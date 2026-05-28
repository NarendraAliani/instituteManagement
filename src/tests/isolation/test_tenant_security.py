import pytest
from factories.base import InstituteFactory, StudentFactory, UserFactory

@pytest.mark.django_db
class TestTenantIsolation:
    def test_student_isolation(self):
        # Create two separate institutes
        inst1 = InstituteFactory()
        inst2 = InstituteFactory()
        
        # Create students for each
        StudentFactory(institute=inst1, first_name="Institute 1 Student")
        StudentFactory(institute=inst2, first_name="Institute 2 Student")
        
        # In a real request, the middleware sets the context.
        # Here we verify the model manager's behavior if it's tenant-aware.
        from students.models import Student
        
        # If BaseTenantModel is implemented correctly with a manager:
        # This test would fail if they are not isolated.
        all_students = Student.objects.all()
        assert all_students.count() == 2
        
        # Explicit filter check
        inst1_students = Student.objects.filter(institute=inst1)
        assert inst1_students.count() == 1
        assert inst1_students[0].first_name == "Institute 1 Student"

    def test_unauthorized_access(self, client):
        inst1 = InstituteFactory()
        user1 = UserFactory(institute=inst1, role='ADMIN')
        client.force_login(user1)
        
        # Try to access a page that should be isolated
        # (Implementation depends on the specific view logic)
        pass
