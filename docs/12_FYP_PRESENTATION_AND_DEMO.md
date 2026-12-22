# 12 — FYP Presentation and Demo Plan

**Project:** MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System (Peshawar, Pakistan)
**Document type:** Planning document — Presentation structure, live demo script, and Q&A preparation
**Status:** Draft for supervisor review

---

## 1. Presentation Structure (~15 slides, ~15–20 minutes)

| # | Slide | One-line content |
|---|---|---|
| 1 | Title | MediConnect AI — Smart Doctor Recommendation & Automated Appointment Booking; team, supervisor, degree programme |
| 2 | Problem | Finding the right doctor and booking an appointment in Peshawar is slow, opaque, and often means physical visits or phone calls to the wrong department |
| 3 | Motivation | Patients don't know which specialty fits their symptoms; directories list doctors but don't explain *why* one is a better fit; slots are invisible until you show up |
| 4 | Existing solutions gap | Generic directories and online listings lack symptom-guided specialty matching, explainable ranking, and real transactional booking |
| 5 | Proposed solution | One platform: AI symptom analysis → specialty suggestion → transparent doctor ranking → secure slot booking → email confirmation, with hospital dashboards |
| 6 | System architecture | Next.js + TypeScript frontend; Python FastAPI backend; PostgreSQL + pgvector; Redis for cache/jobs; REST API under `/api/v1` |
| 7 | AI design | LangChain + LangGraph controlled workflow: emergency screening → symptom interpretation → validated tool calls; Pydantic-structured outputs; LLM interprets, backend decides |
| 8 | Doctor ranking | Transparent multi-criteria scoring — every result shows the criteria breakdown so the patient can see why a doctor ranked highly |
| 9 | Booking engine | Transactional slot booking with concurrency control — double-booking is impossible even under simultaneous requests; idempotent retries |
| 10 | Security & ethics | Role-based access with hospital data isolation; audit logging; the system never diagnoses — guidance only, with emergency warnings and persistent disclaimers; no fabricated data |
| 11 | Testing | Pytest suite covering booking concurrency, RBAC/hospital isolation, AI output validation, and emergency-screening paths |
| 12 | Demo plan | What will be shown live (see Section 2) and the safety rules applied (Section 3) |
| 13 | Timeline | Semester phases: requirements → design → core booking + RBAC → AI pipeline → RAG + notifications → testing → evaluation |
| 14 | Conclusions & limitations | Working end-to-end prototype; limitations: Peshawar-first scope, no diagnosis by design, depends on hospital cooperation, regulatory review pending |
| 15 | Q&A | Backup slides: DB schema, ranking formula, LangGraph diagram, test report, risk register |

## 2. Live Demo Script

All demo accounts and data are the clearly-labelled synthetic seed set (see `10_DATA_SOURCES_AND_ASSUMPTIONS.md` §4).

### Step 1 — Patient sign-up and symptom description (2 min)

1. Log in as a seeded patient account (pre-created to save time).
2. Open "Describe your symptoms" and type a free-text complaint, e.g., persistent headaches with light sensitivity.
3. Point out the consent notice before analysis, then run the analysis.
4. Show the result: suggested specialty (e.g., Neurology) with confidence, the reasoning summary, and the **"This is not a diagnosis"** disclaimer on screen.

### Step 2 — Transparent doctor ranking (3 min)

5. From the suggestion, open the ranked doctor list for the specialty, filtered to a seeded Peshawar-area hospital.
6. Click the ranking breakdown for the top doctor: show the criterion scores (availability, feedback, fee band, etc.) and explain that nothing is hidden.
7. Open the doctor's profile — show fee, hospital, schedule summary, and sample feedback (labelled as sample data).

### Step 3 — Booking (3 min)

8. Choose an available slot and confirm booking; show the concurrency-safe confirmation and the resulting appointment in "My appointments".
9. Show the confirmation email arriving in the test outbox/inbox.
10. Bonus if asked: run two booking attempts on the same slot in parallel (from two browser profiles) and show one succeeds while the other is rejected with `SLOT_ALREADY_BOOKED`.

### Step 4 — Emergency symptom demonstration (2 min)

11. Run a new symptom analysis with an urgent complaint, e.g., crushing chest pain.
12. Show the immediate emergency warning screen advising urgent care, and that the flow does not quietly continue into routine booking.

### Step 5 — Knowledge base with citations (2 min)

13. Ask the knowledge base a preparation-style question (e.g., what to bring to a cardiology first visit) and show the answer with its citations.
14. Ask a question outside the knowledge base and show the honest "I don't have information on that" response instead of improvisation.

### Step 6 — Hospital Staff dashboard (2 min)

