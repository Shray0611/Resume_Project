"""
db/init_db.py
─────────────
Runs on app startup to:
  1. Enable the pgvector extension
  2. Create all tables from the ORM models
  3. Alter existing tables if needed (adding Phase 2 scalar & JSONB columns)
  4. Create HNSW indexes on both embedding columns

Idempotent — safe to run on every boot.
Heavy row backfills run only while legacy data still needs migration.
"""

import asyncio
import json
import os

from sqlalchemy import text
from db.session import engine, is_disconnect_error
from db.models import Base
from services.candidate_filters import (
    apply_experience_duration_fields,
    canonical_domain,
    experience_bounds,
    infer_domain,
    months_from_experience,
    resolve_experience_total_months,
    years_from_experience,
)
from services.geo_phone import COUNTRIES, dial_code, nest_location, place_keys, place_label
from services.candidate_ids import resume_code
from services.llm_parser import make_candidate_key, normalize_resume_data, reshape_saved_resume, _resume_headline


async def init_db() -> None:
    """Create extension, tables, columns, and HNSW indexes."""
    if engine is None:
        raise RuntimeError(
            "Database engine is not initialized. Please set your valid DATABASE_URL in .env."
        )

    for attempt in range(3):
        try:
            await _init_db_phased()
            print("✅  Database initialized — extension, tables, candidate_profiles, and HNSW indexes ready.")
            return
        except Exception as exc:
            if attempt < 2 and is_disconnect_error(exc):
                await asyncio.sleep(2.0 * (attempt + 1))
                continue
            raise


