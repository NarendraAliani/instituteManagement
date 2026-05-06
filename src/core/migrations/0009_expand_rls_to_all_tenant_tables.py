from django.db import migrations


RLS_TABLES = [
    ("academics_course", "idx_academics_course_institute"),
    ("academics_faculty", "idx_academics_faculty_institute"),
    ("academics_batch", "idx_academics_batch_institute"),
    ("students_enquiry", "idx_students_enquiry_institute"),
    ("students_enquiryfollowup", "idx_students_enquiryfollowup_institute"),
    ("students_student", "idx_students_institute"),
    ("students_enrollment", "idx_students_enrollment_institute"),
    ("students_attendance", "idx_students_attendance_institute"),
    ("students_certificatetemplate", "idx_students_certificatetemplate_institute"),
    ("students_certificate", "idx_students_certificate_institute"),
    ("finance_feereceipt", "idx_finance_feereceipt_institute"),
    ("finance_expensecategory", "idx_finance_expensecategory_institute"),
    ("finance_expense", "idx_finance_expense_institute"),
    ("core_auditlog", "idx_core_auditlog_institute"),
    ("core_suggestion", "idx_core_suggestion_institute"),
]


POLICY_EXPR = """
(
    COALESCE(NULLIF(current_setting('app.is_superadmin', true), ''), 'false')::boolean
    OR institute_id = NULLIF(current_setting('app.current_institute', true), '')::uuid
)
"""


def _apply_rls(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        for table_name, index_name in RLS_TABLES:
            cursor.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;")
            cursor.execute(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;")
            cursor.execute(f"CREATE INDEX IF NOT EXISTS {index_name} ON {table_name}(institute_id);")
            cursor.execute(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table_name};")
            cursor.execute(
                f"""
                CREATE POLICY tenant_isolation_policy ON {table_name}
                FOR ALL
                USING {POLICY_EXPR}
                WITH CHECK {POLICY_EXPR};
                """
            )


def _revert_rls(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        for table_name, index_name in RLS_TABLES:
            cursor.execute(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table_name};")
            cursor.execute(f"DROP INDEX IF EXISTS {index_name};")
            cursor.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")


class Migration(migrations.Migration):

    dependencies = [
        ("academics", "0002_batch_telegram_group_id"),
        ("students", "0008_rls_policy"),
        ("finance", "0003_alter_feereceipt_date"),
        ("core", "0008_alter_saasanalytics_event_type"),
    ]

    operations = [
        migrations.RunPython(_apply_rls, _revert_rls),
    ]

