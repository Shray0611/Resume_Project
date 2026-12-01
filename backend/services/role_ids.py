"""Human-readable role and JD version identifiers (HS-001, HS-001-01)."""

import re

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

ROLE_ID_PATTERN = re.compile(r"^HS-\d{3}$")


def jd_code(role_id: str, version_number: int) -> str:
    return f"{role_id}-{version_number:02d}"


def normalize_role_id(value: str) -> str:
    raw = (value or "").strip().upper()
    match = re.match(r"^HS-(\d+)$", raw)
    if match:
        return f"HS-{int(match.group(1)):03d}"
    if raw and not raw.startswith("HS-"):
        digits = re.sub(r"\D", "", raw)
        if digits:
            return f"HS-{int(digits):03d}"
    return raw


def is_valid_role_id(value: str) -> bool:
    return bool(ROLE_ID_PATTERN.match((value or "").strip().upper()))


async def role_id_exists(db: AsyncSession, role_id: str) -> bool:
    row = await db.execute(
        text("SELECT 1 FROM roles WHERE id = :id LIMIT 1"),
        {"id": role_id},
    )
    return row.scalar() is not None


async def next_role_id(db: AsyncSession) -> str:
    result = await db.execute(
        text(
            """
            SELECT COALESCE(
                MAX(
                    CAST(NULLIF(regexp_replace(id, '^HS-', ''), '') AS INTEGER)
                ),
                0
            ) + 1
            FROM roles
            WHERE id ~ '^HS-[0-9]+$'
            """
        )
    )
    n = int(result.scalar_one())
    return f"HS-{n:03d}"


async def next_version_number(db: AsyncSession, role_id: str) -> int:
    result = await db.execute(
        text("SELECT COALESCE(MAX(version_number), 0) + 1 FROM jds WHERE role_id = :rid"),
        {"rid": role_id},
    )
    return int(result.scalar_one())