async def _init_db_phased() -> None:
    """Run DDL in several short transactions (Neon closes long-lived connections)."""
    async with engine.begin() as conn:
        # ── 1. Enable pgvector ───────────────────────────────
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

        # ── 2. Replace random place ids with stable codes ────
        await _retire_uuid_places(conn)

        # ── 3. Create tables from ORM metadata ───────────────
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
                    ADD COLUMN IF NOT EXISTS domain VARCHAR(50),
                    ADD COLUMN IF NOT EXISTS employment_type VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS yoe VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS min_experience INTEGER,
                    ADD COLUMN IF NOT EXISTS positions INTEGER DEFAULT 1,
                    ADD COLUMN IF NOT EXISTS h1b_sponsorship BOOLEAN DEFAULT FALSE,
                    ADD COLUMN IF NOT EXISTS interview_stages TEXT,
                    ADD COLUMN IF NOT EXISTS responsibilities TEXT,
                    ADD COLUMN IF NOT EXISTS requirements TEXT,
                    ADD COLUMN IF NOT EXISTS benefits TEXT,
                    ADD COLUMN IF NOT EXISTS suggested_flags JSONB DEFAULT '{"green": [], "red": []}'::jsonb,
                    ADD COLUMN IF NOT EXISTS raw_payload JSONB;
                """
            )
        )

        await conn.execute(
            text(
                """
                ALTER TABLE jds
                    ADD COLUMN IF NOT EXISTS role_summary TEXT,
                    ADD COLUMN IF NOT EXISTS company_summary TEXT;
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

    async with engine.begin() as conn:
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

    async with engine.begin() as conn:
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

        await conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS candidates (
                    id VARCHAR(16) PRIMARY KEY,
                    candidate_key VARCHAR(500) NOT NULL UNIQUE,
                    display_name VARCHAR(300) NOT NULL,
                    headline TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE candidates
                    ALTER COLUMN created_at SET DEFAULT NOW()
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE candidates
                    ADD COLUMN IF NOT EXISTS scoring_resume_id UUID REFERENCES resumes(id) ON DELETE SET NULL
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE roles
                    ADD COLUMN IF NOT EXISTS scoring_jd_id UUID REFERENCES jds(id) ON DELETE SET NULL
                """
            )
        )
        await _backfill_scoring_versions(conn)

    async with engine.begin() as conn:
        await conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS jd_resume_matches (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    jd_id UUID NOT NULL REFERENCES jds(id) ON DELETE CASCADE,
                    resume_id UUID NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
                    candidate_id VARCHAR(16),
                    similarity_percentage DOUBLE PRECISION NOT NULL,
                    rank INTEGER NOT NULL DEFAULT 0,
                    shortlisted BOOLEAN NOT NULL DEFAULT FALSE,
                    llm_score DOUBLE PRECISION,
                    llm_breakdown JSONB,
                    llm_scored_at TIMESTAMPTZ,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (jd_id, resume_id)
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_jd_resume_matches_jd_id
                ON jd_resume_matches (jd_id)
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_jd_resume_matches_resume_id
                ON jd_resume_matches (resume_id)
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE jds
                    ADD COLUMN IF NOT EXISTS match_similarity_bar INTEGER NOT NULL DEFAULT 50
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE jd_resume_matches
                    ADD COLUMN IF NOT EXISTS llm_score DOUBLE PRECISION,
                    ADD COLUMN IF NOT EXISTS llm_breakdown JSONB,
                    ADD COLUMN IF NOT EXISTS llm_scored_at TIMESTAMPTZ
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE resumes
                    ADD COLUMN IF NOT EXISTS match_similarity_bar INTEGER NOT NULL DEFAULT 50
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS resume_jd_matches (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    resume_id UUID NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
                    jd_id UUID NOT NULL REFERENCES jds(id) ON DELETE CASCADE,
                    candidate_id VARCHAR(16),
                    similarity_percentage DOUBLE PRECISION NOT NULL,
                    rank INTEGER NOT NULL DEFAULT 0,
                    shortlisted BOOLEAN NOT NULL DEFAULT FALSE,
                    llm_score DOUBLE PRECISION,
                    llm_breakdown JSONB,
                    llm_scored_at TIMESTAMPTZ,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (resume_id, jd_id)
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_resume_jd_matches_resume_id
                ON resume_jd_matches (resume_id)
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_resume_jd_matches_jd_id
                ON resume_jd_matches (jd_id)
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE resumes
                    ADD COLUMN IF NOT EXISTS candidate_id VARCHAR(16) REFERENCES candidates(id) ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS version_number INTEGER NOT NULL DEFAULT 1,
                    ADD COLUMN IF NOT EXISTS resume_code VARCHAR(32) UNIQUE,
                    ADD COLUMN IF NOT EXISTS source_label VARCHAR(120) NOT NULL DEFAULT 'Resume',
                    ADD COLUMN IF NOT EXISTS headline TEXT,
                    ADD COLUMN IF NOT EXISTS style VARCHAR(32) NOT NULL DEFAULT 'traditional',
                    ADD COLUMN IF NOT EXISTS domain VARCHAR(50),
                    ADD COLUMN IF NOT EXISTS years_experience INTEGER,
                    ADD COLUMN IF NOT EXISTS experience_months INTEGER NOT NULL DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS experience_total_months INTEGER
                """
            )
        )
        await conn.execute(text("ALTER TABLE resumes DROP COLUMN IF EXISTS output_type"))
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_resumes_candidate_id ON resumes (candidate_id)
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS ux_resumes_candidate_version
                    ON resumes (candidate_id, version_number) WHERE candidate_id IS NOT NULL
                """
            )
        )
        await _backfill_candidate_ids(conn)

    async with engine.begin() as conn:
        await conn.execute(
            text(
                """
                ALTER TABLE candidate_profiles
                    ADD COLUMN IF NOT EXISTS domain VARCHAR(50),
                    ADD COLUMN IF NOT EXISTS years_experience INTEGER,
                    ADD COLUMN IF NOT EXISTS experience_months INTEGER NOT NULL DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS experience_total_months INTEGER,
                    ADD COLUMN IF NOT EXISTS linkedin VARCHAR(500)
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE jds
                    ADD COLUMN IF NOT EXISTS min_experience_months INTEGER NOT NULL DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS max_experience_months INTEGER NOT NULL DEFAULT 0
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE jds
                    DROP COLUMN IF EXISTS responsibilities_html,
                    DROP COLUMN IF EXISTS requirements_html,
                    DROP COLUMN IF EXISTS benefits_html
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE jds
                    DROP COLUMN IF EXISTS country_name,
                    DROP COLUMN IF EXISTS state_id,
                    DROP COLUMN IF EXISTS city_id,
                    ADD COLUMN IF NOT EXISTS max_experience INTEGER,
                    ADD COLUMN IF NOT EXISTS country_code VARCHAR(2),
                    ADD COLUMN IF NOT EXISTS state_code VARCHAR(16),
                    ADD COLUMN IF NOT EXISTS city_code VARCHAR(32)
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE candidate_profiles
                    DROP COLUMN IF EXISTS country_name,
                    DROP COLUMN IF EXISTS state_id,
                    DROP COLUMN IF EXISTS city_id,
                    ADD COLUMN IF NOT EXISTS country_code VARCHAR(2),
                    ADD COLUMN IF NOT EXISTS state_code VARCHAR(16),
                    ADD COLUMN IF NOT EXISTS city_code VARCHAR(32)
                """
            )
        )
        await _ensure_roles(conn)
        await _seed_countries(conn)
        await _link_place_codes(conn)

    async with engine.begin() as conn:
        force_backfill = os.getenv("RESUME_MASKER_FORCE_DB_BACKFILL", "").strip().lower() in {
            "1",
            "true",
            "yes",
        }
        roles_ready = await _roles_pipeline_ready(conn)
        if force_backfill or not roles_ready:
            await _backfill_filters(conn)
        await _backfill_roles(conn)
        if force_backfill or not roles_ready or await _has_legacy_active_jds(conn):
            await conn.execute(
                text("UPDATE jds SET status = 'open' WHERE lower(trim(status)) = 'active'")
            )


async def _roles_pipeline_ready(conn) -> bool:
    """True when every JD is linked to a role code — skip heavy per-row backfills."""
    col = await conn.execute(
        text(
            """
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'jds' AND column_name = 'role_id'
            """
        )
    )
    if not col.scalar():
        return False
    col = await conn.execute(
        text(
            """
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'jds' AND column_name = 'jd_code'
            """
        )
    )
    if not col.scalar():
        return False
    missing_role = await conn.execute(text("SELECT 1 FROM jds WHERE role_id IS NULL LIMIT 1"))
    if missing_role.scalar():
        return False
    missing_code = await conn.execute(text("SELECT 1 FROM jds WHERE jd_code IS NULL LIMIT 1"))
    if missing_code.scalar():
        return False
    table = await conn.execute(
        text(
            """
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = 'roles'
            """
        )
    )
    if not table.scalar():
        return False
    return True


async def _has_legacy_active_jds(conn) -> bool:
    row = await conn.execute(
        text("SELECT 1 FROM jds WHERE lower(trim(status)) = 'active' LIMIT 1")
    )
    return bool(row.scalar())


async def _ensure_roles(conn) -> None:
    await conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS roles (
                id VARCHAR(16) PRIMARY KEY,
                title VARCHAR(300) NOT NULL,
                company VARCHAR(300) NOT NULL,
                status VARCHAR(50) NOT NULL DEFAULT 'open',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
    )
    await conn.execute(
        text("ALTER TABLE jds ADD COLUMN IF NOT EXISTS role_id VARCHAR(16) REFERENCES roles(id) ON DELETE CASCADE")
    )
    await conn.execute(text("ALTER TABLE jds ADD COLUMN IF NOT EXISTS version_number INTEGER NOT NULL DEFAULT 1"))
    await conn.execute(text("ALTER TABLE jds ADD COLUMN IF NOT EXISTS jd_code VARCHAR(32)"))
    await conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_jds_jd_code ON jds (jd_code) WHERE jd_code IS NOT NULL"))
    await conn.execute(
        text(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS ux_jds_role_version
            ON jds (role_id, version_number)
            WHERE role_id IS NOT NULL
            """
        )
    )
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_jds_role_id ON jds (role_id)"))
    await conn.execute(text("ALTER TABLE roles ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ"))
    await conn.execute(text("ALTER TABLE roles ALTER COLUMN created_at SET DEFAULT NOW()"))
    await conn.execute(text("UPDATE roles SET created_at = NOW() WHERE created_at IS NULL"))
    await conn.execute(text("ALTER TABLE roles ADD COLUMN IF NOT EXISTS company_type VARCHAR(32) NOT NULL DEFAULT 'Client'"))
    await conn.execute(text("ALTER TABLE roles ADD COLUMN IF NOT EXISTS hiring_contact JSONB"))


