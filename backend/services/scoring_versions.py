"""Resolve which resume/JD version is used for library ranking and matching."""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Candidate, JD, Resume, Role


def _default_resume(versions: List[Resume]) -> Optional[Resume]:
    """Lowest version number (v1), or next lowest if v1 was removed."""
    if not versions:
        return None
    return min(versions, key=lambda r: (r.version_number or 999_999, r.created_at or r.id))


def build_scoring_resume_id_map(
    candidates: Iterable[Candidate],
    resumes_by_candidate: Dict[str, List[Resume]],
) -> Dict[str, UUID]:
    """Resolve scoring resume per candidate from rows already in memory."""
    out: Dict[str, UUID] = {}
    for candidate in candidates:
        preferred = candidate.scoring_resume_id
        versions = resumes_by_candidate.get(candidate.id, [])
        if preferred and any(v.id == preferred for v in versions):
            out[candidate.id] = preferred
            continue
        default = _default_resume(versions)
        if default:
            out[candidate.id] = default.id
    return out


def _default_jd(versions: list[JD]) -> Optional[JD]:
    if not versions:
        return None
    return min(versions, key=lambda j: (j.version_number or 999_999, j.created_at or j.id))


async def scoring_resume_id_by_candidate(db: AsyncSession) -> Dict[str, UUID]:
    """Map HS-C id -> resume UUID used when ranking against a job."""
    candidates = (await db.execute(select(Candidate))).scalars().all()
    resumes = (await db.execute(select(Resume).where(Resume.candidate_id.is_not(None)))).scalars().all()
    by_candidate: Dict[str, List[Resume]] = {}
    for resume in resumes:
        if resume.candidate_id:
            by_candidate.setdefault(resume.candidate_id, []).append(resume)
    return build_scoring_resume_id_map(candidates, by_candidate)


async def scoring_jd_id_by_role(db: AsyncSession) -> Dict[str, UUID]:
    """Map HS-### id -> JD UUID used when ranking jobs for a resume."""
    roles = (await db.execute(select(Role))).scalars().all()
    jds = (await db.execute(select(JD).where(JD.role_id.is_not(None)))).scalars().all()
    by_role: Dict[str, list[JD]] = {}
    for jd in jds:
        if jd.role_id:
            by_role.setdefault(jd.role_id, []).append(jd)

    out: Dict[str, UUID] = {}
    for role in roles:
        preferred = role.scoring_jd_id
        versions = by_role.get(role.id, [])
        if preferred and any(j.id == preferred for j in versions):
            out[role.id] = preferred
            continue
        default = _default_jd(versions)
        if default:
            out[role.id] = default.id
    return out


async def reassign_scoring_after_resume_delete(
    db: AsyncSession,
    candidate_id: str,
    deleted_resume_id: UUID,
) -> None:
    candidate = await db.get(Candidate, candidate_id)
    if not candidate or candidate.scoring_resume_id != deleted_resume_id:
        return
    result = await db.execute(
        select(Resume).where(Resume.candidate_id == candidate_id, Resume.id != deleted_resume_id)
    )
    remaining = list(result.scalars().all())
    candidate.scoring_resume_id = _default_resume(remaining).id if remaining else None


async def reassign_scoring_after_jd_delete(
    db: AsyncSession,
    role_id: str,
    deleted_jd_id: UUID,
) -> None:
    role = await db.get(Role, role_id)
    if not role or role.scoring_jd_id != deleted_jd_id:
        return
    result = await db.execute(select(JD).where(JD.role_id == role_id, JD.id != deleted_jd_id))
    remaining = list(result.scalars().all())
    role.scoring_jd_id = _default_jd(remaining).id if remaining else None