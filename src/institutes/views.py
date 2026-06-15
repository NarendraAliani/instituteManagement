from django.views.generic import ListView, View, TemplateView
from django.shortcuts import redirect, get_object_or_404, render
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.utils import timezone
from django.db.models import Count
from .models import Institute, Subscription, BillingTransaction
from .utils import get_active_gateway_config
from core.permissions import PermissionRequiredMixin
from core.rbac import P

class SuperAdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_superadmin

class InstituteListView(SuperAdminRequiredMixin, ListView):
    model = Institute
    template_name = 'institutes.html'
    context_object_name = 'institutes'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        status_filter = self.request.GET.get('status', '').upper().strip()
        subs = Subscription.all_objects.select_related('institute').order_by('-created_at')
        if status_filter in dict(Subscription.Status.choices):
            subs = subs.filter(status=status_filter)
        context['subscriptions'] = subs
        context['subscription_status_filter'] = status_filter
        context['subscription_status_counts'] = Subscription.all_objects.values('status').annotate(total=Count('id'))
        active_subs = Subscription.all_objects.filter(
            status=Subscription.Status.ACTIVE,
            is_active=True,
        )
        context['monthly_revenue'] = sum(sub.monthly_price for sub in active_subs)
        return context

    def post(self, request, *args, **kwargs):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        name = request.POST.get('name')
        subdomain = request.POST.get('subdomain')
        contact_email = request.POST.get('contact_email')
        admin_password = request.POST.get('admin_password')
        contact_phone = request.POST.get('contact_phone')
        address = request.POST.get('address')
        google_form_webhook_secret = request.POST.get('google_form_webhook_secret', '').strip() or None
        
        logo = request.FILES.get('logo')
        signature = request.FILES.get('signature')
        valid_upto = request.POST.get('valid_upto') or None
        is_active = request.POST.get('is_active') == '1'
        
        institute = Institute.objects.create(
            name=name,
            subdomain=subdomain,
            contact_email=contact_email,
            contact_phone=contact_phone,
            address=address,
            logo=logo,
            signature=signature,
            google_form_webhook_secret=google_form_webhook_secret,
            valid_upto=valid_upto,
            is_active=is_active
        )

        Subscription.all_objects.create(
            institute=institute,
            plan_name=Subscription.PlanName.BASIC,
            status=Subscription.Status.ACTIVE,
            start_date=timezone.now(),
            end_date=None,
            is_active=is_active,
            payment_gateway='manual',
            payment_reference=None,
        )
        
        # Create the initial Admin User for this institute
        if contact_email and admin_password:
            User.objects.create_user(
                username=contact_email, # using email as username by default
                email=contact_email,
                password=admin_password,
                institute=institute,
                role=User.Role.INSTITUTE_ADMIN,
                is_staff=True # allow them to potentially use django admin if needed
            )
            messages.success(request, f"Institute '{name}' registered and admin account created.")
            
        return redirect('institutes')

class ToggleInstituteStatusView(SuperAdminRequiredMixin, View):
    def post(self, request, pk):
        institute = get_object_or_404(Institute, pk=pk)
        institute.is_active = not institute.is_active
        institute.save()
        status_text = "activated" if institute.is_active else "deactivated"
        messages.success(request, f"Institute '{institute.name}' has been {status_text}.")
        return redirect(request.META.get('HTTP_REFERER', 'institutes'))


class ApproveSubscriptionView(SuperAdminRequiredMixin, View):
    """SuperAdmin action to approve a pending subscription after verifying payment."""
    def post(self, request, pk):
        from django.db import transaction as db_transaction

        pending_sub = get_object_or_404(
            Subscription.all_objects,
            pk=pk,
            status=Subscription.Status.PENDING_VERIFICATION,
        )
        institute = pending_sub.institute

        with db_transaction.atomic():
            # Deactivate current active subscription
            Subscription.all_objects.filter(
                institute=institute, is_active=True
            ).update(is_active=False)

            # Promote pending subscription to active
            pending_sub.status = Subscription.Status.ACTIVE
            pending_sub.is_active = True
            pending_sub.save(update_fields=['status', 'is_active', 'updated_at'])

            # Mark related billing transaction as SUCCESS
            BillingTransaction.all_objects.filter(
                subscription=pending_sub,
                status=BillingTransaction.Status.PENDING,
            ).update(status=BillingTransaction.Status.SUCCESS)

            # Update institute state
            institute.is_trial = False
            institute.trial_end_date = None
            institute.is_active = True
            institute.save(update_fields=['is_trial', 'trial_end_date', 'is_active', 'updated_at'])

        messages.success(
            request,
            f"Subscription for '{institute.name}' approved and upgraded to {pending_sub.get_plan_name_display()}."
        )
        return redirect(request.META.get('HTTP_REFERER', 'institutes'))

