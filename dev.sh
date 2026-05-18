#!/bin/bash
set -euo pipefail

echo "==========================================="
echo "EduSuite IMS - Developer Runner (Linux/macOS)"
echo "==========================================="

if [ ! -d "venv" ]; then
  echo "[1/5] Creating virtualenv..."
  python3 -m venv venv
else
  echo "[1/5] Virtualenv detected."
fi

echo "[2/5] Installing dependencies..."
./venv/bin/python -m pip install -r requirements.txt

echo "[3/5] Bootstrapping .env (secrets + defaults)..."
./venv/bin/python scripts/bootstrap_env.py

echo "[4/5] Pre-flight checks..."
./venv/bin/python src/manage.py check_system

echo "[5/5] Applying migrations..."
(cd src && ../venv/bin/python manage.py migrate --noinput)

echo "Starting server at http://127.0.0.1:8080/ (CTRL+C to stop)"
(cd src && ../venv/bin/python manage.py runserver 0.0.0.0:8080)

