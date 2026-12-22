# System Architecture — MediConnect AI

## AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System

Version 1.0 | 【Student Name】 | Supervisor: 【Supervisor Name】

---

## 1. Architectural Overview

MediConnect AI follows a **three-tier architecture** with an embedded, **controlled AI agent layer**. The guiding principle is: *the LLM interprets, the backend validates.* The AI layer is never allowed to touch the database directly or bypass business rules.

### 1.1 Tiers

| Tier | Technology | Responsibility |
|---|---|---|
| Presentation | Next.js + React + TypeScript + Tailwind CSS | Server-rendered pages, patient booking UI, doctor/staff dashboards, admin console |
| Application | Python + FastAPI + SQLAlchemy + Pydantic | REST API, authentication/RBAC, ranking engine, transactional booking, validation of all AI output |
| Data | PostgreSQL + pgvector, Redis | Relational store + vector index for the RAG knowledge base; Redis for caching and background jobs (email) |
| Agent layer | LangChain + LangGraph | Controlled multi-step workflows: symptom intake → validation → specialty suggestion → tool calls (backend-implemented) |

### 1.2 Key architectural decisions

- **Single source of truth.** PostgreSQL holds all domain data. pgvector lives inside the same PostgreSQL instance, avoiding a separate vector database.
- **Backend-validated AI.** Every LLM response is parsed into a Pydantic schema; invalid output is retried once and then rejected. AI tool calls are dispatched to backend functions that re-check permissions and invariants.
- **Hospital data isolation.** Hospital-scoped resources carry a `hospital_id`; staff queries are automatically filtered by the caller's hospital at the repository layer.
- **Mock Mode.** A configuration flag swaps the LangGraph model nodes for deterministic mock nodes; workflow shape, validation, and storage are identical in both modes.
- **Background jobs.** Email confirmations/reminders and embedding jobs run via Redis-backed workers so API latency stays low and provider outages don't block booking.

---

## 2. High-Level Component Diagram

```
                        +--------------------------------------+
                        |            Patient Browser           |
                        +------------------+-------------------+
                                           |
                                HTTPS/JSON (REST)
                                           |
                        +------------------v-------------------+
                        |        Frontend (Next.js/React/TS)   |
                        |  Patient UI | Doctor | Staff | Admin |
                        +------------------+-------------------+
                                           |
                        +------------------v-------------------+
                        |          FastAPI Backend             |
                        | +--------------------------------+   |
                        | | Auth / RBAC middleware         |   |
                        | | Symptom Analysis endpoints     |   |
                        | | Ranking engine (explainable)   |   |
                        | | Booking service (transactions) |   |
                        | | Hospital search                |   |
                        | | RAG endpoint / KB management   |   |
                        | | Dashboard & admin endpoints    |   |
                        | +--------------------------------+   |
                        |            | Pydantic validation     |
                        +------+---------------------+--------+
                               |                     |
             SQL (SQLAlchemy)  |                     | LangChain/LangGraph
                               v                     v
        +-----------------------+------+   +---------------------------+
        | PostgreSQL + pgvector        |   | Agent Layer (LangGraph)   |
        | users, doctors, hospitals,   |   | intake -> validate ->     |
        | appointments, kb_documents,  |   | specialty -> tool calls   |
        | audit_logs ...               |   |   (tools call backend)    |
        +------------------------------+   | [Mock Mode: same graph,   |
                               ^           |  deterministic nodes]     |
                               | tool calls +---------------------------+
                               | (validated)         |
        +----------------------+--------+            |
        | Redis                                  <---+ (model calls when
        |  - response caching                     |   Live Mode enabled)
        |  - background job queue --------------> +-------------------+
        +---------------------------------------->| Workers: email,   |
                                                  | embedding jobs    |
                                                  +-------------------+
```

---

## 3. Module Breakdown