class InstituteSettingsView(PermissionRequiredMixin, View):
    """Allows Institute Admins to update their own institute branding and settings."""
    template_name = 'institute_settings.html'
    required_permission = P.INSTITUTE_SETTINGS_VIEW

    def get(self, request):
        if request.user.is_superadmin:
            messages.info(request, 'Super Admins manage institutes from the Institutes page.')
            return redirect('institutes')
        institute = request.user.institute
        return render(request, self.template_name, {'institute': institute})

    def post(self, request):
        if request.user.is_superadmin:
            return redirect('institutes')
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute associated with your account.')
            return redirect('dashboard')

        institute.name = request.POST.get('name', institute.name).strip()
        institute.contact_email = request.POST.get('contact_email', institute.contact_email).strip()
        institute.contact_phone = request.POST.get('contact_phone', institute.contact_phone or '').strip()
        institute.address = request.POST.get('address', institute.address or '').strip()
        institute.telegram_bot_token = request.POST.get('telegram_bot_token', institute.telegram_bot_token or '').strip() or None
        institute.telegram_chat_id = request.POST.get('telegram_chat_id', institute.telegram_chat_id or '').strip() or None
        
        # Razorpay Settings
        institute.razorpay_key_id = request.POST.get('razorpay_key_id', institute.razorpay_key_id or '').strip() or None
        new_secret = request.POST.get('razorpay_key_secret', '').strip()
        if new_secret:
            institute.razorpay_key_secret = new_secret
        new_webhook_secret = request.POST.get('razorpay_webhook_secret', '').strip()
        if new_webhook_secret:
            institute.razorpay_webhook_secret = new_webhook_secret
        institute.is_online_payment_enabled = request.POST.get('is_online_payment_enabled') == 'on'

        if 'logo' in request.FILES:
            institute.logo = request.FILES['logo']
        if 'signature' in request.FILES:
            institute.signature = request.FILES['signature']

        # Option to clear images
        if request.POST.get('clear_logo') == '1' and not request.FILES.get('logo'):
            institute.logo = None
        if request.POST.get('clear_signature') == '1' and not request.FILES.get('signature'):
            institute.signature = None

        institute.save()
        messages.success(request, 'Institute settings updated successfully.')
        return redirect('institute_settings')


class SubscriptionView(PermissionRequiredMixin, TemplateView):
    template_name = 'subscription.html'
    required_permission = P.SUBSCRIPTION_VIEW

    def get(self, request, *args, **kwargs):
        if request.user.is_superadmin:
            return redirect('institutes')
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        institute = self.request.user.institute
        subscription = institute.current_subscription if institute else None
        context['institute'] = institute
        context['subscription'] = subscription
        context['plan_config'] = Subscription.PLAN_FEATURES
        if institute:
            context['billing_transactions'] = BillingTransaction.all_objects.filter(
                institute=institute
            ).order_by('-created_at')[:20]
            # Check for any pending verification subscription
            context['pending_subscription'] = Subscription.all_objects.filter(
                institute=institute,
                status=Subscription.Status.PENDING_VERIFICATION,
            ).order_by('-created_at').first()
        return context


