"""
Idempotent seed command for multi-role/multi-tenant testing.

Creates:
  - Institute "Alpha Academy"   (subdomain: alpha)
  - Institute "Beta Institute"  (subdomain: beta)
  - For each institute: INSTITUTE_ADMIN, STAFF, STUDENT users
  - 1 global SUPER_ADMIN (no institute)
  - Sample courses, batches, faculty, students, enrollments, one fee receipt
    per institute so every list view has data.

Run:  python manage.py seed_test_data
Re-runnable: uses get_or_create everywhere; safe to run on an existing DB.
Prints all credentials at the end.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from academics.models import Course, Batch, Faculty
from finance.models import FeeReceipt, ExpenseCategory
from institutes.models import Institute, Subscription
from students.models import Student, Enrollment


INSTITUTES = [
    {
        "name": "Alpha Academy",
        "subdomain": "alpha",
        "contact_email": "contact@alpha.test",
        "contact_phone": "9000000001",
    },
    {
        "name": "Beta Institute",
        "subdomain": "beta",
        "contact_email": "contact@beta.test",
        "contact_phone": "9000000002",
    },
]

# username / password / role / institute (None = super admin)
SUPER_ADMIN_CREDS = ("superadmin@test.com", "Admin@1234")


class Command(BaseCommand):
    help = "Seeds 2 institutes + all 4 roles for integration/manual testing (idempotent)."

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("=== Seeding test data ==="))

        # ── Super Admin ───────────────────────────────────────────────────────
        sa_user = self._ensure_user(
            username=SUPER_ADMIN_CREDS[0],
            password=SUPER_ADMIN_CREDS[1],
            role=User.Role.SUPER_ADMIN,
            institute=None,
            first_name="Super",
            last_name="Admin",
        )

        created_users = [("SUPER_ADMIN", sa_user.username, SUPER_ADMIN_CREDS[1], "—")]

        for cfg in INSTITUTES:
            institute = self._ensure_institute(cfg)
            self._ensure_subscription(institute)
            self._ensure_academic_data(institute)

            for role, suffix, label in [
                (User.Role.INSTITUTE_ADMIN, "ia", "Institute Admin"),
                (User.Role.STAFF,           "staff", "Staff"),
                (User.Role.STUDENT,         "student", "Student"),
            ]:
                slug = cfg["subdomain"]
                username = f"{slug}.{suffix}@test.com"
                password = f"{label.replace(' ','')}@1234"
                user = self._ensure_user(
                    username=username,
                    password=password,
                    role=role,
                    institute=institute,
                    first_name=label,
                    last_name=cfg["name"].split()[0],
                )
                created_users.append((label, username, password, cfg["name"]))

        # ── Summary ──────────────────────────────────────────────────────────
        self.stdout.write(self.style.SUCCESS("\nSeeding complete. Credentials:\n"))
        self.stdout.write(
            f"  {'ROLE':<20} {'USERNAME':<35} {'PASSWORD':<25} {'INSTITUTE'}\n"
        )
        self.stdout.write("  " + "-" * 90)
        for role, uname, pwd, inst in created_users:
            self.stdout.write(f"  {role:<20} {uname:<35} {pwd:<25} {inst}")
        self.stdout.write("")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _ensure_institute(self, cfg: dict) -> Institute:
        institute, created = Institute.objects.get_or_create(
            subdomain=cfg["subdomain"],
            defaults={
                "name": cfg["name"],
                "contact_email": cfg["contact_email"],
                "contact_phone": cfg["contact_phone"],
                "is_active": True,
                "is_trial": False,
            },
        )
        if not created:
            self.stdout.write(f"  Institute '{institute.name}' already exists — skipping create.")
        else:
            self.stdout.write(f"  Created institute: {institute.name}")
        return institute

    def _ensure_subscription(self, institute: Institute):
        active = Subscription.all_objects.filter(institute=institute, is_active=True).first()
        if not active:
            Subscription.all_objects.create(
                institute=institute,
                plan_name=Subscription.PlanName.PRO,
                status=Subscription.Status.ACTIVE,
                start_date=timezone.now(),
                end_date=timezone.now() + timedelta(days=365),
                is_active=True,
                payment_gateway="internal",
            )
            self.stdout.write(f"  Created PRO subscription for {institute.name}")

    def _ensure_academic_data(self, institute: Institute):
        # Use all_objects throughout: management commands run without a request
        # context so TenantManager returns .none(), but all_objects bypasses it.
        slug = institute.subdomain.upper()

        today = date.today()

        # Faculty — use first() to tolerate pre-existing demo data
        faculty = Faculty.all_objects.filter(institute=institute).first()
        if not faculty:
            faculty = Faculty.all_objects.create(
                institute=institute,
                name=f"{institute.name.split()[0]} Trainer",
                specialization="General",
                contact_1="9000000099",
            )

        # Course
        course = Course.all_objects.filter(institute=institute, code=f"{slug}-101").first()
        if not course:
            course = Course.all_objects.create(
                institute=institute,
                code=f"{slug}-101",
                name=f"{institute.name.split()[0]} Foundation Course",
                duration_value=3,
                standard_fee=Decimal("5000.00"),
            )

        # Batch
        batch = Batch.all_objects.filter(institute=institute, batch_name=f"{slug}-Batch-A").first()
        if not batch:
            batch = Batch.all_objects.create(
                institute=institute,
                batch_name=f"{slug}-Batch-A",
                course=course,
                faculty=faculty,
                max_students=30,
                start_date=today,
                expected_end_date=today + timedelta(days=90),
                days_pattern="Mon,Wed,Fri",
                start_time="09:00:00",
                end_time="11:00:00",
                is_active=True,
            )

        # Student
        student = Student.all_objects.filter(institute=institute, enrollment_no=f"{slug}001").first()
        if not student:
            student = Student.all_objects.create(
                institute=institute,
                enrollment_no=f"{slug}001",
                first_name="Test",
                last_name="Student",
                whatsapp_number="9111111111",
                occupation="Student",
                status=Student.Status.ACTIVE,
            )

        # Enrollment
        enrollment = Enrollment.all_objects.filter(institute=institute, student=student, course=course).first()
        enr_created = False
        if not enrollment:
            enrollment = Enrollment.all_objects.create(
                institute=institute,
                student=student,
                course=course,
                batch=batch,
                base_fee=Decimal("5000.00"),
                discount=Decimal("0.00"),
                net_fee=Decimal("5000.00"),
                status=Enrollment.Status.ENROLLED,
            )
            enr_created = True

        # Fee Receipt
        if enr_created or not FeeReceipt.all_objects.filter(institute=institute).exists():
            if not FeeReceipt.all_objects.filter(institute=institute, receipt_no=f"{slug}-RCP-001").exists():
                FeeReceipt.all_objects.create(
                    institute=institute,
                    receipt_no=f"{slug}-RCP-001",
                    enrollment=enrollment,
                    amount=Decimal("2000.00"),
                    payment_mode=FeeReceipt.PaymentMode.CASH,
                    date=today,
                )

        # Expense Category
        if not ExpenseCategory.all_objects.filter(institute=institute, name="Office Supplies").exists():
            ExpenseCategory.all_objects.create(
                institute=institute,
                name="Office Supplies",
            )

    def _ensure_user(
        self,
        username: str,
        password: str,
        role: str,
        institute,
        first_name: str = "",
        last_name: str = "",
    ) -> User:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": username,
                "first_name": first_name,
                "last_name": last_name,
                "role": role,
                "institute": institute,
                "is_active": True,
            },
        )
        if created:
            user.set_password(password)
            user.save()
        return user
