from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('institutes', '0010_alter_paymentgatewayconfig_key_secret_and_more'),
    ]

    operations = [
        # Remove the old global unique constraint on reference_id
        migrations.AlterField(
            model_name='billingtransaction',
            name='reference_id',
            field=models.CharField(max_length=255),
        ),
        # Add per-institute unique constraint
        migrations.AddConstraint(
            model_name='billingtransaction',
            constraint=models.UniqueConstraint(
                fields=['reference_id', 'institute'],
                name='unique_billing_ref_per_institute',
            ),
        ),
    ]
