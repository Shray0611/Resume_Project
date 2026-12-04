"""
run.py
──────
Safe server launcher for FastAPI + Uvicorn on Windows & Python 3.13.

Usage:
    cd backend
    python run.py

Fixes the Windows multiprocessing dictConfig reload mutation crash.
"""

import sys
import os

# Add backend directory to path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import load_env  # noqa: F401 — backend/.env
import uvicorn
from copy import deepcopy


def start_server():
    print("=" * 65)
    print("🚀 Starting AI Resume Screening Engine...")
    print("📍 Host: http://127.0.0.1:8000")
    print("📖 Docs: http://127.0.0.1:8000/docs")
    print("=" * 65)

    # In Python 3.13 on Windows, passing deepcopy of LOGGING_CONFIG
    # prevents the multiprocessing child process dictConfig mutation crash.
    log_config = deepcopy(uvicorn.config.LOGGING_CONFIG)

    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        # Batches rapid file saves so Windows does not spawn a reload worker that dies with KeyboardInterrupt noise.
        reload_delay=1.0,
        log_config=log_config,
    )


if __name__ == "__main__":
    start_server()

