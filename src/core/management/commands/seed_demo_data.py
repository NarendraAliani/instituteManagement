import random
from datetime import datetime, timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from institutes.models import Institute, Subscription
from students.models import Student, Enrollment
from academics.models import Course, Batch, Faculty
from finance.models import ExpenseCategory


class Command(BaseCommand):
    help = 'Seeds the Demo Institute with realistic sample data.'

    def handle(self, *args, **options):
        self.stdout.write("Seeding demo data...")

        demo_inst, created = Institute.objects.get_or_create(
            subdomain='demo',
            defaults={
                'name': 'EduSuite Demo Academy',
                'contact_email': 'demo@edusuite.com',
                'is_trial': False,
            }
        )

        if not created:
            self.stdout.write("Resetting existing demo records...")
            Enrollment.objects.filter(institute=demo_inst).delete()
            Student.objects.filter(institute=demo_inst).delete()
            Batch.objects.filter(institute=demo_inst).delete()
            Course.objects.filter(institute=demo_inst).delete()
            Faculty.objects.filter(institute=demo_inst).delete()
            ExpenseCategory.objects.filter(institute=demo_inst).delete()
            Subscription.all_objects.filter(institute=demo_inst, is_active=True).update(is_active=False)

        user, user_created = User.objects.get_or_create(
            username='demo',
            defaults={
                'email': 'demo@edusuite.com',
                'first_name': 'Demo',
                'last_name': 'Admin',
                'institute': demo_inst,
                'role': User.Role.STAFF,
                'is_active': True,
            }
        )
        if user_created:
            user.set_password('password')
            user.save()

        Subscription.all_objects.create(
            institute=demo_inst,
            plan_name=Subscription.PlanName.ENTERPRISE,
            status=Subscription.Status.ACTIVE,
            start_date=timezone.now(),
            end_date=None,
            is_active=True,
            payment_gateway='internal',
            payment_reference='demo-seed',
        )

        courses = [
            Course.objects.create(
                institute=demo_inst,
                name="Full Stack Web Dev",
                code="FSWD",
                description="Learn MERN stack",
                duration_value=6,
                duration_type=Course.DurationType.MONTHS,
                standard_fee=35000,
            ),
            Course.objects.create(
                institute=demo_inst,
                name="Data Science Pro",
                code="DSP",
                description="Python and Machine Learning",
                duration_value=8,
                duration_type=Course.DurationType.MONTHS,
                standard_fee=48000,
            ),
            Course.objects.create(
                institute=demo_inst,
                name="Digital Marketing",
                code="DMKT",
                description="SEO and Social Media",
                duration_value=4,
                duration_type=Course.DurationType.MONTHS,
                standard_fee=22000,
            ),
        ]

        faculty = Faculty.objects.create(
            institute=demo_inst,
            name='Demo Faculty',
            specialization='General',
            contact_1='9999999999',
        )

        batches = []
        for course in courses:
            batches.append(
                Batch.objects.create(
                    institute=demo_inst,
                    course=course,
                    faculty=faculty,
                    batch_name=f"{course.code} - Morning Batch",
                    start_date=timezone.now().date(),
                    expected_end_date=timezone.now().date() + timedelta(days=120),
                    days_pattern='Mon,Wed,Fri',
                    start_time=datetime.strptime('10:00', '%H:%M').time(),
                    end_time=datetime.strptime('12:00', '%H:%M').time(),
                )
            )

        first_names = ["Rahul", "Sneha", "Amit", "Priya", "Vikram", "Anjali", "Suresh", "Megha"]
        last_names = ["Sharma", "Verma", "Gupta", "Patel", "Singh", "Jain", "Reddy", "Nair"]

        for i in range(15):
            first_name = random.choice(first_names)
            last_name = random.choice(last_names)
            student = Student.objects.create(
                institute=demo_inst,
                enrollment_no=f"DEMO-{1000 + i}",
                first_name=first_name,
                last_name=last_name,
                email=f"{first_name.lower()}.{last_name.lower()}{i}@example.com",
                whatsapp_number=f"9876543{i:03d}",
                telegram_number=f"9876543{i:03d}",
                occupation='Student',
                gender=random.choice([Student.Gender.MALE, Student.Gender.FEMALE]),
            )

            batch = random.choice(batches)
            Enrollment.objects.create(
                institute=demo_inst,
                student=student,
                course=batch.course,
                batch=batch,
                base_fee=batch.course.standard_fee,
                discount=0,
                net_fee=batch.course.standard_fee,
            )

        ExpenseCategory.objects.create(institute=demo_inst, name="Rent", description="Monthly office rent")
        ExpenseCategory.objects.create(institute=demo_inst, name="Utilities", description="Electricity and internet")

        demo_inst.last_demo_reset = timezone.now()
        demo_inst.is_trial = False
        demo_inst.save(update_fields=['last_demo_reset', 'is_trial', 'updated_at'])

        self.stdout.write(self.style.SUCCESS('Successfully seeded demo institute data.'))