class UpgradePlanView(PermissionRequiredMixin, View):
    template_name = 'upgrade_plan.html'
    required_permission = P.SUBSCRIPTION_CHANGE

    def get(self, request, *args, **kwargs):
        if request.user.is_superadmin:
            return redirect('institutes')
        institute = request.user.institute
        gateway_cfg = get_active_gateway_config("razorpay", institute=institute)
        return render(request, self.template_name, {
            'plan_config': Subscription.PLAN_FEATURES,
            'current_subscription': institute.current_subscription if institute else None,
            'razorpay_key_id': gateway_cfg.key_id if gateway_cfg else "",
        })

    def post(self, request, *args, **kwargs):
        if request.user.is_superadmin:
            return redirect('institutes')

        institute = request.user.institute
        if not institute:
            messages.error(request, "No institute linked with this account.")
            return redirect('dashboard')

        selected_plan = request.POST.get('plan_name', '').upper().strip()
        payment_reference = (request.POST.get('payment_reference') or '').strip() or None
        payment_gateway = (request.POST.get('payment_gateway') or '').strip() or None

        if selected_plan not in dict(Subscription.PlanName.choices):
            messages.error(request, "Invalid plan selected.")
            return redirect('upgrade_plan')

        if not payment_gateway:
            payment_gateway = 'manual'

        # Determine if this is a verified online payment
        is_verified_payment = (
            payment_gateway == 'razorpay'
            and payment_reference
            and len(payment_reference) > 5  # Razorpay IDs are long alphanumeric strings
        )

        try:
            from django.db import transaction as db_transaction
            import time

            with db_transaction.atomic():
                if is_verified_payment:
                    # --- VERIFIED PAYMENT: Activate immediately ---
                    Subscription.all_objects.filter(institute=institute, is_active=True).update(is_active=False)

                    new_subscription = Subscription.all_objects.create(
                        institute=institute,
                        plan_name=selected_plan,
                        status=Subscription.Status.ACTIVE,
                        start_date=timezone.now(),
                        end_date=None,
                        is_active=True,
                        payment_reference=payment_reference,
                        payment_gateway=payment_gateway,
                    )

                    ref_id = payment_reference
                    base_ref = ref_id
                    counter = 1
                    while BillingTransaction.all_objects.filter(reference_id=ref_id).exists():
                        ref_id = f"{base_ref}-{counter}"
                        counter += 1

                    BillingTransaction.all_objects.create(
                        institute=institute,
                        subscription=new_subscription,
                        amount=new_subscription.monthly_price,
                        status=BillingTransaction.Status.SUCCESS,
                        payment_gateway=payment_gateway,
                        reference_id=ref_id,
                    )

                    # Update institute state
                    institute.is_trial = False
                    institute.trial_end_date = None
                    institute.is_active = True
                    institute.save(update_fields=['is_trial', 'trial_end_date', 'is_active', 'updated_at'])

                    messages.success(
                        request,
                        f"Payment verified! Your plan has been upgraded to {selected_plan}. Full access is now enabled."
                    )

                else:
                    # --- UNVERIFIED / MANUAL: Create as Pending Verification ---
                    # Do NOT deactivate current plan — keep it running until verified
                    new_subscription = Subscription.all_objects.create(
                        institute=institute,
                        plan_name=selected_plan,
                        status=Subscription.Status.PENDING_VERIFICATION,
                        start_date=timezone.now(),
                        end_date=None,
                        is_active=False,  # Not active until verified
                        payment_reference=payment_reference,
                        payment_gateway=payment_gateway,
                    )

                    ref_id = payment_reference or f"pending-{int(time.time())}-{str(institute.id)[:8]}"
                    base_ref = ref_id
                    counter = 1
                    while BillingTransaction.all_objects.filter(reference_id=ref_id).exists():
                        ref_id = f"{base_ref}-{counter}"
                        counter += 1

                    BillingTransaction.all_objects.create(
                        institute=institute,
                        subscription=new_subscription,
                        amount=new_subscription.monthly_price,
                        status=BillingTransaction.Status.PENDING,
                        payment_gateway=payment_gateway,
                        reference_id=ref_id,
                    )

                    messages.info(
                        request,
                        f"Your request to upgrade to {selected_plan} has been submitted. "
                        f"The plan will be activated after payment verification by the admin."
                    )

        except Exception as e:
            messages.error(request, f"Failed to process plan change: {str(e)}")

        return redirect('subscription')
