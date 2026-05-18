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

echo [3/4] Verifying local environment configuration (.env)...
python scripts\bootstrap_env.py

echo [4/4] Synchronizing Database Architecture...
cd src
echo - Running pre-flight checks...
..\venv\Scripts\python.exe manage.py check_system
echo - Applying existing migrations...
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
