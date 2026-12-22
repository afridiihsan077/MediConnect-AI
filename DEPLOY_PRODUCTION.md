# Deploy MediConnect AI — free production setup (Vercel + Render + Neon)

Three free services, all connected to your GitHub repo. Total time: ~20 minutes. No credit card needed for any of them.

**Architecture:** Vercel serves the Next.js frontend → its `/api` proxy forwards to the FastAPI backend on Render → backend uses a free Postgres database on Neon.

> Code changes already made for deployment (in this repo copy): the frontend proxy target is now an env var (`API_PROXY_TARGET`), CORS origins are an env var (`FRONTEND_ORIGINS`), and the backend can create its tables on first boot (`AUTO_CREATE_SCHEMA=true`) — needed because the repo has no Alembic migrations folder yet, whatever `backend/DEPLOYMENT.md` says. Embeddings are stored as JSON text, so **no pgvector extension is required** for the app to run.

## Step 1 — Database (Neon, ~3 min)
1. Go to neon.tech → sign in with GitHub → Create project (name: `mediconnect`).
2. From the project's Connection Details, note: **host** (e.g. `ep-xxxx.aws.neon.tech`), **database** name, **user**, **password**. Port is 5432.
   - If the host string shows a pooler host (`-pooler` in the name), use the **direct** host for this app (remove `-pooler`) — SQLAlchemy holds its own pool.

## Step 2 — Backend (Render, ~7 min)
1. Go to render.com → sign in with GitHub → **New + → Blueprint** → select the `MediConnect-AI` repo. Render reads `render.yaml` and creates the `mediconnect-backend` service.
2. Fill in the env vars it asks for (`sync: false` ones):
   - `SECRET_KEY` — any long random string (40+ characters)
   - `POSTGRES_HOST`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` — from Neon (Step 1)
   - `FRONTEND_ORIGINS` — leave blank for now; you will set it in Step 4
3. Deploy. First build takes a few minutes. When it is live, open `https://mediconnect-backend.onrender.com/api/health` — you should see `{"status":"ok",...}`.
4. **Seed the demo data:** in the Render service → **Shell** tab, run:
   ```
   python scripts/seed_dev.py
   ```
   (Creates the demo hospital, doctor, slots and KB docs so the live site is not empty. For your real 24-doctor directory, use `scripts/import_complete_data.py` with the data package instead.)

⚠️ Render's free tier **sleeps after ~15 minutes idle** — the first request after that takes ~30–60 seconds to wake. Normal for a free FYP demo; mention it in your viva before the examiner thinks it hung.

## Step 3 — Frontend (Vercel, ~5 min)
1. Go to vercel.com → sign in with GitHub → **Add New → Project** → import `MediConnect-AI`.
2. Set **Root Directory: `frontend`** (important — the repo root is not the Next.js app).
3. Add one Environment Variable:
   - `API_PROXY_TARGET` = `https://mediconnect-backend.onrender.com` (your Render URL from Step 2, no trailing slash)
4. Deploy. Vercel gives you a URL like `https://mediconnect-ai.vercel.app`.

## Step 4 — Connect the two (2 min)
1. Back in Render → `mediconnect-backend` → Environment: set `FRONTEND_ORIGINS` = your Vercel URL (e.g. `https://mediconnect-ai.vercel.app`). The service redeploys automatically.
   (Strictly, the browser only talks to Vercel's proxy, so CORS rarely blocks anything — but auth flows and any direct calls need this set correctly.)
2. Open your Vercel URL. Check: hospitals/doctors load, symptom analysis answers, login works. If data pages spin, open the Render `/api/health` link once to wake the backend, then refresh.

## Environment variables — summary

| Where | Variable | Value |
|-------|----------|-------|
| Render | `ENVIRONMENT` | `production` |
| Render | `AUTO_CREATE_SCHEMA` | `true` |
| Render | `AI_MOCK_MODE` | `true` (keep mock AI for the demo; no API key needed) |
| Render | `SECRET_KEY` | long random string |
| Render | `POSTGRES_*` | from Neon |
| Render | `FRONTEND_ORIGINS` | your Vercel URL |
| Vercel | `API_PROXY_TARGET` | your Render backend URL |

## If something fails
- **Frontend loads, data doesn't** → backend asleep or down: open `/api/health` on the Render URL directly.
- **Backend logs show Postgres connection errors** → re-check the four `POSTGRES_*` values; use Neon's direct (non-pooler) host.
- **Vercel build fails about root directory** → Project Settings → Root Directory must be `frontend`.
- **Everything works locally but not live** → compare env vars against the table above; 90% of deploy failures are a missing or mistyped env var.
