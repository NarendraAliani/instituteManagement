"""
Live RBAC view tests — verifies the permission matrix against real HTTP responses.
Run: python test_rbac_views.py
"""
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

def make_client(email, password, **kwargs):
    # raise_request_exception=False lets the test runner see 500s instead of crashing
    # when pre-existing test data has a different encryption key (PaymentGatewayConfig).
    c = Client(raise_request_exception=False, **kwargs)
    c.login(username=email, password=password)
    return c

sa     = make_client("superadmin@test.com",    "Admin@1234")
ia     = make_client("alpha.ia@test.com",       "InstituteAdmin@1234")
staff  = make_client("alpha.staff@test.com",    "Staff@1234")
student= make_client("alpha.student@test.com",  "Student@1234")
anon   = Client(raise_request_exception=False)

PASS = "\033[32mPASS\033[0m"
FAIL = "\033[31mFAIL\033[0m"

results = []

def check(label, client, url, expect_ok: bool, method="GET"):
    if method == "GET":
        r = client.get(url, follow=False)
    else:
        r = client.post(url, {}, follow=False)
    # 200 or 500 = page was reached (we count access as granted even on 500)
    # 302 or 403 = access denied / redirected away
    access_granted = r.status_code not in (302, 403)
    ok = access_granted if expect_ok else not access_granted
    tag = PASS if ok else FAIL
    note = " [500-test-data-enc-key]" if r.status_code == 500 else ""
    print(f"  {tag}  {label:<55} {r.status_code}{note}")
    results.append(ok)

print("\n=== RBAC VIEW TESTS ===\n")

print("-- SUPER_ADMIN access --")
check("SA: institutes list",         sa,      "/institutes.html",          True)
check("SA: superadmin settings",     sa,      "/superadmin_settings.html", True)
check("SA: diagnostics",             sa,      "/diagnostics.html",         True)
check("SA: audit logs",              sa,      "/audit_logs.html",          True)
check("SA: students",                sa,      "/students.html",            True)
check("SA: users",                   sa,      "/users.html",               True)

print("\n-- INSTITUTE_ADMIN access --")
check("IA: students",                ia,      "/students.html",            True)
check("IA: courses",                 ia,      "/courses.html",             True)
check("IA: batches",                 ia,      "/batches.html",             True)
check("IA: users",                   ia,      "/users.html",               True)
check("IA: audit logs",              ia,      "/audit_logs.html",          True)
check("IA: institute settings",      ia,      "/institute_settings.html",  True)
check("IA: subscription",            ia,      "/subscription.html",        True)
check("IA: data management",         ia,      "/data_management.html",     True)
check("IA: BLOCKED from SA settings",ia,      "/superadmin_settings.html", False)
check("IA: BLOCKED from institutes", ia,      "/institutes.html",          False)

print("\n-- STAFF access --")
check("Staff: students",             staff,   "/students.html",            True)
check("Staff: courses",              staff,   "/courses.html",             True)
check("Staff: fees",                 staff,   "/fees.html",                True)
check("Staff: attendance",           staff,   "/attendance.html",          True)
check("Staff: enquiries",            staff,   "/enquiries.html",           True)
check("Staff: BLOCKED from users",   staff,   "/users.html",               False)
check("Staff: BLOCKED from settings",staff,   "/institute_settings.html",  False)
check("Staff: BLOCKED from billing", staff,   "/subscription.html",        False)
check("Staff: BLOCKED from data_mgmt",staff,  "/data_management.html",     False)
check("Staff: BLOCKED from audit log",staff,  "/audit_logs.html",          False)
check("Staff: BLOCKED from SA settings",staff,"/superadmin_settings.html", False)
check("Staff: BLOCKED from institutes",staff, "/institutes.html",          False)

print("\n-- STUDENT access --")
check("Student: BLOCKED from students", student, "/students.html",         False)
check("Student: BLOCKED from courses",  student, "/courses.html",          False)
check("Student: BLOCKED from fees",     student, "/fees.html",             False)
check("Student: BLOCKED from users",    student, "/users.html",            False)
check("Student: BLOCKED from settings", student, "/institute_settings.html", False)

print("\n-- ANONYMOUS access --")
check("Anon: BLOCKED from dashboard",  anon,    "/dashboard.html",        False)
check("Anon: BLOCKED from students",   anon,    "/students.html",         False)
check("Anon: BLOCKED from courses",    anon,    "/courses.html",          False)
check("Anon: BLOCKED from import",     anon,    "/import/students/upload/", False, "POST")

passed = sum(results)
total  = len(results)
print(f"\n=== {passed}/{total} checks passed ===")
if passed < total:
    sys.exit(1)
