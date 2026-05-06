@echo off
TITLE EduSuite IMS - Run Migrations
echo Running migrations (Students, Institutes, Finance)...
call D:\IMS\venv\Scripts\activate.bat
cd /d D:\IMS\src
python manage.py makemigrations students institutes finance
python manage.py migrate
echo.
echo Done! Migrations applied. You can close this window.
pause
