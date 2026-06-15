from django.views.generic import ListView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import json
from .models import Student, Enrollment, Attendance, Certificate, CertificateTemplate, Enquiry, EnquiryFollowUp
from academics.models import Course, Batch
from institutes.models import Institute
from django.template.loader import render_to_string
from core.permissions import PermissionRequiredMixin
from core.rbac import P


class StudentListView(PermissionRequiredMixin, ListView):
    required_permission = P.STUDENTS_VIEW
    model = Student
    template_name = 'students.html'
    context_object_name = 'students'
    
    def get_queryset(self):
        return Student.objects.filter(institute=self.request.user.institute)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        if inst:
            from django.db.models import Max
            max_no = Student.objects.filter(institute=inst).aggregate(
                max_no=Max('enrollment_no')
            )['max_no']
            try:
                context['next_enrollment_no'] = int(max_no) + 1 if max_no else 1
            except (ValueError, TypeError):
                context['next_enrollment_no'] = Student.objects.filter(institute=inst).count() + 1
        return context

    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('students')

        try:
            from .services import StudentService
            student = StudentService.register_student(request.POST, request.FILES, institute)
            messages.success(request, f"Student {student.get_full_name()} registered successfully.")
        except Exception as e:
            messages.error(request, f"Registration failed: {str(e)}")
            
        return redirect('students')


class EnrollmentListView(PermissionRequiredMixin, ListView):
    required_permission = P.ENROLLMENTS_VIEW
    model = Enrollment
    template_name = 'enrollments.html'
    context_object_name = 'enrollments'

    def get_queryset(self):
        return Enrollment.objects.filter(institute=self.request.user.institute)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        context['students'] = Student.objects.filter(institute=inst)
        context['courses'] = Course.objects.filter(institute=inst)
        context['batches'] = Batch.objects.filter(institute=inst)
        return context

    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('enrollments')

        student = Student.objects.filter(id=request.POST.get('student_id'), institute=institute).first()
        course = Course.objects.filter(id=request.POST.get('course_id'), institute=institute).first()
        batch = Batch.objects.filter(id=request.POST.get('batch_id'), institute=institute).first()

        if student and course:
            Enrollment.objects.create(
                institute=institute,
                student=student,
                course=course,
                batch=batch,
                base_fee=request.POST.get('base_fee', 0),
                net_fee=request.POST.get('net_fee', 0),
                next_installment_date=request.POST.get('next_installment_date')
            )
            messages.success(request, f"Enrollment created for {student.get_full_name()}.")
        
        return redirect('enrollments')


class AttendanceListView(PermissionRequiredMixin, ListView):
    required_permission = P.ATTENDANCE_VIEW
    model = Attendance
    template_name = 'attendance.html'
    context_object_name = 'attendance_records'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        today = timezone.now().date()
        batches = Batch.objects.filter(is_active=True)
        context['batches'] = batches
        
        # Get selected date and batch from GET params (or defaults)
        selected_date_str = self.request.GET.get('date', '')
        selected_batch_id = self.request.GET.get('batch_id', '')
        
        # Parse selected date, default to today
        if selected_date_str:
            try:
                from datetime import datetime
                selected_date = datetime.strptime(selected_date_str, '%Y-%m-%d').date()
            except ValueError:
                selected_date = today
        else:
            selected_date = today
        
        context['selected_date'] = selected_date.strftime('%Y-%m-%d')
        
        # Get the selected batch
        selected_batch = None
        if selected_batch_id:
            selected_batch = Batch.objects.filter(id=selected_batch_id).first()
        
        if not selected_batch and batches.exists():
            selected_batch = batches.first()
        
        context['selected_batch'] = selected_batch
        context['selected_batch_id'] = selected_batch.id if selected_batch else ''
        
        # Get students enrolled in the selected batch
        roster = []
        if selected_batch:
            enrollments = Enrollment.objects.filter(
                batch=selected_batch,
                status='ENROLLED'
            ).select_related('student')
            
            # Get existing attendance records for this batch + date
            existing_records = {}
            if selected_date:
                for rec in Attendance.objects.filter(batch=selected_batch, date=selected_date):
                    existing_records[rec.student_id] = rec.status
            
            for enr in enrollments:
                student = enr.student
                
                # Calculate overall attendance percentage for this student in this batch
                total_days = Attendance.objects.filter(
                    batch=selected_batch, student=student
                ).count()
                present_days = Attendance.objects.filter(
                    batch=selected_batch, student=student, status='Present'
                ).count()
                late_days = Attendance.objects.filter(
                    batch=selected_batch, student=student, status='Late'
                ).count()
                
                if total_days > 0:
                    # Count Late as half-present for percentage
                    attendance_pct = round(((present_days + late_days * 0.5) / total_days) * 100, 1)
                else:
                    attendance_pct = None  # No data yet
                
                roster.append({
                    'student': student,
                    'existing_status': existing_records.get(student.id, ''),
                    'attendance_pct': attendance_pct,
                    'total_days': total_days,
                    'present_days': present_days,
                })
        
        context['roster'] = roster
        
        # Count existing attendance for the header badges
        present_count = sum(1 for r in roster if r['existing_status'] == 'Present')
        absent_count = sum(1 for r in roster if r['existing_status'] == 'Absent')
        late_count = sum(1 for r in roster if r['existing_status'] == 'Late')
        unmarked_count = sum(1 for r in roster if r['existing_status'] == '')
        context['present_count'] = present_count
        context['absent_count'] = absent_count
        context['late_count'] = late_count
        context['unmarked_count'] = unmarked_count
        context['has_existing_records'] = any(r['existing_status'] for r in roster)
        
        return context
        
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('attendance')
        
        batch_id = request.POST.get('batch_id')
        batch = Batch.objects.filter(id=batch_id).first()
        date = request.POST.get('date')
        
        if not batch or not date:
            messages.error(request, 'Please select a valid batch and date.')
            return redirect('attendance')
        
        student_ids = request.POST.getlist('student_ids')
        saved_count = 0
        for s_id in student_ids:
            status = request.POST.get(f'status_{s_id}', 'Present')
            student = Student.objects.filter(id=s_id).first()
            if student and batch:
                Attendance.objects.update_or_create(
                    institute=institute,
                    batch=batch,
                    student=student,
                    date=date,
                    defaults={'status': status}
                )
                saved_count += 1
        
        messages.success(request, f'Attendance saved for {saved_count} student(s) in {batch.batch_name} on {date}.')
        return redirect(f'/attendance.html?batch_id={batch_id}&date={date}')

