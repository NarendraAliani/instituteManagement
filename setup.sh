#!/bin/bash

echo "==========================================="
echo "Institute Management System Setup"
echo "==========================================="

set -euo pipefail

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
echo "Open: http://127.0.0.1:8080/"
echo "(Press CTRL+C to stop the server)"
echo
python manage.py runserver 0.0.0.0:8080
