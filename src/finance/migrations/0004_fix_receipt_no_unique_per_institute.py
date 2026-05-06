from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0003_alter_feereceipt_date'),
        ('institutes', '0001_initial'),
    ]

    operations = [
        # 1. Remove the old global unique constraint on receipt_no
        migrations.AlterField(
            model_name='feereceipt',
            name='receipt_no',
            field=models.CharField(max_length=50),
        ),
        # 2. Add per-institute unique constraint
        migrations.AddConstraint(
            model_name='feereceipt',
            constraint=models.UniqueConstraint(
                fields=['receipt_no', 'institute'],
                name='unique_receipt_per_institute',
            ),
        ),
    ]
