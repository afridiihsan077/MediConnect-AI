# Final Year Project Proposal

## 1. Project Title

**MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System**

A web-based platform that helps patients describe their health concerns in natural language, receive an AI-assisted suggestion of the appropriate medical specialty, view a transparent and explainable ranking of suitable doctors, and securely book hospital appointments online.

---

## 2. Student & Supervisor

| Role | Name |
|---|---|
| Student | 【Student Name】 |
| Registration No. | 【Registration Number】 |
| Supervisor | 【Supervisor Name】 |
| Co-Supervisor (if any) | 【Co-Supervisor Name】 |
| Department | 【Department of Software Engineering】 |
| Session | 【Academic Session】 |

---

## 3. Introduction & Motivation

Finding the right doctor is a surprisingly difficult task for patients in Pakistan. A person experiencing, for example, persistent lower-back pain usually does not know whether to consult an orthopedic surgeon, a neurologist, a physiotherapist, or a general physician. In Peshawar — the initial target region of this project — patients typically rely on word of mouth, guesswork, or physically visiting hospitals to inquire about available specialists, their consultation fees, and their availability. This process is time-consuming, stressful, and often results in patients consulting the wrong type of specialist or missing follow-ups entirely.

At the same time, hospitals maintain appointment schedules that are largely managed manually or through isolated local systems. There is no widely available, integrated platform in this context that combines:

1. Natural-language symptom understanding (so patients do not need to know medical terminology),
2. A transparent, explainable ranking of doctors (so patients can trust the recommendation instead of seeing an opaque score), and
3. Reliable, conflict-free appointment booking (so two patients can never be double-booked into the same slot).

Recent advances in Large Language Models (LLMs) and orchestration frameworks such as LangChain and LangGraph make it feasible to build controlled, multi-step AI workflows that interpret patient input, suggest a specialty, and call backend tools — while a conventional, well-engineered backend validates every AI output. This project applies that architecture to a real, locally relevant problem.

**Motivation summary:** the project aims to reduce the gap between patients and the right specialist by combining NLP-based symptom analysis, explainable multi-criteria doctor ranking, and transactional booking in a single trustworthy system.

---

## 4. Problem Statement

Patients in Pakistan — starting with Peshawar — struggle to find the right medical specialist and to book hospital appointments. The core deficiencies in the current landscape are:

- **No symptom-aware guidance.** Existing directories list doctors by name but do not help a patient map their symptoms to the correct specialty.
- **Opaque or absent doctor information.** Qualifications, fees, availability, and patient feedback are scattered, outdated, or unavailable, making comparison impossible.
- **No integrated booking.** Searching, choosing, and booking span phone calls and in-person visits, with no single transactional flow.
- **Double-booking risk.** Manual or weakly synchronized systems allow two patients to be booked into the same slot.
- **Trust and safety gaps.** Any AI involvement in healthcare must avoid diagnosing patients, must handle missing data honestly, and must escalate urgent symptoms to emergency guidance.

In short: there is no integrated system that combines NLP symptom analysis, transparent doctor ranking, and secure appointment booking for this region.

---

## 5. Proposed Solution

MediConnect AI is a full-stack web application with an embedded, controlled AI agent layer:

- **AI Symptom Analysis & Specialty Suggestion.** The patient describes their problem in plain language (English or Urdu-English mix). An LLM-based workflow (LangChain + LangGraph) extracts structured symptom information and suggests the most relevant medical specialty. The system **never diagnoses** — it only recommends which type of professional to see, and displays emergency warnings when symptoms suggest urgency.
- **Transparent, Explainable Doctor Ranking.** Doctors are ranked by a multi-criteria model over specialty match, qualifications, availability, location, consultation fee, and patient feedback. Every ranking is shown with a human-readable explanation, and **missing data is not treated as a negative** — a doctor with no recorded fee is not penalized for it.
- **Secure Transactional Booking.** Appointments are booked through a backend transaction with concurrency control (row-level locking plus a uniqueness constraint on doctor + time slot), making double-booking impossible.
- **Hospital Search.** Patients browse hospitals by city, area, and available specialties, starting with Peshawar.
- **RAG Knowledge Base.** A retrieval-augmented generation layer answers health-facility and service questions from curated documents, always with citations to the source document.
- **Role-Based Access.** Four roles — Patient, Doctor, Hospital Staff, and Super Admin — with strict permission boundaries and hospital-level data isolation.
- **Notifications.** Email confirmations and appointment reminders.
- **Hospital Dashboard.** Staff and doctors manage schedules, slots, and appointments.
- **Mock Mode.** The full system runs without any paid AI service by substituting deterministic mock AI responses, enabling development, testing, and demonstration at zero API cost.

**Technology stack:**

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Database | PostgreSQL + pgvector |
| AI/Agent | LangChain, LangGraph (controlled multi-step workflows) |
| Cache/Background jobs | Redis |
| Testing | Pytest |

---

## 6. Objectives

1. **O1 — Symptom-to-specialty guidance.** Implement an NLP/LLM workflow that converts a free-text patient description into structured data and suggests the appropriate specialty, with backend (Pydantic) validation of every AI output and emergency-symptom detection.
2. **O2 — Explainable doctor ranking.** Build a multi-criteria ranking engine (specialty, qualifications, availability, location, fee, feedback) whose scores are decomposable and explainable to the end user.
3. **O3 — Reliable booking.** Implement transactional appointment booking with concurrency control that provably prevents double-booking under concurrent requests.
4. **O4 — Hospital discovery.** Provide hospital search by city, area, and specialty with correct hospital-scoped data.
5. **O5 — Trustworthy AI interaction.** Provide a RAG knowledge base with citations, patient consent collection, audit logging, and strict role-based access control.
6. **O6 — Operational independence.** Deliver a Mock Mode so the entire platform functions and is testable without paid AI services.
7. **O7 — Engineering quality.** Achieve automated test coverage (Pytest) of core backend flows, particularly booking concurrency and AI output validation.

