from django.views.generic import ListView, View, CreateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.urls import reverse_lazy
from django.db.models import Sum
from .models import FeeReceipt, Expense, ExpenseCategory
from students.models import Enrollment
from institutes.models import Institute
from django.template.loader import render_to_string
from django.utils import timezone
import uuid
from core.permissions import PermissionRequiredMixin
from core.rbac import P


class EnrollmentFeeView(PermissionRequiredMixin, ListView):
    required_permission = P.FEES_VIEW
    model = Enrollment
    template_name = 'fees.html'
    context_object_name = 'enrollments'
    
    def get_queryset(self):
        return Enrollment.objects.filter(institute=self.request.user.institute)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        totals = Enrollment.objects.filter(institute=inst).aggregate(
            total_expected=Sum('net_fee')
        )
        total_expected = totals['total_expected'] or 0
        total_collected = FeeReceipt.objects.filter(institute=inst).aggregate(
            total=Sum('amount')
        )['total'] or 0

        context['total_expected'] = total_expected
        context['total_collected'] = total_collected
        context['total_pending'] = total_expected - total_collected
        if inst:
            from django.db.models import Max
            max_no = FeeReceipt.objects.filter(institute=inst).aggregate(
                max_no=Max('receipt_no')
            )['max_no']
            try:
                context['next_receipt_no'] = int(max_no) + 1 if max_no else 1
            except (ValueError, TypeError):
                context['next_receipt_no'] = FeeReceipt.objects.filter(institute=inst).count() + 1
        return context
        
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('fees')
        
        enrollment = Enrollment.objects.filter(id=request.POST.get('enrollment_id'), institute=institute).first()
        if enrollment:
            from django.db.models import Max
            max_no = FeeReceipt.objects.filter(institute=institute).aggregate(
                max_no=Max('receipt_no')
            )['max_no']
            try:
                receipt_seq = int(max_no) + 1 if max_no else 1
            except (ValueError, TypeError):
                receipt_seq = FeeReceipt.objects.filter(institute=institute).count() + 1
            
            receipt_no = str(receipt_seq)
            while FeeReceipt.objects.filter(institute=institute, receipt_no=receipt_no).exists():
                receipt_seq += 1
                receipt_no = str(receipt_seq)
            
            FeeReceipt.objects.create(
                institute=institute,
                enrollment=enrollment,
                receipt_no=receipt_no,
                amount=request.POST.get('amount', 0),
                payment_mode=request.POST.get('payment_mode', 'CASH'),
                transaction_reference=request.POST.get('reference', ''),
                date=request.POST.get('date') or timezone.now().date()
            )
            
            # Update next installment date on enrollment
            next_date = request.POST.get('next_installment_date')
            if next_date:
                enrollment.next_installment_date = next_date
                enrollment.save()
            elif enrollment.pending_fee <= 0:
                # Clear installment date if fully paid
                enrollment.next_installment_date = None
                enrollment.save()
        return redirect('fees')

class ReceiptListView(PermissionRequiredMixin, ListView):
    required_permission = P.RECEIPTS_VIEW
    model = FeeReceipt
    template_name = 'receipts.html'
    context_object_name = 'receipts'

    def get_queryset(self):
        return FeeReceipt.objects.filter(institute=self.request.user.institute)

class ReceiptPDFView(PermissionRequiredMixin, View):
    required_permission = P.RECEIPTS_PDF
    def get(self, request, pk):
        receipt = get_object_or_404(FeeReceipt, pk=pk, institute=request.user.institute)
        return render(request, 'finance/receipt_print_view.html', {'receipt': receipt})

class ExpenseListView(PermissionRequiredMixin, ListView):
    required_permission = P.EXPENSES_VIEW
    model = Expense
    template_name = 'expenses.html'
    context_object_name = 'expenses'

    def get_queryset(self):
        return Expense.objects.filter(institute=self.request.user.institute)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        expenses = Expense.objects.filter(institute=inst)
        context['total_expenses'] = expenses.aggregate(Sum('amount'))['amount__sum'] or 0
        context['cash_expenses'] = expenses.filter(payment_mode='CASH').aggregate(Sum('amount'))['amount__sum'] or 0
        context['online_expenses'] = expenses.filter(payment_mode='ONLINE').aggregate(Sum('amount'))['amount__sum'] or 0
        context['categories'] = ExpenseCategory.objects.filter(institute=inst)
        context['today'] = timezone.now().date()
        return context

    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            return redirect('expenses')
        
        category_id = request.POST.get('category')
        category = ExpenseCategory.objects.filter(id=category_id, institute=institute).first() if category_id else None
        
        Expense.objects.create(
            institute=institute,
            title=request.POST.get('title'),
            category=category,
            amount=request.POST.get('amount'),
            date=request.POST.get('date') or timezone.now().date(),
            vendor_name=request.POST.get('vendor_name'),
            payment_mode=request.POST.get('payment_mode'),
            description=request.POST.get('description'),
            recorded_by=request.user
        )
        return redirect('expenses')

