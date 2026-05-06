from celery import shared_task
from config.celery import TenantAwareTask
from core.tenant import get_current_institute
import logging

from .models import CommunicationLog, CommunicationTemplate
from .services import NotificationService

logger = logging.getLogger('communications')

@shared_task(base=TenantAwareTask, bind=True, max_retries=3)
def send_whatsapp_message(self, log_id: int, institute_id=None, is_superadmin=False):
    """
    Asynchronous Celery task to send a WhatsApp message.
    Features:
    - Retries automatically up to 3 times on failure.
    - Tenant-aware routing.
    """
    try:
        log_entry = CommunicationLog.objects.get(id=log_id)
    except CommunicationLog.DoesNotExist:
        logger.error(f"CommunicationLog {log_id} not found. Aborting.")
        return False

    success = NotificationService.process_message(log_entry)
    
    if not success and log_entry.retry_count < self.max_retries:
        # Retry with exponential backoff (e.g. 60s, 120s, 240s)
        countdown = 60 * (2 ** log_entry.retry_count)
        logger.warning(f"Retrying message {log_id} in {countdown} seconds.")
        raise self.retry(countdown=countdown)
    
    return success

@shared_task(base=TenantAwareTask)
def bulk_send_whatsapp_broadcast(template_id: int, recipient_list: list, institute_id=None, is_superadmin=False):
    """
    Spawns individual tasks for mass broadcasting.
    recipient_list: [{'name': 'John Doe', 'phone': '1234567890', 'context': {'amount': '500'}}]
    """
    try:
        template = CommunicationTemplate.objects.get(id=template_id)
    except CommunicationTemplate.DoesNotExist:
        return False

    for recipient in recipient_list:
        # Simple string formatting for variables
        body = template.body
        context = recipient.get('context', {})
        for key, value in context.items():
            body = body.replace(f"{{{key}}}", str(value))
        
        # Create log entry
        log_entry = CommunicationLog.objects.create(
            recipient_name=recipient['name'],
            phone_number=recipient['phone'],
            template_used=template,
            message_body=body,
            institute_id=institute_id
        )
        
        # Queue individual task to prevent one failure failing the whole batch
        send_whatsapp_message.delay(
            log_id=log_entry.id, 
            institute_id=institute_id,
            is_superadmin=is_superadmin
        )
    
    return True
