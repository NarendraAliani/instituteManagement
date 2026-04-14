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
    echo [3/4] Environment Config (.env) found.
)

echo [4/4] Synchronizing Database Architecture...
cd src
python manage.py makemigrations
python manage.py migrate
echo.

echo ===============================================
echo ALL SYSTEMS GO! Starting the IMS Engine...
echo ===============================================
echo Your Institute application is now LIVE locally.
echo Go to your web browser and open: 
echo http://127.0.0.1:8000
echo.
echo (Do NOT close this command window. Press CTRL+C to stop the server)
echo.

python manage.py runserver 0.0.0.0:8000
