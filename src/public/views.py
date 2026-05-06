from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import user_passes_test
from django.core.management import call_command
from .models import Lead, DemoRequest
from accounts.models import User
from institutes.models import Institute, Subscription
from core.models import SaaSAnalytics


def _split_full_name(full_name):
    """
    Split a full name into Django's first_name and last_name fields.
    """
    cleaned = (full_name or '').strip()
    if not cleaned:
        return '', ''
    parts = cleaned.split(None, 1)
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else ''
    return first_name, last_name

def demo_request_view(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        institute_name = request.POST.get('institute_name')
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        students = request.POST.get('students')
        message = request.POST.get('message')

        if name and institute_name and phone:
            DemoRequest.objects.create(
                name=name,
                institute_name=institute_name,
                phone=phone,
                email=email,
                students=students,
                message=message
            )
            messages.success(request, "Success! We've received your demo request. Our team will contact you shortly.")
            return redirect('public:home')
        else:
            messages.error(request, "Please fill in all required fields.")
    return redirect('public:home')

def home_view(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        email = request.POST.get('email')
        institute_name = request.POST.get('institute_name')
        phone_number = request.POST.get('phone_number')
        message = request.POST.get('message')

        if full_name and email:
            Lead.objects.create(
                full_name=full_name,
                email=email,
                institute_name=institute_name,
                phone_number=phone_number,
                message=message
            )
            messages.success(request, "Thank you! Your request has been received. We'll contact you shortly.")
            return redirect('public:home')
        else:
            messages.error(request, "Please provide your name and email.")
    return render(request, 'public/home.html')

def demo_login_view(request):
    """
    Auto-logins the special demo user. Ensures data is fresh and tracks session.
    """
    try:
        # 1. Ensure Demo Institute exists
        demo_inst, _ = Institute.objects.get_or_create(
            subdomain='demo',
            defaults={
                'name': 'EduSuite Demo Academy',
                'contact_email': 'demo@edusuite.com',
                'is_trial': False
            }
        )
        
        # 2. Ensure Demo User exists
        user, created = User.objects.get_or_create(
            username='demo',
            defaults={
                'email': 'demo@edusuite.com',
                'first_name': 'Demo',
                'last_name': 'Account',
                'institute': demo_inst,
                'role': User.Role.STAFF,
                'is_active': True
            }
        )
        
        if created:
            user.set_password('password')
            user.save()

        Subscription.all_objects.get_or_create(
            institute=demo_inst,
            status=Subscription.Status.ACTIVE,
            defaults={
                'plan_name': Subscription.PlanName.ENTERPRISE,
                'start_date': timezone.now(),
                'end_date': None,
                'is_active': True,
                'payment_gateway': 'internal',
                'payment_reference': 'demo-seed',
            }
        )

        # 3. Smart Seeding: Seed data if missing OR last reset was > 24 hours ago
        from students.models import Student
        from django.utils import timezone
        
        needs_seed = False
        if not Student.objects.filter(institute=demo_inst).exists():
            needs_seed = True
        elif demo_inst.last_demo_reset:
            # If last reset was more than 24 hours ago
            if (timezone.now() - demo_inst.last_demo_reset).total_seconds() > 86400:
                needs_seed = True
        else:
            needs_seed = True
            
        if needs_seed:
            call_command('seed_demo_data')
        
        # 4. Track Analytics
        SaaSAnalytics.objects.create(
            event_type='DEMO_SESSION',
            institute=demo_inst,
            user=user,
            metadata={
                'ip': request.META.get('REMOTE_ADDR'), 
                'user_agent': request.META.get('HTTP_USER_AGENT'),
                'was_reset': needs_seed
            }
        )

        # 5. Log in and redirect
        login(request, user)
        messages.info(request, "Welcome to the EduSuite Sandbox! Explore freely—data modification is disabled.")
        return redirect('dashboard')
        
    except Exception as e:
        messages.error(request, f"Demo system is currently undergoing maintenance. Please try again later.")
        return redirect('public:home')

def signup_view(request):
    """
    Handles trial signup by creating a new Institute and Admin user. Tracks signup.
    """
    if request.method == 'POST':
        institute_name = request.POST.get('institute_name')
        full_name = request.POST.get('full_name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        password = request.POST.get('password')

        if institute_name and full_name and email and password:
            first_name, last_name = _split_full_name(full_name)

            # Check if user already exists
            if User.objects.filter(email=email).exists():
                messages.error(request, "A user with this email already exists.")
                return render(request, 'public/signup.html')

            # Create Institute (Tenant)
            subdomain = institute_name.lower().replace(' ', '-')[:30]
            # Handle subdomain collisions
            base_subdomain = subdomain
            counter = 1
            while Institute.objects.filter(subdomain=subdomain).exists():
                subdomain = f"{base_subdomain}-{counter}"
                counter += 1

            institute = Institute.objects.create(
                name=institute_name,
                subdomain=subdomain,
                contact_email=email,
                contact_phone=phone,
                is_trial=True,
                trial_end_date=timezone.now() + timezone.timedelta(days=7)
            )

            Subscription.all_objects.create(
                institute=institute,
                plan_name=Subscription.PlanName.BASIC,
                status=Subscription.Status.TRIAL,
                start_date=timezone.now(),
                end_date=institute.trial_end_date,
                is_active=True,
            )

            # Create Admin User
            user = User.objects.create_user(
                username=email,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                institute=institute,
                role=User.Role.INSTITUTE_ADMIN,
            )
            
            # Track Analytics
            SaaSAnalytics.objects.create(
                event_type='TRIAL_SIGNUP',
                institute=institute,
                user=user,
                metadata={'source': 'landing_page'}
            )
            
            login(request, user)
            messages.success(request, f"Welcome to EduSuite IMS! Your 7-day trial for {institute_name} has started.")
            return redirect('dashboard')
        else:
            messages.error(request, "Please fill in all fields correctly.")
            
    return render(request, 'public/signup.html')

def trial_expired_view(request):
    return render(request, 'public/trial_expired.html')

def faq_view(request): return render(request, 'public/faq.html')
def privacy_policy_view(request): return render(request, 'public/privacy.html')
def terms_of_service_view(request): return render(request, 'public/terms.html')
def cookie_policy_view(request): return render(request, 'public/cookies.html')

def is_superadmin(user):
    return user.is_authenticated and user.is_superadmin

@user_passes_test(is_superadmin)
def lead_list_view(request):
    leads = Lead.objects.all()
    demo_requests = DemoRequest.objects.all()
    total_leads_count = leads.count()
    total_demos_count = demo_requests.count()
    today = timezone.now().date()
    leads_today = leads.filter(created_at__date=today).count()
    converted_count = leads.filter(status='CONVERTED').count()
    conversion_rate = round((converted_count / total_leads_count) * 100, 1) if total_leads_count > 0 else 0
    
    return render(request, 'public/enquiries.html', {
        'leads': leads, 'demo_requests': demo_requests,
        'total_leads': total_leads_count + total_demos_count,
        'leads_today': leads_today, 'conversion_rate': conversion_rate, 'today': today
    })

@user_passes_test(is_superadmin)
def update_lead_status(request, pk, status):
    lead = get_object_or_404(Lead, pk=pk)
    if status in Lead.Status.values:
        lead.status = status
        lead.is_processed = (status != 'NEW')
        lead.save()
        messages.success(request, f"Lead status updated to {lead.get_status_display()}")
    return redirect('public:enquiries')

@user_passes_test(is_superadmin)
def update_demo_status(request, pk, status):
    demo = get_object_or_404(DemoRequest, pk=pk)
    if status in DemoRequest.Status.values:
        demo.status = status
        demo.is_processed = (status != 'NEW')
        demo.save()
        messages.success(request, f"Demo Request status updated to {demo.get_status_display()}")
    return redirect('public:enquiries')

@user_passes_test(is_superadmin)
def toggle_lead_status(request, pk):
    lead = Lead.objects.get(pk=pk)
    lead.is_processed = not lead.is_processed
    lead.status = 'CONTACTED' if lead.is_processed else 'NEW'
    lead.save()
    return redirect('public:enquiries')
