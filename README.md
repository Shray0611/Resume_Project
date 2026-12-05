# HeroScouter

Monorepo: **backend** (FastAPI on Render) + **frontend** (Vite on Vercel).

## Local dev

**Backend** — `cd backend`, venv, `pip install -r requirements.txt`, create `backend/.env`, `python run.py` → http://127.0.0.1:8000

**Frontend** — `cd frontend`, `npm install`, `npm run dev` → http://127.0.0.1:5173 (proxies `/api` to :8000)

---

## Deploy backend (Render)

Create a **Web Service** from this repo.

| Setting | Value |
|--------|--------|
| **Root Directory** | `backend` |
| **Branch** | `main` or `master` (match GitHub) |
| **Runtime** | Python 3 |
| **Build Command** | `pip install --upgrade pip && pip install -r requirements.txt` |
| **Start Command** | `uvicorn main:app --host 0.0.0.0 --port $PORT` |
| **Health Check Path** | `/health` |
| **Region** | **Oregon (US West)** — Gemini returns “User location is not supported” from Render Singapore and some EU regions |

**Environment variables** (paste from your local `backend/.env`):

| Key | Required |
|-----|----------|
| `DATABASE_URL` | Yes — prefer Neon **direct** host (not `-pooler`) |
| `GEMINI_API_KEY` | Yes |
| `GROQ_API_KEY` | Yes |
| `PYTHON_VERSION` | **`3.12.7`** (avoids Python 3.14 + FastAPI crash on Render) |

`backend/runtime.txt` also pins `python-3.12.7`. Set `PYTHON_VERSION` in the dashboard so the first build does not use 3.14.

After deploy, open:

- `https://YOUR-SERVICE.onrender.com/health`
- `https://YOUR-SERVICE.onrender.com/docs`

First boot runs DB migration via `init_db` (can take 1–2 minutes on Neon).

---

## Deploy frontend (Vercel)

| Setting | Value |
|--------|--------|
| **Root Directory** | `frontend` |
| **Production branch** | same as GitHub (`main` / `master`) |
| **Build Command** | `npm run build` |
| **Output Directory** | `dist` |

**Environment variable** (Production):

| Key | Value |
|-----|--------|
| `VITE_API_BASE` | `https://YOUR-SERVICE.onrender.com` (no trailing slash) |

Redeploy after changing `VITE_API_BASE`. No `frontend/.env` in git — use Vercel env UI only.

`frontend/vercel.json` enables React Router on refresh.

---

## Repo layout

```
backend/     API, load_env.py, runtime.txt, requirements.txt (pinned)
frontend/    SPA, vercel.json
```

`.env` files are gitignored (`backend/.env` locally, Render/Vercel env in hosting UI).