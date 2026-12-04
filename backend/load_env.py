"""
Load `backend/.env` when the API runs from any working directory (separate deploy).
"""

from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")