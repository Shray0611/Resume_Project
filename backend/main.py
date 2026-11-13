"""
main.py
───────
FastAPI entry-point for the AI Resume Screening Engine.

Phase 1 — only boots the server and initialises the database.
No API endpoints yet.

Run with:
    cd backend
    uvicorn main:app --reload
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from db.init_db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run DB init on startup, cleanup on shutdown."""
    await init_db()
    yield                       # app runs here
    # (nothing to tear down for now)


app = FastAPI(
    title="AI Resume Screening Engine",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health_check():
    return {"status": "ok", "phase": 1, "message": "Database schema is live."}