class IDCardListView(PermissionRequiredMixin, ListView):
    required_permission = P.IDCARDS_VIEW
    model = Student
    template_name = 'idcards.html'
    context_object_name = 'students'

    def get_queryset(self):
        return Student.objects.filter(institute=self.request.user.institute)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['batches'] = Batch.objects.filter(institute=self.request.user.institute)
        return context

class IDCardPDFView(PermissionRequiredMixin, View):
    required_permission = P.IDCARDS_VIEW

    def get(self, request, pk):
        student = get_object_or_404(Student, pk=pk, institute=request.user.institute)
        return render(request, 'students/idcard_print_view.html', {'student': student})

class CertificateListView(PermissionRequiredMixin, ListView):
    required_permission = P.CERTIFICATES_VIEW
    model = Certificate
    template_name = 'certificates.html'
    context_object_name = 'certificates'

    def get_queryset(self):
        return Certificate.objects.filter(institute=self.request.user.institute).select_related('student', 'enrollment__course', 'template')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        context['enrollments'] = Enrollment.objects.filter(institute=inst, status='COMPLETED').select_related('student', 'course', 'batch')
        context['all_enrollments'] = Enrollment.objects.filter(institute=inst).select_related('student', 'course', 'batch')
        context['batches'] = Batch.objects.filter(institute=inst)
        context['cert_templates'] = CertificateTemplate.objects.filter(institute=inst, is_active=True)
        return context

    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute associated with your account.')
            return redirect('certificates')
            
        action = request.POST.get('action')
        
        if action == 'add_template':
            name = request.POST.get('name', '').strip()
            html_content = request.POST.get('html_content', '')
            bg_mode = request.POST.get('background_mode', 'CSS')
            
            if not name:
                messages.error(request, 'Template name is required.')
                return redirect('certificates')

            tmpl = CertificateTemplate(
                institute=institute,
                name=name,
                html_content=html_content,
                background_mode=bg_mode
            )
            if 'background_image' in request.FILES:
                tmpl.bg_image = request.FILES['background_image']
            if 'signature_image' in request.FILES:
                tmpl.signature_image = request.FILES['signature_image']
            tmpl.save()
            messages.success(request, f"Template '{name}' created successfully.")
            
        elif action == 'issue_certificate':
            enrollment_id = request.POST.get('enrollment_id')
            template_id = request.POST.get('template_id')
            cert_type = request.POST.get('certificate_type', 'Course Completion')
            
            enrollment = Enrollment.objects.filter(id=enrollment_id, institute=institute).first()
            tmpl = CertificateTemplate.objects.filter(id=template_id, institute=institute).first()
            
            if enrollment and tmpl:
                # Institute-scoped sequential cert number
                cert_seq = Certificate.objects.filter(institute=institute).count() + 1
                cert_no = f"CERT-{timezone.now().year}-{1000 + cert_seq}"
                while Certificate.objects.filter(certificate_no=cert_no).exists():
                    cert_seq += 1
                    cert_no = f"CERT-{timezone.now().year}-{1000 + cert_seq}"
                
                Certificate.objects.create(
                    institute=institute,
                    student=enrollment.student,
                    enrollment=enrollment,
                    template=tmpl,
                    certificate_no=cert_no,
                    certificate_type=cert_type
                )
                messages.success(request, f"Certificate {cert_no} issued for {enrollment.student.get_full_name()}.")
            else:
                messages.error(request, 'Invalid enrollment or template selection.')
                
        return redirect('certificates')

