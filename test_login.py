import os
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.dev"
os.environ["FIELD_ENCRYPTION_KEY"] = "1234567890abcdef1234567890abcdef"
os.environ["SECRET_KEY"] = "dev-secret-key-for-local-testing-only"
os.environ["DEBUG"] = "True"
os.environ["ALLOWED_HOSTS"] = "*"

import django
django.setup()

from django.test import Client

creds = [
    ("superadmin@test.com",    "Admin@1234",          "SUPER_ADMIN"),
    ("alpha.ia@test.com",      "InstituteAdmin@1234", "ALPHA_IA"),
    ("alpha.staff@test.com",   "Staff@1234",          "ALPHA_STAFF"),
    ("alpha.student@test.com", "Student@1234",        "ALPHA_STUDENT"),
    ("beta.ia@test.com",       "InstituteAdmin@1234", "BETA_IA"),
    ("beta.staff@test.com",    "Staff@1234",          "BETA_STAFF"),
]

print("\n=== Login verification ===")
for username, password, label in creds:
    c = Client()
    r = c.post("/login/", {"username": username, "password": password}, follow=True)
    final = r.redirect_chain[-1][0] if r.redirect_chain else "(no redirect)"
    status = "PASS" if "dashboard" in final else "FAIL"
    print(f"  {status}  {label:<18} -> {final}  (HTTP {r.status_code})")

print("\n=== Cross-tenant isolation test ===")
# Alpha IA logs in, tries to access beta's student by raw URL
from institutes.models import Institute
from students.models import Student
beta = Institute.objects.filter(subdomain="beta").first()
beta_student = Student.all_objects.filter(institute=beta).first()
if beta_student:
    c = Client()
    c.login(username="alpha.ia@test.com", password="InstituteAdmin@1234")
    # Try edit via GenericEditView
    r = c.get(f"/action/edit/students/student/{beta_student.pk}/")
    print(f"  Alpha IA -> Beta student edit: HTTP {r.status_code} (expect 302/403/404, NOT 200)")
    status = "PASS" if r.status_code != 200 else "FAIL - DATA LEAK"
    print(f"  Isolation test: {status}")
else:
    print("  No beta student found (seed may not have run yet)")
