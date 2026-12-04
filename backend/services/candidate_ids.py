"""Human-readable candidate and resume version ids (HS-C-001, HS-C-001-01)."""

import re

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

CANDIDATE_ID_PATTERN = re.compile(r"^HS-C-\d{3}$")


def resume_code(candidate_id: str, version_number: int) -> str:
    return f"{candidate_id}-{version_number:02d}"


def normalize_candidate_id(value: str) -> str:
    raw = (value or "").strip().upper()
    match = re.match(r"^HS-C-(\d+)$", raw)
    if match:
        return f"HS-C-{int(match.group(1)):03d}"
    if raw and not raw.startswith("HS-C-"):
        digits = re.sub(r"\D", "", raw)
        if digits:
            return f"HS-C-{int(digits):03d}"
    return raw


def is_valid_candidate_id(value: str) -> bool:
    return bool(CANDIDATE_ID_PATTERN.match((value or "").strip().upper()))


async def candidate_id_exists(db: AsyncSession, candidate_id: str) -> bool:
    row = await db.execute(
        text("SELECT 1 FROM candidates WHERE id = :id LIMIT 1"),
        {"id": candidate_id},
    )
    return row.scalar() is not None


async def next_candidate_id(db: AsyncSession) -> str:
    result = await db.execute(
        text(
            """
            SELECT COALESCE(
                MAX(
                    CAST(NULLIF(regexp_replace(id, '^HS-C-', ''), '') AS INTEGER)
                ),
                0
            ) + 1
            FROM candidates
            WHERE id ~ '^HS-C-[0-9]+$'
            """
        )
    )
    n = int(result.scalar_one())
    return f"HS-C-{n:03d}"


async def next_resume_version(db: AsyncSession, candidate_id: str) -> int:
    result = await db.execute(
        text(
            "SELECT COALESCE(MAX(version_number), 0) + 1 FROM resumes WHERE candidate_id = :cid"
        ),
        {"cid": candidate_id},
    )
    return int(result.scalar_one())


async def resume_version_exists(
    db: AsyncSession,
    candidate_id: str,
    version_number: int,
) -> bool:
    row = await db.execute(
        text(
            """
            SELECT 1 FROM resumes
            WHERE candidate_id = :cid AND version_number = :ver
            LIMIT 1
            """
        ),
        {"cid": candidate_id, "ver": int(version_number)},
    )
    return row.scalar() is not None