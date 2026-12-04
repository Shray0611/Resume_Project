"""Persist vector-threshold matches from a resume version to JD versions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import JD, JdResumeMatch, Resume, ResumeJdMatch
from services.matching_engine import calculate_match, rank_jds_for_candidate


async def _shortlist_map(db: AsyncSession, resume_id: UUID | str) -> Dict[str, bool]:
    result = await db.execute(select(ResumeJdMatch).where(ResumeJdMatch.resume_id == resume_id))
    return {str(row.jd_id): bool(row.shortlisted) for row in result.scalars().all()}


async def rematch_jobs_for_resume(
    db: AsyncSession,
    resume_id: UUID | str,
    *,
    min_similarity_pct: float,
) -> Dict[str, Any]:
    """Replace saved role matches. Keeps shortlist flags. Drops LLM scores."""
    resume = await db.get(Resume, resume_id)
    if not resume:
        raise ValueError(f"Resume with id '{resume_id}' not found.")

    bar = max(0.0, min(100.0, float(min_similarity_pct)))
    ranking = await rank_jds_for_candidate(resume_id, db)
    kept_shortlist = await _shortlist_map(db, resume_id)
    passing = [
        row
        for row in ranking.get("rankings") or []
        if float(row.get("similarity_percentage") or 0) + 1e-9 >= bar
    ]

    await db.execute(delete(ResumeJdMatch).where(ResumeJdMatch.resume_id == resume_id))
    now = datetime.now(timezone.utc)
    for row in passing:
        jd_id = row["jd_id"]
        match = ResumeJdMatch(
            resume_id=resume_id,
            jd_id=jd_id,
            candidate_id=resume.candidate_id,
            similarity_percentage=float(row["similarity_percentage"]),
            rank=int(row.get("rank") or 0),
            shortlisted=kept_shortlist.get(str(jd_id), False),
            created_at=now,
            updated_at=now,
        )
        db.add(match)

    resume.match_similarity_bar = int(round(bar))
    await db.commit()
    return await list_jobs_for_resume(db, resume_id)


async def list_jobs_for_resume(db: AsyncSession, resume_id: UUID | str) -> Dict[str, Any]:
    resume = await db.get(Resume, resume_id)
    if not resume:
        raise ValueError(f"Resume with id '{resume_id}' not found.")

    result = await db.execute(
        select(ResumeJdMatch, JD)
        .join(JD, JD.id == ResumeJdMatch.jd_id)
        .where(ResumeJdMatch.resume_id == resume_id)
        .order_by(ResumeJdMatch.rank.asc())
    )
    other_res = await db.execute(
        select(JdResumeMatch).where(
            JdResumeMatch.resume_id == resume_id,
            JdResumeMatch.shortlisted.is_(True),
        )
    )
    shortlisted_from_role = {str(row.jd_id): row for row in other_res.scalars().all()}

    matches: List[Dict[str, Any]] = []
    for match, jd in result.all():
        data = match.to_dict()
        data["jobTitle"] = jd.title
        data["company"] = jd.company
        data["jdCode"] = jd.jd_code
        data["roleId"] = jd.role_id
        data["domain"] = jd.domain
        other = shortlisted_from_role.get(str(match.jd_id))
        native = bool(data.get("shortlisted"))
        if other and native:
            data["shortlistOrigin"] = "both"
            data["crossMatchId"] = str(other.id)
        elif other:
            data["shortlisted"] = True
            data["shortlistOrigin"] = "role"
            data["crossMatchId"] = str(other.id)
        elif native:
            data["shortlistOrigin"] = "candidate"
        matches.append(data)

    in_results = {m["jdId"] for m in matches}
    cross_res = await db.execute(
        select(JdResumeMatch, JD)
        .join(JD, JD.id == JdResumeMatch.jd_id)
        .where(JdResumeMatch.resume_id == resume_id, JdResumeMatch.shortlisted.is_(True))
        .order_by(JdResumeMatch.updated_at.desc())
    )
    cross_shortlist: List[Dict[str, Any]] = []
    for match, jd in cross_res.all():
        if str(match.jd_id) in in_results:
            continue
        data = match.to_dict()
        data["jobTitle"] = jd.title
        data["company"] = jd.company
        data["jdCode"] = jd.jd_code
        data["roleId"] = jd.role_id
        data["domain"] = jd.domain
        data["llmScore"] = None
        data["llmBreakdown"] = None
        cross_shortlist.append(data)

    return {
        "resume_id": str(resume.id),
        "candidate_name": resume.name,
        "candidate_id": resume.candidate_id,
        "resume_code": resume.resume_code,
        "match_similarity_bar": getattr(resume, "match_similarity_bar", None) or 50,
        "count": len(matches),
        "shortlisted_count": sum(1 for m in matches if m.get("shortlisted")) + len(cross_shortlist),
        "matches": matches,
        "cross_shortlist": cross_shortlist,
    }


async def set_resume_job_shortlisted(
    db: AsyncSession,
    match_id: UUID | str,
    *,
    shortlisted: bool,
) -> Dict[str, Any]:
    match = await db.get(ResumeJdMatch, match_id)
    if not match:
        raise ValueError("Match not found.")
    match.shortlisted = shortlisted
    match.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(match)
    return match.to_dict()


async def save_resume_job_llm(db: AsyncSession, match_id: UUID | str) -> Dict[str, Any]:
    match = await db.get(ResumeJdMatch, match_id)
    if not match:
        raise ValueError("Match not found.")
    resume = await db.get(Resume, match.resume_id)
    bar = (getattr(resume, "match_similarity_bar", None) or 50) / 100.0
    result = await calculate_match(
        jd_id=match.jd_id,
        resume_id=match.resume_id,
        db=db,
        min_similarity=bar,
        perspective="role_for_candidate",
    )
    now = datetime.now(timezone.utc)
    score = result.get("final_score")
    match.llm_score = float(score) if score is not None else None
    match.llm_breakdown = result
    match.llm_scored_at = now
    match.updated_at = now
    await db.commit()
    await db.refresh(match)
    payload = match.to_dict()
    payload["llmBreakdown"] = result
    return payload
