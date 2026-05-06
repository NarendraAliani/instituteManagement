from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('students', '0008_rls_policy'),
        ('institutes', '0001_initial'),
    ]

    operations = [
        # 1. Remove the old global unique constraint on enrollment_no
        migrations.AlterField(
            model_name='student',
            name='enrollment_no',
            field=models.CharField(max_length=50),
        ),
        # 2. Add per-institute unique constraint for enrollment_no
        migrations.AddConstraint(
            model_name='student',
            constraint=models.UniqueConstraint(
                fields=['enrollment_no', 'institute'],
                name='unique_enrollment_per_institute',
            ),
        ),
        # 3. Remove the old global unique constraint on certificate_no
        migrations.AlterField(
            model_name='certificate',
            name='certificate_no',
            field=models.CharField(max_length=50),
        ),
        # 4. Add per-institute unique constraint for certificate_no
        migrations.AddConstraint(
            model_name='certificate',
            constraint=models.UniqueConstraint(
                fields=['certificate_no', 'institute'],
                name='unique_cert_per_institute',
            ),
        ),
    ]
