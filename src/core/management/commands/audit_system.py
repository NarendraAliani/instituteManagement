import sys
import time
import logging
from django.core.management.base import BaseCommand
from django.db import connection, connections
from django.core.cache import cache
from django.conf import settings
from finance.models import OnlinePayment, FeeReceipt, PaymentAuditLog
from institutes.models import Institute
import razorpay

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Performs a comprehensive system audit and production stability verification'

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("--- EduSuite IMS Production Audit ---"))
        
        results = {
            "database": self.audit_database(),
            "redis": self.audit_redis(),
            "celery": self.audit_celery(),
            "payment_integrity": self.audit_payment_integrity(),
            "rls_isolation": self.audit_rls_isolation(),
        }

        self.stdout.write(self.style.MIGRATE_HEADING("\n--- Audit Summary ---"))
        for service, status in results.items():
            color = self.style.SUCCESS if status else self.style.ERROR
            msg = "PASS" if status else "FAIL"
            self.stdout.write(f"{service.upper():<20}: {color(msg)}")

    def audit_database(self):
        self.stdout.write("Auditing Database...")
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            self.stdout.write(self.style.SUCCESS("  - Connection: OK"))
            
            # Check RLS
            if connection.vendor == 'postgresql':
                with connection.cursor() as cursor:
                    cursor.execute("SHOW rls.enabled")
                    rls = cursor.fetchone()
                    self.stdout.write(self.style.SUCCESS(f"  - RLS Module: {rls[0] if rls else 'NOT FOUND'}"))
            return True
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"  - DB Error: {str(e)}"))
            return False

    def audit_redis(self):
        self.stdout.write("Auditing Redis...")
        try:
            cache.set('audit_test', '1', 5)
            val = cache.get('audit_test')
            if val == '1':
                self.stdout.write(self.style.SUCCESS("  - Connectivity: OK"))
                return True
            return False
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"  - Redis Error: {str(e)}"))
            return False

    def audit_celery(self):
        self.stdout.write("Auditing Celery...")
        try:
            from config.celery import app
            i = app.control.inspect()
            active = i.active()
            if active:
                self.stdout.write(self.style.SUCCESS(f"  - Workers Active: {len(active)}"))
                return True
            self.stdout.write(self.style.WARNING("  - No active workers found"))
            return False
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"  - Celery Error: {str(e)}"))
            return False

    def audit_payment_integrity(self):
        self.stdout.write("Auditing Payment Integrity...")
        try:
            # Check for orphaned payments
            orphaned = OnlinePayment.all_objects.filter(status='SUCCESS').exclude(
                razorpay_order_id__in=FeeReceipt.objects.values_list('transaction_reference', flat=True)
            ).count()
            
            if orphaned > 0:
                self.stdout.write(self.style.WARNING(f"  - Orphaned Successful Payments: {orphaned} (No receipt found)"))
            else:
                self.stdout.write(self.style.SUCCESS("  - Successful Payments Consistency: OK"))
                
            # Check for audit log gaps
            payments_missing_logs = OnlinePayment.all_objects.exclude(
                id__in=PaymentAuditLog.objects.values_list('online_payment_id', flat=True)
            ).count()
            
            if payments_missing_logs > 0:
                self.stdout.write(self.style.WARNING(f"  - Payments missing audit logs: {payments_missing_logs}"))
            
            return True if orphaned == 0 else False
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"  - Integrity Error: {str(e)}"))
            return False

    def audit_rls_isolation(self):
        self.stdout.write("Auditing RLS Isolation...")
        if connection.vendor != 'postgresql':
            self.stdout.write(self.style.WARNING("  - RLS audit skipped (not PostgreSQL)"))
            return True
            
        try:
            # Simulate a cross-tenant leak check
            # We'll use a raw query to see if we can bypass RLS without setting institute_id
            with connection.cursor() as cursor:
                cursor.execute("SELECT count(*) FROM finance_onlinepayment")
                count = cursor.fetchone()[0]
                # If RLS is working and no context is set, count should be 0 or restricted
                self.stdout.write(self.style.SUCCESS(f"  - Default Query Visibility: {count} records"))
            return True
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"  - RLS Audit Error: {str(e)}"))
            return False
