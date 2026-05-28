"""
Email service for sending payment receipts and notifications.
"""
import logging
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from django.utils.html import strip_tags

logger = logging.getLogger('communications')


class EmailService:
    """
    Service for sending transactional emails including payment receipts.
    """
    
    @staticmethod
    def send_payment_receipt(institute, subscription, billing_intent, user_email=None):
        """
        Send payment receipt email after successful subscription payment.
        
        Args:
            institute: Institute instance
            subscription: Subscription instance
            billing_intent: BillingOrderIntent instance with payment details
            user_email: Optional email override (defaults to institute contact_email)
        
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        try:
            recipient_email = user_email or institute.contact_email
            if not recipient_email:
                logger.warning(f"No email address for institute {institute.id}")
                return False
            
            # Prepare context for email template
            context = {
                'institute': institute,
                'subscription': subscription,
                'billing_intent': billing_intent,
                'plan_name': subscription.get_plan_name_display(),
                'amount': billing_intent.payable_amount,
                'discount': billing_intent.discount_amount,
                'base_amount': billing_intent.base_amount,
                'promo_code': billing_intent.promo_code,
                'payment_id': billing_intent.razorpay_payment_id,
                'order_id': billing_intent.razorpay_order_id,
                'payment_date': billing_intent.updated_at,
                'valid_from': subscription.start_date,
                'valid_until': subscription.end_date,
            }
            
            # Render email templates
            subject = f'Payment Receipt - {institute.name} - {subscription.get_plan_name_display()} Plan'
            html_content = render_to_string('emails/payment_receipt.html', context)
            text_content = strip_tags(html_content)
            
            # Create email
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[recipient_email],
            )
            email.attach_alternative(html_content, "text/html")
            
            # Send email
            email.send(fail_silently=False)
            
            logger.info(f"Payment receipt sent to {recipient_email} for institute {institute.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send payment receipt for institute {institute.id}: {str(e)}")
            return False
    
    @staticmethod
    def send_subscription_activated(institute, subscription, user_email=None):
        """
        Send notification when subscription is activated.
        
        Args:
            institute: Institute instance
            subscription: Subscription instance
            user_email: Optional email override
        
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        try:
            recipient_email = user_email or institute.contact_email
            if not recipient_email:
                logger.warning(f"No email address for institute {institute.id}")
                return False
            
            context = {
                'institute': institute,
                'subscription': subscription,
                'plan_name': subscription.get_plan_name_display(),
                'valid_from': subscription.start_date,
                'valid_until': subscription.end_date,
            }
            
            subject = f'Subscription Activated - {institute.name}'
            html_content = render_to_string('emails/subscription_activated.html', context)
            text_content = strip_tags(html_content)
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[recipient_email],
            )
            email.attach_alternative(html_content, "text/html")
            email.send(fail_silently=False)
            
            logger.info(f"Subscription activation email sent to {recipient_email} for institute {institute.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send subscription activation email for institute {institute.id}: {str(e)}")
            return False
    
    @staticmethod
    def send_payment_failed(institute, billing_intent, user_email=None):
        """
        Send notification when payment fails.
        
        Args:
            institute: Institute instance
            billing_intent: BillingOrderIntent instance
            user_email: Optional email override
        
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        try:
            recipient_email = user_email or institute.contact_email
            if not recipient_email:
                logger.warning(f"No email address for institute {institute.id}")
                return False
            
            context = {
                'institute': institute,
                'billing_intent': billing_intent,
                'plan_name': billing_intent.plan_name,
                'amount': billing_intent.payable_amount,
                'failure_reason': billing_intent.failure_reason,
            }
            
            subject = f'Payment Failed - {institute.name}'
            html_content = render_to_string('emails/payment_failed.html', context)
            text_content = strip_tags(html_content)
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[recipient_email],
            )
            email.attach_alternative(html_content, "text/html")
            email.send(fail_silently=False)
            
            logger.info(f"Payment failed email sent to {recipient_email} for institute {institute.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send payment failed email for institute {institute.id}: {str(e)}")
            return False