class ExpenseCategoryListView(PermissionRequiredMixin, ListView):
    required_permission = P.EXPENSE_CATEGORIES_VIEW
    model = ExpenseCategory
    template_name = 'expense_categories.html'
    context_object_name = 'categories'
    
    def get_queryset(self):
        return ExpenseCategory.objects.filter(institute=self.request.user.institute)

    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            return redirect('expense_categories')
        
        ExpenseCategory.objects.create(
            institute=institute,
            name=request.POST.get('name'),
            description=request.POST.get('description')
        )
        return redirect('expense_categories')
from .models import FeeReceipt, Expense, ExpenseCategory, OnlinePayment, PaymentAuditLog, FailedWebhookLog
from django.contrib import messages

class PaymentDashboardView(PermissionRequiredMixin, ListView):
    required_permission = P.PAYMENT_DASHBOARD_VIEW
    """
    Unified payment dashboard for SuperAdmins (platform-wide) and 
    Institute Admins (tenant-specific).
    """
    model = OnlinePayment
    template_name = 'finance/payment_dashboard.html'
    context_object_name = 'payments'
    paginate_by = 50

    def get_queryset(self):
        if self.request.user.is_superadmin:
            return OnlinePayment.all_objects.all().order_by('-created_at')
        return OnlinePayment.objects.filter(institute=self.request.user.institute).order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_superadmin:
            context['is_platform_view'] = True
            context['failed_webhooks'] = FailedWebhookLog.all_objects.filter(is_resolved=False)[:10]
            context['total_volume'] = OnlinePayment.all_objects.filter(status='SUCCESS').aggregate(Sum('amount'))['amount__sum'] or 0
        else:
            context['is_platform_view'] = False
            inst = self.request.user.institute
            context['total_collected'] = OnlinePayment.objects.filter(institute=inst, status='SUCCESS').aggregate(Sum('amount'))['amount__sum'] or 0
            context['pending_orders'] = OnlinePayment.objects.filter(institute=inst, status='PENDING').count()
        
        return context

    def post(self, request, *args, **kwargs):
        """
        Handle manual reconciliation and other administrative actions.
        """
        action = request.POST.get('action')
        payment_id = request.POST.get('payment_id')
        
        if action == 'reconcile' and payment_id:
            from .tasks import reconcile_stale_payments
            # For simplicity in this demo, we run it synchronously here if triggered manually
            # In production, this should be delayed to Celery
            payment = get_object_or_404(OnlinePayment, id=payment_id)
            if not request.user.is_superadmin and payment.institute != request.user.institute:
                messages.error(request, "Permission denied.")
                return redirect('payment_dashboard')
            
            # Manual reconciliation logic
            from .utils import get_razorpay_client
            from .services.payments import PaymentService
            try:
                client = get_razorpay_client(payment.institute)
                order = client.order.fetch(payment.razorpay_order_id)
                if order['status'] == 'paid':
                    payments = client.order.payments(payment.razorpay_order_id)
                    if payments['items']:
                        latest = payments['items'][0]
                        PaymentService.process_payment_success(
                            order_id=payment.razorpay_order_id,
                            payment_id=latest['id'],
                            signature='MANUAL_RECONCILE',
                            payload=latest,
                            actor=f'user_{request.user.id}'
                        )
                        messages.success(request, f"Payment {payment.razorpay_order_id} reconciled successfully.")
                else:
                    messages.info(request, f"Order status is still '{order['status']}' on Razorpay.")
            except Exception as e:
                messages.error(request, f"Reconciliation failed: {str(e)}")
        
        return redirect('payment_dashboard')
