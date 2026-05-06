from django.db import migrations


def _apply_subscription_rls(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("ALTER TABLE institutes_subscription ENABLE ROW LEVEL SECURITY;")
        cursor.execute("ALTER TABLE institutes_subscription FORCE ROW LEVEL SECURITY;")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_institutes_subscription_institute ON institutes_subscription(institute_id);"
        )
        cursor.execute("DROP POLICY IF EXISTS tenant_isolation_policy ON institutes_subscription;")
        cursor.execute(
            """
            CREATE POLICY tenant_isolation_policy ON institutes_subscription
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


def _revert_subscription_rls(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("DROP POLICY IF EXISTS tenant_isolation_policy ON institutes_subscription;")
        cursor.execute("DROP INDEX IF EXISTS idx_institutes_subscription_institute;")
        cursor.execute("ALTER TABLE institutes_subscription DISABLE ROW LEVEL SECURITY;")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0009_expand_rls_to_all_tenant_tables"),
        ("institutes", "0007_subscription"),
    ]

    operations = [
        migrations.RunPython(_apply_subscription_rls, _revert_subscription_rls),
    ]

