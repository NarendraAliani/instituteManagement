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

class EnrollmentFeeView(LoginRequiredMixin, ListView):
    model = Enrollment
    template_name = 'fees.html'
    context_object_name = 'enrollments'
    
    def get_queryset(self):
        return Enrollment.objects.filter(institute=self.request.user.institute)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        enrollments = Enrollment.objects.filter(institute=inst)
        total_expected = sum(enr.net_fee for enr in enrollments)
        total_collected = sum(enr.total_paid for enr in enrollments)
        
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

class ReceiptListView(LoginRequiredMixin, ListView):
    model = FeeReceipt
    template_name = 'receipts.html'
    context_object_name = 'receipts'
    
    def get_queryset(self):
        return FeeReceipt.objects.filter(institute=self.request.user.institute)

class ReceiptPDFView(LoginRequiredMixin, View):
    def get(self, request, pk):
        receipt = get_object_or_404(FeeReceipt, pk=pk, institute=request.user.institute)
        return render(request, 'finance/receipt_print_view.html', {'receipt': receipt})

class ExpenseListView(LoginRequiredMixin, ListView):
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

class ExpenseCategoryListView(LoginRequiredMixin, ListView):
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
