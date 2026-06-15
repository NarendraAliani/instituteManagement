import pytest
from factories.base import InstituteFactory, StudentFactory, UserFactory
from core.tenant import set_current_institute, set_tenant_bypass
from students.models import Student


@pytest.mark.django_db
class TestTenantIsolation:
    """
    Permanent regression guard for TenantManager isolation.

    TenantManager.get_queryset() behaviour:
      - No institute in context  → qs.none()    (safe default, returns nothing)
      - Institute A in context   → filtered to A only
      - Institute B in context   → filtered to B only
      - set_tenant_bypass(True)  → unfiltered (all rows)
    """

    def setup_method(self):
        set_tenant_bypass(False)
        set_current_institute(None)

    def teardown_method(self):
        set_current_institute(None)
        set_tenant_bypass(False)

    def test_student_isolation(self):
        inst1 = InstituteFactory()
        inst2 = InstituteFactory()

        StudentFactory(institute=inst1, first_name="Alpha Student")
        StudentFactory(institute=inst2, first_name="Beta Student")

        # all_objects bypasses TenantManager — confirms both rows exist in DB.
        assert Student.all_objects.count() == 2

        # Tenant-scoped queries: each institute sees only its own rows.
        set_current_institute(inst1)
        qs1 = Student.objects.all()
        assert qs1.count() == 1
        assert qs1.first().first_name == "Alpha Student"

        set_current_institute(inst2)
        qs2 = Student.objects.all()
        assert qs2.count() == 1
        assert qs2.first().first_name == "Beta Student"

    def test_no_context_returns_nothing(self):
        """When no institute is in thread-local context, TenantManager returns empty."""
        inst1 = InstituteFactory()
        StudentFactory(institute=inst1)

        set_current_institute(None)
        assert Student.objects.count() == 0

    def test_bypass_returns_all(self):
        """set_tenant_bypass(True) makes TenantManager return all rows."""
        inst1 = InstituteFactory()
        inst2 = InstituteFactory()
        StudentFactory(institute=inst1)
        StudentFactory(institute=inst2)

        set_tenant_bypass(True)
        assert Student.objects.count() == 2

    def test_unauthorized_access(self, client):
        inst1 = InstituteFactory()
        user1 = UserFactory(institute=inst1, role='INSTITUTE_ADMIN')
        client.force_login(user1)
        # Placeholder for view-level access control tests.
        pass
