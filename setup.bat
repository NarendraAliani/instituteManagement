@echo off
TITLE EduSuite IMS - Launch System
echo ===========================================
echo EduSuite IMS - Single Button Setup ^& Runner
echo ===========================================
echo.

IF NOT EXIST "venv" (
    echo [1/4] Creating secure Python Virtual Environment...
    python -m venv venv
) ELSE (
    echo [1/4] Virtual Environment detected.
)

echo [2/4] Activating Environment ^& Verifying Application Packages...
call venv\Scripts\activate.bat
pip install -r requirements.txt --quiet --disable-pip-version-check

IF NOT EXIST ".env" (
    echo [3/4] Generating base environment configuration...
    copy .env.example .env >nul
) ELSE (
    echo [3/4] Environment Config .env found.
)

echo [4/4] Synchronizing Database Architecture...
cd src

echo - Cleaning up old conflicting migration files...
if exist core\migrations\0002_postgresql_rls_hardening.py del core\migrations\0002_postgresql_rls_hardening.py
if exist core\migrations\__pycache__\0002_postgresql_rls_hardening*.pyc del core\migrations\__pycache__\0002_postgresql_rls_hardening*.pyc

echo - Resolving any migration conflicts...
python manage.py makemigrations --merge --noinput
echo - Checking for core architectural changes...
python manage.py makemigrations core --noinput
python manage.py migrate core --noinput
python manage.py makemigrations public --noinput
python manage.py migrate public --noinput
python manage.py makemigrations institutes --noinput
python manage.py migrate institutes --noinput
python manage.py makemigrations finance --noinput
python manage.py migrate finance --noinput
echo - Synchronizing global data structures...
python clean_db.py
python clear_sessions.py
python manage.py makemigrations --noinput
python manage.py migrate --noinput
echo.

echo ===============================================
echo ALL SYSTEMS GO! Starting the IMS Engine...
echo ===============================================
echo.
echo 1. TO USE ON THIS COMPUTER:
echo    Open: http://127.0.0.1:8080
echo.
echo 2. TO USE ON OTHER DEVICES (LAN):
echo    Find your computer's IP address (e.g., 192.168.1.5)
echo    and open: http://[YOUR-IP]:8080
echo.
echo (Do NOT close this command window. Press CTRL+C to stop the server)
echo.

python manage.py runserver 0.0.0.0:8080
