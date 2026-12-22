# 10 — Data Sources and Assumptions

**Project:** MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System (Peshawar, Pakistan)
**Document type:** Planning document — Data needs, sourcing, synthetic data policy, and assumptions
**Status:** Draft for supervisor review

---

## 1. Purpose and Scope

This document records what data MediConnect AI needs to function, where that data will come from for the Peshawar pilot scope, how synthetic data will be governed, and the assumptions the project makes. The governing rule is the project's academic commitment: **no fabricated doctors, qualifications, reviews, or fees presented as real.**

## 2. Data Needs

| # | Data entity | Description | Needed for |
|---|---|---|---|
| 1 | Hospitals | Name, address/area, contact, departments, operating hours | Hospital search, booking context |
| 2 | Doctors | Name, specialty, hospital affiliation, qualification summary, consultation fee band, availability | Doctor search, ranking, booking |
| 3 | Specialties | Canonical list (Cardiology, Dermatology, etc.) with descriptions | Symptom-to-specialty mapping, filters |
| 4 | Schedules | Per-doctor weekly availability and slot durations | Slot generation, booking engine |
| 5 | Fees | Consultation fee or fee band per doctor | Transparent ranking, patient choice |
| 6 | Feedback | Patient ratings/comments on completed appointments | Ranking signals, transparency |
| 7 | Knowledge base documents | Specialty overviews, preparation guidance, hospital FAQs | RAG answers with citations |
| 8 | Users | Patients, doctors, staff, admin accounts | Authentication, RBAC |

Items 1–5 constitute the **directory data** the system displays to patients; items 6–7 are generated or curated during the project.

## 3. Data Sourcing Strategy for Peshawar

Three sources are used, in increasing order of effort. Every record carries a `data_source` field (`public_listing`, `curated`, `synthetic`) so provenance is always visible.

### 3.1 Public listings

- Hospital names, addresses, and departments for well-known Peshawar hospitals are collected from publicly available listings (official hospital pages and public directories).
- Only factual, public, non-personal directory information is collected. No patient data and no private contact details.

### 3.2 Manual curation with permission

- Where a hospital or doctor's details are incomplete, the team attempts direct contact (email/phone/visit) to confirm details and request permission to list them.
- Consent is recorded (who, when, channel) in a simple permissions register.
- If permission is not granted or contact fails, the record is **not** published as real data — it is either dropped or replaced by a synthetic equivalent.

### 3.3 Synthetic seed data (clearly labelled)

- To make the system demonstrably functional (search, ranking, booking under load), the seed database includes synthetic hospitals and doctors.
- Synthetic records are marked `synthetic` in the database and the UI shows a visible "Sample data" badge wherever such records appear.
- This is consistent with the Mock Mode principle: the full patient journey must work without any real-world integration.

## 4. Synthetic Data Policy

Synthetic data exists to test software, not to impersonate reality. Rules:

1. **Obviously fictional names.** Doctor names use recognisably fictional patterns (e.g., "Dr. Ayesha Rahman (Sample)" or invented names that do not correspond to known practitioners), never the name of a real, identifiable doctor unless that doctor has given written permission.
2. **Placeholder registration numbers.** Qualifications reference a PMDC-style placeholder format such as `PMDC-XXXX-SAMPLE`; real registration numbers are never invented for a named person.
3. **Realistic but generic profiles.** Specialties, fee bands, and schedules are realistic in shape (so ranking and booking behave meaningfully) but are not attributed to any real individual.
4. **No synthetic reviews presented as real.** Seed feedback is labelled as sample feedback in the UI and excluded from any evaluation statistics presented in the thesis unless explicitly described as synthetic.
5. **No fabricated qualifications.** Degree names are generic (e.g., "MBBS, FCPS (sample)") without claiming a specific real institution for a specific real person.
6. **Provenance field is mandatory.** Every seed script writes `data_source='synthetic'`; a database constraint prevents directory records without a valid source label.

## 5. Assumptions List

The design assumes the following. Each assumption is a risk if it fails; the mitigation is noted.

| # | Assumption | If it fails |
|---|---|---|
| A1 | Hospitals are willing to have their public directory information listed (with permission where curated). | Use synthetic hospital data; keep feature functional in Mock Mode. |
| A2 | Doctors keep their schedules and fees reasonably up to date (via staff or self-service). | Stale slots cause failed bookings; mitigation: cancellation/notification flow and a "last updated" indicator. |
| A3 | Patients have internet access and an email address. | Limits reach; noted as a limitation; email is the only mandatory channel initially (see `DECISIONS.md` D-010). |
| A4 | An LLM API (or the Mock Mode fallback) is available during development and evaluation. | Mock Mode provides deterministic specialty suggestion so the system still works. |
| A5 | A PostgreSQL instance with the pgvector extension is available. | Fallback: standard PostgreSQL with a documented migration note (similarity degraded). |
| A6 | SMTP access (institutional or free-tier provider) is available for notifications. | Emails are logged to a local outbox table for development. |
| A7 | Feedback quality is sufficient to influence ranking once real usage exists. | For the FYP, ranking weights are configurable and feedback is one transparent factor among several. |
| A8 | The university permits a demo containing clearly-labelled synthetic health data. | All data is synthetic; no real patient data exists anywhere in the project, so exposure risk is minimal. |

## 6. Data Update Policy

- **During development:** directory data is updated manually by the team via seed scripts and the Super Admin / Hospital Staff endpoints (which doubles as a feature test).
- **Source refresh:** public-listing-derived records are re-checked before each evaluation milestone; any record that cannot be re-verified is flagged `needs_review` and hidden from patient search until confirmed.
- **Change log:** a simple `data_change_log` table records who changed which directory record and when — consistent with the audit-logging commitment.
- **Feedback:** only feedback from authenticated patients with a completed appointment is accepted; staff can flag abusive content for removal, with the removal audited.
- **Knowledge base:** documents are versioned; updating a document re-triggers embedding generation so citations always point to the version that produced the answer.

## 7. Limitations of Data

- **Scope:** data covers Peshawar only in the FYP; other cities and regions are out of scope and the UI states this rather than showing empty, misleading results.
- **Freshness:** schedules and fees depend on hospital cooperation (A2); the system shows a "last updated" indicator and treats stale data explicitly as a limitation.
- **Completeness:** the directory will not include every Peshawar doctor or hospital; absence from the list does not imply anything about a provider's quality.
- **Feedback volume:** early-stage feedback will be sparse; ranking must not over-weight it, and the thesis will not claim statistical significance from small samples.
- **Language:** initial symptom analysis is in English/roman Urdu; regional-language nuance is a limitation and future work.
- **No clinical data:** the project holds no medical records, lab results, or diagnosis history, and cannot make any claims that would require them.

---

*Related documents: `09_PRIVACY_SECURITY_AND_ETHICS.md` (ethical stance and no-fabrication rules), `11_API_AND_INTEGRATION_DESIGN.md` (endpoints that serve this data), `DECISIONS.md` D-007 (Peshawar-first scope), D-006 (Mock Mode).*
