from types import SimpleNamespace

from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse

from core.permissions import role_required
from api.v1.docs_views import api_documentation


class RoleRequiredTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_role_required_accepts_string_role_name(self):
        @role_required("SUPER_ADMIN")
        def protected_view(request):
            return "ok"

        request = self.factory.get("/")
        request.user = SimpleNamespace(
            is_authenticated=True,
            role="SUPER_ADMIN",
            is_superadmin=False,
        )

        self.assertEqual(protected_view(request), "ok")

    def test_role_required_redirects_when_role_missing(self):
        @role_required(["SUPER_ADMIN"])
        def protected_view(request):
            return "ok"

        request = self.factory.get("/")
        request.user = SimpleNamespace(
            is_authenticated=True,
            role="STAFF",
            is_superadmin=False,
        )

        response = protected_view(request)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("dashboard"), response.url)


class ApiDocumentationTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_api_documentation_returns_endpoint_catalog(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(
            username="docs@example.com",
            email="docs@example.com",
            password="testpass123",
            role=user_model.Role.SUPER_ADMIN,
        )

        request = self.factory.get("/api/v1/docs/")
        request.user = user
        response = api_documentation(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version"], "v1")
        self.assertTrue(any(ep["path"] == "/api/v1/payment/create-order/" for ep in response.data["endpoints"]))


class LoginViewTests(TestCase):
    def test_login_view_can_authenticate_user(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(
            username="admin@example.com",
            email="admin@example.com",
            password="testpass123",
            role=user_model.Role.SUPER_ADMIN,
            is_active=True,
        )

        response = self.client.post(
            reverse("login"),
            {"username": user.username, "password": "testpass123"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("dashboard"), response.url)


class DataManagementAccessTests(TestCase):
    def test_staff_cannot_access_data_management(self):
        from institutes.models import Institute

        institute = Institute.objects.create(
            name="Access Institute",
            subdomain="access-institute",
            contact_email="owner@access.test",
        )
        user_model = get_user_model()
        user = user_model.objects.create_user(
            username="staff@example.com",
            email="staff@example.com",
            password="testpass123",
            role=user_model.Role.STAFF,
            is_active=True,
            institute=institute,
        )

        self.client.force_login(user)
        response = self.client.get(reverse("data_management"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("dashboard"), response.url)