| Module | Location | Summary |
|---|---|---|
| Auth & RBAC | `backend/app/auth` | Registration, login, JWT sessions, role guards, consent capture |
| Symptom Analysis | `backend/app/analysis` | REST endpoints around the LangGraph workflow; persists `symptoms_analysis_logs` |
| Agent Workflows | `backend/app/agents` | LangGraph graphs (symptom analysis, RAG), prompt templates, Mock Mode node implementations |
| Ranking | `backend/app/ranking` | Multi-criteria scoring (specialty, qualifications, availability, location, fee, feedback) with explanation output; missing data treated as unknown, never negative |
| Booking | `backend/app/booking` | Transactional slot booking (`SELECT ... FOR UPDATE` + unique constraint), cancellation, status transitions |
| Hospitals | `backend/app/hospitals` | Hospital search by city/area/specialty; hospital-scoped CRUD for staff |
| Knowledge Base | `backend/app/kb` | Document management, embedding pipeline (pgvector), cited RAG answers |
| Notifications | `backend/app/notifications` | Email templates, Redis job enqueue, retry handling |
| Dashboard | `backend/app/dashboard` | Staff/doctor schedule and appointment management, statistics |
| Admin | `backend/app/admin` | Approvals, specialty catalogue, audit log viewer, Mock Mode toggle |
| Audit | `backend/app/audit` | Cross-cutting audit logging of security-relevant events |
| Frontend pages | `frontend/app/...` | Route groups per role; disclaimers and emergency warnings rendered at the component level |

---

## 4. Request Flow Examples

### 4.1 Symptom Analysis Flow

```
Patient                 Frontend            FastAPI                LangGraph              PostgreSQL
   |  symptom text          |                  |                       |                      |
   |----------------------->|  POST /analysis  |                       |                      |
   |                        |----------------->| consent check (FR-1.5)|                      |
   |                        |                  |  red-flag scan        |                      |
   |                        |                  |----(if red flag)----->| emergency response   |
   |                        |                  |   else: run graph     |                      |
   |                        |                  |---------------------->| intake node          |
   |                        |                  |                       |  -> validate node    |
   |                        |                  |                       |  (Pydantic schema)   |
   |                        |                  |                       |  -> specialty node   |
   |                        |                  |<-- structured result -|                      |
   |                        |                  | backend re-validation |                      |
   |                        |                  |---------------------------------------------> |
   |                        |                  |   insert symptoms_analysis_logs,             |
   |                        |                  |   mode = live|mock                           |
   |<--- analysis + specialty suggestion + disclaimer +-------|                        |
```

Key invariants: the workflow cannot skip validation; invalid LLM output never reaches the database or the patient; red-flag symptoms short-circuit to an emergency warning that recommends immediate professional evaluation instead of booking.

### 4.2 Booking Flow with Concurrency Control

```
Patient A     Patient B         FastAPI                 PostgreSQL
   |              |     POST /appointments (same slot)     |
   |------------->|--------------->|                       |
   |              |                | BEGIN TRANSACTION     |
   |              |                | SELECT slot FOR UPDATE|  <- B blocks here
   |              |                |  (row lock on slot)   |
   |              |                | slot free? yes        |
   |              |                | INSERT appointment A  |
   |              |                | mark slot booked      |
   |              |                | COMMIT                |
   |<-- success --|                |                       |
   |              |                | lock acquired (B)     |
   |              |                | slot already booked   |
   |              |                | ROLLBACK -> 409 error |
   |              |<--- failure ---|                       |
```

Defense in depth against double-booking:

1. **Row lock.** `SELECT ... FOR UPDATE` on the time slot serializes concurrent bookings.
2. **Unique constraint.** `UNIQUE (doctor_id, time_slot_id)` on `appointments` makes even a lost-lock race impossible to commit.
3. **Status re-check.** Only slots with status `available` and start time in the future may be booked.
4. **Pytest concurrency test.** A dedicated test fires N parallel booking requests at one slot and asserts exactly one success.

On success, a confirmation email job is enqueued to Redis; the HTTP response returns immediately.

---

## 5. Agent Workflow Design (LangGraph)

The symptom analysis agent is a **state machine**, not a free-form chat:

