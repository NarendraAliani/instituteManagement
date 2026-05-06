from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('students', '0007_alter_student_telegram_number_and_more'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Enable Row-Level Security
            ALTER TABLE students_student ENABLE ROW LEVEL SECURITY;
            
            -- Force RLS even for table owners/superusers
            ALTER TABLE students_student FORCE ROW LEVEL SECURITY;

            -- Create Index for RLS Performance
            CREATE INDEX IF NOT EXISTS idx_students_institute ON students_student(institute_id);

            -- Create the tenant isolation policy
            -- SuperAdmins bypass this via the OR current_setting('app.is_superadmin', true) = 'true'
            CREATE POLICY tenant_isolation_policy
            ON students_student
            USING (
                institute_id::text = current_setting('app.current_institute', true)
                OR current_setting('app.is_superadmin', true) = 'true'
            );
            """,
            reverse_sql="""
            DROP POLICY IF EXISTS tenant_isolation_policy ON students_student;
            DROP INDEX IF EXISTS idx_students_institute;
            ALTER TABLE students_student DISABLE ROW LEVEL SECURITY;
            """
        )
    ]
