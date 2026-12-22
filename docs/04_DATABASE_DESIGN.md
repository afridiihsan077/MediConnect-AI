# Database Design — MediConnect AI

## PostgreSQL (+ pgvector) Schema Design

Version 1.0 | 【Student Name】 | Supervisor: 【Supervisor Name】

---

## 1. Design Principles

1. **Hospital data isolation.** Every hospital-scoped table carries a `hospital_id` foreign key; staff access is always filtered by it (see Section 6).
2. **Double-booking is impossible at the schema level.** Concurrency is guarded first by transactions and finally by a unique constraint on `appointments (doctor_id, time_slot_id)` — the database is the last line of defense, not the application.
3. **AI outputs are data, not authority.** Symptom analysis results are stored as audited logs (`symptoms_analysis_logs`) with a `mode` column (`live` | `mock`) and never treated as diagnoses.
4. **Academic integrity.** The schema supports the no-fabrication policy: doctor qualifications, fees, and feedback come only from entered/verified records; there is no table or field designed to hold generated content presented as real.
5. **Missing data is representable.** Nullable columns for fee, qualifications, and feedback mean "unknown" — matching the ranking rule that missing data is not a negative.
6. **Auditable security.** A dedicated `audit_logs` table captures security-relevant events with actor, action, and timestamp.
7. **Extensibility.** Cities, specialties, and hospitals are data rows, not schema changes.

---

## 2. ERD Overview

```
users 1-----1 patients
users 1-----1 doctors                specialties
users 1-----1 hospital_staff           |  ^
                                       |  | many-to-many
hospitals 1---< hospital_staff         v  |
hospitals 1---< doctors  >-----< doctor_specialties >----- specialties
hospitals 1---< schedules 1---< time_slots
doctors   1---< schedules
time_slots 1---< appointments >---1 patients
appointments 1---1 feedback_ratings
hospitals 1---< kb_documents
users    1---< symptoms_analysis_logs
users    1---< audit_logs
```

Identity model: one `users` row per person; role-specific extensions (`patients`, `doctors`, `hospital_staff`) reference `users.id` and carry role-specific data. This keeps authentication uniform while isolating role data.

---

## 3. Tables

### 3.1 `users`

Purpose: authentication and identity for all roles; consent flag lives here.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK, default gen_random_uuid() |
| email | VARCHAR(255) | UNIQUE, NOT NULL |
| password_hash | VARCHAR(255) | NOT NULL |
| full_name | VARCHAR(150) | NOT NULL |
| phone | VARCHAR(20) | NULL |
| role | VARCHAR(20) | NOT NULL, CHECK in ('patient','doctor','hospital_staff','super_admin') |
| consent_accepted_at | TIMESTAMPTZ | NULL (required before symptom analysis) |
| is_active | BOOLEAN | NOT NULL, DEFAULT TRUE |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

### 3.2 `patients`

Purpose: patient-specific profile data.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| user_id | UUID | UNIQUE, NOT NULL, FK -> users(id) ON DELETE CASCADE |
| city | VARCHAR(80) | NULL |
| area | VARCHAR(120) | NULL |
| date_of_birth | DATE | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

### 3.3 `hospitals`

Purpose: hospital master record; root of data isolation.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| name | VARCHAR(200) | NOT NULL |
| city | VARCHAR(80) | NOT NULL (initially 'Peshawar') |
| area | VARCHAR(120) | NULL |
| address | TEXT | NULL |
| contact_phone | VARCHAR(20) | NULL |
| contact_email | VARCHAR(255) | NULL |
| approval_status | VARCHAR(20) | NOT NULL, DEFAULT 'pending', CHECK in ('pending','approved','rejected') |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

### 3.4 `hospital_staff`

Purpose: links staff users to exactly one hospital (FR-1.4).

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| user_id | UUID | UNIQUE, NOT NULL, FK -> users(id) ON DELETE CASCADE |
| hospital_id | UUID | NOT NULL, FK -> hospitals(id) |
| designation | VARCHAR(100) | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

