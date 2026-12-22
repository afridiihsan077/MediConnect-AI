# MediConnect AI — Backend

FastAPI backend for the AI-Powered Smart Doctor Recommendation & Appointment Booking System (FYP).

**Status:** Phases 1–7 complete — **30/30 tests passing**. Frontend skeleton (Next.js) builds cleanly and is E2E-verified against the backend.

## Phases implemented

| Phase | Scope | Key modules |
|-------|-------|-------------|
| 1 — Foundation | JWT auth, roles, config, DB session | `app/core/security.py`, `app/api/v1/routes/auth.py` |
| 2 — Hospitals & Doctors | Approval workflow, specialty catalogue, hospital data isolation | `app/models/hospital.py`, `app/models/doctor.py`, `routes/hospitals.py`, `routes/doctors.py` |
| 3 — Scheduling & Booking | Weekly schedules, idempotent slot generation, transactional booking with double-booking backstop, cancellation | `app/models/scheduling.py`, `routes/schedules.py`, `routes/appointments.py` |
| 4 — Transdoctor ranking | Deterministic, explainable multi-criteria scoring with missing-data handling | `app/services/ranking.py` |
| 5 — Symptom analysis | Mock provider + Layer-1 emergency detection, validated specialty, audit log | `app/services/symptoms.py`, `routes/symptoms.py` |
| 6 — Knowledge base & RAG | KB document ingest, deterministic embedding + top-k similarity retrieval, extractive answers with citations, scope guard, notifications (email + reminders, Mock Mode) | `app/models/knowledge_base.py`, `app/services/embedding.py`, `app/services/rag.py`, `app/services/notifications.py`, `routes/knowledge_base.py` |

## Structure

```
backend/
├── app/
│   ├── main.py                # FastAPI app, CORS, routers
│   ├── core/                  # config (.env), security (JWT, bcrypt, roles)
│   ├── db/                    # engine/session, declarative base
│   ├── models/                # user, hospital, doctor, scheduling (+ symptom audit log)
│   ├── schemas/               # Pydantic request/response models
│   ├── services/              # ranking engine, symptom analysis provider contract
│   └── api/
│       ├── deps.py            # get_current_user, require_roles (RBAC)
│       └── v1/routes/         # auth, hospitals, specialties, doctors, schedules, appointments, symptoms
├── tests/                     # 20 pytest cases (SQLite in-memory)
├── .env.example
└── requirements.txt
```

## Run locally

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt
copy .env.example .env                              # edit SECRET_KEY & DB credentials
uvicorn app.main:app --reload                       # http://127.0.0.1:8000/docs
```

## Tests

```bash
pytest tests/ -v
```

Tests run on in-memory SQLite (no Postgres/Redis needed). Coverage:

- **Auth (5):** register → login → me, duplicate email 409, wrong password 401, missing token 401
- **Hospitals & doctors (5):** approval workflow (pending hidden → approved public), specialty catalogue, staff-scoped doctor creation, cross-hospital isolation (404, no existence leak), unknown specialty 400
- **Scheduling & booking (6):** idempotent slot generation (6×30min slots), book → conflict 409 → cancel → rebook flow, staff cannot self-book, past-date rejected, double-booking DB backstop (partial unique index rejects a second active appointment even if the slot is wrongly marked available)
- **Ranking (2):** deterministic ordering, missing data never penalizes, weights tunable
- **Symptoms (2):** mock analysis returns validated specialty + audit log row, emergency banner with recall over precision

> True parallel-request race testing runs against PostgreSQL per `docs/08_TESTING_AND_EVALUATION.md`; the in-memory SQLite engine shares one connection, so threaded HTTP calls can't add proof there.

## API (Phase 1–5)

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET  | /api/health | — | Liveness + Mock Mode flag |
| POST | /api/v1/auth/register · login · refresh | — | Account & tokens |
| GET  | /api/v1/auth/me | JWT | Current user |
| POST/GET/PATCH | /api/v1/hospitals… | public / admin | Search & approval |
| GET/POST | /api/v1/specialties | public / admin | Specialty catalogue |
| POST/GET/PATCH | /api/v1/doctors… | staff / admin | Doctor management (hospital-scoped) |
| POST/GET/DELETE | /api/v1/schedules… + /generate-slots | staff | Weekly schedules → concrete slots |
| GET | /api/v1/appointments/slots | JWT | Available slots by doctor+date |
| POST | /api/v1/appointments | patient | Book (locks slot row; 409 on race) |
| POST | /api/v1/appointments/{id}/cancel | patient(staff too) | Cancel → slot freed |
| GET | /api/v1/appointments | any role | Role-scoped booking list |
| POST | /api/v1/symptoms/analyze | JWT | Mock symptom analysis → specialty + emergency banner |

## Safety & design rules enforced in code

- No diagnosis ever; symptom analysis only suggests specialties + guidance (docs/09 ethics, docs/05 §6)
- Hospital isolation: staff scope comes from `hospital_staff` join, never client input (D-012)
- Double-booking: `SELECT … FOR UPDATE` + partial unique index `WHERE status != 'cancelled'` (D-011)
- Missing doctor data (fee, experience, ratings) is `NULL` = "unknown", never a ranking penalty (D-014)
- Emergency detection identical in Mock and Live modes; false alarms acceptable, missed emergencies not
