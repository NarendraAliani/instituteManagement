# IMS (Institute Management System)

A comprehensive, production-ready SaaS platform designed for multi-tenant institute management. Built with a robust Django backend, PostgreSQL database, and an intuitive Bootstrap 5 frontend. 

EduSuite IMS enables Super Admins to manage multiple independent educational institutes from a single codebase, while Institute Admins and Staff operate in completely isolated environments.

---

## 🏛️ Core Architecture

### 1. Multi-Tenant Data Isolation
The core philosophy of this platform is **Row-Level Security / Multi-Tenancy**.
- **`TenantMiddleware`**: Automatically intercepts all web traffic, identifies the logged-in user, and extracts their associated `Institute`.
- **`TenantManager`**: A custom Django database manager that injects `filter(institute=current_institute)` into every database query globally. This guarantees that an Admin from "Institute A" can never query, view, or modify data belonging to "Institute B", even if they try to manipulate API endpoints.

### 2. Role-Based Access Control (RBAC)
The system is protected by strict role boundaries enforced via decorators (`@role_required`):
- **Super Admin**: Master overseer. Can create new institutes, suspend subscriptions, view cross-institute analytics, and manage global system roles.
- **Institute Admin**: The highest authority within a specific institute. Manages staff, curriculum, and financials.
- **Staff/Faculty**: Operational users handling day-to-day student enrollments, attendance, and fee collection.
- **Student**: Read-only portal users (via the API layer) for viewing personal fee receipts and attendance.

### 3. Automated Audit Logging
- **`AuditLogMiddleware`**: Operates silently in the background, automatically capturing every state-modifying action (`POST`, `PUT`, `DELETE`). It records *who* did *what*, *when*, and via *which module*, creating a permanent, tamper-proof paper trail for accountability.

---

## 🧩 Key Modules & Capabilities

### 🎓 Academics & Faculty Management
- **Course & Batch Mapping**: Define dynamic curriculums with customizable base fees and duration parameters. Map students to specific batches.
- **Faculty Roster**: Maintain staff records, specializations, and contact information.

### 👨‍🎓 Student Management & CRM
- **Pre-Admission Enquiries**: Track prospective students from initial contact (WhatsApp, Walk-in, Google Forms) to final conversion.
- **Enrollment Engine**: A dynamic enrollment process with automated sequential ID generation.
- **Attendance Tracker**: Daily batch-wise attendance marking with bulk capabilities.

### 💰 Finance & Ledger
- **Fee Management**: Track base fees, discounts, and net pending fees per student.
- **Receipt Generation**: Accept multi-mode payments (Cash, UPI, Bank) and automatically generate downloadable PDF fee receipts.
- **Expenditure Tracker**: A complete ledger system for tracking institute expenses (rent, salaries, utilities) to calculate true monthly profitability.

### 📄 Automated Document Generation
- **Dynamic Certificates**: Generate course completion certificates using a powerful HTML-to-PDF template engine. Supports custom backgrounds, dynamic student data injection (`{{student_name}}`), and live previews.
- **ID Cards**: Auto-generate printable student ID cards complete with photos and barcode formatting.

### 📢 Communications
- **Telegram Notification Engine**: Send automated, batch-specific alerts directly to students via Telegram groups.

---

## 🔒 Security & Hardening

As per the `Production Audit Log v1.0`, the system is heavily fortified:
- **Strict Input Validation**: Database-level regex validations for phone numbers and dynamic scrubbing of invalid sentinel values (e.g., `N/A`, `0`, `-`).
- **Data Integrity Constraints**: Database-level unique constraints preventing duplicate student enrollments per institute.
- **HTTP Security**: Enforced `X-Frame-Options` (Clickjacking protection), XSS filtering, and Content-Type sniffing prevention.
- **API Layer**: Segmented Django Rest Framework (DRF) layer (`/api/v1/`) with strict read-only permissions for financial data to prevent unauthorized external tampering.

---

## 🚀 Deployment (VPS / Docker Ready)

The system is designed to be effortlessly deployed on a Linux VPS (Virtual Private Server) using Docker.

### Planned Production Infrastructure
1. **Gunicorn**: High-performance Python WSGI HTTP Server serving the Django application.
2. **PostgreSQL 14+**: A highly resilient, production-grade relational database.
3. **Docker Compose**: Orchestrates the web and database containers with a single `docker-compose up` command, handling automated volume mounting and networking.

### Local Development Setup
For local testing and contributions, a single-button runner is provided:
```powershell
# Windows
.\setup.bat

# Linux/Mac
./setup.sh
```
This automatically manages the Python virtual environment, installs dependencies, runs data migrations, and launches the `runserver` at `http://127.0.0.1:8080/`.