### 3.5 `doctors`

Purpose: doctor profile, hospital affiliation, and ranking inputs (all nullable fields mean "unknown", not "bad").

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| user_id | UUID | UNIQUE, NOT NULL, FK -> users(id) ON DELETE CASCADE |
| hospital_id | UUID | NOT NULL, FK -> hospitals(id) |
| full_name | VARCHAR(150) | NOT NULL |
| qualification_text | TEXT | NULL (e.g., entered verified credentials) |
| years_experience | INTEGER | NULL, CHECK (years_experience >= 0) |
| consultation_fee | NUMERIC(10,2) | NULL (NULL = unknown, never treated as negative in ranking) |
| room_number | VARCHAR(30) | NULL |
| bio | TEXT | NULL |
| is_verified | BOOLEAN | NOT NULL, DEFAULT FALSE (set by Super Admin) |
| approval_status | VARCHAR(20) | NOT NULL, DEFAULT 'pending' |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

### 3.6 `specialties`

Purpose: catalogue of medical specialties used by symptom analysis, ranking, and search.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| name | VARCHAR(120) | UNIQUE, NOT NULL (e.g., 'Cardiology', 'Orthopedics') |
| description | TEXT | NULL |
| is_active | BOOLEAN | NOT NULL, DEFAULT TRUE |

### 3.7 `doctor_specialties`

Purpose: many-to-many between doctors and specialties (a doctor may have a primary and secondary specialties).

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| doctor_id | UUID | NOT NULL, FK -> doctors(id) ON DELETE CASCADE |
| specialty_id | UUID | NOT NULL, FK -> specialties(id) |
| is_primary | BOOLEAN | NOT NULL, DEFAULT FALSE |
| | | UNIQUE (doctor_id, specialty_id) |

### 3.8 `schedules`

Purpose: a doctor's recurring weekly availability pattern at their hospital.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| doctor_id | UUID | NOT NULL, FK -> doctors(id) ON DELETE CASCADE |
| hospital_id | UUID | NOT NULL, FK -> hospitals(id) |
| weekday | SMALLINT | NOT NULL, CHECK (weekday BETWEEN 0 AND 6) |
| start_time | TIME | NOT NULL |
| end_time | TIME | NOT NULL, CHECK (end_time > start_time) |
| slot_duration_minutes | INTEGER | NOT NULL, DEFAULT 30 |
| is_active | BOOLEAN | NOT NULL, DEFAULT TRUE |
| | | UNIQUE (doctor_id, weekday, start_time) |

### 3.9 `time_slots`

Purpose: concrete bookable slots generated from schedules (or entered by staff). This is the row locked during booking.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| schedule_id | UUID | NULL, FK -> schedules(id) ON DELETE SET NULL |
| doctor_id | UUID | NOT NULL, FK -> doctors(id) |
| hospital_id | UUID | NOT NULL, FK -> hospitals(id) |
| slot_date | DATE | NOT NULL |
| start_time | TIME | NOT NULL |
| end_time | TIME | NOT NULL, CHECK (end_time > start_time) |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'available', CHECK in ('available','booked','blocked') |
| | | UNIQUE (doctor_id, slot_date, start_time) |

### 3.10 `appointments`

