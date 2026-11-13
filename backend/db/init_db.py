"""
db/init_db.py
─────────────
Runs on app startup to:
  1. Enable the pgvector extension
  2. Create all tables from the ORM models
  3. Create HNSW indexes on both embedding columns

Idempotent — safe to run on every boot.
"""

from sqlalchemy import text
from db.session import engine
from db.models import Base


async def init_db() -> None:
    """Create extension, tables, and HNSW indexes."""
    if engine is None:
        raise RuntimeError(
            "Database engine is not initialized. Please set your valid DATABASE_URL in .env."
        )

    async with engine.begin() as conn:
        # ── 1. Enable pgvector ───────────────────────────────
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

        # ── 2. Create tables from ORM metadata ───────────────
        await conn.run_sync(Base.metadata.create_all)

        # ── 3. HNSW indexes for cosine similarity searches ───
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_jd_requirements_embedding
                ON jd_requirements
                USING hnsw (embedding vector_cosine_ops)
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_resume_chunks_embedding
                ON resume_chunks
                USING hnsw (embedding vector_cosine_ops)
                """
            )
        )

    print("✅  Database initialized — extension, tables, and HNSW indexes ready.")

