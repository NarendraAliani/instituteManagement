import os
import django
import sys
from datetime import date

# Set up Django environment
sys.path.append('d:/IMS/src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from academics.models import Batch
from institutes.models import Institute
from accounts.models import User

def check_schedule():
    try:
        user = User.objects.get(username='Admin')
        inst = user.institute
        if not inst:
            print("No institute linked to user.")
            return

        today = date.today()
        day_name = today.strftime('%a')
        print(f"Today: {today} ({day_name})")
        
        batches = Batch.objects.filter(institute=inst)
        print(f"Total Batches for {inst.name}: {batches.count()}")
        
        todays_batches = Batch.objects.filter(
            institute=inst,
            is_active=True,
            days_pattern__icontains=day_name
        )
        
        print(f"Today's Batches Found: {todays_batches.count()}")
        for b in batches:
            print(f"- {b.batch_name}: active={b.is_active}, days='{b.days_pattern}', matches_day={day_name in b.days_pattern}")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_schedule()
