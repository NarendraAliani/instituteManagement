from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction


TENANT_TABLES = [
    "academics_course",
    "academics_faculty",
    "academics_batch",
    "students_enquiry",
    "students_enquiryfollowup",
    "students_student",
    "students_enrollment",
    "students_attendance",
    "students_certificatetemplate",
    "students_certificate",
    "finance_feereceipt",
    "finance_expensecategory",
    "finance_expense",
    "core_auditlog",
    "core_suggestion",
]


class Command(BaseCommand):
    help = "Validate PostgreSQL RLS isolation across tenant tables."

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            self.stdout.write(self.style.WARNING("Skipped: check_rls_integrity requires PostgreSQL."))
            return

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id::text FROM institutes_institute ORDER BY created_at ASC LIMIT 2;"
                )
                rows = cursor.fetchall()

                if len(rows) < 2:
                    self.stdout.write(
                        self.style.WARNING(
                            "Need at least 2 institutes to validate cross-tenant blocking."
                        )
                    )
                    return

                tenant_a, tenant_b = rows[0][0], rows[1][0]
                cursor.execute("SET LOCAL app.is_superadmin = 'false';")
                cursor.execute("SET LOCAL app.current_institute = %s;", [tenant_a])

                failures = []
                for table_name in TENANT_TABLES:
                    cursor.execute(
                        f"SELECT COUNT(*) FROM {table_name} WHERE institute_id::text = %s;",
                        [tenant_b],
                    )
                    visible_cross_tenant = cursor.fetchone()[0]
                    if visible_cross_tenant > 0:
                        failures.append((table_name, visible_cross_tenant))

                if failures:
                    self.stdout.write(self.style.ERROR("RLS integrity check failed:"))
                    for table_name, leaked_count in failures:
                        self.stdout.write(
                            self.style.ERROR(f" - {table_name}: {leaked_count} cross-tenant rows visible")
                        )
                    raise CommandError("Cross-tenant data became visible under tenant-scoped RLS context.")

                self.stdout.write(
                    self.style.SUCCESS(
                        f"RLS integrity check passed for {len(TENANT_TABLES)} tenant tables."
                    )
                )
