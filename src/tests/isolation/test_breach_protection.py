import pytest
from django.urls import reverse
from factories.base import InstituteFactory, UserFactory, StudentFactory


@pytest.mark.django_db
class TestTenantBreachProtection:
    """
    Critical security tests: a user from one institute cannot access or
    modify data belonging to another institute.
    """

    def test_direct_object_reference_vulnerability(self, client):
        inst_target = InstituteFactory()
        inst_attacker = InstituteFactory()

        student = StudentFactory(institute=inst_target, first_name="Target Student")

        # INSTITUTE_ADMIN is the correct role name; 'ADMIN' does not exist.
        attacker = UserFactory(institute=inst_attacker, role='INSTITUTE_ADMIN')
        client.force_login(attacker)

        url = f"/students/edit/{student.id}/"
        response = client.get(url)

        assert response.status_code in [403, 404]

    def test_bulk_query_leakage(self, client):
        inst1 = InstituteFactory()
        inst2 = InstituteFactory()

        StudentFactory.create_batch(5, institute=inst1)
        StudentFactory.create_batch(3, institute=inst2)

        # Must use a valid role so PermissionRequiredMixin passes.
        user2 = UserFactory(institute=inst2, role='INSTITUTE_ADMIN')
        client.force_login(user2)

        response = client.get(reverse('students'))
        assert response.status_code == 200

        # context_object_name = 'students' on StudentListView
        students_in_context = response.context['students']
        assert students_in_context.count() == 3
        for student in students_in_context:
            assert student.institute == inst2

    def test_api_isolation(self, client):
        """
        A user from inst2 hitting the detail URL for inst1's student should
        receive 404: TenantManager hides the row before DRF even checks it.
        """
        inst1 = InstituteFactory()
        inst2 = InstituteFactory()

        student1 = StudentFactory(institute=inst1)
        # Must use a valid role so ActionHasPermission (STUDENTS_VIEW) passes.
        user2 = UserFactory(institute=inst2, role='INSTITUTE_ADMIN')
        client.force_login(user2)

        # Session auth is in DEFAULT_AUTHENTICATION_CLASSES; force_login works here.
        url = f"/api/v1/students/{student1.id}/"
        response = client.get(url)

        # TenantManager filters student1 out of inst2's queryset → 404.
        assert response.status_code == 404
