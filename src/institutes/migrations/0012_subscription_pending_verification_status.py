from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('institutes', '0011_fix_billing_ref_unique_per_institute'),
    ]

    operations = [
        migrations.AlterField(
            model_name='subscription',
            name='status',
            field=models.CharField(
                choices=[
                    ('TRIAL', 'Trial'),
                    ('ACTIVE', 'Active'),
                    ('PENDING_VERIFICATION', 'Pending Verification'),
                    ('EXPIRED', 'Expired'),
                    ('SUSPENDED', 'Suspended'),
                ],
                default='TRIAL',
                max_length=25,
            ),
        ),
    ]