class CertificatePreviewView(PermissionRequiredMixin, View):
    required_permission = P.CERTIFICATES_ADD
    def post(self, request):
        institute = request.user.institute
        template_id = request.POST.get('template_id')
        enrollment_id = request.POST.get('enrollment_id')
        cert_type = request.POST.get('certificate_type', 'Course Completion')

        if not institute:
            return JsonResponse({'error': 'No institute associated with your account.'}, status=400)

        tmpl = CertificateTemplate.objects.filter(id=template_id, institute=institute).first()
        enrollment = Enrollment.objects.filter(id=enrollment_id, institute=institute).first()

        if not tmpl:
            return JsonResponse({'error': f'Template not found (id={template_id}). Make sure a template is created and selected.'}, status=400)
        if not enrollment:
            return JsonResponse({'error': f'Enrollment not found (id={enrollment_id}). Make sure the enrollment belongs to your institute.'}, status=400)

        html = tmpl.html_content
        student = enrollment.student

        # Build father name
        father_parts = [student.father_first_name, student.father_middle_name, student.father_last_name]
        father_name = ' '.join([p for p in father_parts if p])

        # Replace ALL placeholder variants (with and without spaces inside braces)
        replacements = {
            'student_name': student.get_full_name(),
            'course_name': enrollment.course.name,
            'issue_date': timezone.now().date().strftime('%d %B %Y'),
            'cert_no': 'CERT-PREVIEW-000',
            'father_name': father_name,
            'batch_name': enrollment.batch.batch_name if enrollment.batch else 'N/A',
            'institute_name': institute.name,
            'certificate_type': cert_type,
        }
        for key, value in replacements.items():
            html = html.replace('{{' + key + '}}', str(value))
            html = html.replace('{{ ' + key + ' }}', str(value))

        bg_url = tmpl.bg_image.url if tmpl.bg_image else ''
        sig_url = tmpl.signature_image.url if tmpl.signature_image else ''
        inst_logo_url = institute.logo.url if institute.logo else ''
        inst_sig_url = institute.signature.url if institute.signature else ''

        return JsonResponse({
            'html': html,
            'bg_image': bg_url,
            'bg_mode': tmpl.background_mode,
            'signature': sig_url or inst_sig_url,
            'logo': inst_logo_url,
            'institute_name': institute.name,
        })

class CertificatePDFView(PermissionRequiredMixin, View):
    required_permission = P.CERTIFICATES_VIEW
    def get(self, request, pk):
        cert = get_object_or_404(Certificate, pk=pk, institute=request.user.institute)
        return render(request, 'students/certificate_print_view.html', {'cert': cert})


