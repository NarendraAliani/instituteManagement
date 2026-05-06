import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from students.models import Student
from academics.models import Course, Batch
from finance.models import FeeReceipt

def strip_prefix(value, prefixes):
    if not value:
        return value
    for p in prefixes:
        if value.startswith(p):
            return value[len(p):]
    return value

def migrate():
    print("Starting data migration to numeric IDs...")

    # 1. Students
    students = Student.objects.all()
    print(f"Updating {students.count()} Student records...")
    for s in students:
        old_no = s.enrollment_no
        new_no = strip_prefix(old_no, ['STU-'])
        if old_no != new_no:
            s.enrollment_no = new_no
            s.save(update_fields=['enrollment_no'])
            print(f"  Student: {old_no} -> {new_no}")

    # 2. Courses
    courses = Course.objects.all()
    print(f"Updating {courses.count()} Course records...")
    for c in courses:
        old_code = c.code
        new_code = strip_prefix(old_code, ['CRS-'])
        if old_code != new_code:
            c.code = new_code
            c.save(update_fields=['code'])
            print(f"  Course: {old_code} -> {new_code}")

    # 3. Fee Receipts
    receipts = FeeReceipt.objects.all()
    print(f"Updating {receipts.count()} FeeReceipt records...")
    for r in receipts:
        old_no = r.receipt_no
        new_no = strip_prefix(old_no, ['REC-', 'RCP-'])
        if old_no != new_no:
            r.receipt_no = new_no
            r.save(update_fields=['receipt_no'])
            print(f"  Receipt: {old_no} -> {new_no}")

    # 4. Batches
    batches = Batch.objects.all()
    print(f"Updating {batches.count()} Batch records...")
    for b in batches:
        old_name = b.batch_name
        # Strip 'B' prefix if it exists and is followed by a number
        new_name = strip_prefix(old_name, ['B'])
        if old_name != new_name and new_name.isdigit():
            b.batch_name = new_name
            b.save(update_fields=['batch_name'])
            print(f"  Batch: {old_name} -> {new_name}")

    print("Migration completed successfully.")

if __name__ == "__main__":
    migrate()
