# Software Requirements Specification (SRS)

## MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System

Version: 1.0 | Status: Draft for supervisor review | 【Student Name】 / 【Supervisor Name】

---

## 1. Introduction

### 1.1 Purpose

This document specifies the functional and non-functional requirements of MediConnect AI. It is intended for the project supervisor, evaluation committees, and the development team, and serves as the baseline for design, implementation, and test planning.

### 1.2 Scope

MediConnect AI is a web platform for Peshawar (initial region) that:

- Analyzes free-text patient symptoms (NLP/LLM) and suggests the appropriate medical specialty. It never diagnoses.
- Ranks doctors with a transparent, explainable multi-criteria model (specialty, qualifications, availability, location, fee, feedback).
- Books hospital appointments transactionally with concurrency control that prevents double-booking.
- Provides hospital search by city/area/specialty, a RAG knowledge base with citations, email notifications and reminders, a hospital dashboard, and role-based administration.

Excluded: medical diagnosis, payments, native mobile apps, telemedicine, EMR integration, cities beyond Peshawar in v1.

### 1.3 Definitions & Acronyms

| Term | Definition |
|---|---|
| LLM | Large Language Model used to interpret user input and produce structured output |
| RAG | Retrieval-Augmented Generation — answering from curated documents with citations |
| LangGraph | Orchestration framework used to define the controlled multi-step AI workflow |
| Mock Mode | Configuration in which deterministic mock AI responses replace paid AI services |
| Slot | A bookable unit of a doctor's schedule at a specific date and time |
| Double-booking | Two or more confirmed appointments for the same doctor and slot (forbidden) |
| Data isolation | Restricting hospital staff users to data belonging to their own hospital |
| Red-flag symptom | Symptom pattern that triggers an emergency warning and urgent-care guidance |

### 1.4 References

Project proposal (01_FYP_PROPOSAL.md), system architecture (03_SYSTEM_ARCHITECTURE.md), database design (04_DATABASE_DESIGN.md), and applicable academic integrity policies of the department.

---

## 2. Overall Description

### 2.1 Product Perspective

MediConnect AI is a new, standalone three-tier web system: a Next.js frontend, a Python FastAPI backend, and a PostgreSQL (+pgvector) database, with Redis for caching and background jobs and a LangChain/LangGraph agent layer embedded behind the backend. The backend is the single authority: the LLM only interprets; all AI outputs are validated by Pydantic schemas and backend rules before use.

### 2.2 User Classes

| Role | Description | Primary capabilities |
|---|---|---|
| Patient | General public user | Symptom analysis, doctor/hospital search, view explainable rankings, book/cancel appointments, receive notifications, ask the RAG knowledge base |
| Doctor | Registered medical professional of a hospital | Manage own profile and schedules, view own appointments, see feedback about themselves |
| Hospital Staff | Employee of a specific hospital | Manage the hospital's doctors, schedules, slots, and appointments via dashboard — strictly scoped to their own hospital |
| Super Admin | Platform administrator | Approve hospitals and doctors, manage specialties, oversee audit logs, manage knowledge base documents, monitor system health |

### 2.3 Assumptions & Dependencies

