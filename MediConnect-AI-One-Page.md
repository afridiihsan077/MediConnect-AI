# MediConnect AI — One Page (Current Status, 2026-12-22)

**AI-Powered Smart Doctor Recommendation & Appointment Booking System**
BS Software Engineering FYP — Ihsan ul Haq, BSSE (B), session 2023–2027.
Supervisor: [to be filled]

## What it does
Patient describes symptoms in natural language (English / Roman Urdu) →
system suggests a probable specialty and urgency (not a diagnosis) →
shows PM&DC-verified doctors at Peshawar hospitals with explainable ranking →
patient confirms → appointment booked transactionally (no double-booking).
Emergency red flags (e.g. chest pain, breathing difficulty) stop routine
booking and direct the patient to emergency care.

## Current checked position (not yet confirmed live in the app)
- Directory: 9 hospitals, 93 doctors, from official hospital websites only.
- Verification: 49 PM&DC-verified / 44 pending. Only verified + approved
  doctors are patient-visible; pending stay hidden.
- Gaps stated honestly: PIC and Ali Medical Centre Peshawar = 0 doctors
  pending direct hospital contact; no official fees published, so fee fields
  are blank rather than invented.
- Tests: 132 symptom classification cases (127 English, 5 Roman Urdu,
  0 Pashto), including 20 emergency cases; clinician validation pending.
- RAG: 14 verified source documents registered; full-text ingestion is
  licence-checked, not assumed.
- Demo schedules/slots/patients/appointments are synthetic, clearly labelled,
  and never presented as real availability.

## Stack
Next.js / React / TypeScript / Tailwind · FastAPI / SQLAlchemy / Pydantic ·
PostgreSQL (SQLite dev fallback) · Mock Mode AI providers at present
(symptom, embedding, answer, email) with the same validation/safety contracts
a live LLM must pass. LangChain/LangGraph, pgvector and Redis are planned/
configured, not claimed as live.

## Safety and data rules
No diagnosis, treatment or prescription advice. LLM interprets, backend
validates and decides; no AI output directly creates a booking. Real data is
never fabricated; synthetic data is labelled; unverified doctors stay pending.

## Next steps
Connect GitHub and push deploy-ready fixes → deploy Neon → Render → Vercel →
import verified package and pass acceptance checks (public doctors = 49) →
hospital outreach and clinician validation.
