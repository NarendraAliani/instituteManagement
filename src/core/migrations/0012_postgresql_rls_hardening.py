from django.db import migrations


FORWARD_SQL = """
-- Function to check if the current user is a SuperAdmin (bypassing RLS)
CREATE OR REPLACE FUNCTION is_superadmin() RETURNS BOOLEAN AS $$
BEGIN
    RETURN current_setting('app.is_superadmin', True) = 'true';
END;
$$ LANGUAGE plpgsql;

-- Helper: safe current institute UUID (empty string -> NULL)
-- NOTE: app.current_institute is set by middleware per request.
CREATE OR REPLACE FUNCTION current_institute_uuid() RETURNS uuid AS $$
DECLARE
    v text;
BEGIN
    v := nullif(current_setting('app.current_institute', true), '');
    IF v IS NULL THEN
        RETURN NULL;
    END IF;
    RETURN v::uuid;
END;
$$ LANGUAGE plpgsql;

-- Apply RLS to AuditLog
ALTER TABLE core_auditlog ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS auditlog_isolation_policy ON core_auditlog;
CREATE POLICY auditlog_isolation_policy ON core_auditlog
USING (is_superadmin() OR institute_id = current_institute_uuid());

-- Apply RLS to Suggestion
ALTER TABLE core_suggestion ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS suggestion_isolation_policy ON core_suggestion;
CREATE POLICY suggestion_isolation_policy ON core_suggestion
USING (is_superadmin() OR institute_id = current_institute_uuid());

-- Apply RLS to Students
ALTER TABLE students_student ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS student_isolation_policy ON students_student;
CREATE POLICY student_isolation_policy ON students_student
USING (is_superadmin() OR institute_id = current_institute_uuid());

-- Apply RLS to Enrollments
ALTER TABLE students_enrollment ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS enrollment_isolation_policy ON students_enrollment;
CREATE POLICY enrollment_isolation_policy ON students_enrollment
USING (is_superadmin() OR institute_id = current_institute_uuid());

-- Apply RLS to Fees
ALTER TABLE finance_feereceipt ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS feereceipt_isolation_policy ON finance_feereceipt;
CREATE POLICY feereceipt_isolation_policy ON finance_feereceipt
USING (is_superadmin() OR institute_id = current_institute_uuid());
"""

REVERSE_SQL = """
DROP POLICY IF EXISTS auditlog_isolation_policy ON core_auditlog;
ALTER TABLE core_auditlog DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS suggestion_isolation_policy ON core_suggestion;
ALTER TABLE core_suggestion DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS student_isolation_policy ON students_student;
ALTER TABLE students_student DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS enrollment_isolation_policy ON students_enrollment;
ALTER TABLE students_enrollment DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS feereceipt_isolation_policy ON finance_feereceipt;
ALTER TABLE finance_feereceipt DISABLE ROW LEVEL SECURITY;

DROP FUNCTION IF EXISTS current_institute_uuid();
DROP FUNCTION IF EXISTS is_superadmin();
"""


def _run_postgres_only(schema_editor, sql):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(sql)

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0011_billing_transaction_rls'),
        ('institutes', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(
            code=lambda apps, schema_editor: _run_postgres_only(schema_editor, FORWARD_SQL),
            reverse_code=lambda apps, schema_editor: _run_postgres_only(schema_editor, REVERSE_SQL),
        ),
    ]
