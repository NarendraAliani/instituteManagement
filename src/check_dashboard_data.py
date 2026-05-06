import os
import django
import sys

# Set up Django environment
sys.path.append('d:/IMS/src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import User
from students.models import Student, Enquiry
from institutes.models import Institute

def check_data():
    try:
        user = User.objects.get(username='Admin')
        print(f"User: {user.username}")
        print(f"Role: {user.role}")
        print(f"Institute: {user.institute}")
        
        if user.institute:
            inst = user.institute
            student_count = Student.objects.filter(institute=inst).count()
            active_student_count = Student.objects.filter(institute=inst, status='ACTIVE').count()
            enquiry_count = Enquiry.objects.filter(institute=inst).count()
            
            print(f"Institute Name: {inst.name}")
            print(f"Total Students: {student_count}")
            print(f"Active Students: {active_student_count}")
            print(f"Total Enquiries: {enquiry_count}")
        else:
            print("No institute linked to this user.")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_data()
