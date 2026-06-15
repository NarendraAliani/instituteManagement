from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from finance.models import OnlinePayment, FeeReceipt
from finance.utils import get_razorpay_client, verify_razorpay_signature
from students.models import Enrollment
from core.permissions import permission_required
from core.rbac import P
from django.db import transaction
import json
import logging
import time

logger = logging.getLogger(__name__)

@permission_required(P.FEES_ADD)
def create_razorpay_order(request, enrollment_id):
    """
    Creates a Razorpay order and returns the order_id for the frontend checkout.
    """
    institute = request.user.institute
    if not institute or not institute.is_online_payment_enabled:
        return JsonResponse({'error': 'Online payment is not enabled for this institute.'}, status=400)

    enrollment = get_object_or_404(Enrollment, id=enrollment_id, institute=institute)
    
    # Get amount from POST or use pending balance
    try:
        amount = request.POST.get('amount')
        if not amount:
            amount = enrollment.pending_fee
        
        amount = float(amount)
        if amount <= 0:
            return JsonResponse({'error': 'Invalid payment amount.'}, status=400)
            
        amount_in_paisa = int(amount * 100)
        
        client = get_razorpay_client(institute)
        if not client:
            return JsonResponse({'error': 'Razorpay keys are not configured.'}, status=400)
            
        data = {
            "amount": amount_in_paisa,
            "currency": "INR",
            "receipt": f"ENR_{enrollment.id}_{int(time.time())}"[:40],
            "payment_capture": 1 # Auto-capture payment
        }
        
        order = client.order.create(data=data)
        
        # Track the payment attempt
        payment = OnlinePayment.objects.create(
            institute=institute,
            enrollment=enrollment,
            amount=amount,
            razorpay_order_id=order['id'],
            status=OnlinePayment.Status.PENDING
        )
        
        student = enrollment.student
        return JsonResponse({
            'order_id': order['id'],
            'amount': amount_in_paisa,
            'key_id': institute.razorpay_key_id,
            'institute_name': institute.name,
            'student_name': student.get_full_name(),
            'student_email': student.email or institute.contact_email,
            'student_phone': student.whatsapp_number or institute.contact_phone
        })
        
    except Exception as e:
        logger.error(f"Razorpay Order Creation Failed: {str(e)}")
        return JsonResponse({'error': 'Payment gateway error. Please try again later.'}, status=500)

@csrf_exempt
@permission_required(P.FEES_ADD)
def verify_razorpay_payment(request):
    """
    Verifies the Razorpay payment signature after successful checkout.
    Uses PaymentService for atomic, concurrency-safe processing.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method'}, status=405)
        
    try:
        data = json.loads(request.body)
        razorpay_order_id = data.get('razorpay_order_id')
        razorpay_payment_id = data.get('razorpay_payment_id')
        razorpay_signature = data.get('razorpay_signature')
        
        if not all([razorpay_order_id, razorpay_payment_id, razorpay_signature]):
            return JsonResponse({'error': 'Missing payment credentials'}, status=400)
            
        institute = request.user.institute
        client = get_razorpay_client(institute)
        
        # 1. Immediate Signature Verification
        params_dict = {
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': razorpay_payment_id,
            'razorpay_signature': razorpay_signature
        }
        
        try:
            client.utility.verify_payment_signature(params_dict)
            
            # 2. Hand off to Service for Atomic Processing
            from .services.payments import PaymentService
            payment, created_receipt = PaymentService.process_payment_success(
                order_id=razorpay_order_id,
                payment_id=razorpay_payment_id,
                signature=razorpay_signature,
                payload=data,
                actor=f'user_{request.user.id}',
                ip_address=request.META.get('REMOTE_ADDR')
            )
            
            return JsonResponse({
                'status': 'success', 
                'message': 'Payment verified successfully',
                'order_id': razorpay_order_id
            })
            
        except Exception as sig_err:
            logger.error(f"Signature Verification Failed: {str(sig_err)}")
            # Mark as failed in service
            from .services.payments import PaymentService
            PaymentService.process_payment_failure(
                order_id=razorpay_order_id,
                error_code='SIG_VERIFY_FAILED',
                error_description=str(sig_err),
                payload=data,
                actor=f'user_{request.user.id}',
                ip_address=request.META.get('REMOTE_ADDR')
            )
            return JsonResponse({'error': 'Payment verification failed. Please contact support.'}, status=400)
            
    except Exception as e:
        logger.error(f"Payment Verification View Error: {str(e)}")
        return JsonResponse({'error': 'Server error during verification.'}, status=500)
