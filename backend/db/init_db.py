"""
db/init_db.py
─────────────
Runs on app startup to:
  1. Enable the pgvector extension
  2. Create all tables from the ORM models
  3. Alter existing tables if needed (adding Phase 2 scalar & JSONB columns)
  4. Create HNSW indexes on both embedding columns

Idempotent — safe to run on every boot.
"""

from sqlalchemy import text
from db.session import engine
from db.models import Base


async def init_db() -> None:
    """Create extension, tables, columns, and HNSW indexes."""
    if engine is None:
        raise RuntimeError(
            "Database engine is not initialized. Please set your valid DATABASE_URL in .env."
        )

    async with engine.begin() as conn:
        # ── 1. Enable pgvector ───────────────────────────────
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

        # ── 2. Create tables from ORM metadata ───────────────
        await conn.run_sync(Base.metadata.create_all)

        # ── 3. Add Phase 2 columns to jds if not present ────
        await conn.execute(
            text(
                """
                ALTER TABLE jds
                    ADD COLUMN IF NOT EXISTS industry VARCHAR(150),
                    ADD COLUMN IF NOT EXISTS funding_stage VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS company_size VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS company_website VARCHAR(500),
                    ADD COLUMN IF NOT EXISTS company_logo_url VARCHAR(500),
                    ADD COLUMN IF NOT EXISTS status VARCHAR(50) DEFAULT 'active',
                    ADD COLUMN IF NOT EXISTS work_location VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS salary_min NUMERIC,
                    ADD COLUMN IF NOT EXISTS salary_max NUMERIC,
                    ADD COLUMN IF NOT EXISTS currency VARCHAR(10) DEFAULT 'USD',
                    ADD COLUMN IF NOT EXISTS equity_min NUMERIC,
                    ADD COLUMN IF NOT EXISTS equity_max NUMERIC,
                    ADD COLUMN IF NOT EXISTS job_category VARCHAR(150),
                    ADD COLUMN IF NOT EXISTS employment_type VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS yoe VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS positions INTEGER DEFAULT 1,
                    ADD COLUMN IF NOT EXISTS h1b_sponsorship BOOLEAN DEFAULT FALSE,
                    ADD COLUMN IF NOT EXISTS interview_stages TEXT,
                    ADD COLUMN IF NOT EXISTS responsibilities TEXT,
                    ADD COLUMN IF NOT EXISTS requirements TEXT,
                    ADD COLUMN IF NOT EXISTS benefits TEXT,
                    ADD COLUMN IF NOT EXISTS responsibilities_html TEXT,
                    ADD COLUMN IF NOT EXISTS requirements_html TEXT,
                    ADD COLUMN IF NOT EXISTS benefits_html TEXT,
                    ADD COLUMN IF NOT EXISTS suggested_flags JSONB DEFAULT '{"green": [], "red": []}'::jsonb,
                    ADD COLUMN IF NOT EXISTS raw_payload JSONB;
                """
            )
        )

        # ── 4. Add req_type to jd_requirements if not present ─
        await conn.execute(
            text(
                """
                ALTER TABLE jd_requirements
                    ADD COLUMN IF NOT EXISTS req_type VARCHAR(50) DEFAULT 'requirement';
                """
            )
        )

        # ── 5. HNSW indexes for cosine similarity searches ───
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

        # ── 6. Candidate profile supporting indexes ──────────
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_candidate_profiles_resume_id
                ON candidate_profiles (resume_id)
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_candidate_profiles_candidate_key
                ON candidate_profiles (candidate_key)
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS ux_candidate_profiles_one_current
                ON candidate_profiles (candidate_key)
                WHERE is_current IS TRUE
                """
            )
        )

    print("✅  Database initialized — extension, tables, candidate_profiles, and HNSW indexes ready.")
