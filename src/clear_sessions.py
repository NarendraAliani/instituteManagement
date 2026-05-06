import os
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.contrib.sessions.models import Session

def clear_corrupted_sessions():
    count = Session.objects.all().count()
    Session.objects.all().delete()
    print(f"Cleared {count} corrupted sessions from the database.")

if __name__ == '__main__':
    clear_corrupted_sessions()
