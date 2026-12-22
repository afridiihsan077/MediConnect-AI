# 09 — Privacy, Security and Ethics

**Project:** MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System (Peshawar, Pakistan)
**Document type:** Planning document — Privacy, Security and Ethics
**Status:** Draft for supervisor review

---

## 1. Purpose and Scope

This document defines the ethical stance, privacy principles, security controls, medical-safety safeguards, and compliance considerations for MediConnect AI. It is a planning document for the Final Year Project, not a legal opinion. It guides design and implementation decisions so that the system handles health-related information responsibly from the first commit.

## 2. Ethical Stance

The project is built on three non-negotiable ethical commitments.

### 2.1 Guidance, not diagnosis

- MediConnect AI **never diagnoses**. The AI symptom analysis module maps a patient's free-text description of symptoms to a **suggested medical specialty** and general preparation guidance only.
- All AI outputs are framed as "this may help you find the right department/doctor", never as "you have condition X".
- The system explicitly instructs the LLM, via system prompts and structured output schemas, that it must not produce disease labels, severity prognoses, or treatment plans.

### 2.2 Transparency

- Doctor ranking is **explainable by design**: every ranked list shows the criteria (e.g., experience indicators, availability, patient feedback, fee band) and how each doctor scored, so patients can see *why* a doctor was recommended.
- When the RAG knowledge base answers a question, the answer includes **citations** to the source documents stored in the system.
- The AI's suggestion is always shown alongside the raw patient input, so the user can verify what the system understood.

### 2.3 No fabricated data

- The project will **not fabricate doctors, qualifications, reviews, or fees**. Every doctor and hospital record is either (a) sourced from public listings and manually curated with permission, or (b) clearly labelled synthetic seed data (see `10_DATA_SOURCES_AND_ASSUMPTIONS.md`).
- No fabricated statistics will appear in the thesis, presentation, or UI (e.g., "diagnostic accuracy 95%") unless measured by the project's own documented evaluation.

## 3. Data Privacy Principles

| Principle | How it is applied |
|---|---|
| **Minimal collection** | Only data needed for booking and notification is collected: name, email, phone (optional), appointment details. No CNIC, no payment data, no health history database. |
| **Consent** | Users consent at registration to symptom text being processed by the AI service. Symptom analysis requires an explicit per-session consent step. |
| **Purpose limitation** | Symptom text is used only for specialty suggestion. It is not used for ranking doctors, marketing, or shared with hospitals. |
| **Data minimisation in logs** | Symptom free-text is never written to application logs; log statements reference session IDs, not content. |
| **User access & deletion** | A patient can view and delete their account and associated appointments; deletion removes personal data while retaining anonymised operational records where needed for integrity. |
| **Hospital data isolation** | Hospital staff accounts can only see appointments and doctors belonging to their own hospital. Enforced in the API layer, not just the UI. |

## 4. Data Handling

### 4.1 What is stored

- **User accounts:** email, hashed password, role, phone (optional).
- **Appointments:** patient, doctor, hospital, slot, status, timestamps.
- **Symptom sessions:** the free-text input, the suggested specialty, and the reasoning summary — retained for the session and short-term review; not permanently attached to the patient profile.
- **Feedback:** numeric ratings and optional comments on completed appointments.
- **Audit logs:** actor, action, resource, timestamp (no symptom content, no passwords).

### 4.2 Retention and deletion

| Data | Retention | Deletion behaviour |
|---|---|---|
| Account data | Until user deletes account | Hard delete of profile; appointments anonymised |
| Symptom session text | Short retention window (configurable, default 30 days) | Automatic purge job |
| Appointments | Retained for booking integrity | Anonymised on account deletion |
| Audit logs | Retained for the project duration | Never editable, only purgeable by Super Admin |
| Backups | Local development backups only | Not required in FYP scope; documented as a production gap |

## 5. Security Controls

### 5.1 Authentication and authorisation (RBAC)

Four roles are enforced on every endpoint: **Patient**, **Doctor**, **Hospital Staff**, **Super Admin**.

| Role | Capabilities |
|---|---|
| Patient | Symptom analysis, search doctors/hospitals, book/cancel own appointments, leave feedback, manage own profile |
| Doctor | View own schedule and appointments, update own profile within hospital scope |
| Hospital Staff | Manage own hospital's doctors, schedules, and appointments (hospital-scoped) |
| Super Admin | Approve hospitals, manage users and roles, view audit logs |

### 5.2 Technical controls