class EnquiryListView(PermissionRequiredMixin, ListView):
    required_permission = P.ENQUIRIES_VIEW
    model = Enquiry
    template_name = 'enquiries.html'
    context_object_name = 'enquiries'

    def get_queryset(self):
        qs = Enquiry.objects.filter(institute=self.request.user.institute).select_related(
            'course_interest', 'assigned_to', 'converted_student'
        )
        status_filter = self.request.GET.get('status', '')
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        context['courses'] = Course.objects.filter(institute=inst, is_active=True)
        context['status_choices'] = Enquiry.Status.choices
        context['source_choices'] = Enquiry.Source.choices
        context['selected_status'] = self.request.GET.get('status', '')

        all_enquiries = Enquiry.objects.filter(institute=inst)
        context['count_new'] = all_enquiries.filter(status='NEW').count()
        context['count_contacted'] = all_enquiries.filter(status='CONTACTED').count()
        context['count_followup'] = all_enquiries.filter(status='FOLLOWUP').count()
        context['count_interested'] = all_enquiries.filter(status='INTERESTED').count()
        context['count_converted'] = all_enquiries.filter(status='CONVERTED').count()
        context['count_lost'] = all_enquiries.filter(status='LOST').count()
        context['count_total'] = all_enquiries.count()

        today = timezone.now().date()
        context['followups_today'] = all_enquiries.filter(
            next_followup_date=today
        ).exclude(status__in=['CONVERTED', 'LOST']).count()

        if inst and inst.google_form_webhook_secret:
            context['webhook_url'] = self.request.build_absolute_uri(
                f'/api/enquiry/webhook/{inst.google_form_webhook_secret}/'
            )
        else:
            context['webhook_url'] = None

        context['today'] = today
        return context

    def post(self, request, *args, **kwargs):
        action = request.POST.get('action', 'add_enquiry')
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured. Please add an institute first.')
            return redirect('enquiries')
        
        if action == 'add_enquiry':
            name = request.POST.get('name', '').strip()
            phone = request.POST.get('phone', '').strip()
            email = request.POST.get('email', '').strip()
            course_id = request.POST.get('course_interest')
            source = request.POST.get('source', 'WALKIN')
            notes = request.POST.get('notes', '').strip()
            next_followup = request.POST.get('next_followup_date') or None
            
            if not name or not phone:
                messages.error(request, 'Name and Phone are required.')
                return redirect('enquiries')
            
            course = Course.objects.filter(id=course_id).first() if course_id else None
            
            Enquiry.objects.create(
                institute=institute,
                name=name,
                phone=phone,
                email=email or None,
                course_interest=course,
                source=source,
                notes=notes or None,
                next_followup_date=next_followup,
            )
            messages.success(request, f"Enquiry from '{name}' added successfully.")
            return redirect('enquiries')
        
        elif action == 'add_followup':
            enquiry_id = request.POST.get('enquiry_id')
            note = request.POST.get('followup_note', '').strip()
            new_status = request.POST.get('new_status', '')
            next_followup = request.POST.get('next_followup_date') or None
            
            enquiry = get_object_or_404(Enquiry, id=enquiry_id)
            
            EnquiryFollowUp.objects.create(
                institute=institute,
                enquiry=enquiry,
                note=note,
                status_changed_to=new_status if new_status else None,
                next_followup_date=next_followup,
            )
            
            # Update enquiry status and next follow-up
            if new_status:
                enquiry.status = new_status
            if next_followup:
                enquiry.next_followup_date = next_followup
            enquiry.save()
            
            messages.success(request, f"Follow-up added for '{enquiry.name}'.")
            return redirect('enquiries')
        
        elif action == 'update_status':
            enquiry_id = request.POST.get('enquiry_id')
            new_status = request.POST.get('new_status')
            enquiry = get_object_or_404(Enquiry, id=enquiry_id)
            enquiry.status = new_status
            enquiry.save()
            messages.success(request, f"Status updated to '{enquiry.get_status_display()}' for '{enquiry.name}'.")
            return redirect('enquiries')
        
        return redirect('enquiries')


@method_decorator(csrf_exempt, name='dispatch')
class EnquiryWebhookView(View):
    """
    API endpoint for Google Form webhook integration.
    URL: /api/enquiry/webhook/<secret_key>/
    
    Accepts POST data with fields: name, phone, email, course_interest
    Can handle both JSON and form-encoded data.
    """
    def post(self, request, secret_key):
        # Validate webhook secret
        institute = Institute.objects.filter(
            google_form_webhook_secret=secret_key,
            is_active=True
        ).first()
        
        if not institute:
            return JsonResponse({'error': 'Invalid webhook key'}, status=403)
        
        # Parse data - support both JSON and form-encoded
        try:
            if request.content_type and 'json' in request.content_type:
                data = json.loads(request.body)
            else:
                data = request.POST.dict()
        except (json.JSONDecodeError, Exception):
            return JsonResponse({'error': 'Invalid data format'}, status=400)
        
        name = data.get('name', '').strip()
        phone = data.get('phone', '').strip()
        email = data.get('email', '').strip()
        course_text = data.get('course_interest', '').strip()
        
        if not name or not phone:
            return JsonResponse({
                'error': 'Missing required fields: name, phone'
            }, status=400)
        
        # Try to match course_text to an existing course
        course = None
        if course_text:
            course = Course.objects.filter(
                institute=institute,
                name__icontains=course_text,
                is_active=True
            ).first()
        
        enquiry = Enquiry.objects.create(
            institute=institute,
            name=name,
            phone=phone,
            email=email or None,
            course_interest=course,
            course_interest_text=course_text or None,
            source='GOOGLE_FORM',
            status='NEW',
            notes=f"Submitted via Google Form"
        )
        
        return JsonResponse({
            'status': 'success',
            'enquiry_id': enquiry.id,
            'message': f"Enquiry from '{name}' recorded."
        }, status=201)
    
    def get(self, request, secret_key):
        """Health check for the webhook - returns status."""
        institute = Institute.objects.filter(
            google_form_webhook_secret=secret_key,
            is_active=True
        ).first()
        
        if not institute:
            return JsonResponse({'error': 'Invalid webhook key'}, status=403)
        
        return JsonResponse({
            'status': 'active',
            'institute': institute.name,
            'message': 'Webhook is active and ready to receive enquiries.'
        })

