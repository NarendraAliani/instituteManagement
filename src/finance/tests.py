from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model

from accounts.models import User
from academics.models import Course
from core.tenant import set_current_institute, set_tenant_bypass
from finance.models import OnlinePayment, PaymentAuditLog, FeeReceipt
from finance.services.payments import PaymentService
from finance.tasks import _expire_payment
from institutes.models import Institute
from students.models import Student, Enrollment


class PaymentServiceTests(TestCase):
    def setUp(self):
        self.institute = Institute.objects.create(
            name="Test Institute",
            subdomain="test-institute",
            contact_email="admin@test.com",
        )
        self.user_model = get_user_model()
        self.user = self.user_model.objects.create_user(
            username="admin@test.com",
            email="admin@test.com",
            password="testpass123",
            role=User.Role.INSTITUTE_ADMIN,
            institute=self.institute,
        )
        self.course = Course.objects.create(
            institute=self.institute,
            code="C-101",
            name="Core Course",
            duration_value=3,
            standard_fee="5000.00",
        )
        self.student = Student.objects.create(
            institute=self.institute,
            enrollment_no="ENR-001",
            first_name="Asha",
            last_name="Kumar",
            whatsapp_number="9999999999",
            occupation="Student",
        )
        self.enrollment = Enrollment.objects.create(
            institute=self.institute,
            student=self.student,
            course=self.course,
            base_fee="5000.00",
            discount="0.00",
            net_fee="5000.00",
        )
        set_current_institute(self.institute)
        set_tenant_bypass(False)

    def tearDown(self):
        set_current_institute(None)
        set_tenant_bypass(False)

    def test_process_payment_success_creates_receipt_and_audit(self):
        payment = OnlinePayment.objects.create(
            institute=self.institute,
            enrollment=self.enrollment,
            amount="1500.00",
            razorpay_order_id="order_test_001",
        )

        updated_payment, created = PaymentService.process_payment_success(
            order_id=payment.razorpay_order_id,
            payment_id="pay_test_001",
            signature="sig_test_001",
            payload={"event": "payment.captured"},
            actor="webhook",
        )

        self.assertTrue(created)
        self.assertEqual(updated_payment.status, OnlinePayment.Status.SUCCESS)
        self.assertTrue(FeeReceipt.all_objects.filter(institute=self.institute, transaction_reference="pay_test_001").exists())
        self.assertEqual(
            PaymentAuditLog.all_objects.filter(online_payment=payment, event_type=PaymentAuditLog.EventType.STATUS_CHANGE).count(),
            1,
        )

    def test_process_payment_success_is_idempotent(self):
        payment = OnlinePayment.objects.create(
            institute=self.institute,
            enrollment=self.enrollment,
            amount="1500.00",
            razorpay_order_id="order_test_002",
            status=OnlinePayment.Status.SUCCESS,
            razorpay_payment_id="pay_existing",
        )

        updated_payment, created = PaymentService.process_payment_success(
            order_id=payment.razorpay_order_id,
            payment_id="pay_existing",
            signature="sig_existing",
            payload=None,
        )

        self.assertFalse(created)
        self.assertEqual(updated_payment.id, payment.id)


class ReconciliationTaskTests(TestCase):
    def setUp(self):
        self.institute = Institute.objects.create(
            name="Reconcile Institute",
            subdomain="reconcile-institute",
            contact_email="admin@reconcile.test",
        )
        self.course = Course.objects.create(
            institute=self.institute,
            code="RC-101",
            name="Reconcile Course",
            duration_value=6,
            standard_fee="7000.00",
        )
        self.student = Student.objects.create(
            institute=self.institute,
            enrollment_no="RC-001",
            first_name="Ravi",
            last_name="Sharma",
            whatsapp_number="8888888888",
            occupation="Student",
        )
        self.enrollment = Enrollment.objects.create(
            institute=self.institute,
            student=self.student,
            course=self.course,
            base_fee="7000.00",
            discount="0.00",
            net_fee="7000.00",
        )
        set_current_institute(self.institute)
        set_tenant_bypass(False)

    def tearDown(self):
        set_current_institute(None)
        set_tenant_bypass(False)

    def test_expire_payment_records_correct_status_before(self):
        payment = OnlinePayment.objects.create(
            institute=self.institute,
            enrollment=self.enrollment,
            amount="2000.00",
            razorpay_order_id="order_reconcile_001",
            status=OnlinePayment.Status.PENDING,
            created_at=timezone.now() - timedelta(days=3),
        )

        _expire_payment(payment)

        payment.refresh_from_db()
        self.assertEqual(payment.status, OnlinePayment.Status.EXPIRED)
        audit = PaymentAuditLog.all_objects.get(online_payment=payment)
        self.assertEqual(audit.status_before, OnlinePayment.Status.PENDING)
        self.assertEqual(audit.status_after, OnlinePayment.Status.EXPIRED)
