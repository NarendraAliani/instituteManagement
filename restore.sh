#!/bin/bash
set -e

echo "====================================="
echo " IMS Database Restore Utility (Docker) "
echo "====================================="

if [ "$#" -ne 1 ]; then
    echo "Usage: ./restore.sh <backup_file.sql.gz>"
    echo "Example: ./restore.sh backup_20260430_100000.sql.gz"
    exit 1
fi

BACKUP_FILE=$1

if [ ! -f "$BACKUP_FILE" ]; then
    echo "Error: Backup file '$BACKUP_FILE' not found."
    exit 1
fi

# Extract target DB credentials from .env if available, otherwise use defaults
DB_NAME=${DB_NAME:-ims_prod}
DB_USER=${DB_USER:-ims_user}

echo "Step 1: Stopping web/celery containers to prevent writes..."
docker-compose stop web celery

echo "Step 2: Restoring backup '$BACKUP_FILE' into database '$DB_NAME'..."
# Use pg_restore inside the db container
docker exec -i ims_postgres pg_restore -U "$DB_USER" -d "$DB_NAME" -c --if-exists < "$BACKUP_FILE"

echo "Step 3: Restarting services..."
docker-compose start web celery

echo "====================================="
echo " Restore completed successfully! "
echo "====================================="
