"""
Import/Export Views for EduSuite IMS
Handles CSV template downloads and CSV/Excel data uploads for all modules.
"""
import csv
import io
from datetime import datetime, date
from django.http import HttpResponse, JsonResponse
from django.views import View
from django.shortcuts import redirect
from django.contrib import messages
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from django.contrib.auth.mixins import LoginRequiredMixin

from institutes.models import Institute
from students.models import Student, Enquiry, Enrollment, Attendance
from academics.models import Course, Batch, Faculty
from finance.models import FeeReceipt, Expense, ExpenseCategory

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _csv_response(filename: str, headers: list, rows: list = None) -> HttpResponse:
    """Return a CSV HttpResponse with the given headers and optional sample rows."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(headers)
    if rows:
        for row in rows:
            writer.writerow(row)
    return response


def _parse_date(value: str):
    """Try common date formats and return a date object or None."""
    if not value or not value.strip():
        return None
    for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m/%d/%Y', '%d-%b-%Y'):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------------------
# 1. Student Directory
# ---------------------------------------------------------------------------

STUDENT_HEADERS = [
    'enrollment_no', 'first_name', 'middle_name', 'last_name',
    'father_first_name', 'father_middle_name', 'father_last_name',
    'dob', 'gender', 'email', 'whatsapp_number', 'telegram_number',
    'address', 'qualification', 'occupation',
    'college_name', 'source_medium', 'status', 'created_at'
]

STUDENT_SAMPLE = [
    ['Anish', 'Dipakbhai', 'Tolani', 'Dipak', '', 'Tolani',
     '2009-08-04', 'M', 'anish@example.com', '7383387847', '',
     '12 Lotus Park, Surat', 'HSC', 'Student', 'MIT College', 'Google',
     'ACTIVE'],
    ['Lavina', '', 'Moorajani', 'Ramesh', '', 'Moorajani',
     '2008-12-19', 'F', 'lavina@example.com', '9725094428', '',
     '7 Rose Street, Surat', 'HSC', 'Student', '', 'Referral',
     'ACTIVE'],
]


class StudentTemplateDownloadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return _csv_response('students_template.csv', STUDENT_HEADERS, STUDENT_SAMPLE)


class StudentExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = Student.objects.filter(institute=institute).order_by('enrollment_no')
        rows = []
        for obj in queryset:
            rows.append([
                obj.enrollment_no, obj.first_name, obj.middle_name or '', obj.last_name,
                obj.father_first_name, obj.father_middle_name or '', obj.father_last_name,
                obj.dob, obj.gender, obj.email or '', obj.whatsapp_number, obj.telegram_number or '',
                obj.address or '', obj.qualification or '', obj.occupation,
                obj.college_name or '', obj.source_medium or '', obj.status,
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'students_export_{date.today()}.csv', STUDENT_HEADERS, rows)


class StudentImportView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured.')
            return redirect('students')

        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'No file uploaded.')
            return redirect('students')

        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
        except Exception as e:
            messages.error(request, f'Could not read file: {e}')
            return redirect('students')

        created = skipped = errors = 0
        error_details = []

        for i, row in enumerate(reader, start=2):  # row 1 = header
            fn = (row.get('first_name') or '').strip()
            ln = (row.get('last_name') or '').strip()
            phone = (row.get('whatsapp_number') or '').strip()

            if not fn or not phone:
                skipped += 1
                error_details.append(f'Row {i}: first_name and whatsapp_number are required — skipped.')
                continue

            dob_val = _parse_date(row.get('dob', ''))
            if not dob_val:
                dob_val = date(2000, 1, 1)

            gender = (row.get('gender') or 'M').strip().upper()
            if gender not in ('M', 'F', 'O'):
                gender = 'M'

            occupation = (row.get('occupation') or 'Student').strip()
            if occupation not in ('Student', 'Professional'):
                occupation = 'Student'

            status = (row.get('status') or 'ACTIVE').strip().upper()
            if status not in ('ACTIVE', 'DROPPED', 'ALUMNI'):
                status = 'ACTIVE'

            try:
                seq = Student.objects.count() + 1
                Student.objects.create(
                    institute=institute,
                    enrollment_no=str(seq),
                    first_name=fn,
                    middle_name=(row.get('middle_name') or '').strip() or None,
                    last_name=ln,
                    father_first_name=(row.get('father_first_name') or 'Unknown').strip(),
                    father_middle_name=(row.get('father_middle_name') or '').strip() or None,
                    father_last_name=(row.get('father_last_name') or '').strip(),
                    dob=dob_val,
                    gender=gender,
                    email=(row.get('email') or '').strip() or None,
                    whatsapp_number=phone,
                    telegram_number=(row.get('telegram_number') or '').strip() or None,
                    address=(row.get('address') or '').strip(),
                    qualification=(row.get('qualification') or '').strip() or None,
                    occupation=occupation,
                    college_name=(row.get('college_name') or '').strip() or None,
                    source_medium=(row.get('source_medium') or '').strip() or None,
                    status=status,
                )
                created += 1
            except Exception as e:
                errors += 1
                error_details.append(f'Row {i}: {e}')

        _flash_import_result(request, created, skipped, errors, error_details)
        return redirect('students')


# ---------------------------------------------------------------------------
# 2. Enquiries
# ---------------------------------------------------------------------------

ENQUIRY_HEADERS = [
    'name', 'phone', 'email', 'course_interest_code',
    'source', 'status', 'next_followup_date', 'notes', 'created_at'
]

ENQUIRY_SAMPLE = [
    ['Rahul Sharma', '9876543210', 'rahul@example.com', '1', 'WALKIN', 'NEW', '2026-04-20', 'Interested in evening batch'],
    ['Priya Patel', '9988776655', '', '', 'PHONE', 'FOLLOWUP', '', 'Called twice, needs brochure'],
]


class EnquiryTemplateDownloadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return _csv_response('enquiries_template.csv', ENQUIRY_HEADERS, ENQUIRY_SAMPLE)


class EnquiryExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = Enquiry.objects.filter(institute=institute).order_by('-created_at')
        rows = []
        for obj in queryset:
            rows.append([
                obj.name, obj.phone, obj.email or '',
                obj.course_interest.code if obj.course_interest else '',
                obj.source, obj.status,
                obj.next_followup_date or '', obj.notes or '',
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'enquiries_export_{date.today()}.csv', ENQUIRY_HEADERS, rows)


class EnquiryImportView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured.')
            return redirect('enquiries')

        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'No file uploaded.')
            return redirect('enquiries')

        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
        except Exception as e:
            messages.error(request, f'Could not read file: {e}')
            return redirect('enquiries')

        created = skipped = errors = 0
        error_details = []

        VALID_SOURCES = {c[0] for c in Enquiry.Source.choices}
        VALID_STATUSES = {c[0] for c in Enquiry.Status.choices}

        for i, row in enumerate(reader, start=2):
            name = (row.get('name') or '').strip()
            phone = (row.get('phone') or '').strip()

            if not name or not phone:
                skipped += 1
                error_details.append(f'Row {i}: name and phone are required — skipped.')
                continue

            source = (row.get('source') or 'WALKIN').strip().upper()
            if source not in VALID_SOURCES:
                source = 'OTHER'

            status = (row.get('status') or 'NEW').strip().upper()
            if status not in VALID_STATUSES:
                status = 'NEW'

            course_code = (row.get('course_interest_code') or '').strip()
            course = Course.objects.filter(code=course_code, institute=institute).first() if course_code else None

            try:
                Enquiry.objects.create(
                    institute=institute,
                    name=name,
                    phone=phone,
                    email=(row.get('email') or '').strip() or None,
                    course_interest=course,
                    source=source,
                    status=status,
                    next_followup_date=_parse_date(row.get('next_followup_date', '')),
                    notes=(row.get('notes') or '').strip() or None,
                )
                created += 1
            except Exception as e:
                errors += 1
                error_details.append(f'Row {i}: {e}')

        _flash_import_result(request, created, skipped, errors, error_details)
        return redirect('enquiries')


# ---------------------------------------------------------------------------
# 3. Courses
# ---------------------------------------------------------------------------

COURSE_HEADERS = [
    'code', 'name', 'duration_value', 'duration_type',
    'standard_fee', 'description', 'is_active', 'created_at'
]

COURSE_SAMPLE = [
    ['1', 'Python Programming', '3', 'Months', '8000', 'Beginner to advanced Python', 'TRUE'],
    ['2', 'Web Development', '6', 'Months', '15000', 'HTML, CSS, JS, React & Django', 'TRUE'],
    ['3', 'Data Science', '120', 'Hours', '20000', 'Data analysis and ML basics', 'TRUE'],
]


class CourseTemplateDownloadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return _csv_response('courses_template.csv', COURSE_HEADERS, COURSE_SAMPLE)


class CourseExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = Course.objects.filter(institute=institute).order_by('code')
        rows = []
        for obj in queryset:
            rows.append([
                obj.code, obj.name, obj.duration_value, obj.duration_type,
                obj.standard_fee, obj.description or '',
                'TRUE' if obj.is_active else 'FALSE',
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'courses_export_{date.today()}.csv', COURSE_HEADERS, rows)


class CourseImportView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured.')
            return redirect('courses')

        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'No file uploaded.')
            return redirect('courses')

        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
        except Exception as e:
            messages.error(request, f'Could not read file: {e}')
            return redirect('courses')

        created = skipped = errors = 0
        error_details = []

        for i, row in enumerate(reader, start=2):
            name = (row.get('name') or '').strip()
            if not name:
                skipped += 1
                error_details.append(f'Row {i}: name is required — skipped.')
                continue

            duration_type = (row.get('duration_type') or 'Months').strip().capitalize()
            if duration_type not in ('Months', 'Hours'):
                duration_type = 'Months'

            is_active_raw = (row.get('is_active') or 'TRUE').strip().upper()
            is_active = is_active_raw in ('TRUE', '1', 'YES')

            try:
                seq = Course.objects.count() + 1
                Course.objects.create(
                    institute=institute,
                    code=str(seq),
                    name=name,
                    duration_value=int(row.get('duration_value') or 1),
                    duration_type=duration_type,
                    standard_fee=float(row.get('standard_fee') or 0),
                    description=(row.get('description') or '').strip() or None,
                    is_active=is_active,
                )
                created += 1
            except Exception as e:
                errors += 1
                error_details.append(f'Row {i}: {e}')

        _flash_import_result(request, created, skipped, errors, error_details)
        return redirect('courses')


# ---------------------------------------------------------------------------
# 4. Batches
# ---------------------------------------------------------------------------

BATCH_HEADERS = [
    'batch_name',
    'course_code',      # e.g. 1
    'faculty_name',     # exact name match (optional)
    'max_students',
    'start_date',       # YYYY-MM-DD
    'expected_end_date',  # YYYY-MM-DD (optional)
    'days_pattern',     # e.g. Mon,Wed,Fri
    'telegram_group_id',
    'start_time',       # HH:MM  (24-hr)
    'end_time',
    'is_active',        # TRUE / FALSE
]

BATCH_SAMPLE = [
    ['Python Morning', '1', 'Rajesh Kumar', '20', '2026-05-01', '2026-08-01', 'Mon,Wed,Fri', '-100123456789', '09:00', '11:00', 'TRUE'],
    ['Web Dev Evening', '2', '', '25', '2026-05-05', '', 'Tue,Thu,Sat', '', '18:00', '20:00', 'TRUE'],
]


class BatchTemplateDownloadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return _csv_response('batches_template.csv', BATCH_HEADERS, BATCH_SAMPLE)


class BatchExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = Batch.objects.filter(institute=institute)
        rows = []
        for obj in queryset:
            rows.append([
                obj.batch_name, obj.course.code,
                obj.faculty.name if obj.faculty else '',
                obj.max_students, obj.start_date, obj.expected_end_date or '',
                obj.days_pattern, obj.telegram_group_id or '',
                obj.start_time.strftime('%H:%M'), obj.end_time.strftime('%H:%M'),
                'TRUE' if obj.is_active else 'FALSE'
            ])
        return _csv_response(f'batches_export_{date.today()}.csv', BATCH_HEADERS, rows)


class BatchImportView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured.')
            return redirect('batches')

        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'No file uploaded.')
            return redirect('batches')

        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
        except Exception as e:
            messages.error(request, f'Could not read file: {e}')
            return redirect('batches')

        created = skipped = errors = 0
        error_details = []

        for i, row in enumerate(reader, start=2):
            batch_name = (row.get('batch_name') or '').strip()
            course_code = (row.get('course_code') or '').strip()
            if not batch_name or not course_code:
                skipped += 1
                error_details.append(f'Row {i}: batch_name and course_code are required — skipped.')
                continue

            course = Course.objects.filter(code=course_code, institute=institute).first()
            if not course:
                skipped += 1
                error_details.append(f'Row {i}: Course "{course_code}" not found — skipped.')
                continue

            faculty_name = (row.get('faculty_name') or '').strip()
            faculty = Faculty.objects.filter(name__iexact=faculty_name, institute=institute).first() if faculty_name else None

            start_date = _parse_date(row.get('start_date', ''))
            if not start_date:
                skipped += 1
                error_details.append(f'Row {i}: Invalid start_date — skipped.')
                continue

            is_active_raw = (row.get('is_active') or 'TRUE').strip().upper()
            is_active = is_active_raw in ('TRUE', '1', 'YES')

            try:
                Batch.objects.create(
                    institute=institute,
                    batch_name=batch_name,
                    course=course,
                    faculty=faculty,
                    max_students=int(row.get('max_students') or 30),
                    start_date=start_date,
                    expected_end_date=_parse_date(row.get('expected_end_date', '')),
                    days_pattern=(row.get('days_pattern') or 'Mon-Fri').strip(),
                    telegram_group_id=(row.get('telegram_group_id') or '').strip() or None,
                    start_time=(row.get('start_time') or '09:00').strip(),
                    end_time=(row.get('end_time') or '11:00').strip(),
                    is_active=is_active,
                )
                created += 1
            except Exception as e:
                errors += 1
                error_details.append(f'Row {i}: {e}')

        _flash_import_result(request, created, skipped, errors, error_details)
        return redirect('batches')


# ---------------------------------------------------------------------------
# 5. Enrollments
# ---------------------------------------------------------------------------

ENROLLMENT_HEADERS = [
    'id', 'enrollment_no', 'student_name', 'course_code', 'batch_name',
    'base_fee', 'discount', 'net_fee', 'total_paid', 'pending_fee',
    'next_installment_date', 'status', 'created_at'
]

ENROLLMENT_SAMPLE = [
    ['1', '1', 'Python Morning', '8000', '500', '7500', '2026-05-15', 'ENROLLED'],
    ['2', '2', 'Web Dev Evening', '15000', '0', '15000', '2026-05-20', 'ENROLLED'],
]


class EnrollmentTemplateDownloadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return _csv_response('enrollments_template.csv', ENROLLMENT_HEADERS, ENROLLMENT_SAMPLE)


class EnrollmentExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = Enrollment.objects.filter(institute=institute).order_by('-created_at')
        rows = []
        for obj in queryset:
            rows.append([
                obj.id, obj.student.enrollment_no, obj.student.get_full_name(),
                obj.course.code, obj.batch.batch_name if obj.batch else '',
                obj.base_fee, obj.discount, obj.net_fee,
                obj.total_paid, obj.pending_fee,
                obj.next_installment_date or '', obj.status,
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'enrollments_export_{date.today()}.csv', ENROLLMENT_HEADERS, rows)


class EnrollmentImportView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured.')
            return redirect('enrollments')

        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'No file uploaded.')
            return redirect('enrollments')

        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
        except Exception as e:
            messages.error(request, f'Could not read file: {e}')
            return redirect('enrollments')

        created = skipped = errors = 0
        error_details = []

        VALID_STATUSES = {'ENROLLED', 'COMPLETED', 'DROPPED'}

        for i, row in enumerate(reader, start=2):
            enrollment_no = (row.get('enrollment_no') or '').strip()
            course_code = (row.get('course_code') or '').strip()
            if not enrollment_no or not course_code:
                skipped += 1
                error_details.append(f'Row {i}: enrollment_no and course_code are required — skipped.')
                continue

            student = Student.objects.filter(enrollment_no=enrollment_no, institute=institute).first()
            if not student:
                skipped += 1
                error_details.append(f'Row {i}: Student "{enrollment_no}" not found — skipped.')
                continue

            course = Course.objects.filter(code=course_code, institute=institute).first()
            if not course:
                skipped += 1
                error_details.append(f'Row {i}: Course "{course_code}" not found — skipped.')
                continue

            batch_name = (row.get('batch_name') or '').strip()
            batch = Batch.objects.filter(batch_name__iexact=batch_name, course=course, institute=institute).first() if batch_name else None

            status = (row.get('status') or 'ENROLLED').strip().upper()
            if status not in VALID_STATUSES:
                status = 'ENROLLED'

            try:
                base_fee = float(row.get('base_fee') or 0)
                discount = float(row.get('discount') or 0)
                net_fee = float(row.get('net_fee') or base_fee - discount)

                Enrollment.objects.create(
                    institute=institute,
                    student=student,
                    course=course,
                    batch=batch,
                    base_fee=base_fee,
                    discount=discount,
                    net_fee=net_fee,
                    next_installment_date=_parse_date(row.get('next_installment_date', '')),
                    status=status,
                )
                created += 1
            except Exception as e:
                errors += 1
                error_details.append(f'Row {i}: {e}')

        _flash_import_result(request, created, skipped, errors, error_details)
        return redirect('enrollments')


# ---------------------------------------------------------------------------
# 6. Fees / Fee Receipts
# ---------------------------------------------------------------------------

FEES_HEADERS = [
    'receipt_no', 'enrollment_no', 'student_name', 'course_code',
    'amount', 'payment_mode', 'transaction_reference',
    'payment_date', 'next_installment_date', 'created_at'
]

FEES_SAMPLE = [
    ['1', '1', '3000', 'CASH', '', '2026-04-15', '2026-05-15'],
    ['2', '2', '5000', 'ONLINE', 'UPI/TXN12345', '2026-04-15', '2026-05-15'],
]


class FeesTemplateDownloadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return _csv_response('fees_template.csv', FEES_HEADERS, FEES_SAMPLE)


class FeesExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = FeeReceipt.objects.filter(institute=institute).order_by('-created_at')
        rows = []
        for obj in queryset:
            rows.append([
                obj.receipt_no,
                obj.enrollment.student.enrollment_no,
                obj.enrollment.student.get_full_name(),
                obj.enrollment.course.code,
                obj.amount, obj.payment_mode,
                obj.transaction_reference or '',
                obj.date,
                obj.enrollment.next_installment_date or '',
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'fees_export_{date.today()}.csv', FEES_HEADERS, rows)


class FeesImportView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured.')
            return redirect('fees')

        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'No file uploaded.')
            return redirect('fees')

        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
        except Exception as e:
            messages.error(request, f'Could not read file: {e}')
            return redirect('fees')

        created = skipped = errors = 0
        error_details = []

        VALID_MODES = {c[0] for c in FeeReceipt.PaymentMode.choices}

        for i, row in enumerate(reader, start=2):
            enrollment_no = (row.get('enrollment_no') or '').strip()
            course_code = (row.get('course_code') or '').strip()
            amount_raw = (row.get('amount') or '').strip()

            if not enrollment_no or not amount_raw:
                skipped += 1
                error_details.append(f'Row {i}: enrollment_no and amount are required — skipped.')
                continue

            student = Student.objects.filter(enrollment_no=enrollment_no, institute=institute).first()
            if not student:
                skipped += 1
                error_details.append(f'Row {i}: Student "{enrollment_no}" not found — skipped.')
                continue

            # Find enrollment
            enrollment_qs = Enrollment.objects.filter(student=student, institute=institute)
            if course_code:
                course = Course.objects.filter(code=course_code, institute=institute).first()
                if course:
                    enrollment_qs = enrollment_qs.filter(course=course)
            enrollment = enrollment_qs.first()

            if not enrollment:
                skipped += 1
                error_details.append(f'Row {i}: No enrollment found for "{enrollment_no}" — skipped.')
                continue

            mode = (row.get('payment_mode') or 'CASH').strip().upper()
            if mode not in VALID_MODES:
                mode = 'CASH'

            try:
                receipt_date = _parse_date(row.get('payment_date', '')) or date.today()
                seq = FeeReceipt.objects.count() + 1
                FeeReceipt.objects.create(
                    institute=institute,
                    enrollment=enrollment,
                    receipt_no=str(seq),
                    amount=float(amount_raw),
                    payment_mode=mode,
                    transaction_reference=(row.get('transaction_reference') or '').strip() or None,
                    date=receipt_date,
                )
                
                # Update enrollment's next installment date if provided
                next_date = _parse_date(row.get('next_installment_date', ''))
                if next_date:
                    enrollment.next_installment_date = next_date
                    enrollment.save()
                    
                created += 1
            except Exception as e:
                errors += 1
                error_details.append(f'Row {i}: {e}')

        _flash_import_result(request, created, skipped, errors, error_details)
        return redirect('fees')


# ---------------------------------------------------------------------------
# 7. Expenditure
# ---------------------------------------------------------------------------

EXPENDITURE_HEADERS = [
    'title', 'category', 'amount', 'date',
    'vendor_name', 'payment_mode', 'description', 'status', 'created_at'
]

EXPENDITURE_SAMPLE = [
    ['Office Supplies', 'Admin', '1200', '2026-04-10', 'Stationary Mart', 'CASH', 'Pens, notebooks for staff', 'APPROVED'],
    ['Internet Bill', 'Utilities', '2500', '2026-04-01', 'ISP Provider', 'ONLINE', 'Monthly broadband', 'APPROVED'],
    ['Furniture Repair', 'Maintenance', '3500', '2026-04-05', 'Ravi Carpenter', 'CASH', 'Chair and table repair', 'PENDING'],
]


class ExpenditureTemplateDownloadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return _csv_response('expenditure_template.csv', EXPENDITURE_HEADERS, EXPENDITURE_SAMPLE)


class ExpenditureExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = Expense.objects.filter(institute=institute).order_by('-date')
        rows = []
        for obj in queryset:
            rows.append([
                obj.title, obj.category.name if obj.category else '',
                obj.amount, obj.date, obj.vendor_name or '',
                obj.payment_mode, obj.description or '', obj.status,
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'expenditure_export_{date.today()}.csv', EXPENDITURE_HEADERS, rows)


class ExpenditureImportView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured.')
            return redirect('expenses')

        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'No file uploaded.')
            return redirect('expenses')

        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
        except Exception as e:
            messages.error(request, f'Could not read file: {e}')
            return redirect('expenses')

        created = skipped = errors = 0
        error_details = []

        VALID_STATUSES = {'PENDING', 'APPROVED', 'REJECTED'}
        VALID_MODES = {c[0] for c in FeeReceipt.PaymentMode.choices}

        for i, row in enumerate(reader, start=2):
            title = (row.get('title') or '').strip()
            amount_raw = (row.get('amount') or '').strip()

            if not title or not amount_raw:
                skipped += 1
                error_details.append(f'Row {i}: title and amount are required — skipped.')
                continue

            # Auto-create category if needed
            category_name = (row.get('category') or '').strip()
            category = None
            if category_name:
                category, _ = ExpenseCategory.objects.get_or_create(
                    institute=institute,
                    name=category_name
                )

            status = (row.get('status') or 'PENDING').strip().upper()
            if status not in VALID_STATUSES:
                status = 'PENDING'

            mode = (row.get('payment_mode') or 'CASH').strip().upper()
            if mode not in VALID_MODES:
                mode = 'CASH'

            exp_date = _parse_date(row.get('date', '')) or date.today()

            try:
                Expense.objects.create(
                    institute=institute,
                    title=title,
                    category=category,
                    amount=float(amount_raw),
                    date=exp_date,
                    vendor_name=(row.get('vendor_name') or '').strip() or None,
                    payment_mode=mode,
                    description=(row.get('description') or '').strip() or None,
                    status=status,
                )
                created += 1
            except Exception as e:
                errors += 1
                error_details.append(f'Row {i}: {e}')

        _flash_import_result(request, created, skipped, errors, error_details)
        return redirect('expenses')


# ---------------------------------------------------------------------------
# 8. Attendance
# ---------------------------------------------------------------------------

ATTENDANCE_HEADERS = [
    'enrollment_no', 'student_name', 'batch_name', 'date', 'status', 'created_at'
]

ATTENDANCE_SAMPLE = [
    ['STU-1', 'Python Morning', '2026-04-14', 'Present'],
    ['STU-1', 'Python Morning', '2026-04-15', 'Absent'],
    ['STU-2', 'Python Morning', '2026-04-14', 'Late'],
]


class AttendanceTemplateDownloadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return _csv_response('attendance_template.csv', ATTENDANCE_HEADERS, ATTENDANCE_SAMPLE)


class AttendanceExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = Attendance.objects.filter(institute=institute).order_by('-date')
        rows = []
        for obj in queryset:
            rows.append([
                obj.student.enrollment_no, obj.student.get_full_name(),
                obj.batch.batch_name, obj.date, obj.status,
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'attendance_export_{date.today()}.csv', ATTENDANCE_HEADERS, rows)


class AttendanceImportView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute:
            messages.error(request, 'No institute configured.')
            return redirect('attendance')

        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'No file uploaded.')
            return redirect('attendance')

        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
        except Exception as e:
            messages.error(request, f'Could not read file: {e}')
            return redirect('attendance')

        created = skipped = errors = 0
        error_details = []

        VALID_STATUSES = {'Present', 'Absent', 'Late'}

        for i, row in enumerate(reader, start=2):
            enrollment_no = (row.get('enrollment_no') or '').strip()
            batch_name = (row.get('batch_name') or '').strip()
            att_date = _parse_date(row.get('date', ''))

            if not enrollment_no or not batch_name or not att_date:
                skipped += 1
                error_details.append(f'Row {i}: enrollment_no, batch_name, and date are required — skipped.')
                continue

            student = Student.objects.filter(enrollment_no=enrollment_no, institute=institute).first()
            if not student:
                skipped += 1
                error_details.append(f'Row {i}: Student "{enrollment_no}" not found — skipped.')
                continue

            batch = Batch.objects.filter(batch_name__iexact=batch_name, institute=institute).first()
            if not batch:
                skipped += 1
                error_details.append(f'Row {i}: Batch "{batch_name}" not found — skipped.')
                continue

            status = (row.get('status') or 'Present').strip().capitalize()
            if status not in VALID_STATUSES:
                status = 'Present'

            try:
                Attendance.objects.update_or_create(
                    institute=institute,
                    batch=batch,
                    student=student,
                    date=att_date,
                    defaults={'status': status},
                )
                created += 1
            except Exception as e:
                errors += 1
                error_details.append(f'Row {i}: {e}')

        _flash_import_result(request, created, skipped, errors, error_details)
        return redirect('attendance')


# ---------------------------------------------------------------------------
# 9. Faculty
# ---------------------------------------------------------------------------

FACULTY_HEADERS = ['name', 'phone', 'email', 'specialization', 'is_active', 'created_at']

class FacultyExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = Faculty.objects.filter(institute=institute).order_by('name')
        rows = []
        for obj in queryset:
            rows.append([
                obj.name, obj.phone or '', obj.email or '',
                obj.specialization or '', 'TRUE' if obj.is_active else 'FALSE',
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'faculty_export_{date.today()}.csv', FACULTY_HEADERS, rows)

# ---------------------------------------------------------------------------
# 10. Expense Categories
# ---------------------------------------------------------------------------

CATEGORY_HEADERS = ['name', 'description', 'created_at']

class CategoryExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('dashboard')
        queryset = ExpenseCategory.objects.filter(institute=institute).order_by('name')
        rows = []
        for obj in queryset:
            rows.append([
                obj.name, obj.description or '',
                obj.created_at.strftime('%Y-%m-%d %H:%M')
            ])
        return _csv_response(f'expense_categories_export_{date.today()}.csv', CATEGORY_HEADERS, rows)


# ---------------------------------------------------------------------------
# Helper: flash result messages
# ---------------------------------------------------------------------------

def _flash_import_result(request, created, skipped, errors, error_details):
    if created:
        messages.success(request, f'✅ Import complete: {created} record(s) created successfully.')
    if skipped:
        messages.warning(request, f'⚠️ {skipped} row(s) skipped (missing required fields or no matching record).')
    if errors:
        preview = '; '.join(error_details[:5])
        if len(error_details) > 5:
            preview += f' … and {len(error_details) - 5} more.'
        messages.error(request, f'❌ {errors} row(s) had errors: {preview}')
    if not created and not skipped and not errors:
        messages.info(request, 'No data rows found in the uploaded file.')
