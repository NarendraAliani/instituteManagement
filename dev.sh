#!/bin/bash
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

echo "==========================================="
echo "EduSuite IMS - Developer Runner (Linux/macOS)"
echo "==========================================="
echo "Using PORT=${PORT}"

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

echo "Starting server at http://127.0.0.1:${PORT}/ (CTRL+C to stop)"
(cd src && ../venv/bin/python manage.py runserver "0.0.0.0:${PORT}")
