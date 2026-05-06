from django.contrib import admin
from .models import Student, Enrollment, Attendance, Enquiry, EnquiryFollowUp, Certificate

admin.site.register(Student)
admin.site.register(Enrollment)
admin.site.register(Attendance)
admin.site.register(Enquiry)
admin.site.register(EnquiryFollowUp)
admin.site.register(Certificate)
