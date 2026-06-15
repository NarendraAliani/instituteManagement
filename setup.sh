#!/bin/bash

echo "==========================================="
echo "Institute Management System Setup"
echo "==========================================="

set -euo pipefail

if [ -f ".env" ]; then
  while IFS= read -r line; do
    case "$line" in
      PORT=*)
        PORT="${line#PORT=}"
        export PORT
        ;;
    esac
  done < .env
fi

PORT="${PORT:-8080}"

echo "1. Creating / reusing Virtual Environment..."
if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
source venv/bin/activate

echo "2. Installing Dependencies..."
pip install -r requirements.txt

echo "3. Verifying local environment configuration (.env)..."
python scripts/bootstrap_env.py

echo "4. Running pre-flight checks..."
python src/manage.py check_system

echo "5. Applying existing migrations..."
cd src
python manage.py migrate --noinput

echo "==============================================="
echo "ALL SYSTEMS GO! Starting the IMS Engine..."
echo "==============================================="
echo
echo "Using PORT=${PORT}"
echo "Open: http://127.0.0.1:${PORT}/"
echo "(Press CTRL+C to stop the server)"
echo
python manage.py runserver "0.0.0.0:${PORT}"