```
                 +--------+        +-----------+        +---------------------+
  user input --> | INTAKE |------->| VALIDATE  |------->| SPECIALTY_SUGGESTION |
                 +--------+        +-----------+        +---------------------+
                     |                  |                       |
                     |            invalid? retry (max 1)        |
                     |                  | retry failed          |
                     |                  v                       v
                     |            +-----------+        +---------------------+
                     +----------->|   FAIL    |        |  RED_FLAG_CHECK      |
                                  | (error    |        |  urgent? -> EMERGENCY
                                  |  message, |        |  else -> TOOL_CALLS:
                                  |  logged)  |        |   get_specialties,
                                  +-----------+        |   get_doctors_by_-
                                                       |     specialty
                                                       +---------------------+
```

- **INTAKE.** Normalizes the patient's free-text description into the graph state.
- **VALIDATE.** Parses the LLM's structured extraction into a Pydantic schema (symptoms, duration, severity). Failure routes to FAIL — nothing unvalidated proceeds.
- **SPECIALTY_SUGGESTION.** Maps validated symptoms to 1–3 candidate specialties with a confidence indicator.
- **RED_FLAG_CHECK.** Deterministic backend rules (keyword/pattern list) that override the flow to EMERGENCY output when urgent symptoms are present.
- **TOOL_CALLS.** The agent may invoke only registered backend tools (specialty lookup, doctor lookup). Each tool re-checks authorization and data invariants server-side; tool results are validated like any other LLM output.
- **Determinism and boundaries.** The graph's edges and termination conditions are fixed in code. The LLM chooses values within schemas, never control flow beyond the defined edges, and never has database credentials.

The RAG agent uses the same discipline: retrieve → (if nothing relevant, refuse) → generate answer strictly from retrieved chunks → attach citations.

---

## 6. Data Isolation Model for Hospitals

- Every hospital-scoped table (`doctors`, `hospital_staff`, `schedules`, `time_slots`, `appointments`, `feedback_ratings`) carries a `hospital_id` foreign key.
- JWT claims include the caller's role and, for staff/doctors, their `hospital_id`.
- A repository-level filter automatically injects `hospital_id = :caller_hospital_id` for Hospital Staff and Doctor queries; the filter cannot be bypassed from endpoint code.
- Super Admin queries are unscoped but audited.
- Cross-hospital booking (patient books a doctor of another hospital) is allowed **only** through patient-facing flows, which never expose other hospitals' internal records to staff users.
- All admin-level and cross-hospital reads are recorded in `audit_logs`.

---

## 7. Mock Mode Architecture

- A single configuration flag (`AI_MODE=live|mock`) is read at startup.
- In Mock Mode, LangGraph model nodes are replaced by deterministic mock implementations that return schema-valid sample outputs; the graph, Pydantic validation, red-flag rules, persistence, and endpoints are unchanged.
- Benefits: zero-cost development and demonstration, reproducible tests, and resilience to provider outages (NFR-4.2). Every analysis log records whether it was produced in live or mock mode (FR-9.5), keeping evaluation transparent.
- Ranking and booking are pure backend logic and are identical in both modes.

---

## 8. Deployment View

### 8.1 Development (single machine)

```
[ Next.js dev server :3000 ]  --/api-->  [ FastAPI uvicorn :8000 ]
        PostgreSQL :5432   |   Redis :6379   |   worker process
        docker-compose: postgres+pgvector, redis
        AI_MODE=mock by default
```

### 8.2 Production (target)

```
[ HTTPS reverse proxy / load balancer ]
            |
   +--------+---------+
   |                  |
[ Next.js build ]  [ FastAPI behind uvicorn workers (N replicas) ]
   |                  |                    |
   |           [ PostgreSQL + pgvector ]   [ Redis ]
   |                  |                    |
   |                  +------- workers (email, embeddings, reminders)
   |
   Scheduled jobs: appointment reminders (cron/queue)
```

- Static frontend served from the Next.js build; API served by uvicorn workers.
- PostgreSQL with pgvector extension; nightly backups.
- Redis persistence enabled for job queues.
- Secrets via environment variables; `AI_MODE` selectable per environment so production can run Mock Mode if a paid API is unavailable — the system degrades, it does not fabricate.
