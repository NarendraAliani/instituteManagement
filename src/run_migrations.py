import os
import django
import sys
from django.core.management import call_command

# Set up Django environment
sys.path.append('d:/IMS/src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

def run_migrations():
    try:
        print("Running makemigrations...")
        call_command('makemigrations')
        print("Running migrate...")
        call_command('migrate')
        print("Migrations completed successfully.")
    except Exception as e:
        print(f"Error during migrations: {e}")

if __name__ == "__main__":
    run_migrations()
