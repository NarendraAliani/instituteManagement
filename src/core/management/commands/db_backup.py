import os
import subprocess
from datetime import datetime
from django.core.management.base import BaseCommand
from django.conf import settings

class Command(BaseCommand):
    help = 'Performs a database backup with rotation.'

    def add_arguments(self, parser):
        parser.add_argument('--rotate', type=int, default=7, help='Number of daily backups to keep')

    def handle(self, *args, **options):
        self.stdout.write("📦 Starting Database Backup...")
        
        backup_dir = os.path.join(settings.BASE_DIR, 'backups')
        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir)

        db_conf = settings.DATABASES['default']
        engine = db_conf['ENGINE']
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        if 'postgresql' in engine:
            self.backup_postgresql(db_conf, backup_dir, timestamp)
        else:
            self.backup_sqlite(db_conf, backup_dir, timestamp)

        self.rotate_backups(backup_dir, options['rotate'])
        self.stdout.write(self.style.SUCCESS(f"✅ Backup completed and rotated (kept last {options['rotate']} versions)."))

    def backup_postgresql(self, conf, directory, ts):
        filename = f"db_backup_{ts}.sql"
        path = os.path.join(directory, filename)
        
        # Note: Requires pg_dump to be in PATH and .pgpass or PGPASSWORD env var
        env = os.environ.copy()
        if conf.get('PASSWORD'):
            env['PGPASSWORD'] = conf['PASSWORD']
            
        cmd = [
            'pg_dump',
            '-h', conf.get('HOST', 'localhost'),
            '-U', conf['USER'],
            '-d', conf['NAME'],
            '-f', path
        ]
        
        try:
            subprocess.run(cmd, env=env, check=True)
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"PostgreSQL backup failed: {str(e)}"))

    def backup_sqlite(self, conf, directory, ts):
        import shutil
        db_path = conf['NAME']
        filename = f"db_backup_{ts}.sqlite3"
        dest_path = os.path.join(directory, filename)
        shutil.copy2(db_path, dest_path)

    def rotate_backups(self, directory, keep):
        backups = sorted([os.path.join(directory, f) for f in os.listdir(directory) if f.startswith('db_backup_')])
        if len(backups) > keep:
            for old_backup in backups[:-keep]:
                os.remove(old_backup)
                self.stdout.write(f"🗑️ Deleted old backup: {os.path.basename(old_backup)}")
