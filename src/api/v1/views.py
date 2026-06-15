from rest_framework import viewsets, filters
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from students.models import Student
from finance.models import FeeReceipt
from .serializers import StudentSerializer, FeeReceiptSerializer
from core.api_response import success
from core.permissions import HasPermission, ActionHasPermission
from core.rbac import P
from core.throttling import BurstThrottle

class StudentViewSet(viewsets.ModelViewSet):
    serializer_class = StudentSerializer
    permission_classes = [IsAuthenticated, ActionHasPermission]
    action_permissions = {
        'list':           P.STUDENTS_VIEW,
        'retrieve':       P.STUDENTS_VIEW,
        'create':         P.STUDENTS_ADD,
        'update':         P.STUDENTS_CHANGE,
        'partial_update': P.STUDENTS_CHANGE,
        'destroy':        P.STUDENTS_DELETE,
    }
    throttle_classes = [BurstThrottle]
    
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['gender', 'status']
    search_fields = ['first_name', 'last_name', 'email']
    ordering_fields = ['created_at']

    def get_queryset(self):
        # TenantManager handles isolation; prefetch enrollment graph to avoid N+1
        return Student.objects.select_related('institute').prefetch_related(
            'enrollments',
            'enrollments__course',
            'enrollments__batch',
        ).order_by('-created_at')

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
            
        serializer = self.get_serializer(queryset, many=True)
        return success(serializer.data, message="Students fetched successfully")

    def perform_create(self, serializer):
        serializer.save(institute=self.request.user.institute)

class FeeReceiptViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only API for fees to prevent tampering outside the main UI flow.
    """
    serializer_class = FeeReceiptSerializer
    permission_classes = [IsAuthenticated, HasPermission]
    required_permission = P.FEES_VIEW  # STAFF/IA only; STUDENT gets 403 at permission gate

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['payment_mode']
    search_fields = [
        'receipt_no',
        'enrollment__student__first_name',
        'enrollment__student__last_name',
    ]
    ordering_fields = ['date']

    def get_queryset(self):
        return FeeReceipt.objects.select_related(
            'institute',
            'enrollment',
            'enrollment__student',
            'enrollment__course',
        ).order_by('-date', '-created_at')
        
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
            
        serializer = self.get_serializer(queryset, many=True)
        return success(serializer.data, message="Fee receipts fetched successfully")