- **Password hashing:** bcrypt (or argon2) with per-user salt; plaintext passwords never stored or logged.
- **JWT sessions:** short-lived access tokens carrying role claims; refresh tokens rotated on use. Role claims are re-checked server-side on every request — the token is never trusted for authorisation decisions alone.
- **HTTPS:** enforced in deployment configuration; local development may use HTTP but production/evaluation deployment uses TLS.
- **Input validation:** every request body and query parameter is validated by Pydantic schemas; SQLAlchemy ORM with parameterised queries prevents SQL injection; free-text is length-limited and sanitised before display.
- **Hospital data isolation:** every staff/doctor query is filtered by `hospital_id` derived from the authenticated user's membership, never from client input. Enforced via a shared dependency in FastAPI.
- **Booking concurrency:** slot booking uses database-level transactional locking (e.g., `SELECT ... FOR UPDATE` / unique constraint on confirmed slots) so double-booking cannot occur even under concurrent requests.
- **Audit logging:** sensitive operations — login, role change, hospital approval, appointment status change, account deletion — are written to an append-only audit table with actor, action, resource, and timestamp.

## 6. Medical Safety Controls

- **Emergency warnings:** the symptom analyser screens for red-flag patterns (e.g., chest pain, severe bleeding, unconsciousness, breathing difficulty). If detected, the system immediately displays an emergency notice advising the user to seek urgent care or contact emergency services, and does **not** proceed to routine booking as if nothing is wrong.
- **Persistent disclaimers:** the AI suggestion UI always displays "This is not a diagnosis. Consult a qualified doctor." The system footer repeats this on relevant pages.
- **Escalation guidance:** when the AI is uncertain (low-confidence specialty mapping), it says so and suggests consulting a general physician or the hospital help desk instead of guessing.
- **LLM guardrails:** structured outputs are validated with Pydantic; if the LLM attempts to output a diagnosis-like field, the response is rejected and re-generated or downgraded to a safe fallback message.
- **RAG-only answers:** knowledge-base answers must cite retrieved documents; if no supporting document is retrieved, the system says it does not know rather than improvising.

## 7. Compliance Considerations (Pakistan Context)

The team is not qualified to give legal advice; the following are design considerations to be reviewed with the supervisor and, where possible, the university's ethics guidance.

- Health-related personal data in Pakistan falls under evolving data-protection discussion; the project will follow generally accepted privacy principles (consent, purpose limitation, security) as described in Section 3 and will track 【relevant regulation】 for the final compliance statement.
- Medical practice and telemedicine-adjacent services are regulated; because MediConnect AI provides **discovery and booking only**, and explicitly not diagnosis or treatment, it aims to stay within a facilitation role. The project will review 【relevant regulation】 before any real deployment claim.
- If any hospital integration processes patient data on the hospital's behalf, a data-handling agreement would be required in a production scenario; in the FYP scope, only clearly-permitted, non-personal hospital/directory data is used.
- The final thesis will include a limitations section noting that regulatory compliance varies by region and that the system, as an academic prototype, has not been certified against any specific regime.

## 8. Ethical Review Checklist

Used before each evaluation milestone and before the final demo.

- [ ] No screen, report, or slide in the system presents an AI output as a diagnosis.
- [ ] Emergency-warning path demonstrated and tested (including in demo with mock data).
- [ ] Every AI answer from the knowledge base shows its citations or an explicit "insufficient information" message.
- [ ] Doctor ranking view displays the criteria breakdown, not just an opaque score.
- [ ] No real patient data anywhere in the repository, database seed, screenshots, or demo.
- [ ] All seed doctors/hospitals are real (public, permitted) or clearly synthetic (fictional names, placeholder registration numbers).
- [ ] Symptom text excluded from all log statements and from analytics exports.
- [ ] Hospital staff account cannot read another hospital's data (tested in Pytest).
- [ ] Audit log records all sensitive operations listed in Section 5.2.
- [ ] Consent text at registration and at symptom analysis is accurate about what is processed and stored.
- [ ] Account deletion works end-to-end and is tested.

## 9. Incident Response Note

Although the FYP will not hold production-scale personal data, a simple incident process is defined so the habit exists:

1. **Identify & contain:** if a data exposure or safety-critical defect is found (e.g., a staff endpoint leaking cross-hospital data), disable the affected feature or take the demo deployment offline.
2. **Assess:** determine what data or safety surface was affected; check audit logs.
3. **Fix & verify:** patch, add a regression test (Pytest), and re-run the ethical review checklist item that failed.
4. **Report:** inform the FYP supervisor of any incident involving real personal data or a safety-critical behaviour, and document it in the project log — before the final evaluation if at all possible.

---

*Related documents: `10_DATA_SOURCES_AND_ASSUMPTIONS.md` (data provenance), `11_API_AND_INTEGRATION_DESIGN.md` (auth and validation at the API layer), `DECISIONS.md` (security-related decision records).*
