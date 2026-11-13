-- ====================================================================
-- AI Resume Screening Engine - Phase 1 Schema Migration
-- Neon PostgreSQL with pgvector (768 dimensions)
-- ====================================================================

-- 1. Enable the pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Job Descriptions table (UI metadata & hard filters, NO vectors)
CREATE TABLE IF NOT EXISTS jds (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(300) NOT NULL,
    company VARCHAR(300) NOT NULL,
    min_experience INTEGER,
    location VARCHAR(300),
    visa_sponsored BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. JD Requirements table (text, type, weight, and 768-d vector embedding)
CREATE TABLE IF NOT EXISTS jd_requirements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    jd_id UUID NOT NULL REFERENCES jds(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    type VARCHAR(50) NOT NULL CHECK (type IN ('requirement', 'responsibility')),
    weight NUMERIC(4, 2) NOT NULL DEFAULT 1.0,
    embedding vector(768)
);

-- 4. Resumes table (Candidate UI data & raw parsed JSON, NO vectors)
CREATE TABLE IF NOT EXISTS resumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(300) NOT NULL,
    raw_parsed JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Resume Chunks table (isolated resume piece + 768-d vector embedding)
CREATE TABLE IF NOT EXISTS resume_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resume_id UUID NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    chunk_type VARCHAR(100) NOT NULL,
    chunk_text TEXT NOT NULL,
    embedding vector(768)
);

-- 6. HNSW Indexes with vector_cosine_ops for fast cosine similarity searches
CREATE INDEX IF NOT EXISTS ix_jd_requirements_embedding
    ON jd_requirements
    USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS ix_resume_chunks_embedding
    ON resume_chunks
    USING hnsw (embedding vector_cosine_ops);