Purpose: the booking record; the unique constraint is the double-booking backstop.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| patient_id | UUID | NOT NULL, FK -> patients(id) |
| doctor_id | UUID | NOT NULL, FK -> doctors(id) |
| hospital_id | UUID | NOT NULL, FK -> hospitals(id) |
| time_slot_id | UUID | NOT NULL, FK -> time_slots(id) |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'booked', CHECK in ('booked','completed','cancelled') |
| booked_by | VARCHAR(20) | NOT NULL, CHECK in ('patient','staff') |
| reason_note | TEXT | NULL (patient's own words; optional) |
| reference_code | VARCHAR(12) | UNIQUE, NOT NULL (human-friendly booking reference for emails) |
| booked_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |
| cancelled_at | TIMESTAMPTZ | NULL |
| cancellation_reason | TEXT | NULL |
| | | **UNIQUE (doctor_id, time_slot_id)** — guarantees no double-booking |
| | | UNIQUE (time_slot_id) — one active appointment per slot |

### 3.11 `feedback_ratings`

Purpose: patient feedback for a completed appointment; feeds the ranking engine.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| appointment_id | UUID | UNIQUE, NOT NULL, FK -> appointments(id) ON DELETE CASCADE |
| patient_id | UUID | NOT NULL, FK -> patients(id) |
| doctor_id | UUID | NOT NULL, FK -> doctors(id) |
| hospital_id | UUID | NOT NULL, FK -> hospitals(id) |
| rating | SMALLINT | NOT NULL, CHECK (rating BETWEEN 1 AND 5) |
| comment | TEXT | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

Integrity note: feedback may only be created for appointments with status `completed` (enforced in the service layer); one feedback row per appointment via the UNIQUE constraint.

### 3.12 `symptoms_analysis_logs`

Purpose: audit trail of every AI symptom analysis; supports evaluation and demonstrates the "never diagnoses, always logs" policy.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| user_id | UUID | NULL, FK -> users(id) (NULL if not logged in) |
| raw_input | TEXT | NOT NULL (patient's symptom description) |
| structured_output | JSONB | NOT NULL (validated Pydantic payload) |
| suggested_specialty_ids | JSONB | NOT NULL (array of specialty ids) |
| is_emergency_flag | BOOLEAN | NOT NULL, DEFAULT FALSE |
| mode | VARCHAR(10) | NOT NULL, CHECK in ('live','mock') |
| model_name | VARCHAR(100) | NULL (NULL in mock mode) |
| validation_status | VARCHAR(20) | NOT NULL, DEFAULT 'valid', CHECK in ('valid','retry','failed') |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

### 3.13 `kb_documents`

Purpose: curated knowledge base documents for the RAG layer, with pgvector embeddings.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| hospital_id | UUID | NULL, FK -> hospitals(id) (NULL = platform-wide document) |
| title | VARCHAR(200) | NOT NULL |
| content | TEXT | NOT NULL |
| chunk_text | TEXT | NOT NULL (the retrievable chunk) |
| embedding | VECTOR(1536) | NOT NULL (pgvector; dimension set by embedding model) |
| source_label | VARCHAR(200) | NOT NULL (citation label shown to users) |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'active', CHECK in ('active','retired') |
| created_by | UUID | NULL, FK -> users(id) |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

### 3.14 `audit_logs`

Purpose: append-only record of security-relevant events (FR-9.3).

| Column | Type | Constraint |
|---|---|---|
| id | BIGINT | PK (generated identity) |
| actor_user_id | UUID | NULL, FK -> users(id) (NULL for anonymous events) |
| action | VARCHAR(100) | NOT NULL (e.g., 'auth.login', 'hospital.approve', 'appointment.cancel', 'kb.update', 'consent.accept') |
| entity_type | VARCHAR(60) | NULL |
| entity_id | UUID | NULL |
| hospital_id | UUID | NULL, FK -> hospitals(id) (for scoping admin searches) |
| detail | JSONB | NULL (minimal necessary metadata) |
| ip_address | INET | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() |

Append-only: no UPDATE/DELETE grants for the application role.

---

## 4. Indexing Strategy

| Index | Table | Rationale |
|---|---|---|
| `idx_users_email` (unique) | users | Login lookup |
| `idx_hospitals_city_area` | hospitals (city, area) | Hospital search by city/area (FR-5.2) |
| `idx_doctors_hospital` | doctors (hospital_id) | Isolation-scoped staff queries |
| `idx_doctor_specialties_specialty` | doctor_specialties (specialty_id) | Ranking and search by specialty |
| `idx_time_slots_lookup` | time_slots (doctor_id, slot_date, status) | "Show available slots by date" (FR-4.1) |
| `uq_appointments_doctor_slot` (unique) | appointments (doctor_id, time_slot_id) | Double-booking prevention (FR-4.3) |
| `idx_appointments_patient` | appointments (patient_id, status) | Patient appointment history |
| `idx_appointments_hospital_date` | appointments (hospital_id, slot_date) | Hospital dashboard day view (FR-8.1) |
| `ivf_kb_embedding` (pgvector) | kb_documents USING ivfflat (embedding vector_cosine_ops) | Fast approximate-nearest-neighbor retrieval for RAG (FR-6.5); created after initial data load with lists tuned to corpus size |

Composite indexes follow the isolation-first rule: `hospital_id` appears early in index column order for staff-facing queries.

---

## 5. Concurrency & Transaction Strategy

Booking is the only high-contention write path; the strategy is layered:

1. **Transaction with row lock.**
   ```sql
   BEGIN;
     SELECT status FROM time_slots
      WHERE id = :slot_id AND doctor_id = :doctor_id
      FOR UPDATE;                 -- serializes concurrent bookers

     -- application check: status = 'available' AND slot_date/time in future

     INSERT INTO appointments
       (patient_id, doctor_id, hospital_id, time_slot_id, status,
        booked_by, reference_code, booked_at)
     VALUES (...);

     UPDATE time_slots SET status = 'booked' WHERE id = :slot_id;
   COMMIT;
   ```
   A second concurrent transaction blocks on `FOR UPDATE` until the first commits, then sees `status = 'booked'` and aborts with HTTP 409.
2. **Unique constraint backstop.** `UNIQUE (doctor_id, time_slot_id)` (and `UNIQUE (time_slot_id)`) on `appointments` means even a hypothetical lock-evasion path cannot commit two appointments for one slot — the database rejects it. This makes double-booking provably impossible, not merely unlikely.
3. **Cancellation.** Cancellation sets `appointments.status = 'cancelled'`, stamps `cancelled_at`, and returns the slot to `available` — also inside a transaction with the slot row locked.
4. **Isolation level.** Default `READ COMMITTED` is sufficient because the slot row is explicitly locked; no read-anomaly workaround is needed.
5. **Verification.** A Pytest suite fires N parallel booking requests at one slot and asserts exactly one 2xx response and N−1 conflicts (NFR-4.1).

---

## 6. Data Isolation (hospital_id scoping)

- All hospital-scoped tables (`doctors`, `hospital_staff`, `schedules`, `time_slots`, `appointments`, `feedback_ratings`) include `hospital_id` NOT NULL.
- The backend repository layer automatically appends `AND hospital_id = :caller_hospital_id` for Hospital Staff and Doctor roles, derived from the JWT — endpoint code cannot forget it.
- Super Admin bypasses scoping but every such access is written to `audit_logs`.
- Patient-facing reads are scoped by explicit filters (city/hospital) and never expose another hospital's internal management data.
- `kb_documents.hospital_id` NULL means a platform-wide document; non-NULL means hospital-specific content, likewise scoped.

---

## 7. Sample Seed Data Policy

- **All seed data is synthetic and clearly labelled.** No fabricated doctors, qualifications, reviews, or fees are ever presented as real (academic commitment in the proposal).
- A `seed` package generates internally consistent mock data: synthetic hospitals (e.g., "Mock City Hospital — synthetic data"), synthetic doctors with plausible but clearly fictitious names, `is_verified = FALSE` by default, and feedback generated only where the seed also creates completed appointments (no orphan praise).
- Seeded `symptoms_analysis_logs` carry `mode = 'mock'` so evaluation can distinguish demonstration data from live runs.
- Seed scripts are idempotent, environment-gated (`ENV=development` only), and excluded from production deployment.
- The data model is production-ready for real hospital records once a hospital partnership supplies them; switching from seed data to real data requires no schema change.
