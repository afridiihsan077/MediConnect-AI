# 07 — Project Plan and Timeline

**Project:** MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System for Pakistan (Peshawar pilot)
**Document type:** Project plan, methodology, and timeline
**Status:** Planning draft

---

## 1. Methodology

The project follows an **iterative, agile-style methodology adapted to a single-student FYP**, with a supervisor checkpoint at the end of each phase acting as a lightweight "phase gate".

Key characteristics:

- **Phase-gated iterations:** work is organized into the 9 defined phases (Phase 0–8). Each phase ends with a review against explicit exit criteria before the next phase begins.
- **Vertical slices within phases:** each phase delivers working, testable increments (e.g. Phase 3 delivers a booking engine that actually prevents double-booking, not just schemas).
- **Test-alongside-development:** Pytest coverage grows with each phase; AI evaluation harnesses are built in the same phase as the AI features they assess.
- **Safety and integrity commitments as gates:** no phase is "done" if it introduces fabricated data paths, unvalidated LLM output, or missing emergency handling.
- **Flexibility:** the plan acknowledges university exam periods and holiday disruptions; buffers are built into the schedule (see risk register).

Version control discipline: all work on GitHub, meaningful commits per feature, feature branches merged after self-review; the repository is the single source of truth for code, docs, and test results.

---

## 2. Phase Breakdown

| Phase | Name | Objectives | Key deliverables | Exit criteria |
|---|---|---|---|---|
| **0** | Repository & proposal documents | Set up repo, CI skeleton, and all planning documents (architecture, DB design, API design, AI design, research review, plan, test plan) | Git repo, README, docs 01–08, project board | Supervisor approves proposal package; repo builds locally |
| **1** | Foundation | Auth (JWT, role-based access for Patient/Doctor/Hospital Staff/Super Admin), database schema, config management, project scaffolding (FastAPI + SQLAlchemy + Next.js) | Working auth flows, role model, DB migrations, health endpoints | Login/roles work end-to-end; unit tests for auth pass; CI green |
| **2** | Hospital & doctor management | Hospital onboarding, doctor profiles with qualifications/fees/schedules, hospital data isolation, staff dashboard foundations | CRUD APIs + UI, hospital-scoped access rules, seed/demo data (realistic but clearly synthetic) | Isolation tests pass (hospital A cannot see hospital B); staff role tests pass |
| **3** | Scheduling & booking engine | Slot generation, transactional booking with concurrency control, cancellation/rescheduling, booking state machine | Booking APIs, concurrency test suite, confirmation email flow | Double-booking prevented under simulated concurrent requests; booking tests pass |
| **4** | Doctor recommendation | Weighted multi-criteria ranking engine, missing-data re-normalization, explanation generation, ranking UI | Ranking service with per-criterion explanations, ranking tests, tuning of weights | Ranked results reproducible; explanations rendered for 100% of results; rubric review with supervisor |
| **5** | AI symptom interface & agent | Symptom-to-specialty LLM flow with Pydantic validation, emergency detection (both layers), LangGraph agent, Mock Mode engine | Symptom UI, agent workflow, red-flag corpus tests, Mock Mode parity tests | Emergency recall tests pass in both modes; no unvalidated LLM output paths; refusal paths tested |
| **6** | RAG & notifications | Knowledge base ingestion pipeline, pgvector retrieval, citation rendering, email notifications & reminders via background jobs | RAG assistant with citations, ingestion scripts, reminder scheduler | Citation-correctness checks pass; reminders delivered in test environment |
| **7** | Integration, security & usability | End-to-end flows, security hardening, authorization matrix tests, usability testing with real users, AI evaluation runs | E2E test suite, security test results, usability findings + fixes, AI evaluation report | All acceptance criteria in doc 08 met or consciously deferred with justification |
| **8** | Deployment & deliverables | Production deployment, final demo, thesis writing, presentation preparation | Deployed system, demo script, final thesis chapters, presentation | Supervisor signs off deliverables; demo runs on deployed instance |

---

## 3. Timeline

Week ranges are placeholders to be filled once the official academic calendar is confirmed.

| Phase | Week range | Duration (est.) |
|---|---|---|
| Phase 0 — Repo & proposal | 【Week 1 – Week 2】 | 2 weeks |
| Phase 1 — Foundation | 【Week 3 – Week 5】 | 3 weeks |
| Phase 2 — Hospital & doctor management | 【Week 6 – Week 8】 | 3 weeks |
| Phase 3 — Scheduling & booking engine | 【Week 9 – Week 11】 | 3 weeks |
| Phase 4 — Doctor recommendation | 【Week 12 – Week 14】 | 3 weeks |
| Phase 5 — AI symptom interface & agent | 【Week 15 – Week 18】 | 4 weeks |
| Phase 6 — RAG & notifications | 【Week 19 – Week 21】 | 3 weeks |
| Phase 7 — Integration, security & usability | 【Week 22 – Week 24】 | 3 weeks |
| Phase 8 — Deployment & deliverables | 【Week 25 – Week 28】 | 4 weeks |

Contingency: Phases 5–6 (AI phases) carry the highest schedule risk; Phase 8 includes buffer for slippage. If AI phases overrun, Mock Mode guarantees a complete, demonstrable system regardless of LLM progress.

---

## 4. Milestones

