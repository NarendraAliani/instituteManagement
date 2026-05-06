from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('institutes', '0001_initial'), # Adjust to your actual initial migration
    ]

    operations = [
        # 1. Enable RLS on core tables
        migrations.RunSQL(
            sql="""
            -- Function to check if the current user is a SuperAdmin (bypassing RLS)
            CREATE OR REPLACE FUNCTION is_superadmin() RETURNS BOOLEAN AS $$
            BEGIN
                RETURN current_setting('app.is_superadmin', True) = 'true';
            END;
            $$ LANGUAGE plpgsql;

            -- Apply RLS to AuditLog
            ALTER TABLE core_auditlog ENABLE ROW LEVEL SECURITY;
            CREATE POLICY auditlog_isolation_policy ON core_auditlog
            USING (is_superadmin() OR institute_id = current_setting('app.current_institute', True)::INTEGER);

            -- Apply RLS to Suggestion
            ALTER TABLE core_suggestion ENABLE ROW LEVEL SECURITY;
            CREATE POLICY suggestion_isolation_policy ON core_suggestion
            USING (is_superadmin() OR institute_id = current_setting('app.current_institute', True)::INTEGER);

            -- Apply RLS to Students
            ALTER TABLE students_student ENABLE ROW LEVEL SECURITY;
            CREATE POLICY student_isolation_policy ON students_student
            USING (is_superadmin() OR institute_id = current_setting('app.current_institute', True)::INTEGER);

            -- Apply RLS to Enrollments
            ALTER TABLE students_enrollment ENABLE ROW LEVEL SECURITY;
            CREATE POLICY enrollment_isolation_policy ON students_enrollment
            USING (is_superadmin() OR institute_id = current_setting('app.current_institute', True)::INTEGER);

            -- Apply RLS to Fees
            ALTER TABLE finance_feereceipt ENABLE ROW LEVEL SECURITY;
            CREATE POLICY feereceipt_isolation_policy ON finance_feereceipt
            USING (is_superadmin() OR institute_id = current_setting('app.current_institute', True)::INTEGER);
            """,
            reverse_sql="""
            DROP POLICY IF EXISTS auditlog_isolation_policy ON core_auditlog;
            ALTER TABLE core_auditlog DISABLE ROW LEVEL SECURITY;
            -- Repeat for other tables...
            """
        ),
    ]
