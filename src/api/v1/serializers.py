from rest_framework import serializers
from students.models import Student
from finance.models import FeeReceipt

class StudentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Student
        fields = ['id', 'enrollment_no', 'first_name', 'last_name', 'email', 'whatsapp_number', 'status', 'created_at']
        read_only_fields = ['enrollment_no', 'institute']

class FeeReceiptSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='enrollment.student.get_full_name', read_only=True)
    course_name = serializers.CharField(source='enrollment.course.name', read_only=True)
    
    class Meta:
        model = FeeReceipt
        fields = ['id', 'receipt_no', 'amount', 'payment_mode', 'date', 'student_name', 'course_name', 'transaction_reference']
        read_only_fields = ['receipt_no', 'institute']