| # | Milestone | Target week | Evidence of completion |
|---|---|---|---|
| M1 | Proposal package approved | 【end of Phase 0】 | Signed-off docs 01–08 |
| M2 | Foundation complete (auth + roles + DB) | 【end of Phase 1】 | Auth demo, green CI |
| M3 | Hospital/doctor domain functional with isolation | 【end of Phase 2】 | Isolation test report |
| M4 | Booking engine prevents double-booking under concurrency | 【end of Phase 3】 | Concurrency test suite passing |
| M5 | Explainable ranking live with tuned weights | 【end of Phase 4】 | Ranking review with supervisor |
| M6 | AI symptom flow safe in both LLM and Mock modes | 【end of Phase 5】 | Emergency-corpus test report |
| M7 | RAG assistant with verified citations + notifications working | 【end of Phase 6】 | Citation check report, reminder demo |
| M8 | Security, usability, and AI evaluation complete | 【end of Phase 7】 | Doc 08 results documented |
| M9 | Deployed system + final deliverables submitted | 【end of Phase 8】 | Deployment URL, thesis submission |

---

## 5. Deliverables List

**Documents**
- Project proposal and all planning documents (docs 01–08), kept updated as design decisions are finalized.
- Final thesis chapters (introduction, literature review, methodology/design, implementation, evaluation, conclusion).

**Software**
- Full source code in the GitHub repository: Next.js/React/TypeScript/Tailwind frontend; Python/FastAPI/SQLAlchemy backend; PostgreSQL + pgvector schema; LangChain/LangGraph AI components; Redis-backed background jobs.
- Test suites (Pytest backend suite, concurrency tests, security tests, frontend tests) and AI evaluation harnesses with the synthetic labelled datasets used.

**Demonstration artifacts**
- Deployed working system (or fully rehearsed local/VPS deployment).
- Scripted demo: symptom entry → specialty suggestion with disclaimer → explainable doctor ranking → concurrent-safe booking → staff dashboard → RAG answer with citations → email reminder.
- Mock Mode demonstration showing full functionality without paid AI services.

**Evidence of evaluation**
- AI evaluation report (specialty accuracy, emergency recall, ranking rubric, RAG citation correctness), usability testing results with SUS scores, and security test results — all documented in doc 08.

---

## 6. Risk Management

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Paid LLM/API costs exceed student budget or API unavailable | Medium | High | Mock Mode as a first-class feature; development and demos never require paid APIs; live mode strictly optional and cost-capped |
| R2 | Difficulty obtaining real hospital participation / realistic data | High | Medium | Use clearly-labeled synthetic seed data generated to realistic Peshawar patterns; commit to no fabricated real-doctor records; seek one pilot hospital via supervisor if feasible |
| R3 | Exam periods and coursework collisions reduce progress | High | Medium | Schedule buffers in Phase 8; plan heavy AI phases away from 【exam weeks】; reduce phase scope instead of skipping tests |
| R4 | LLM output quality/consistency problems (parsing, hallucination) | Medium | High | Pydantic validation, bounded retries, deterministic fallback, refusal paths; quality issues surface as test failures rather than patient-facing errors |
| R5 | Concurrency bugs in booking engine | Medium | High | Database-level transactional controls from Phase 3; dedicated concurrency test suite (doc 08) run in CI |
| R6 | Scope creep (adding features beyond core system) | Medium | Medium | Feature freeze after Phase 6; any new idea recorded for "future work" chapter instead of implementation |
| R7 | Data/privacy incident during testing with real-looking data | Low | High | Synthetic data only; no real patient data ever enters the system; consent and privacy checks in the security test plan |
| R8 | Tooling/environment failures (local machine, VPS, database) | Medium | Low–Medium | Everything in version control; containerized local setup; deployment rehearsed early in Phase 7, not left to Phase 8 |
| R9 | Supervisor availability gaps at phase boundaries | Low | Medium | Submit written phase-end reports so reviews can be asynchronous; keep checkpoints scheduled per academic calendar |

---

## 7. Supervisor Review Checkpoints

At each phase gate the student presents (in person or in writing):

1. **What was built** — demo or code walkthrough of the phase's increment.
2. **Test evidence** — the phase's test suite results and any AI evaluation outputs.
3. **Design decisions and deviations** — anything that changed from the planning docs, with justification.
4. **Next-phase plan** — objectives, risks, and any help needed.

| Checkpoint | Scheduled | Focus of review |
|---|---|---|
| SCP-1 | 【end of Phase 0】 | Proposal package, scope, citation policy |
| SCP-2 | 【end of Phase 1】 | Auth/roles design, DB schema soundness |
| SCP-3 | 【end of Phase 2】 | Hospital data isolation approach, synthetic-data policy |
| SCP-4 | 【end of Phase 3】 | Booking concurrency design and test evidence |
| SCP-5 | 【end of Phase 4】 | Ranking weights, explainability, missing-data policy |
| SCP-6 | 【end of Phase 5】 | AI safety behavior, emergency handling, Mock Mode parity |
| SCP-7 | 【end of Phase 6】 | RAG citation correctness, notification flows |
| SCP-8 | 【end of Phase 7】 | Evaluation results, usability findings, remaining gaps |
| SCP-9 | 【end of Phase 8】 | Final deliverables, demo, thesis readiness |

---

*Related documents: 05 AI and ML Design, 08 Testing and Evaluation.*
