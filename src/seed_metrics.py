import os
import django
import random
from datetime import timedelta

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import SystemMetrics, AuditLog
from accounts.models import User
from django.utils import timezone

def seed_data():
    print("🌱 Seeding dynamic data into SystemMetrics and AuditLog...")
    
    # 1. Seed 30 days of SystemMetrics (Growth Chart)
    today = timezone.now().date()
    base_students = 120
    base_revenue = 45000.0
    
    SystemMetrics.objects.all().delete()
    
    for i in range(30, -1, -1):
        snapshot_date = today - timedelta(days=i)
        
        # Simulate upwards trend
        students = base_students + random.randint(1, 5)
        revenue = base_revenue + random.uniform(500, 2500)
        
        SystemMetrics.objects.create(
            date=snapshot_date,
            total_students=students,
            total_revenue=revenue,
            active_institutes=random.randint(2, 5)
        )
        
        base_students = students
        base_revenue = revenue

    print("✅ Seeded 30 days of growth metrics.")
    
    # 2. Seed some Security Events (AuditLog)
    admin_user = User.objects.filter(is_superuser=True).first()
    
    # Only insert if no security events exist today
    if not AuditLog.objects.filter(action__in=["DELETE", "LOGIN_FAILED", "SECURITY_ALERT"]).exists():
        AuditLog.objects.create(
            user=admin_user,
            action="LOGIN_FAILED",
            module="System",
            description="Failed login attempt from unauthorized IP: 192.168.1.105",
            ip_address="192.168.1.105"
        )
        # Shift the timestamp back slightly
        al1 = AuditLog.objects.last()
        al1.created_at = timezone.now() - timedelta(hours=2)
        al1.save()

        AuditLog.objects.create(
            user=admin_user,
            action="SECURITY_ALERT",
            module="API",
            description="Rate limit exceeded on /api/v1/auth/token endpoint (Potential Brute Force)",
            ip_address="10.0.0.55"
        )
        print("✅ Seeded dummy security events.")
    else:
        print("⚡ Security events already exist, skipping.")

    print("🚀 All done! Refresh your dashboard.")

if __name__ == '__main__':
    seed_data()