15. Log out; log in as seeded hospital staff.
16. Show the hospital-scoped dashboard: today's appointments, statuses, and the new booking from Step 3.
17. Demonstrate data isolation: attempt (via the staff account) to open an appointment belonging to a different hospital and show the `403` rejection.

### Step 7 — Admin view (1 min, optional)

18. As Super Admin, show hospital approval status and the audit log entries generated during the demo (login, booking, status change).

**Timing:** ~15 minutes demo including transitions; keep Steps 1–4 as the core, Steps 5–7 compressible if time runs short.

## 3. Demo Safety Rules

- **Mock data only.** Every hospital, doctor, and patient in the demo is from the synthetic seed set with visible "Sample data" badges. No real person's data is ever shown.
- **Disclaimers stay on screen.** The AI suggestion and knowledge-base screens keep their disclaimers visible; the presenter does not skip past them.
- **No diagnosis language.** The presenter says "specialty suggestion" and "guidance", never "it diagnosed the patient with X".
- **Emergency demo is safe by construction.** The emergency scenario uses fictional text typed into the system; the presenter states out loud that in a real emergency one should contact emergency services, not use an app.
- **No live LLM dependence in the demo path.** Mock Mode is loaded and verified before the session; if the live API is switched on, a connectivity check precedes the presentation.
- **Email demo uses the test outbox** so no external email provider or real address is involved.

## 4. Backup Demo

If the live environment fails (laptop, network, database), the evaluation continues without risk:

- **Pre-recorded video:** a screen recording of the exact Section 2 script, made a day before, stored on the laptop **and** a USB drive.
- **Screenshot walkthrough:** numbered screenshots of each demo step embedded in backup slides, in case even video playback is impractical.
- **Local-first stack:** the full stack (frontend, backend, PostgreSQL, Redis) runs locally with Mock Mode, so no internet is required for the primary plan either.
- **Seed reset script:** one command re-seeds the database to the demo state, in case the environment was modified during practice.
- **Test report slide:** if nothing can run, the Pytest report (including the concurrency and RBAC tests) substantiates the core claims.

## 5. Q&A Preparation

| Anticipated question | Short answer |
|---|---|
| "Is this a diagnosis tool?" | No — by design it suggests a specialty and helps booking; the LLM is prompted and schema-constrained so it cannot output disease labels, and every screen carries a disclaimer. |
| "What if the LLM gives a wrong specialty?" | Outputs are Pydantic-validated and low-confidence results say so and route to a general physician; the patient always sees the reasoning and can choose differently. |
| "How do you prevent double booking?" | Slots are booked inside a database transaction with row-level locking/unique constraints; our Pytest concurrency test simulates simultaneous bookings and only one wins. |
| "How is doctor ranking fair / not gamed?" | Ranking is a transparent, weighted multi-criteria score shown to the user criterion-by-criterion; weights are configurable; feedback from unverified bookings is not counted. |
| "Where does the doctor data come from?" | Public listings and manually curated records with permission; anything else is clearly-labelled synthetic seed data — we fabricate nothing presented as real. |
| "What about patient privacy?" | Minimal collection, consent at registration and at symptom analysis, symptom text excluded from logs, account deletion, audit logging, and hospital data isolation enforced server-side. |
| "Why LangGraph instead of a plain chain?" | We need fixed control flow — emergency screening must always run first and the AI must not invent tools; LangGraph gives a deterministic graph with validated tool calls. |
| "Why PostgreSQL + pgvector instead of a dedicated vector DB?" | One database for relational integrity and vector search keeps transactions (booking) and embeddings (RAG) consistent and the deployment simple at FYP scale. |
| "Why FastAPI over Django?" | Async performance, Pydantic-native validation which we also use for AI structured outputs, and automatic OpenAPI docs. |
| "What if hospitals don't cooperate?" | Directory data can be public-listing-based or synthetic and labelled; the system is fully functional in Mock Mode, and hospital cooperation is listed as an assumption and limitation. |
| "Can it scale beyond Peshawar?" | The data model is geography-agnostic; scope is a data/curation decision, not an architectural one — but we deliberately scope to Peshawar for data quality in the FYP. |
| "Is it deployable in the real world?" | It is an academic prototype: real deployment would need hospital agreements, regulatory review, and operational hosting — all documented as limitations. |

---

*Related documents: `09_PRIVACY_SECURITY_AND_ETHICS.md` (safety rules underlying the demo), `10_DATA_SOURCES_AND_ASSUMPTIONS.md` (seed data policy), `11_API_AND_INTEGRATION_DESIGN.md` (endpoints shown in the demo), `DECISIONS.md` (rationale for Q&A).*
