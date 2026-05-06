import os
import subprocess
import logging
from datetime import datetime
import boto3
from django.conf import settings
from celery import shared_task

logger = logging.getLogger(__name__)

@shared_task
def backup_database():
    """
    Creates a compressed logical backup of the PostgreSQL database and uploads it to S3.
    """
    if not hasattr(settings, 'AWS_STORAGE_BUCKET_NAME') or not settings.AWS_STORAGE_BUCKET_NAME:
        logger.error("AWS_STORAGE_BUCKET_NAME not configured. Skipping backup.")
        return "Backup skipped: S3 bucket not configured."

    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    filename = f"backup_{timestamp}.sql.gz"
    filepath = f"/tmp/{filename}"

    # Extract DB credentials from environment (used in docker-compose)
    db_name = os.getenv("DB_NAME", "ims_prod")
    db_user = os.getenv("DB_USER", "ims_user")
    db_host = "db" # Service name in docker-compose

    command = [
        "pg_dump",
        "-h", db_host,
        "-U", db_user,
        "-F", "c",  # custom compressed format
        "-f", filepath,
        db_name
    ]

    env = os.environ.copy()
    env["PGPASSWORD"] = os.getenv("DB_PASSWORD", "secure_db_pass")

    try:
        subprocess.run(command, check=True, env=env)
        logger.info(f"Database dumped successfully to {filepath}")
    except subprocess.CalledProcessError as e:
        logger.error(f"pg_dump failed: {e}")
        raise

    # Upload to S3
    try:
        s3 = boto3.client(
            's3',
            aws_access_key_id=getattr(settings, 'AWS_ACCESS_KEY_ID', None),
            aws_secret_access_key=getattr(settings, 'AWS_SECRET_ACCESS_KEY', None),
            region_name=getattr(settings, 'AWS_S3_REGION_NAME', None)
        )
        s3.upload_file(filepath, settings.AWS_STORAGE_BUCKET_NAME, filename)
        logger.info(f"Backup uploaded to S3: {filename}")
    except Exception as e:
        logger.error(f"S3 upload failed: {e}")
        if os.path.exists(filepath):
            os.remove(filepath)
        raise

    # Cleanup local file
    if os.path.exists(filepath):
        os.remove(filepath)

    return f"Backup successful: {filename}"

@shared_task
def cleanup_old_backups():
    """
    Deletes backups older than 7 days from S3 to enforce retention policy.
    """
    if not hasattr(settings, 'AWS_STORAGE_BUCKET_NAME') or not settings.AWS_STORAGE_BUCKET_NAME:
        return "Cleanup skipped: S3 bucket not configured."

    bucket = settings.AWS_STORAGE_BUCKET_NAME
    s3 = boto3.client(
        's3',
        aws_access_key_id=getattr(settings, 'AWS_ACCESS_KEY_ID', None),
        aws_secret_access_key=getattr(settings, 'AWS_SECRET_ACCESS_KEY', None),
        region_name=getattr(settings, 'AWS_S3_REGION_NAME', None)
    )

    try:
        objects = s3.list_objects_v2(Bucket=bucket)
        deleted_count = 0

        for obj in objects.get('Contents', []):
            key = obj['Key']
            last_modified = obj['LastModified']

            # Delete backups older than 7 days
            if (datetime.utcnow() - last_modified.replace(tzinfo=None)).days > 7:
                s3.delete_object(Bucket=bucket, Key=key)
                deleted_count += 1
                logger.info(f"Deleted old backup: {key}")

        return f"Cleanup successful: Removed {deleted_count} old backups."
    except Exception as e:
        logger.error(f"Failed to cleanup old backups: {e}")
        raise
