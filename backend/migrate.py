"""
migrate.py
──────────
Standalone CLI script to run database migrations against Neon PostgreSQL.

Usage:
    python backend/migrate.py
"""

import sys
import asyncio

import load_env  # noqa: F401 — backend/.env

from db.session import engine, DATABASE_URL
from db.init_db import init_db


async def main():
    print("=" * 60)
    print("AI Resume Screening Engine — Database Migration Runner")
    print("=" * 60)

    if not DATABASE_URL or "USERNAME:PASSWORD" in DATABASE_URL:
        print("\n❌ ERROR: DATABASE_URL is not configured properly in backend/.env!")
        print("Edit backend/.env and set your PostgreSQL connection string:")
        print("  DATABASE_URL=postgresql://user:pass@ep-xyz.aws.neon.tech/neondb?sslmode=require\n")
        sys.exit(1)

    print(f"Connecting to Neon DB...")
    try:
        await init_db()
        print("\n🎉 Migration completed successfully!")
        print("Tables & columns ready:")
        print("  - jds (all 27+ company & position fields, suggested_flags JSONB, raw_payload)")
        print("  - jd_requirements (id, jd_id, text, req_type, weight, embedding vector(768))")
        print("  - resumes (id, name, raw_parsed, created_at)")
        print("  - resume_chunks (id, resume_id, chunk_type, chunk_text, embedding vector(768))")
        print("  - candidate_profiles (structured validated profile, one current approved per candidate)")
        print("Indexes:")
        print("  - ix_jd_requirements_embedding (HNSW, vector_cosine_ops)")
        print("  - ix_resume_chunks_embedding (HNSW, vector_cosine_ops)")
        print("  - ux_candidate_profiles_one_current (unique current profile per candidate_key)")
    except Exception as e:
        print(f"\n❌ Migration failed with error:\n{e}")
        sys.exit(1)
    finally:
        if engine is not None:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
