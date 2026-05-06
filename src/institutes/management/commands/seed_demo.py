import random
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db import transaction

from institutes.models import Institute, Subscription
from academics.models import Course, Batch, Faculty
from students.models import Student, Enrollment, Enquiry
from finance.models import FeeReceipt, Expense, ExpenseCategory
from core.models import SystemMetrics, AuditLog
from communications.models import CommunicationLog, WhatsAppProvider

User = get_user_model()

class Command(BaseCommand):
    help = 'Seeds realistic demo data for EduSuite IMS presentation.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('🌱 Starting EduSuite IMS Demo Data Seeding...'))
        
        try:
            from faker import Faker
        except ImportError:
            self.stdout.write(self.style.ERROR('Faker not found. Run pip install faker first.'))
            return

        fake = Faker(['en_IN']) # Indian names and addresses
        
        with transaction.atomic():
            self.seed_institutes(fake)
            self.seed_superadmin_metrics()
            
        self.stdout.write(self.style.SUCCESS('🚀 Demo data seeding completed successfully!'))

    def seed_institutes(self, fake):
        demo_institutes = [
            {'name': 'Global Tech Academy', 'tagline': 'Empowering Future Engineers', 'plan': 'PREMIUM'},
            {'name': 'St. Mary’s International School', 'tagline': 'Excellence in Education', 'plan': 'BUSINESS'},
            {'name': 'Sunrise Arts & Science College', 'tagline': 'Shaping Creative Minds', 'plan': 'BASIC'},
        ]

        for inst_data in demo_institutes:
            self.stdout.write(f"  - Seeding Institute: {inst_data['name']}")
            
            # Create Institute
            inst = Institute.objects.create(
                name=inst_data['name'],
                subdomain=inst_data['name'].lower().replace(' ', '-').replace('’', ''),
                email=f"admin@{inst_data['name'].lower().split()[0]}.edu",
                phone=fake.phone_number()[:15],
                address=fake.address(),
                is_trial=False,
                is_currently_valid=True
            )

            # Create Admin User
            admin_user = User.objects.create_user(
                username=f"admin_{inst.subdomain}",
                email=inst.email,
                password='password123',
                first_name='Admin',
                last_name=inst.name.split()[0],
                institute=inst,
                role='ADMIN'
            )

            # Create Faculty
            faculty_list = []
            for _ in range(5):
                f_user = User.objects.create_user(
                    username=fake.user_name() + str(random.randint(10, 99)),
                    email=fake.email(),
                    password='password123',
                    first_name=fake.first_name(),
                    last_name=fake.last_name(),
                    institute=inst,
                    role='STAFF'
                )
                faculty = Faculty.objects.create(
                    user=f_user,
                    institute=inst,
                    specialization=random.choice(['Mathematics', 'Physics', 'Digital Marketing', 'Python', 'History']),
                    experience_years=random.randint(2, 15)
                )
                faculty_list.append(faculty)

            # Create Courses & Batches
            courses = []
            for c_name in ['Computer Science', 'Business Management', 'Digital Arts']:
                course = Course.objects.create(
                    name=c_name,
                    code=c_name[:3].upper() + str(random.randint(100, 999)),
                    institute=inst,
                    duration_months=6,
                    total_fees=random.choice([15000, 25000, 45000])
                )
                courses.append(course)
                
                # Create 2 Batches per course
                for i in range(1, 3):
                    batch = Batch.objects.create(
                        name=f"{c_name} - Batch {i}",
                        course=course,
                        institute=inst,
                        faculty=random.choice(faculty_list),
                        start_date=timezone.now().date() - timedelta(days=60),
                        end_date=timezone.now().date() + timedelta(days=120),
                        max_students=30,
                        is_active=True
                    )
                    
                    # Seed Students & Enrollments
                    for _ in range(random.randint(10, 20)):
                        student_first = fake.first_name()
                        student_last = fake.last_name()
                        student = Student.objects.create(
                            institute=inst,
                            first_name=student_first,
                            last_name=student_last,
                            email=fake.email(),
                            phone=fake.phone_number()[:15],
                            enrollment_no=f"ST-{inst.id}-{random.randint(1000, 9999)}",
                            guardian_name=fake.name(),
                            guardian_phone=fake.phone_number()[:15]
                        )
                        
                        enrollment = Enrollment.objects.create(
                            student=student,
                            batch=batch,
                            institute=inst,
                            status='ACTIVE',
                            total_fees=course.total_fees,
                            paid_fees=random.choice([0, course.total_fees/2, course.total_fees])
                        )
                        
                        # Seed Fees if paid
                        if enrollment.paid_fees > 0:
                            FeeReceipt.objects.create(
                                enrollment=enrollment,
                                institute=inst,
                                amount=enrollment.paid_fees,
                                payment_method=random.choice(['CASH', 'UPI', 'BANK_TRANSFER']),
                                remarks='Monthly Installment'
                            )

            # Seed Expenses
            cat = ExpenseCategory.objects.create(name='General', institute=inst)
            for _ in range(10):
                Expense.objects.create(
                    institute=inst,
                    category=cat,
                    title=random.choice(['Electricity Bill', 'Marketing', 'Office Supplies', 'Internet']),
                    amount=random.uniform(500, 5000),
                    date=timezone.now().date() - timedelta(days=random.randint(0, 30))
                )

    def seed_superadmin_metrics(self):
        self.stdout.write("  - Seeding Global Metrics...")
        today = timezone.now().date()
        for i in range(30, -1, -1):
            date = today - timedelta(days=i)
            SystemMetrics.objects.update_or_create(
                date=date,
                defaults={
                    'total_students': 150 + (30 - i) * 5,
                    'total_revenue': 250000 + (30 - i) * 15000,
                    'active_institutes': 3
                }
            )
