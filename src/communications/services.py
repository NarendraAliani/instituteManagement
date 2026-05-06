import requests
import logging
from abc import ABC, abstractmethod
from typing import Tuple, Dict, Any

from .models import WhatsAppProvider, ProviderType

logger = logging.getLogger('communications')

class BaseWhatsAppProvider(ABC):
    """
    Abstract Base Class representing a generic WhatsApp API Provider.
    """
    def __init__(self, provider_config: WhatsAppProvider):
        self.config = provider_config

    @abstractmethod
    def send_message(self, phone_number: str, message_body: str) -> Tuple[bool, str, str]:
        """
        Sends a message to the specified phone number.
        Returns: (Success: bool, ProviderMessageID: str, ErrorMessage: str)
        """
        pass

class TwilioWhatsAppProvider(BaseWhatsAppProvider):
    def send_message(self, phone_number: str, message_body: str) -> Tuple[bool, str, str]:
        """
        Implementation for Twilio WhatsApp API.
        Requires requests library since we don't assume twilio SDK is installed.
        """
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.config.api_key}/Messages.json"
        
        # Twilio expects numbers in whatsapp:+1234567890 format
        if not phone_number.startswith('whatsapp:'):
            formatted_number = f"whatsapp:{phone_number}"
        else:
            formatted_number = phone_number

        from_number = self.config.phone_number_id
        if not from_number.startswith('whatsapp:'):
            from_number = f"whatsapp:{from_number}"

        payload = {
            'To': formatted_number,
            'From': from_number,
            'Body': message_body
        }

        try:
            response = requests.post(
                url, 
                data=payload, 
                auth=(self.config.api_key, self.config.api_secret),
                timeout=10
            )
            data = response.json()
            if response.status_code in [200, 201]:
                return True, data.get('sid', ''), ""
            else:
                error_msg = data.get('message', 'Unknown Twilio Error')
                logger.error(f"Twilio Error: {error_msg}")
                return False, "", error_msg
        except requests.exceptions.RequestException as e:
            logger.error(f"Twilio Network Error: {str(e)}")
            return False, "", str(e)

class MetaWhatsAppProvider(BaseWhatsAppProvider):
    def send_message(self, phone_number: str, message_body: str) -> Tuple[bool, str, str]:
        """
        Implementation for Official Meta Cloud API.
        """
        # Meta API URL format: https://graph.facebook.com/v17.0/{phone_number_id}/messages
        url = f"https://graph.facebook.com/v17.0/{self.config.phone_number_id}/messages"
        
        # Meta expects numbers without the '+' sign
        clean_number = phone_number.replace('+', '').replace('whatsapp:', '')

        headers = {
            'Authorization': f"Bearer {self.config.api_key}",
            'Content-Type': 'application/json'
        }

        payload = {
            "messaging_product": "whatsapp",
            "to": clean_number,
            "type": "text",
            "text": {
                "body": message_body
            }
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=10)
            data = response.json()
            if response.status_code in [200, 201]:
                message_id = data.get('messages', [{}])[0].get('id', '')
                return True, message_id, ""
            else:
                error_msg = data.get('error', {}).get('message', 'Unknown Meta Error')
                logger.error(f"Meta API Error: {error_msg}")
                return False, "", error_msg
        except requests.exceptions.RequestException as e:
            logger.error(f"Meta Network Error: {str(e)}")
            return False, "", str(e)


class NotificationService:
    """
    Service layer coordinating the communication logic.
    """
    @staticmethod
    def get_provider(provider_config: WhatsAppProvider) -> BaseWhatsAppProvider:
        if provider_config.provider_type == ProviderType.TWILIO:
            return TwilioWhatsAppProvider(provider_config)
        elif provider_config.provider_type == ProviderType.META:
            return MetaWhatsAppProvider(provider_config)
        raise ValueError(f"Unsupported provider type: {provider_config.provider_type}")

    @staticmethod
    def process_message(log_entry) -> bool:
        """
        Dispatches the message log to the appropriate provider.
        """
        from django.utils import timezone
        
        # Fetch active provider for the tenant
        provider_config = WhatsAppProvider.objects.filter(is_active=True).first()
        if not provider_config:
            log_entry.status = 'FAILED'
            log_entry.error_message = "No active WhatsApp provider configured for this institute."
            log_entry.save()
            return False

        try:
            provider = NotificationService.get_provider(provider_config)
            success, message_id, error = provider.send_message(
                phone_number=log_entry.phone_number,
                message_body=log_entry.message_body
            )

            if success:
                log_entry.status = 'SENT'
                log_entry.provider_message_id = message_id
                log_entry.sent_at = timezone.now()
            else:
                log_entry.status = 'FAILED'
                log_entry.error_message = error
                log_entry.retry_count += 1
            
            log_entry.save()
            return success

        except Exception as e:
            logger.exception("Failed to process message")
            log_entry.status = 'FAILED'
            log_entry.error_message = str(e)
            log_entry.retry_count += 1
            log_entry.save()
            return False
