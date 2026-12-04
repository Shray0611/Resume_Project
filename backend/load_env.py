"""
Load `backend/.env` locally. On Render/Vercel, secrets come from the host env instead.
"""

from pathlib import Path

from dotenv import load_dotenv

_env_file = Path(__file__).resolve().parent / ".env"
if _env_file.is_file():
    load_dotenv(_env_file)