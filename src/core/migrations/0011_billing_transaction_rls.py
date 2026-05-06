from django.db import migrations


def _apply_billing_rls(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("ALTER TABLE institutes_billingtransaction ENABLE ROW LEVEL SECURITY;")
        cursor.execute("ALTER TABLE institutes_billingtransaction FORCE ROW LEVEL SECURITY;")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_institutes_billingtransaction_institute ON institutes_billingtransaction(institute_id);"
        )
        cursor.execute("DROP POLICY IF EXISTS tenant_isolation_policy ON institutes_billingtransaction;")
        cursor.execute(
            """
            CREATE POLICY tenant_isolation_policy ON institutes_billingtransaction
            FOR ALL
            USING (
                COALESCE(NULLIF(current_setting('app.is_superadmin', true), ''), 'false')::boolean
                OR institute_id = NULLIF(current_setting('app.current_institute', true), '')::uuid
            )
            WITH CHECK (
                COALESCE(NULLIF(current_setting('app.is_superadmin', true), ''), 'false')::boolean
                OR institute_id = NULLIF(current_setting('app.current_institute', true), '')::uuid
            );
            """
        )


def _revert_billing_rls(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("DROP POLICY IF EXISTS tenant_isolation_policy ON institutes_billingtransaction;")
        cursor.execute("DROP INDEX IF EXISTS idx_institutes_billingtransaction_institute;")
        cursor.execute("ALTER TABLE institutes_billingtransaction DISABLE ROW LEVEL SECURITY;")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0010_subscription_rls"),
        ("institutes", "0008_billingtransaction_subscription_grace_days_and_more"),
    ]

    operations = [
        migrations.RunPython(_apply_billing_rls, _revert_billing_rls),
    ]

