from django.db import migrations


FORWARD_SQL = """
-- Enable Row-Level Security
ALTER TABLE students_student ENABLE ROW LEVEL SECURITY;

-- Force RLS even for table owners/superusers
ALTER TABLE students_student FORCE ROW LEVEL SECURITY;

-- Create Index for RLS Performance
CREATE INDEX IF NOT EXISTS idx_students_institute ON students_student(institute_id);

-- Create the tenant isolation policy
-- SuperAdmins bypass this via app.is_superadmin
DROP POLICY IF EXISTS tenant_isolation_policy ON students_student;
CREATE POLICY tenant_isolation_policy
ON students_student
USING (
    institute_id::text = current_setting('app.current_institute', true)
    OR current_setting('app.is_superadmin', true) = 'true'
);
"""

REVERSE_SQL = """
DROP POLICY IF EXISTS tenant_isolation_policy ON students_student;
DROP INDEX IF EXISTS idx_students_institute;
ALTER TABLE students_student DISABLE ROW LEVEL SECURITY;
"""


def _run_postgres_only(schema_editor, sql):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(sql)

class Migration(migrations.Migration):

    dependencies = [
        ('students', '0007_alter_student_telegram_number_and_more'),
    ]

    operations = [
        migrations.RunPython(
            code=lambda apps, schema_editor: _run_postgres_only(schema_editor, FORWARD_SQL),
            reverse_code=lambda apps, schema_editor: _run_postgres_only(schema_editor, REVERSE_SQL),
        ),
    ]
