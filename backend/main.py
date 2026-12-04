"""
main.py
───────
FastAPI entry-point for the AI Resume Screening Engine.

Phases:
  Phase 1: Neon PostgreSQL pgvector setup & database schema
  Phase 2: Job Description Ingestion & Gemini Embedding (POST /api/v1/ingest-jd)
  Phase 3: Resume Chunking & Embedding (POST /api/v1/ingest-resume, POST /api/v1/upload-resume)
  Phase 4: Core Matching Engine (POST /api/v1/match)

Run with:
    cd backend
    python run.py
    # or: uvicorn main:app --reload --reload-delay 1
"""

import sys
import os
from copy import deepcopy
from contextlib import asynccontextmanager

import load_env  # noqa: F401 — backend/.env

# Safe logging patch for Python 3.13 on Windows to prevent dictConfig reload mutation crash
try:
    import uvicorn.config
    import logging.config
    _orig_configure_logging = uvicorn.config.Config.configure_logging

    def _safe_configure_logging(self):
        if isinstance(self.log_config, dict):
            logging.config.dictConfig(deepcopy(self.log_config))
        else:
            _orig_configure_logging(self)

    uvicorn.config.Config.configure_logging = _safe_configure_logging
except Exception:
    pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db.init_db import init_db
from routers.jd_router import router as jd_router
from routers.resume_router import router as resume_router
from routers.matching_router import router as matching_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run DB init on startup, cleanup on shutdown."""
    await init_db()
    yield


app = FastAPI(
    title="AI Resume Screening Engine",
    version="1.0.0",
    description=(
        "Full-cycle AI Resume Screening Engine: parses & ingests JDs and Resumes, "
        "generates 768-d Gemini embeddings with pgvector HNSW indexing, and runs "
        "individualized requirement matching with 0-100% curve rescaling."
    ),
    lifespan=lifespan,
)

# CORS configuration for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(jd_router)
app.include_router(resume_router)
app.include_router(matching_router)


@app.get("/")
async def root():
    """Render opens the service URL at / — point to health check."""
    return {
        "status": "ok",
        "health": "/health",
        "api_docs": "/docs",
        "api_prefix": "/api/v1",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "system": "AI Resume Screening Engine",
        "phases_active": [1, 2, 3, 4],
        "message": "All database, ingestion, embedding, and matching services are live.",
    }
