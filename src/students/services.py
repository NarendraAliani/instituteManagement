from .models import Student
from core.tenant import get_current_institute
from django.core.exceptions import ValidationError

class StudentService:
    @staticmethod
    def register_student(data, files, institute=None):
        """
        Business logic to register a new student.
        Handles enrollment number generation and validation.
        """
        if not institute:
            institute = get_current_institute()
            
        if not institute:
            raise ValidationError("Institute context is required to register a student.")

        # Generate sequential enrollment number using max to avoid collisions after deletions
        from django.db.models import Max
        max_no = Student.objects.filter(institute=institute).aggregate(
            max_no=Max('enrollment_no')
        )['max_no']
        
        # Try to parse the max as integer; if it fails, fall back to count
        try:
            enrollment_seq = int(max_no) + 1 if max_no else 1
        except (ValueError, TypeError):
            enrollment_seq = Student.objects.filter(institute=institute).count() + 1
        
        enrollment_no = str(enrollment_seq)
        while Student.objects.filter(institute=institute, enrollment_no=enrollment_no).exists():
            enrollment_seq += 1
            enrollment_no = str(enrollment_seq)
            
        student = Student(
            institute=institute,
            enrollment_no=enrollment_no,
            first_name=data.get('first_name', 'Unknown'),
            middle_name=data.get('middle_name', ''),
            last_name=data.get('last_name', ''),
            father_first_name=data.get('father_first_name', ''),
            father_middle_name=data.get('father_middle_name', ''),
            father_last_name=data.get('father_last_name', ''),
            dob=data.get('dob') or None,
            gender=data.get('gender') or None,
            email=data.get('email', ''),
            whatsapp_number=data.get('whatsapp_number', ''),
            telegram_number=data.get('telegram_number', ''),
            address=data.get('address', ''),
            qualification=data.get('qualification', ''),
            occupation=data.get('occupation', 'Student'),
            college_name=data.get('college_name', ''),
            source_medium=data.get('source_medium', '')
        )
        
        # Clean data using model methods
        student.full_clean()
        
        if 'photo' in files:
            student.photo = files['photo']
        if 'id_proof' in files:
            student.id_proof = files['id_proof']
            
        student.save()
        return student