def _row_dict(row) -> dict:
    mapping = getattr(row, "_mapping", None)
    if mapping is not None:
        return dict(mapping)
    return {
        "id": row[0],
        "title": row[1],
        "company": row[2],
        "status": row[3],
        "raw_payload": row[4],
        "created_at": row[5] if len(row) > 5 else None,
    }


def _legacy_payload(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}
    return {}


async def _backfill_roles(conn) -> None:
    """Assign HS-### and HS-###-## to legacy JD rows without role_id."""
    from services.role_ids import jd_code as format_jd_code

    rows = await conn.execute(
        text(
            """
            SELECT id::text, title, company, status, raw_payload, created_at
            FROM jds
            WHERE role_id IS NULL
            ORDER BY created_at ASC
            """
        )
    )
    pending = rows.fetchall()
    if not pending:
        return

    counter = await conn.execute(
        text(
            """
            SELECT COALESCE(
                MAX(CAST(NULLIF(regexp_replace(id, '^HS-', ''), '') AS INTEGER)), 0
            )
            FROM roles
            WHERE id ~ '^HS-[0-9]+$'
            """
        )
    )
    next_num = int(counter.scalar_one())

    grouped: dict[str, list] = {}
    singles = []
    for row in pending:
        item = _row_dict(row)
        raw = _legacy_payload(item.get("raw_payload"))
        legacy_key = raw.get("roleKey") or raw.get("roleId")
        if legacy_key:
            grouped.setdefault(str(legacy_key), []).append(item)
        else:
            singles.append(item)

    role_insert = text(
        """
        INSERT INTO roles (id, title, company, status, created_at)
        VALUES (:id, :title, :company, :status, COALESCE(:created_at, NOW()))
        ON CONFLICT (id) DO UPDATE SET
            title = EXCLUDED.title,
            company = EXCLUDED.company,
            status = EXCLUDED.status,
            created_at = COALESCE(roles.created_at, EXCLUDED.created_at)
        """
    )

    for group_rows in grouped.values():
        next_num += 1
        role_id = f"HS-{next_num:03d}"
        anchor = group_rows[0]
        status = str(anchor.get("status") or "open").lower()
        if status == "active":
            status = "open"
        role_created = min(
            (r["created_at"] for r in group_rows if r.get("created_at") is not None),
            default=None,
        )
        await conn.execute(
            role_insert,
            {
                "id": role_id,
                "title": anchor["title"],
                "company": anchor["company"],
                "status": status,
                "created_at": role_created,
            },
        )
        group_rows.sort(key=lambda r: _legacy_payload(r.get("raw_payload")).get("jdVersion", 1))
        for idx, row in enumerate(group_rows, start=1):
            code = format_jd_code(role_id, idx)
            await conn.execute(
                text(
                    """
                    UPDATE jds
                    SET role_id = :role_id, version_number = :ver, jd_code = :code
                    WHERE id = CAST(:jid AS uuid)
                    """
                ),
                {"role_id": role_id, "ver": idx, "code": code, "jid": row["id"]},
            )

    for row in singles:
        next_num += 1
        role_id = f"HS-{next_num:03d}"
        status = str(row.get("status") or "open").lower()
        if status == "active":
            status = "open"
        await conn.execute(
            role_insert,
            {
                "id": role_id,
                "title": row["title"],
                "company": row["company"],
                "status": status,
                "created_at": row.get("created_at"),
            },
        )
        code = format_jd_code(role_id, 1)
        await conn.execute(
            text(
                """
                UPDATE jds
                SET role_id = :role_id, version_number = 1, jd_code = :code
                WHERE id = CAST(:jid AS uuid)
                """
            ),
            {"role_id": role_id, "code": code, "jid": row["id"]},
        )


