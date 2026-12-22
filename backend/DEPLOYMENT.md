# Deployment Guide — MediConnect AI Backend

## Production stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| App | FastAPI + uvicorn | Behind gunicorn or behind a reverse proxy |
| ASGI server | uvicorn[workers] | `--workers 4 --host 0.0.0.0 --port 8000` |
| Database | PostgreSQL 16 + pgvector | Required in production (row locks, partial indexes) |
| Cache/jobs | Redis | Email queue, reminder scheduling |
| Reverse proxy | nginx | TLS termination, rate limiting |
| Secret management | env file / secrets manager | Never commit `.env` |

## Prerequisites (production)

- PostgreSQL 16+ with the `pgvector` extension installed and enabled
- Redis reachable (for notification queue; wire up later when the live
  notification providers replace `MockEmailSender`/`MockReminderScheduler`)
- Python 3.11+
- `git`, `uvicorn`, `alembic` (migrations)

## 1. Prepare the environment

```bash
# clone (or copy) the repository
cd MediConnect-AI/backend

# create and activate a virtualenv
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
.venv\Scripts\activate      # Windows PowerShell

pip install --upgrade pip
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in real values:

```bash
cp .env.example .env
# edit .env: SECRET_KEY, POSTGRES_*, REDIS_URL, SMTP_*, LLM_API_KEY
```

Critical production settings:
- `ENVIRONMENT=production`
- `SECRET_KEY` — long random string, never the default
- `AI_MOCK_MODE=false` — enable the live LLM provider (wire `LiveSymptomProvider` in `app/api/v1/routes/symptoms.py`)
- `DB_FALLBACK_SQLITE` must NOT be true in production (it is blocked via `settings.is_production`)

## 2. Database setup

```bash
# create the database and enable pgvector
createdb mediconnect
psql -d mediconnect -c "CREATE EXTENSION IF NOT EXISTS vector;"

# run migrations
alembic upgrade head
```

(Add Alembic migrations as models evolve; the current schema uses SQLAlchemy
declarative base and will need an initial migration generated with
`alembic revision --autogenerate`.)

## 3. Run the app

```bash
uvicorn app.main:app --workers 4 --host 0.0.0.0 --port 8000
```

Health check: `GET /api/health` → `{"status":"ok","mock_mode":false}`

## 4. Reverse proxy (nginx example)

```nginx
server {
    listen 80;
    server_name api.mediconnect.local;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # rate limit auth endpoints
    location /api/v1/auth/login {
        limit_req zone=login burst=5 nodelay;
        proxy_pass http://127.0.0.1:8000;
    }
}
```

Add TLS (Let's Encrypt) in production — JWTs and health data travel over the wire.

## 5. Security checklist before go-live

- [ ] `ENVIRONMENT=production` and `SECRET_KEY` changed from default
- [ ] `AI_MOCK_MODE=false` only after the live LLM provider is wired
- [ ] PostgreSQL + pgvector, NOT the dev SQLite fallback
- [ ] `DB_FALLBACK_SQLITE` unset or `false`
- [ ] HTTPS enforced at the reverse proxy
- [ ] CORS origins restricted to your real frontend domain(s)
- [ ] Redis reachable before wiring live notification providers
- [ ] Alembic migrations applied (`alembic upgrade head`)
- [ ] No `.env` committed to git

## 6. What still needs wiring (post-FYP scope)

| Component | Current (Mock) | Production replacement |
|-----------|---------------|------------------------|
| Symptom analysis | keyword engine | `LiveSymptomProvider` (LangChain + LLM) |
| Embeddings | 3-gram hash | real embedding model (OpenAI/COHERE/local) |
| Answer composition | extractive | LLM with citation checking |
| Email | `MockEmailSender` (records) | SMTP/SendGrid/SES |
| Reminders | `MockReminderScheduler` (records) | Redis queue + worker |

All are behind abstract interfaces, so they can be swapped without changing routes.

## 7. Frontend (Next.js)

```bash
cd ../frontend
npm install
npm run build        # static export or standalone server
npm start            # production server on :3000
```

The Next.js `next.config.js` rewrites `/api/*` to `http://127.0.0.1:8000`
in development. In production, point `NEXT_PUBLIC_API_URL` at your real API
domain (update `lib/api.ts` if you host frontend and backend separately).
