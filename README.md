# HeroScouter

Monorepo with **backend** (FastAPI) and **frontend** (React/Vite). Deploy each folder independently.

## Backend

```bash
cd backend
python -m venv .venv
# activate venv, then:
pip install -r requirements.txt
# Create backend/.env (DATABASE_URL, GEMINI_API_KEY, GROQ_API_KEY) — not committed
python run.py
```

API: `http://127.0.0.1:8000` · Docs: `/docs`

`backend/.env` is loaded via `load_env.py` no matter which directory you start the process from.

## Frontend

```bash
cd frontend
npm install
npm run dev    # proxies /api to localhost:8000
npm run build  # static files in dist/
```

For production on a **different host** than the API, add `frontend/.env` (gitignored):

```env
VITE_API_BASE=https://your-api.example.com
```

Leave `VITE_API_BASE` unset when the same origin serves `/api` behind a reverse proxy.