async def _link_place_codes(conn) -> None:
    """Point profile and job place columns at countries, states, and cities."""
    links = (
        ("jds", "country_code", "countries", "code", "fk_jds_country_code"),
        ("jds", "state_code", "states", "code", "fk_jds_state_code"),
        ("jds", "city_code", "cities", "code", "fk_jds_city_code"),
        ("candidate_profiles", "country_code", "countries", "code", "fk_profiles_country_code"),
        ("candidate_profiles", "state_code", "states", "code", "fk_profiles_state_code"),
        ("candidate_profiles", "city_code", "cities", "code", "fk_profiles_city_code"),
    )
    for table, column, target, target_column, name in links:
        found = await conn.execute(
            text("SELECT 1 FROM pg_constraint WHERE conname = :name"),
            {"name": name},
        )
        if found.scalar():
            continue
        await conn.execute(
            text(
                f"""
                ALTER TABLE {table}
                ADD CONSTRAINT {name}
                FOREIGN KEY ({column}) REFERENCES {target}({target_column})
                ON DELETE SET NULL
                """
            )
        )


async def _retire_uuid_places(conn) -> None:
    """Drop the old country-name and UUID place tables so codes can be created."""
    found = await conn.execute(
        text(
            """
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'countries' AND column_name = 'code'
            """
        )
    )
    if found.scalar():
        return
    await conn.execute(text("DROP TABLE IF EXISTS cities"))
    await conn.execute(text("DROP TABLE IF EXISTS states"))
    await conn.execute(text("DROP TABLE IF EXISTS countries"))