- Hospitals (or the project supervisor's arrangement) permit use of their doctor and schedule information; where unavailable, clearly-labelled synthetic seed data is used.
- Email delivery is available via an SMTP provider or equivalent service.
- Internet access exists for live LLM usage; Mock Mode removes this dependency.
- Users accept that the system recommends professional evaluation and does not diagnose.

---

## 3. Functional Requirements

Priority levels: **Must** (mandatory for acceptance), **Should** (important, expected), **Could** (nice to have).

### 3.1 Module: Authentication & Roles

| ID | Requirement | Priority |
|---|---|---|
| FR-1.1 | The system shall allow users to register as Patients with name, email, phone, and password. | Must |
| FR-1.2 | The system shall authenticate users with email and password and issue session tokens (JWT-based). | Must |
| FR-1.3 | The system shall enforce four roles — Patient, Doctor, Hospital Staff, Super Admin — and shall reject unauthorized access to any role-restricted endpoint. | Must |
| FR-1.4 | Hospital Staff accounts shall be linked to exactly one hospital and shall only access that hospital's data. | Must |
| FR-1.5 | The system shall require explicit patient consent (terms and data-use acknowledgement) before first use of symptom analysis. | Must |
| FR-1.6 | The system shall allow users to log out and shall invalidate the session. | Should |
| FR-1.7 | The system shall support password reset via email. | Could |

### 3.2 Module: Symptom Analysis & Specialty Suggestion

| ID | Requirement | Priority |
|---|---|---|
| FR-2.1 | The system shall accept a free-text symptom description from the patient and return a structured analysis (symptoms, affected area, duration, severity as stated by the patient). | Must |
| FR-2.2 | The system shall suggest one or more relevant medical specialties with a confidence indicator, based on the structured analysis. | Must |
| FR-2.3 | The system shall validate all LLM outputs against Pydantic schemas; invalid outputs shall be rejected and retried or reported as an error, never stored as valid results. | Must |
| FR-2.4 | The system shall detect red-flag symptom patterns (e.g., chest pain, difficulty breathing, unconsciousness, severe bleeding) and display a prominent emergency warning advising immediate professional/emergency care instead of proceeding to booking. | Must |
| FR-2.5 | The system shall display, on every analysis result, a clear disclaimer that this is not a diagnosis and that the patient should consult a qualified medical professional. | Must |
| FR-2.6 | The system shall allow the patient to accept a suggested specialty (proceeding to ranked doctors) or re-describe symptoms. | Must |
| FR-2.7 | The system shall log every symptom analysis (input, structured output, suggested specialty, model vs mock flag) to `symptoms_analysis_logs` for auditability. | Must |
| FR-2.8 | The analysis workflow shall run as a controlled multi-step LangGraph flow (intake → validate → specialty suggestion), not as a free-form chat. | Should |
| FR-2.9 | The system shall operate identically in Mock Mode with deterministic responses when live AI is disabled. | Should |

### 3.3 Module: Doctor Ranking

| ID | Requirement | Priority |
|---|---|---|
| FR-3.1 | The system shall rank doctors matching a given specialty using criteria: specialty match, qualifications, availability, location, consultation fee, and patient feedback. | Must |
| FR-3.2 | The system shall present, for each ranked doctor, a human-readable explanation of why they rank where they do (which criteria helped, which were missing). | Must |
| FR-3.3 | The system shall treat missing data as "unknown", not as a negative score; a doctor missing a fee or feedback score shall not be penalized for the absence. | Must |
| FR-3.4 | The system shall display each doctor's verified profile data (specialties, qualifications, fee, availability, hospital) exactly as recorded, without fabricating values. | Must |
| FR-3.5 | The system shall allow filtering results by city/area, hospital, availability day, and maximum fee. | Should |
| FR-3.6 | The system shall allow the patient to sort by fee, feedback, or availability instead of the composite ranking. | Should |

### 3.4 Module: Appointment Booking

| ID | Requirement | Priority |
|---|---|---|
| FR-4.1 | The system shall display a doctor's available time slots by date. | Must |
| FR-4.2 | The system shall book an appointment transactionally: the slot is locked, availability is re-verified, the appointment is created, and the slot is marked booked — all within a single database transaction. | Must |
| FR-4.3 | The system shall prevent double-booking: concurrent booking attempts for the same doctor and slot shall result in exactly one success and explicit failure for the others. | Must |
| FR-4.4 | The system shall show only available (unbooked, in the future) slots to patients. | Must |
| FR-4.5 | The system shall allow a patient to cancel their own appointment, releasing the slot. | Must |
| FR-4.6 | The system shall record booking status transitions (booked, completed, cancelled) with timestamps and the acting user. | Must |
| FR-4.7 | The system shall send an email confirmation on booking and on cancellation. | Must |
| FR-4.8 | The system shall send an appointment reminder email before the appointment time. | Should |
| FR-4.9 | Hospital Staff shall be able to book, reschedule, or cancel appointments on behalf of patients within their own hospital. | Should |

### 3.5 Module: Hospital Search

| ID | Requirement | Priority |
|---|---|---|
| FR-5.1 | The system shall list hospitals with name, city, area, contact information, and specialties offered. | Must |
| FR-5.2 | The system shall support searching hospitals by city (initially Peshawar), by area, and by specialty. | Must |
| FR-5.3 | The system shall show, per hospital, the doctors associated with it and their specialties. | Should |
| FR-5.4 | The system shall support keyword search on hospital name. | Should |

### 3.6 Module: RAG Knowledge Base

| ID | Requirement | Priority |
|---|---|---|
| FR-6.1 | The system shall answer patient questions about hospital services, visiting policies, and preparation guidance using retrieval over curated documents. | Must |
| FR-6.2 | Every RAG answer shall display citations identifying the source document(s) and section used. | Must |
| FR-6.3 | When retrieval finds no relevant content, the system shall say so rather than generating ungrounded content. | Must |
| FR-6.4 | Super Admin shall be able to add, update, and retire knowledge base documents. | Must |
| FR-6.5 | Knowledge base documents shall be embedded (pgvector) and indexed for similarity search. | Must |
| FR-6.6 | The RAG workflow shall be subject to the same validation and disclaimer rules as symptom analysis. | Should |

### 3.7 Module: Notifications

| ID | Requirement | Priority |
|---|---|---|
| FR-7.1 | The system shall send email notifications for booking confirmation, cancellation, and reminders. | Must |
| FR-7.2 | Notification sending shall be queued as background jobs (Redis-backed) so request latency is unaffected. | Should |
| FR-7.3 | Failed notifications shall be retried and their status recorded. | Should |

### 3.8 Module: Hospital Dashboard

| ID | Requirement | Priority |
|---|---|---|
| FR-8.1 | Hospital Staff shall view their hospital's appointments filtered by date, doctor, and status. | Must |
| FR-8.2 | Hospital Staff shall manage doctors (create/update profiles, assign specialties) within their own hospital only. | Must |
| FR-8.3 | Hospital Staff shall manage schedules and time slots for their hospital's doctors. | Must |
| FR-8.4 | Doctors shall view and manage their own schedules and see their own upcoming appointments. | Must |
| FR-8.5 | The dashboard shall show simple statistics (upcoming appointments, completed, cancelled). | Should |
| FR-8.6 | Doctor profile fields presented to patients shall be shown with a verified/unverified indicator set by Super Admin. | Should |

### 3.9 Module: Admin

| ID | Requirement | Priority |
|---|---|---|
| FR-9.1 | Super Admin shall approve or reject newly registered hospitals and doctors. | Must |
| FR-9.2 | Super Admin shall manage the specialty catalogue used by symptom analysis and ranking. | Must |
| FR-9.3 | The system shall record an audit log entry for security-relevant actions (logins, role assignment, hospital/doctor approval, booking changes, knowledge base changes, consent events). | Must |
| FR-9.4 | Super Admin shall view and search the audit log. | Must |
| FR-9.5 | Super Admin shall be able to toggle Mock Mode and view whether each AI log entry came from live AI or Mock Mode. | Should |

---

## 4. Non-Functional Requirements

| ID | Category | Requirement | Priority |
|---|---|---|---|
| NFR-1.1 | Performance | Symptom analysis shall respond within 10 seconds in live-AI mode and within 2 seconds in Mock Mode. | Must |
| NFR-1.2 | Performance | Doctor search and ranking shall respond within 2 seconds for the expected Peshawar-scale dataset. | Must |
| NFR-1.3 | Performance | Booking shall complete within 2 seconds under normal load. | Should |
| NFR-2.1 | Security | All passwords shall be stored hashed (bcrypt/argon2); no plaintext credentials anywhere. | Must |
| NFR-2.2 | Security | All endpoints shall enforce role-based authorization; hospital data shall be isolated per hospital. | Must |
| NFR-2.3 | Security | LLM outputs and tool calls shall be validated server-side (Pydantic); the LLM shall have no direct database access. | Must |
| NFR-2.4 | Security | Security-relevant actions shall be audit-logged with user, action, timestamp, and entity. | Must |
| NFR-2.5 | Security | Symptom inputs and logs shall be stored with minimum necessary detail; patients shall give explicit consent (FR-1.5). | Must |
| NFR-3.1 | Usability | The booking flow shall be completable in no more than 4 steps from a selected doctor. | Must |
| NFR-3.2 | Usability | Safety disclaimers and emergency warnings shall be visually prominent and in plain language. | Must |
| NFR-3.3 | Usability | The UI shall be responsive and usable on mobile browsers. | Should |
| NFR-4.1 | Reliability | No double-booking shall occur under any concurrency level (verified by automated tests). | Must |
| NFR-4.2 | Reliability | If the LLM provider is unavailable, symptom analysis shall either fall back to Mock Mode with a visible notice or fail gracefully with guidance — never present fabricated results. | Must |
| NFR-4.3 | Reliability | Background notification failures shall not affect booking success. | Should |
| NFR-5.1 | Maintainability | AI prompts, ranking weights, and Mock Mode shall be configurable without code changes to core modules. | Must |
| NFR-5.2 | Maintainability | Core backend flows shall have Pytest coverage; booking concurrency shall have dedicated automated tests. | Must |
| NFR-5.3 | Maintainability | The database design shall support adding new cities without schema change. | Should |

---

## 5. External Interfaces

### 5.1 Backend REST API

- The Next.js frontend communicates with the FastAPI backend over HTTPS/JSON.
- Representative endpoints: `POST /auth/register`, `POST /auth/login`, `POST /analysis/symptoms`, `GET /doctors?specialty=&city=`, `GET /doctors/{id}/slots`, `POST /appointments`, `DELETE /appointments/{id}`, `GET /hospitals?city=&area=&specialty=`, `POST /kb/ask`, `GET /dashboard/appointments`.
- All responses use a consistent JSON envelope (data, error); errors return appropriate HTTP status codes with machine-readable codes.
- Authentication via bearer token; role checks enforced server-side.

### 5.2 Email Interface

- Outbound email (confirmation, cancellation, reminders) via SMTP or a transactional email provider, invoked from Redis-backed background workers.
- Email content shall include hospital name, doctor name, date, time, and a booking reference.

### 5.3 AI Service Interface (optional at runtime)

- Live Mode: an LLM provider API used through LangChain/LangGraph.
- Mock Mode: no external calls; deterministic in-process responses. Mode selection is configuration-driven per environment.

---

## 6. Traceability Note

Each functional requirement traces forward to design elements in 03_SYSTEM_ARCHITECTURE.md (modules, request flows, agent workflow) and to schema elements in 04_DATABASE_DESIGN.md (e.g., FR-4.3 → unique constraint on `appointments (doctor_id, time_slot_id)`; FR-2.7 → `symptoms_analysis_logs`; FR-9.3 → `audit_logs`; FR-1.4/FR-8.x → `hospital_id` scoping on relevant tables). Each requirement also traces to test cases in the test plan derived from NFR-4.1, NFR-2.3, and the module-level functional requirements above.
