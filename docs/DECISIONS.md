# Decision Log

**Project:** MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System (Peshawar, Pakistan)

This log records significant architectural and scope decisions, why they were made, and their current status. It exists so the thesis and the evaluation can trace every major choice back to a rationale.

| ID | Date | Decision | Rationale | Status |
|---|---|---|---|---|
| D-001 | 【date】 | Use **FastAPI** (Python) for the backend instead of Django | Async performance for I/O-heavy AI calls; Pydantic-first validation shared with AI structured outputs; automatic OpenAPI documentation; lighter-weight than Django for a service-oriented API | Accepted |
| D-002 | 【date】 | Use **Next.js + React + TypeScript + Tailwind CSS** for the frontend | Server-side rendering and routing out of the box; TypeScript gives end-to-end type safety with the API; Tailwind enables fast, consistent UI for a small team | Accepted |
| D-003 | 【date】 | Use **PostgreSQL with the pgvector extension** instead of a separate vector database | Keeps relational data (users, appointments — transactional integrity is critical for booking) and embeddings (RAG knowledge base) in one consistent store; simpler deployment and backups at FYP scale | Accepted |
| D-004 | 【date】 | Use **LangGraph** for AI workflows instead of ad-hoc chains or a free-form agent | Emergency screening must always run first and the AI must not invent tools or skip steps; a fixed graph with validated tool calls gives deterministic, auditable control flow | Accepted |
| D-005 | 【date】 | Use **Redis** for caching and background jobs | Decouples email sending and reminder scheduling from request handling; caches hot directory queries; lightweight to run locally alongside the dev stack | Accepted |
| D-006 | 【date】 | Build **Mock Mode first**: deterministic fake AI providers behind the same interfaces | The full patient journey must be demonstrable and testable without paid AI services or internet; makes CI testing deterministic and de-risks the demo | Accepted |
| D-007 | 【date】 | Scope the launch dataset to **Peshawar only** | Data quality over breadth: the team can realistically curate and verify Peshawar hospitals within one academic year; the data model stays geography-agnostic for later expansion | Accepted |
| D-008 | 【date】 | All LLM tool calls and outputs are **Pydantic-validated** before use | The LLM proposes, the backend disposes: invalid or diagnosis-like outputs are rejected and fall back to a safe message; this is the core medical-safety mechanism | Accepted |
| D-009 | 【date】 | Use **JWT authentication with role claims** (Patient, Doctor, Hospital Staff, Super Admin) | Stateless auth fits the FastAPI service; role claims enable RBAC and hospital-scoped data isolation enforced server-side on every request | Accepted |
| D-010 | 【date】 | **Email-only notifications** initially (no SMS, no WhatsApp) | One reliable channel is achievable within FYP scope; notification sender is an abstract interface so SMS can be added later without rework | Accepted |
| D-011 | 2026-11-06 | **Partial unique indexes** on appointments (`WHERE status != 'cancelled'`) instead of plain UNIQUE constraints | A plain UNIQUE(time_slot_id) would permanently block rebooking a slot after cancellation; the partial index enforces "one ACTIVE appointment per slot" — the actual invariant from docs/04 §3.10 — in both SQLite and PostgreSQL | Accepted |
| D-012 | 2026-11-06 | Staff↔hospital linkage read **server-side from hospital_staff table**, never from client input | Data isolation (docs/04 §6) must not be forgeable: the hospital scope comes from the JWT identity joined to hospital_staff, so a staffer cannot touch another hospital's doctors even by guessing IDs (returns 404, not 403, to avoid existence leaks) | Accepted |
| D-013 | 2026-11-06 | UUID primary keys (`Uuid` type) across all tables per docs/04 | Matches the approved database design; non-guessable IDs strengthen hospital data isolation; SQLAlchemy `Uuid` type portably renders as CHAR(32) on SQLite tests and native UUID on PostgreSQL | Accepted |

| D-014 | 2026-11-06 | **Deterministic backend doctor ranking** (not an opaque model) | Ranking docs/05 §3: weighted multi-criteria (experience, availability, location, fee, feedback); missing data excluded + re-normalized so new doctors aren't penalized; per-criterion explanations + one-sentence summary per result | Accepted |
| D-015 | 2026-11-06 | **Layer-1 deterministic emergency detection + mock symptom provider** | docs/05 §2: red-flag phrase scan always on (recall > precision); mock keyword→specialty provider emits identical Pydantic contract as live LLM, so frontend/tests are mode-agnostic | Accepted |

| D-015 | 2026-11-06 | **Layer-1 deterministic emergency detection + mock symptom provider** | docs/05 §2: red-flag phrase scan always on (recall > precision); mock keyword→specialty provider emits identical Pydantic contract as live LLM, so frontend/tests are mode-agnostic | Accepted |
| D-016 | 2026-11-06 | **RAG with pgvector-style retrieval + citations**, answer strictly from retrieved context | docs/05 §4: top-k cosine similarity over KB chunks; citations resolved to real chunks; out-of-scope requests (diagnosis/dosage) refused and redirected | Accepted |
| D-017 | 2026-11-06 | **Mock Mode for embeddings + answer composition** (no paid AI needed offline) | Deterministic 3-gram hashing embedding + extractive answer composer; identical contract to live LLM, pgvector retrieval exercised offline | Accepted |
| D-018 | 2026-11-06 | **Email sender + reminder scheduler are abstract interfaces**; Mock Mode records sends/jobs instead of real SMTP | D-010: one reliable notification channel in scope; SMS/WhatsApp can be added behind the same interface later without rework | Accepted |

| D-019 | 2026-11-07 | **Append-only `audit_logs` table** wired into login (success/fail), registration, hospital/doctor approval, booking, cancellation, KB changes | docs/04 §3.14 + docs/09: every security-relevant operation is traceable for the thesis compliance chapter; table has no update/delete paths | Accepted |
| D-020 | 2026-11-07 | **Dev-only SQLite fallback** (`DB_FALLBACK_SQLITE=true`, blocked in production) | Lets the full stack run end-to-end for demos on machines without Postgres; production keeps PostgreSQL because pgvector, row locks (`FOR UPDATE`), and partial indexes are required features | Accepted |

## How to Add Decisions

1. **Assign the next sequential ID** (D-011, D-012, …). Never reuse or renumber existing IDs.
2. **Fill every column.** If the date is unknown, use the commit/week reference; keep the `【date】` placeholder until set.
3. **One decision per row.** If a decision is revised, do not edit the old row — add a new row, and set the old row's Status to `Superseded by D-0XX`.
4. **Status values:** `Proposed` (under discussion) → `Accepted` → `Superseded` or `Rejected`. Rejected ideas worth remembering are logged with Status `Rejected` and the reason in Rationale.
5. **Keep rationale evidence-based.** Rationale should cite a requirement, a documented constraint, or a measured result — not opinion ("we prefer"). No fabricated benchmarks.
6. **Link supporting documents** in a note when relevant (e.g., security decisions → `09_PRIVACY_SECURITY_AND_ETHICS.md`; API decisions → `11_API_AND_INTEGRATION_DESIGN.md`).
7. **Commit the change** to the repository in the same commit as the work the decision enables, so the log and the code stay in sync.
