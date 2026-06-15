import os, sys
sys.path.insert(0, "d:\\IMS\\src")
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.dev"
os.environ["FIELD_ENCRYPTION_KEY"] = "1234567890abcdef1234567890abcdef"
os.environ["SECRET_KEY"] = "dev-secret-key-for-local-testing-only"
os.environ["DEBUG"] = "True"
os.environ["ALLOWED_HOSTS"] = "*"

import django
django.setup()
import logging; logging.disable(logging.CRITICAL)

from django.test import Client
from accounts.models import User
from institutes.models import Institute

alpha_ia_client = Client()
alpha_ia_client.login(username="alpha.ia@test.com", password="InstituteAdmin@1234")

beta = Institute.objects.filter(subdomain="beta").first()

print("\n=== VULNERABILITY TESTS (PRE-FIX) ===\n")

# 1. GenericEditView with auth model (should be forbidden, currently isn't)
superadmin = User.objects.filter(role="SUPER_ADMIN").first()
r = alpha_ia_client.get(f"/action/edit/accounts/user/{superadmin.pk}/")
label = "VULNERABLE" if r.status_code == 200 else f"PROTECTED ({r.status_code})"
print(f"  [1] Alpha IA edit auth User (superadmin pk={superadmin.pk}): HTTP {r.status_code} -> {label}")

# 2. GenericEditView with institute model (global, no institute FK)
r = alpha_ia_client.get(f"/action/edit/institutes/institute/{beta.pk}/")
label = "VULNERABLE" if r.status_code == 200 else f"PROTECTED ({r.status_code})"
print(f"  [2] Alpha IA edit Beta Institute record: HTTP {r.status_code} -> {label}")

# 3. GenericEditView with a non-allowlisted model (institutes/paymentgatewayconfig)
try:
    from institutes.models import PaymentGatewayConfig
    # We can't fetch the object (encrypted fields use a different key in test),
    # but we can still probe the view — it should 403 before reaching get_object().
    r = alpha_ia_client.get(f"/action/edit/institutes/paymentgatewayconfig/1/")
    label = "VULNERABLE" if r.status_code == 200 else f"PROTECTED ({r.status_code})"
    print(f"  [3] Alpha IA edit institutes/paymentgatewayconfig: HTTP {r.status_code} -> {label}")
except Exception as e:
    print(f"  [3] Test error (not a vulnerability): {type(e).__name__}: {e}")

# 4. Import endpoint without login (unauthenticated)
anon_client = Client()
r = anon_client.post("/import/students/upload/", {})
label = "VULNERABLE (unauthenticated write)" if r.status_code not in (302, 403, 401) else f"PROTECTED ({r.status_code})"
print(f"  [4] Unauthenticated POST to /import/students/upload/: HTTP {r.status_code} -> {label}")

# 5. Cross-tenant import: alpha staff tries to import (will go to _get_institute())
alpha_staff_client = Client()
alpha_staff_client.login(username="alpha.staff@test.com", password="Staff@1234")
# We just check the response code and which institute would have been used
import io, csv
csv_data = "first_name,last_name,whatsapp_number,occupation\nXSS,Inject,9999999999,Student"
csv_file = io.BytesIO(csv_data.encode())
csv_file.name = "test.csv"
r = alpha_staff_client.post("/import/students/upload/", {"csv_file": csv_file})
print(f"  [5] Alpha staff CSV import (cross-tenant risk): HTTP {r.status_code}")
# Check if student was created and under which institute
from students.models import Student
xss_student = Student.all_objects.filter(first_name="XSS").first()
if xss_student:
    correct = "Alpha" in xss_student.institute.name
    label = "CORRECT institute" if correct else f"WRONG INSTITUTE: {xss_student.institute.name}"
    print(f"       Student created under: {xss_student.institute.name} -> {label}")
    xss_student.delete()
else:
    print("       No student created (import may have failed or redirected)")

print("\n=== END VULNERABILITY TESTS ===\n")
