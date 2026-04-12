#!/bin/bash

echo "==========================================="
echo "Institute Management System Setup"
echo "==========================================="

echo "1. Creating Virtual Environment..."
python3 -m venv venv
source venv/bin/activate

echo "2. Installing Dependencies..."
pip install -r requirements.txt

echo "3. Creating .env from .env.example (if not exists)..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo ".env created successfully. Please update your DB credentials!"
else
    echo ".env already exists."
fi

echo "4. Setup Complete."
echo "Please update the .env file with your PostgreSQL credentials."
echo "Then run:"
echo "  cd src"
echo "  python manage.py makemigrations"
echo "  python manage.py migrate"
echo "  python manage.py createsuperuser"
echo "  python manage.py runserver"
