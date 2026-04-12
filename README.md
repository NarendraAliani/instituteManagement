# Institute Management System (IMS)

A SaaS-based Institute Management Platform with multi-tenant architecture, built using Django, PostgreSQL, and Bootstrap 5.

## Features
- Multi-tenancy (Data isolated by Institute)
- Role-based Access Control (SuperAdmin, Institute Admin, Staff)
- Student, Course, Batch & Faculty Management
- Fees & Attendance Tracking
- Automated PDF Generation (ID Cards, Certificates, Receipts)
- Dashboard & Reporting Analytics
- Telegram & Email Notifications

## Tech Stack
- **Backend:** Django, Django REST Framework
- **Database:** PostgreSQL
- **Frontend:** HTML5, CSS3, Bootstrap 5, jQuery
- **Libraries:** Chart.js, DataTables, SweetAlert2
- **PDF Engine:** WeasyPrint / ReportLab

## Setup Instructions

### 1. Requirements
- Python 3.10+
- PostgreSQL 14+

### 2. Environment Variables
Copy `.env.example` to `.env` and fill in the values:
```bash
cp .env.example .env
```

### 3. Installation
Run the setup script corresponding to your OS.

**Windows:**
```cmd
setup.bat
```

**Linux/macOS:**
```bash
chmod +x setup.sh
./setup.sh
```

### 4. Running the Dev Server
```bash
cd src
python manage.py runserver
```
