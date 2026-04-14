# Database Architecture

## Approach
This project uses a **Multi-tenant architecture (Row-Level Security / Filtering pattern)**. Every database table (except the `users` and `institutes` super tables) contains an `institute_id` Foreign Key. All queries MUST filter by this `institute_id` to ensure strict horizontal data isolation.

## PostgreSQL Schema Overview

- **Core Tables**: 
  - `institutes` (Tenant profile: ID, Name, Subdomain, Logo, Signature)
  - `users` (SuperAdmin, InstituteAdmin, Staff). Foreign key to `institutes` (nullable for SuperAdmin).
- **Academic Tables**:
  - `students` (Profile details, Document paths, `institute_id`)
  - `courses` (Course Name, Duration, Fees, `institute_id`)
  - `batches` (Batch ID, Start/End Date, Time Slot, `course_id`, `institute_id`)
  - `faculty` (Name, Skills, Email, `institute_id`)
- **Relationship/Transaction Tables**:
  - `enrollments` (M2M between students and courses. Tracks status, discount, net fee, `institute_id`)
  - `fees` / `receipts` (Tracks installments, links to `enrollments`, payment mode, `institute_id`)
  - `attendance` (Tracks date, `batch_id`, `student_id`, status, `institute_id`)

## Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    INSTITUTE {
        uuid id PK
        string name
        string subdomain
        string logo_path
        string signature_path
    }
    
    USER {
        uuid id PK
        uuid institute_id FK "nullable for superadmin"
        string role "SuperAdmin, Admin, Staff"
        string email
        string password_hash
    }

    STUDENT {
        uuid id PK
        uuid institute_id FK
        string enrollment_no
        string student_name "Full name"
        string father_name "Full name"
        date dob
        string gender "M/F/O"
        string email
        string whatsapp_number
        string telegram_number
        string address
        string qualification
        string occupation "Student/Professional"
        string college_name "Nullable"
        string source_medium "Social Media, Pamphlet, etc."
        string photo_path
        string id_proof_path
        string status "Active, Alumni"
    }

    COURSE {
        uuid id PK
        uuid institute_id FK
        string code
        string name
        int duration_months
        decimal standard_fee
    }

    FACULTY {
        uuid id PK
        uuid institute_id FK
        string name
        string email
        string specialization
    }

    BATCH {
        uuid id PK
        uuid institute_id FK
        uuid course_id FK
        uuid faculty_id FK
        string batch_name
        date start_date
        date expected_end_date
        string schedule_pattern
        string time_slot
    }

    ENROLLMENT {
        uuid id PK
        uuid institute_id FK
        uuid student_id FK
        uuid course_id FK
        uuid batch_id FK
        decimal base_fee
        decimal discount
        decimal net_fee
        string status "Enrolled, Completed, Dropped"
    }

    FEE_RECEIPT {
        uuid id PK
        uuid institute_id FK
        uuid enrollment_id FK
        uuid recorded_by FK
        string receipt_no
        decimal amount
        string payment_mode
        datetime date
    }

    ATTENDANCE {
        uuid id PK
        uuid institute_id FK
        uuid batch_id FK
        uuid student_id FK
        date date
        string status "Present, Absent, Late"
    }

    INSTITUTE ||--o{ USER : "has"
    INSTITUTE ||--o{ STUDENT : "has"
    INSTITUTE ||--o{ COURSE : "has"
    INSTITUTE ||--o{ FACULTY : "has"
    INSTITUTE ||--o{ BATCH : "has"
    INSTITUTE ||--o{ ENROLLMENT : "has"
    INSTITUTE ||--o{ FEE_RECEIPT : "has"
    INSTITUTE ||--o{ ATTENDANCE : "has"

    COURSE ||--o{ BATCH : "offered as"
    FACULTY ||--o{ BATCH : "teaches"
    STUDENT ||--o{ ENROLLMENT : "enrolls in"
    COURSE ||--o{ ENROLLMENT : "contains"
    BATCH ||--o{ ENROLLMENT : "has"
    
    ENROLLMENT ||--o{ FEE_RECEIPT : "generates"
    BATCH ||--o{ ATTENDANCE : "tracks"
    STUDENT ||--o{ ATTENDANCE : "has"
```

## Class Diagram (Data Models)

```mermaid
classDiagram
    class BaseTenantModel {
        +UUID id
        +UUID institute_id
        +DateTime created_at
        +DateTime updated_at
        +save()
    }

    class Institute {
        +UUID id
        +String name
        +String subdomain
        +String logo
        +String signature
    }

    class User {
        +UUID institute_id
        +String role
        +String email
        +String full_name
        +login()
        +has_permission(module)
    }

    class Student {
        +String enrollment_no
        +String first_name
        +String last_name
        +Date dob
        +String phone
        +generate_id_card()
    }

    class Course {
        +String code
        +String name
        +Decimal fee
        +Integer duration
    }

    class Batch {
        +UUID course_id
        +UUID faculty_id
        +String name
        +String schedule
        +Date start_date
        +get_schedule()
        +mark_attendance()
    }

    class Enrollment {
        +UUID student_id
        +UUID course_id
        +UUID batch_id
        +Decimal net_fee
        +String status
        +calculate_dues()
        +generate_certificate()
    }

    class FeeReceipt {
        +UUID enrollment_id
        +String receipt_no
        +Decimal amount
        +String mode
        +generate_pdf()
        +send_notification()
    }

    class Attendance {
        +UUID batch_id
        +UUID student_id
        +Date date
        +String status
    }

    BaseTenantModel <|-- User
    BaseTenantModel <|-- Student
    BaseTenantModel <|-- Course
    BaseTenantModel <|-- Batch
    BaseTenantModel <|-- Enrollment
    BaseTenantModel <|-- FeeReceipt
    BaseTenantModel <|-- Attendance

    Institute "1" *-- "*" BaseTenantModel: owns
```
