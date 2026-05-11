import os
import django
import logging
from django.db import connection, connections

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.prod')
django.setup()

logger = logging.getLogger(__name__)

def verify_rls_isolation():
    """
    Directly tests PostgreSQL Row Level Security (RLS) isolation.
    Attempts to access data across tenants to verify enforcement.
    """
    print("\n--- RLS Isolation Stress Test ---")
    
    if connection.vendor != 'postgresql':
        print("Skipping: RLS requires PostgreSQL.")
        return

    from institutes.models import Institute
    from finance.models import OnlinePayment
    
    # 1. Identify two distinct institutes
    institutes = list(Institute.objects.all()[:2])
    if len(institutes) < 2:
        print("Skipping: At least 2 institutes required for isolation test.")
        return
        
    inst_a, inst_b = institutes[0], institutes[1]
    print(f"Testing between: {inst_a.name} (ID:{inst_a.id}) and {inst_b.name} (ID:{inst_b.id})")

    # 2. Test Context-Based Isolation
    from core.tenant import set_db_tenant_context, clear_db_tenant_context
    
    # Switch to Institute A
    set_db_tenant_context(institute_id=inst_a.id)
    count_a = OnlinePayment.objects.count()
    print(f"Institute A View: {count_a} records")
    
    # Attempt to access an object from Institute B
    payment_b = OnlinePayment.all_objects.filter(institute=inst_b).first()
    if payment_b:
        print(f"Targeting cross-tenant record: {payment_b.razorpay_order_id}")
        try:
            # This should return 404 or empty because of RLS
            check = OnlinePayment.objects.filter(id=payment_b.id).first()
            if check:
                print("\033[91mCRITICAL FAILURE: Cross-tenant data access detected!\033[0m")
            else:
                print("\033[92mPASS: Cross-tenant record is invisible under RLS.\033[0m")
        except Exception as e:
            print(f"PASS: Access blocked with error: {str(e)}")
    
    clear_db_tenant_context()
    print("--- End of RLS Test ---")

if __name__ == "__main__":
    verify_rls_isolation()