---

## 7. Scope

### 7.1 In Scope

- Peshawar-based hospitals as the initial dataset region.
- Web application for patients, doctors, hospital staff, and super admin.
- Symptom analysis and specialty suggestion (not diagnosis).
- Explainable multi-criteria doctor ranking.
- Appointment booking with concurrency control and cancellation.
- Hospital search by city/area/specialty.
- RAG knowledge base with cited answers.
- Email notifications and appointment reminders.
- Hospital dashboard for schedule and appointment management.
- Role-based access control, audit logging, patient consent flow.
- Mock Mode for AI-independent operation.

### 7.2 Out of Scope

- Medical diagnosis, treatment advice, or prescription of any kind.
- Payment processing / online fee collection.
- Mobile native applications (the web app will be responsive, but no native apps).
- Cities other than Peshawar in the first release (extensible later).
- Integration with third-party electronic medical record (EMR) systems.
- Video/telemedicine consultations.
- Real-time chat between patients and doctors.
- Pharmacological or laboratory subsystems.

---

## 8. Methodology

The project will follow an incremental, milestone-driven process within the two-semester FYP timeline:

1. **Requirements & Design (Weeks 1–5).** Stakeholder-informed requirements gathering, SRS documentation, database design, and system architecture design. Deliverables: SRS, architecture and database design documents.
2. **Foundation Sprint (Weeks 6–9).** Authentication, role-based access, hospital/doctor data model, hospital search, and basic frontend layout.
3. **AI Sprint (Weeks 10–14).** LangGraph symptom-analysis workflow, Pydantic-validated structured outputs, emergency detection, RAG knowledge base with pgvector.
4. **Ranking & Booking Sprint (Weeks 15–18).** Explainable ranking engine, transactional booking with concurrency control, notifications.
5. **Integration & Hardening (Weeks 19–22).** Hospital dashboard, admin tooling, audit logging, Mock Mode completion, Pytest suites including concurrency tests.
6. **Evaluation & Documentation (Weeks 23–26).** Usability evaluation, performance checks, final report, and demonstration.

**Development practices.** Backend-first validation (Pydantic schemas for all LLM outputs), feature branches with code review, Pytest for unit/integration/concurrency tests, and configuration-driven switching between live AI services and Mock Mode.

**Safety methodology.** The AI layer is treated as *untrusted by default*: the LLM interprets, the backend validates. Emergency keywords and red-flag patterns trigger standardized warnings recommending immediate professional evaluation. No content in the system claims diagnostic capability.

---

## 9. Expected Outcomes

1. A working end-to-end web platform demonstrating symptom-driven specialty suggestion, explainable doctor ranking, and conflict-free appointment booking for Peshawar hospitals.
2. A documented LangGraph agent workflow that reliably produces validated, structured outputs and gracefully degrades (Mock Mode) without external AI services.
3. Demonstrable proof of no double-booking under concurrent booking attempts (automated concurrency tests).
4. A RAG knowledge base that answers user questions with verifiable citations.
5. Complete academic documentation: proposal, SRS, architecture and database design documents, test reports, and final report.
6. A codebase and data model extensible to additional cities and hospitals.

---

## 10. Risk Analysis

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | LLM outputs invalid or unsafe suggestions | Medium | High | Pydantic structured-output validation; backend re-validates every AI result; LLM never writes directly to data |
| R2 | Users mistake specialty suggestion for a diagnosis | Medium | High | Explicit disclaimers on every AI screen; safety-first wording; emergency warnings for urgent symptoms |
| R3 | Hospital API/data access is delayed or refused | Medium | High | Begin contact early; seed with clearly labelled synthetic data; restrict initial scope to willing partner hospitals |
| R4 | Double-booking under concurrent load | Low | High | PostgreSQL transactions with `SELECT ... FOR UPDATE` plus unique constraint on (doctor, slot); automated concurrency tests |
| R5 | Paid AI API quota/cost exceeds student budget | Medium | Medium | Mock Mode as default development path; caching via Redis; strict rate limiting of AI endpoints |
| R6 | Fabricated-looking data undermines academic integrity | Medium | High | Policy: no fabricated doctors, qualifications, reviews, or fees presented as real; all seed data clearly marked synthetic |
| R7 | Scope creep (payments, telemedicine, more cities) | High | Medium | Fixed out-of-scope list in this proposal; change requests go through supervisor approval |
| R8 | Timeline slippage across two semesters | Medium | Medium | Milestone-based plan with buffer weeks; Mock Mode decouples AI availability from demo readiness |
| R9 | Privacy incident involving patient data | Low | High | Consent capture, role-based access, hospital-level data isolation, audit logging, no sharing of identifiable data |

---

## 11. Conclusion

MediConnect AI addresses a concrete, locally relevant problem — patients in Peshawar cannot easily find the right specialist or book hospital appointments — using a modern, safety-conscious AI architecture. By enforcing the principle that the system recommends professional evaluation rather than diagnosing, by making every doctor ranking explainable, by guaranteeing transactional booking, and by ensuring the platform runs without paid AI services through Mock Mode, the project combines genuine engineering depth with academic integrity and social value. The proposed methodology, risk mitigations, and staged milestones make the project achievable within the FYP timeline while producing a foundation that hospitals in other cities could adopt later.
