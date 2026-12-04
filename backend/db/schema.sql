-- ====================================================================
-- AI Resume Screening Engine - Complete Schema (Phases 1 & 2)
-- Neon PostgreSQL with pgvector (768 dimensions)
-- ====================================================================

-- 1. Enable the pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Countries, states, and cities. Keys are stable codes, not random ids.
CREATE TABLE IF NOT EXISTS countries (
    code VARCHAR(2) PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE,
    dial_code VARCHAR(8) NOT NULL
);

CREATE TABLE IF NOT EXISTS states (
    code VARCHAR(16) PRIMARY KEY,
    country_code VARCHAR(2) NOT NULL REFERENCES countries(code),
    name VARCHAR(120) NOT NULL,
    UNIQUE (country_code, name)
);

CREATE TABLE IF NOT EXISTS cities (
    code VARCHAR(32) PRIMARY KEY,
    state_code VARCHAR(16) REFERENCES states(code),
    country_code VARCHAR(2) NOT NULL REFERENCES countries(code),
    name VARCHAR(120) NOT NULL
);

-- 3. Roles (one logical opening; HS-001, HS-002, …)
CREATE TABLE IF NOT EXISTS roles (
    id VARCHAR(16) PRIMARY KEY,
    title VARCHAR(300) NOT NULL,
    company VARCHAR(300) NOT NULL,
    company_type VARCHAR(32) NOT NULL DEFAULT 'Client',
    hiring_contact JSONB,
    status VARCHAR(50) NOT NULL DEFAULT 'open',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Job Descriptions table — one row per JD version (HS-001-01, HS-001-02, …)
CREATE TABLE IF NOT EXISTS jds (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id VARCHAR(16) REFERENCES roles(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL DEFAULT 1,
    jd_code VARCHAR(32) UNIQUE,
    title VARCHAR(300) NOT NULL,
    company VARCHAR(300) NOT NULL,
    industry VARCHAR(150),
    funding_stage VARCHAR(100),
    company_size VARCHAR(100),
    company_website VARCHAR(500),
    company_logo_url VARCHAR(500),
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    work_location VARCHAR(100),
    location VARCHAR(300),
    salary_min NUMERIC,
    salary_max NUMERIC,
    currency VARCHAR(10) NOT NULL DEFAULT 'USD',
    equity_min NUMERIC,
    equity_max NUMERIC,
    job_category VARCHAR(150),
    domain VARCHAR(50),
    employment_type VARCHAR(100),
    yoe VARCHAR(100),
    min_experience INTEGER,
    max_experience INTEGER,
    country_code VARCHAR(2) REFERENCES countries(code) ON DELETE SET NULL,
    state_code VARCHAR(16) REFERENCES states(code) ON DELETE SET NULL,
    city_code VARCHAR(32) REFERENCES cities(code) ON DELETE SET NULL,
    positions INTEGER NOT NULL DEFAULT 1,
    h1b_sponsorship BOOLEAN NOT NULL DEFAULT FALSE,
    visa_sponsored BOOLEAN NOT NULL DEFAULT FALSE,
    interview_stages TEXT,
    role_summary TEXT,
    company_summary TEXT,
    responsibilities TEXT,
    requirements TEXT,
    benefits TEXT,
    suggested_flags JSONB NOT NULL DEFAULT '{"green": [], "red": []}'::jsonb,
    raw_payload JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_jds_role_id ON jds (role_id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_jds_role_version ON jds (role_id, version_number) WHERE role_id IS NOT NULL;

-- 4b. Candidates (HS-C-001 …)
CREATE TABLE IF NOT EXISTS candidates (
    id VARCHAR(16) PRIMARY KEY,
    candidate_key VARCHAR(500) NOT NULL UNIQUE,
    display_name VARCHAR(300) NOT NULL,
    headline TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. JD Requirements table (text, req_type, weight, and 768-d vector embedding)
CREATE TABLE IF NOT EXISTS jd_requirements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    jd_id UUID NOT NULL REFERENCES jds(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    req_type VARCHAR(50) NOT NULL DEFAULT 'requirement',
    type VARCHAR(50) NOT NULL DEFAULT 'requirement',
    weight NUMERIC(4, 2) NOT NULL DEFAULT 1.0,
    embedding vector(768)
);

-- 6. Resumes table (one row per resume version — HS-C-001-01, …)
CREATE TABLE IF NOT EXISTS resumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id VARCHAR(16) REFERENCES candidates(id) ON DELETE SET NULL,
    version_number INTEGER NOT NULL DEFAULT 1,
    resume_code VARCHAR(32) UNIQUE,
    source_label VARCHAR(120) NOT NULL DEFAULT 'Resume',
    headline TEXT,
    style VARCHAR(32) NOT NULL DEFAULT 'traditional',
    name VARCHAR(300) NOT NULL,
    domain VARCHAR(50),
    years_experience INTEGER,
    raw_parsed JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_resumes_candidate_id ON resumes (candidate_id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_resumes_candidate_version ON resumes (candidate_id, version_number) WHERE candidate_id IS NOT NULL;

-- 7. Resume Chunks table (isolated resume piece + 768-d vector embedding)
CREATE TABLE IF NOT EXISTS resume_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resume_id UUID NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    chunk_type VARCHAR(100) NOT NULL,
    chunk_text TEXT NOT NULL,
    embedding vector(768)
);

-- 8. Candidate Profiles table (structured, validated, one current approved profile per candidate)
-- Existing resumes.raw_parsed JSON remains the source used for chunking.
CREATE TABLE IF NOT EXISTS candidate_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resume_id UUID NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    candidate_key VARCHAR(500) NOT NULL,
    full_name VARCHAR(300) NOT NULL,
    email VARCHAR(300),
    phone VARCHAR(100),
    location VARCHAR(300),
    country_code VARCHAR(2) REFERENCES countries(code) ON DELETE SET NULL,
    state_code VARCHAR(16) REFERENCES states(code) ON DELETE SET NULL,
    city_code VARCHAR(32) REFERENCES cities(code) ON DELETE SET NULL,
    domain VARCHAR(50),
    years_experience INTEGER,
    status VARCHAR(50) NOT NULL DEFAULT 'approved',
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    professional_summary TEXT,
    experience JSONB NOT NULL DEFAULT '[]'::jsonb,
    skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    education JSONB NOT NULL DEFAULT '[]'::jsonb,
    achievements_and_awards JSONB NOT NULL DEFAULT '[]'::jsonb,
    projects JSONB,
    certifications JSONB,
    profile_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. HNSW Indexes with vector_cosine_ops for fast cosine similarity searches
CREATE INDEX IF NOT EXISTS ix_jd_requirements_embedding
    ON jd_requirements
    USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS ix_resume_chunks_embedding
    ON resume_chunks
    USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS ix_candidate_profiles_resume_id
    ON candidate_profiles (resume_id);

CREATE INDEX IF NOT EXISTS ix_candidate_profiles_candidate_key
    ON candidate_profiles (candidate_key);

-- Exactly one current approved profile per candidate
CREATE UNIQUE INDEX IF NOT EXISTS ux_candidate_profiles_one_current
    ON candidate_profiles (candidate_key)
    WHERE is_current IS TRUE;