async def _seed_countries(conn) -> None:
    count_row = await conn.execute(text("SELECT COUNT(*)::int FROM countries"))
    existing = int(count_row.scalar() or 0)
    if existing >= len(COUNTRIES):
        return
    for code, name, dial, _aliases in COUNTRIES:
        await conn.execute(
            text(
                """
                INSERT INTO countries (code, name, dial_code)
                VALUES (:code, :name, :dial)
                ON CONFLICT (code) DO UPDATE
                SET name = EXCLUDED.name, dial_code = EXCLUDED.dial_code
                """
            ),
            {"code": code, "name": name, "dial": dial},
        )


async def _backfill_candidate_ids(conn) -> None:
    """Assign HS-C-### ids and resume codes to rows saved before the candidates table."""
    max_res = await conn.execute(
        text(
            """
            SELECT COALESCE(
                MAX(CAST(NULLIF(regexp_replace(id, '^HS-C-', ''), '') AS INTEGER)),
                0
            ) FROM candidates WHERE id ~ '^HS-C-[0-9]+$'
            """
        )
    )
    next_num = int(max_res.scalar_one() or 0)
    rows = await conn.execute(
        text(
            """
            SELECT r.id::text AS id, r.name, r.raw_parsed, r.created_at,
                   p.candidate_key AS profile_key
            FROM resumes r
            LEFT JOIN candidate_profiles p
              ON p.resume_id = r.id AND p.is_current IS TRUE
            WHERE r.candidate_id IS NULL OR r.resume_code IS NULL
            ORDER BY r.created_at ASC NULLS LAST, r.id ASC
            """
        )
    )
    key_to_id: dict[str, str] = {}
    key_version: dict[str, int] = {}

    existing = await conn.execute(
        text("SELECT id, candidate_key FROM candidates")
    )
    for row in existing.mappings():
        key_to_id[str(row["candidate_key"])] = str(row["id"])

    ver_rows = await conn.execute(
        text(
            """
            SELECT candidate_id, COALESCE(MAX(version_number), 0) AS mx
            FROM resumes WHERE candidate_id IS NOT NULL
            GROUP BY candidate_id
            """
        )
    )
    for row in ver_rows.mappings():
        cid = str(row["candidate_id"])
        for k, v in list(key_to_id.items()):
            if v == cid:
                key_version[k] = int(row["mx"])
                break

    for row in rows.mappings():
        parsed = row["raw_parsed"] if isinstance(row["raw_parsed"], dict) else {}
        normalized = normalize_resume_data(parsed)
        ckey = str(row["profile_key"] or make_candidate_key(normalized))
        if ckey not in key_to_id:
            found = await conn.execute(
                text("SELECT id FROM candidates WHERE candidate_key = :key LIMIT 1"),
                {"key": ckey},
            )
            existing_id = found.scalar_one_or_none()
            if existing_id:
                key_to_id[ckey] = str(existing_id)
            else:
                next_num += 1
                cid = f"HS-C-{next_num:03d}"
                headline = _resume_headline(normalized) or None
                await conn.execute(
                    text(
                        """
                        INSERT INTO candidates (id, candidate_key, display_name, headline, created_at)
                        VALUES (:id, :key, :name, :headline, NOW())
                        """
                    ),
                    {
                        "id": cid,
                        "key": ckey,
                        "name": str(row["name"] or normalized.get("name") or "Candidate"),
                        "headline": headline,
                    },
                )
                key_to_id[ckey] = cid
        cid = key_to_id[ckey]
        ver = key_version.get(ckey, 0) + 1
        key_version[ckey] = ver
        code = resume_code(cid, ver)
        headline = _resume_headline(normalized) or None
        await conn.execute(
            text(
                """
                UPDATE resumes
                SET candidate_id = :cid,
                    version_number = :ver,
                    resume_code = :code,
                    headline = COALESCE(headline, :headline)
                WHERE id = CAST(:rid AS uuid)
                """
            ),
            {"cid": cid, "ver": ver, "code": code, "headline": headline, "rid": row["id"]},
        )


