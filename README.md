# MediConnect AI

AI-Powered Smart Doctor Recommendation and Appointment Booking System.
BS Software Engineering Final Year Project by Ihsan ul Haq (BSSE B, 2023-2027), Peshawar.

Patients describe symptoms in natural language, receive a probable-specialty
and urgency suggestion (never a diagnosis), see PM&DC-verified doctors with
explainable ranking, and book an appointment transactionally. Emergency red
flags stop routine booking and direct the patient to emergency care.

## Current status (2026-12-22)
- Checked data package: 9 hospitals, 93 doctors from official hospital
  websites, 49 PM&DC-verified / 44 pending (pending stay hidden publicly),
  132 classification tests, 14 RAG source documents.
- Backend: FastAPI with mock AI providers (Mock Mode), red-flag layer,
  verified-only public doctor listing, booking concurrency protection.
- Frontend: Next.js / React / TypeScript.
- LangChain/LangGraph, pgvector and Redis are designed/planned, not live.
- Demo schedules/slots/patients/appointments are synthetic and labelled;
  never present them as real availability. No real .env, database or
  symptom-log export belongs in this repository.

## Run locally
Backend: copy backend/.env.example to backend/.env, install
backend/requirements.txt, run `uvicorn app.main:app --reload` from backend/.
Frontend: run `npm install` then `npm run dev` from frontend/ (port 3000,
proxies /api to the backend; set API_PROXY_TARGET in production).

## Deploy
Neon (PostgreSQL) -> Render (backend, see render.yaml) -> Vercel (frontend).
See DEPLOY_PRODUCTION.md. Set SECRET_KEY, database and FRONTEND_ORIGINS
values in the hosting dashboards, never in Git.

## Docs
Design documents are in docs/01-12 plus DECISIONS.md. They are the planning
record; where they describe LangGraph/pgvector/Redis or synthetic directory
data, this README's current-status section is the accurate position.
