"""
db/session.py
─────────────
Creates a reusable async SQLAlchemy engine + session factory
connected to the Neon PostgreSQL URL from .env.
"""

import os
import re

import load_env  # noqa: F401 — backend/.env
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

raw_url: str = os.getenv("DATABASE_URL", "").strip()

# Sanitize if copied with `psql '...'` wrapper or quotes from Neon UI
clean_url = raw_url
if clean_url.startswith("psql "):
    clean_url = clean_url[5:].strip()
clean_url = clean_url.strip("'\"")

# Strip channel_binding if present (asyncpg doesn't support channel_binding query param)
clean_url = re.sub(r"[?&]channel_binding=[^&]+", "", clean_url)

# asyncpg handles SSL via connect_args={'ssl': 'require'} rather than query params
# Strip sslmode and ssl query params to prevent connect() argument errors in asyncpg
clean_url = re.sub(r"[?&]sslmode=[^&]+", "", clean_url)
clean_url = re.sub(r"[?&]ssl=[^&]+", "", clean_url)

# Fix trailing question mark if query params were emptied
if clean_url.endswith("?"):
    clean_url = clean_url[:-1]

DATABASE_URL = clean_url

# asyncpg requires the scheme postgresql+asyncpg://
if DATABASE_URL.startswith("postgres://"):
    ASYNC_DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    ASYNC_DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
else:
    ASYNC_DATABASE_URL = DATABASE_URL

engine = None
AsyncSessionLocal = None

if ASYNC_DATABASE_URL and "USERNAME:PASSWORD" not in ASYNC_DATABASE_URL:
    # Use ssl='require' for Neon PostgreSQL
    connect_args = {}
    if "aws.neon.tech" in ASYNC_DATABASE_URL or "sslmode=require" in raw_url:
        connect_args["ssl"] = "require"
    connect_args.setdefault("command_timeout", 120)

    engine = create_async_engine(
        ASYNC_DATABASE_URL,
        echo=False,
        pool_size=5,
        max_overflow=10,
        # Neon closes idle connections. Ping before use and recycle them
        # so a request does not receive a connection that is already dead.
        pool_pre_ping=True,
        pool_recycle=240,
        connect_args=connect_args,
    )

    AsyncSessionLocal = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


def is_disconnect_error(exc: BaseException) -> bool:
    """True when Neon or asyncpg already closed the connection."""
    message = str(exc).lower()
    return (
        "connection is closed" in message
        or "connection was closed" in message
        or "connectiondoesnotexist" in message
        or "server closed the connection" in message
    )


async def reset_session(session: AsyncSession) -> None:
    """Drop a dead transaction so the next statement opens a new connection."""
    try:
        await session.rollback()
    except Exception:
        pass
    try:
        await session.invalidate()
    except Exception:
        pass


async def get_db() -> AsyncSession:
    """FastAPI dependency — yields one session per request."""
    if AsyncSessionLocal is None:
        raise RuntimeError(
            "DATABASE_URL is not configured in .env. Please set your Neon PostgreSQL URL."
        )
    async with AsyncSessionLocal() as session:
        yield session