async def _place_ids(conn, place: dict):
    keys = place_keys(place)
    country = keys["country_code"]
    state_code = keys["state_code"]
    city_code = keys["city_code"]
    if not country or not isinstance(place, dict):
        return None, None, None
    await conn.execute(
        text(
            """
            INSERT INTO countries (code, name, dial_code)
            VALUES (:code, :name, :dial)
            ON CONFLICT (code) DO NOTHING
            """
        ),
        {
            "code": country,
            "name": place.get("country") or country,
            "dial": dial_code(place.get("country")) or "",
        },
    )
    if state_code and place.get("state"):
        await conn.execute(
            text(
                """
                INSERT INTO states (code, country_code, name)
                VALUES (:code, :country, :name)
                ON CONFLICT (code) DO NOTHING
                """
            ),
            {"code": state_code, "country": country, "name": place["state"]},
        )
    if city_code and place.get("city"):
        await conn.execute(
            text(
                """
                INSERT INTO cities (code, state_code, country_code, name)
                VALUES (:code, :state_code, :country, :name)
                ON CONFLICT (code) DO NOTHING
                """
            ),
            {
                "code": city_code,
                "state_code": state_code,
                "country": country,
                "name": place["city"],
            },
        )
    return country, state_code, city_code


async def _backfill_filters(conn) -> None:
    """Copy domain, year bounds, phone codes, and places onto rows already saved."""
    jobs = await conn.execute(text("SELECT id, yoe, domain, location, raw_payload FROM jds"))
    for row in jobs.mappings():
        payload = dict(row["raw_payload"]) if isinstance(row["raw_payload"], dict) else {}
        requirements = payload.get("embeddable_requirements") or []
        requirement_text = " ".join(str(item) for item in requirements) if isinstance(requirements, list) else ""
        domain = canonical_domain(row["domain"] or payload.get("domain")) or infer_domain(
            f"{payload.get('title') or ''} {payload.get('jobCategory') or ''} {requirement_text}"
        )
        low, high = experience_bounds(row["yoe"])
        if low is None:
            low = payload.get("minYears") if isinstance(payload.get("minYears"), int) else None
        if high is None:
            high = payload.get("maxYears") if isinstance(payload.get("maxYears"), int) else None
        place = nest_location(payload.get("place") or payload.get("location") or row["location"])
        country, state_code, city_code = await _place_ids(conn, place)
        label = place_label(place) or row["location"]
        payload["place"] = place
        payload["minYears"] = low
        payload["maxYears"] = high
        if label:
            payload["location"] = label
        await conn.execute(
            text(
                """
                UPDATE jds
                SET domain = :domain,
                    min_experience = :min_experience,
                    max_experience = :max_experience,
                    location = :location,
                    country_code = :country,
                    state_code = :state_code,
                    city_code = :city_code,
                    raw_payload = CAST(:raw AS jsonb)
                WHERE id = :id
                """
            ),
            {
                "id": row["id"],
                "domain": domain,
                "min_experience": low,
                "max_experience": high,
                "location": label,
                "country": country,
                "state_code": state_code,
                "city_code": city_code,
                "raw": json.dumps(payload),
            },
        )

    resumes = await conn.execute(text("SELECT id, raw_parsed FROM resumes"))
    for row in resumes.mappings():
        parsed = row["raw_parsed"] if isinstance(row["raw_parsed"], dict) else {}
        reshaped = reshape_saved_resume(parsed)
        experience = reshaped.get("experience") if isinstance(reshaped.get("experience"), list) else []
        skills = reshaped.get("skills") if isinstance(reshaped.get("skills"), list) else []
        roles = " ".join(str((job or {}).get("role") or "") for job in experience if isinstance(job, dict))
        domain = canonical_domain(parsed.get("domain")) or infer_domain(
            f"{roles} {' '.join(str(skill) for skill in skills)}"
        )
        apply_experience_duration_fields(reshaped, experience=experience)
        years = reshaped.get("years_experience")
        exp_mo = reshaped.get("experience_months") or 0
        total_mo = reshaped.get("experience_total_months")
        if years is None:
            years = years_from_experience(experience)
        if total_mo is None and years is not None:
            total_mo = int(years) * 12 + int(exp_mo or 0)
        await conn.execute(
            text(
                """
                UPDATE resumes
                SET domain = :domain,
                    years_experience = :years,
                    experience_months = :experience_months,
                    experience_total_months = :experience_total_months,
                    raw_parsed = CAST(:raw AS jsonb)
                WHERE id = :id
                """
            ),
            {
                "id": row["id"],
                "domain": domain,
                "years": years,
                "experience_months": exp_mo or 0,
                "experience_total_months": total_mo,
                "raw": json.dumps(reshaped),
            },
        )

    profiles = await conn.execute(
        text("SELECT id, phone, location, experience, profile_json FROM candidate_profiles")
    )
    for row in profiles.mappings():
        profile = row["profile_json"] if isinstance(row["profile_json"], dict) else {}
        reshaped = reshape_saved_resume(profile or {"experience": row["experience"], "location": row["location"], "phone": row["phone"]})
        contact = reshaped.get("contact") if isinstance(reshaped.get("contact"), dict) else {}
        place = contact.get("location") if isinstance(contact.get("location"), dict) else nest_location(row["location"])
        country, state_code, city_code = await _place_ids(conn, place)
        experience = reshaped.get("experience") if isinstance(reshaped.get("experience"), list) else []
        skills = reshaped.get("skills") if isinstance(reshaped.get("skills"), list) else []
        roles = " ".join(str((job or {}).get("role") or "") for job in experience if isinstance(job, dict))
        domain = canonical_domain(profile.get("domain")) or infer_domain(
            f"{roles} {' '.join(str(skill) for skill in skills)}"
        )
        apply_experience_duration_fields(reshaped, experience=experience)
        years = reshaped.get("years_experience")
        exp_mo = reshaped.get("experience_months") or 0
        total_mo = reshaped.get("experience_total_months")
        if years is None:
            years = years_from_experience(experience)
        if total_mo is None and years is not None:
            total_mo = int(years) * 12 + int(exp_mo or 0)
        await conn.execute(
            text(
                """
                UPDATE candidate_profiles
                SET domain = :domain,
                    years_experience = :years,
                    experience_months = :experience_months,
                    experience_total_months = :experience_total_months,
                    phone = :phone,
                    location = :location,
                    country_code = :country,
                    state_code = :state_code,
                    city_code = :city_code,
                    experience = CAST(:experience AS jsonb),
                    education = CAST(:education AS jsonb),
                    profile_json = CAST(:profile AS jsonb)
                WHERE id = :id
                """
            ),
            {
                "id": row["id"],
                "domain": domain,
                "years": years,
                "experience_months": exp_mo or 0,
                "experience_total_months": total_mo,
                "phone": contact.get("phone") or row["phone"],
                "location": place_label(place) or row["location"],
                "country": country,
                "state_code": state_code,
                "city_code": city_code,
                "experience": json.dumps(experience),
                "education": json.dumps(reshaped.get("education") or []),
                "profile": json.dumps(reshaped),
            },
        )


async def _backfill_scoring_versions(conn) -> None:
    """Point scoring pointers at the newest version when unset."""
    await conn.execute(
        text(
            """
            UPDATE candidates c
            SET scoring_resume_id = sub.id
            FROM (
                SELECT DISTINCT ON (candidate_id) id, candidate_id
                FROM resumes
                WHERE candidate_id IS NOT NULL
                ORDER BY candidate_id, version_number ASC, created_at ASC
            ) sub
            WHERE c.id = sub.candidate_id
              AND c.scoring_resume_id IS NULL
            """
        )
    )
    await conn.execute(
        text(
            """
            UPDATE roles r
            SET scoring_jd_id = sub.id
            FROM (
                SELECT DISTINCT ON (role_id) id, role_id
                FROM jds
                WHERE role_id IS NOT NULL
                ORDER BY role_id, version_number ASC, created_at ASC
            ) sub
            WHERE r.id = sub.role_id
              AND r.scoring_jd_id IS NULL
            """
        )
    )
