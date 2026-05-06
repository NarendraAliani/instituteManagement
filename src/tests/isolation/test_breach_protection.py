import pytest
from django.urls import reverse
from factories.base import InstituteFactory, UserFactory, StudentFactory

@pytest.mark.django_db
class TestTenantBreachProtection:
    """
    Critical security tests to ensure a user from one institute 
    cannot access or modify data from another institute.
    """

    def test_direct_object_reference_vulnerability(self, client):
        # 1. Setup two institutes
        inst_target = InstituteFactory()
        inst_attacker = InstituteFactory()
        
        # 2. Target has a student
        student = StudentFactory(institute=inst_target, first_name="Target Student")
        
        # 3. Attacker logs in
        attacker = UserFactory(institute=inst_attacker, role='ADMIN')
        client.force_login(attacker)
        
        # 4. Attacker tries to view/edit target student via URL guessing
        # Assuming URL pattern: /students/edit/<id>/
        url = f"/students/edit/{student.id}/"
        
        response = client.get(url)
        
        # The system should either return 404 (because the student is filtered out)
        # or 403 Forbidden.
        assert response.status_code in [403, 404]

    def test_bulk_query_leakage(self, client):
        # Setup data
        inst1 = InstituteFactory()
        inst2 = InstituteFactory()
        
        StudentFactory.create_batch(5, institute=inst1)
        StudentFactory.create_batch(3, institute=inst2)
        
        # Login as inst2 admin
        user2 = UserFactory(institute=inst2, role='ADMIN')
        client.force_login(user2)
        
        # Access students list
        url = reverse('students') # Assuming name is 'students'
        response = client.get(url)
        
        # Should only see 3 students, not 8
        students_in_context = response.context['students']
        assert students_in_context.count() == 3
        for student in students_in_context:
            assert student.institute == inst2

    def test_api_isolation(self, client):
        # Verify REST API isolation
        inst1 = InstituteFactory()
        inst2 = InstituteFactory()
        
        student1 = StudentFactory(institute=inst1)
        user2 = UserFactory(institute=inst2, role='ADMIN')
        client.force_login(user2)
        
        # Attempt to access API detail endpoint for other tenant
        url = f"/api/v1/students/{student1.id}/"
        response = client.get(url)
        
        assert response.status_code == 404
