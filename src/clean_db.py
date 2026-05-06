import os
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from students.models import Student

def clean_duplicates():
    print("Finding duplicate emails per institute...")
    
    # Keep track of seen emails per institute
    seen = set()
    duplicates_fixed = 0
    
    # Fix all existing empty strings to NULL to avoid SQLite unique constraint issues
    empty_students = Student.objects.filter(email="")
    for s in empty_students:
        s.email = None
        s.save(update_fields=['email'])

    # We order by created_at so we keep the first one
    students = Student.objects.exclude(email__isnull=True).order_by('created_at')
    
    for student in students:
        key = (student.institute_id, student.email)
        if key in seen:
            print(f"Fixing duplicate: {student.email} for {student.get_full_name()}")
            # Set to None instead of empty string because SQLite treats NULLs as unique
            student.email = None
            student.save(update_fields=['email'])
            duplicates_fixed += 1
        else:
            seen.add(key)
            
    print(f"Done. Fixed {duplicates_fixed} duplicates.")

if __name__ == '__main__':
    clean_duplicates()
