"""
migrate.py
──────────
Standalone CLI script to run database migrations against Neon PostgreSQL.

Usage:
    cd backend
    python migrate.py

Actions performed:
  1. Verifies connection to Neon PostgreSQL
  2. Enables pgvector extension: CREATE EXTENSION IF NOT EXISTS vector;
  3. Creates `jds`, `jd_requirements`, `resumes`, `resume_chunks` tables
  4. Builds HNSW indexes using `vector_cosine_ops` on embedding columns
"""

import sys
import asyncio
from dotenv import load_dotenv

load_dotenv()

from db.session import engine, DATABASE_URL
from db.init_db import init_db


async def main():
    print("=" * 60)
    print("AI Resume Screening Engine — Database Migration Runner")
    print("=" * 60)

    if not DATABASE_URL or "USERNAME:PASSWORD" in DATABASE_URL:
        print("\n❌ ERROR: DATABASE_URL is not configured properly in .env!")
        print("Please edit .env and paste your Neon PostgreSQL connection string:")
        print("  DATABASE_URL=postgresql://user:pass@ep-xyz.aws.neon.tech/neondb?sslmode=require\n")
        sys.exit(1)

    print(f"Connecting to Neon DB...")
    try:
        await init_db()
        print("\n🎉 Migration completed successfully!")
        print("Tables created:")
        print("  - jds (id, title, company, min_experience, location, visa_sponsored, created_at)")
        print("  - jd_requirements (id, jd_id, text, type, weight, embedding vector(768))")
        print("  - resumes (id, name, raw_parsed, created_at)")
        print("  - resume_chunks (id, resume_id, chunk_type, chunk_text, embedding vector(768))")
        print("Indexes created:")
        print("  - ix_jd_requirements_embedding (HNSW, vector_cosine_ops)")
        print("  - ix_resume_chunks_embedding (HNSW, vector_cosine_ops)")
    except Exception as e:
        print(f"\n❌ Migration failed with error:\n{e}")
        sys.exit(1)
    finally:
        if engine is not None:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
