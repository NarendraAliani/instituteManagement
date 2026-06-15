from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from .models import Course, Faculty, Batch
from institutes.models import Institute
from core.permissions import PermissionRequiredMixin
from core.rbac import P


class CourseListView(PermissionRequiredMixin, ListView):
    required_permission = P.COURSES_VIEW
    model = Course
    template_name = 'courses.html'
    context_object_name = 'courses'
    
    def get_queryset(self):
        return Course.objects.filter(institute=self.request.user.institute)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        if inst:
            context['next_course_code'] = Course.objects.filter(institute=inst).count() + 1
        return context

    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('courses')

        course_seq = Course.objects.filter(institute=institute).count() + 1
        course = Course.objects.create(
            institute=institute,
            code=str(course_seq),
            name=request.POST.get('name', 'Unknown'),
            duration_value=request.POST.get('duration_value', 1),
            duration_type=request.POST.get('duration_type', 'Months'),
            standard_fee=request.POST.get('standard_fee', 0),
            description=request.POST.get('description', '')
        )
        # Handle file upload if present
        if 'brochure' in request.FILES:
            course.brochure = request.FILES['brochure']
            course.save()

        return redirect('courses')


class FacultyListView(PermissionRequiredMixin, ListView):
    required_permission = P.FACULTY_VIEW
    model = Faculty
    template_name = 'faculty.html'
    context_object_name = 'faculty_list'
    
    def get_queryset(self):
        return Faculty.objects.filter(institute=self.request.user.institute)

    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('faculty')

        faculty = Faculty.objects.create(
            institute=institute,
            name=request.POST.get('name', 'Unknown'),
            email=request.POST.get('email', ''),
            contact_1=request.POST.get('contact', ''),
            specialization=request.POST.get('specialization', '')
        )
        if 'photo' in request.FILES:
            faculty.photo = request.FILES['photo']
            faculty.save()
            
        return redirect('faculty')


class BatchListView(PermissionRequiredMixin, ListView):
    required_permission = P.BATCHES_VIEW
    model = Batch
    template_name = 'batches.html'
    context_object_name = 'batches'
    
    def get_queryset(self):
        return Batch.objects.filter(institute=self.request.user.institute)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        context['courses'] = Course.objects.filter(institute=inst, is_active=True)
        context['faculty'] = Faculty.objects.filter(institute=inst)
        if inst:
            context['next_batch_no'] = Batch.objects.filter(institute=inst).count() + 1
        return context

    def post(self, request, *args, **kwargs):
        institute = request.user.institute
        if not institute: return redirect('batches')

        course_id = request.POST.get('course_id')
        faculty_id = request.POST.get('faculty_id')
        
        course = Course.objects.filter(id=course_id, institute=institute).first() if course_id else None
        fac = Faculty.objects.filter(id=faculty_id, institute=institute).first() if faculty_id else None

        batch_seq = Batch.objects.filter(institute=institute).count() + 1
        batch_name = request.POST.get('batch_name')
        if not batch_name or batch_name == 'B001':
            batch_name = str(batch_seq)

        Batch.objects.create(
            institute=institute,
            batch_name=batch_name,
            course=course,
            faculty=fac,
            start_date=request.POST.get('start_date', '2026-01-01'),
            start_time=request.POST.get('start_time', '09:00'),
            end_time=request.POST.get('end_time', '11:00'),
            days_pattern=request.POST.get('days_pattern', 'Mon-Fri'),
            telegram_group_id=request.POST.get('telegram_group_id', '')
        )
        return redirect('batches')
