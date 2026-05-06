import os
import django
import sqlite3
from pathlib import Path

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.base')
import sys
BASE_DIR = Path(__file__).resolve().parent
sys.path.append(str(BASE_DIR / 'src'))
django.setup()

from django.contrib.auth import get_user_model
from institutes.models import Institute
from django.utils import timezone

User = get_user_model()

def run_fix():
    print("--- EduSuite IMS Fixer ---")
    
    db_path = BASE_DIR / 'src' / 'db.sqlite3'
    print(f"Checking Database: {db_path}")
    
    if db_path.exists():
        print("Manual Schema Update (Adding Status Columns)...")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Add columns to Lead and DemoRequest tables manually to bypass migration blocks
        try:
            cursor.execute("ALTER TABLE public_lead ADD COLUMN status VARCHAR(20) DEFAULT 'NEW';")
            print("[OK] Added 'status' to public_lead")
        except sqlite3.OperationalError:
            print("[SKIP] 'status' already exists in public_lead")

        try:
            cursor.execute("ALTER TABLE public_demorequest ADD COLUMN status VARCHAR(20) DEFAULT 'NEW';")
            print("[OK] Added 'status' to public_demorequest")
        except sqlite3.OperationalError:
            print("[SKIP] 'status' already exists in public_demorequest")
            
        try:
            cursor.execute("ALTER TABLE institutes_institute ADD COLUMN is_trial BOOLEAN DEFAULT 1;")
            cursor.execute("ALTER TABLE institutes_institute ADD COLUMN trial_end_date DATETIME;")
            print("[OK] Added trial fields to institutes_institute")
        except sqlite3.OperationalError:
            print("[SKIP] Trial fields already exist in institutes_institute")

        conn.commit()
        conn.close()
    
    print("\nRunning Django Migrations (Standard)...")
    from django.core.management import call_command
    try:
        call_command('migrate')
        print("[OK] Migrations applied.")
    except Exception as e:
        print(f"[FAIL] Migrations failed: {e}")

    print("\nSetting up Demo Environment...")
    # Create Demo Institute
    demo_inst, created = Institute.objects.get_or_create(
        name="Demo Institute",
        defaults={
            'subdomain': 'demo',
            'contact_email': 'demo@edusuite.com',
            'is_trial': False
        }
    )
    if created: print("[OK] Created Demo Institute")
    else: print("[SKIP] Demo Institute exists")

    # Create Demo User
    if not User.objects.filter(username='demo').exists():
        User.objects.create_user(
            username='demo',
            email='demo@edusuite.com',
            password='password',
            full_name='Demo User',
            institute=demo_inst
        )
        print("[OK] Created Demo User (username: demo, password: password)")
    else:
        print("[SKIP] Demo User exists")

    print("\nAll done! You can now run 'python src/manage.py runserver 8080'")

if __name__ == "__main__":
    run_fix()
