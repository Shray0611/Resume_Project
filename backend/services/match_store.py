"""Persist vector-threshold matches between a JD version and resume versions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import JdResumeMatch, JD, Resume, ResumeJdMatch
from services.matching_engine import calculate_match, rank_candidates_for_jd


async def _shortlist_map(db: AsyncSession, jd_id: UUID | str) -> Dict[str, bool]:
    result = await db.execute(select(JdResumeMatch).where(JdResumeMatch.jd_id == jd_id))
    return {str(row.resume_id): bool(row.shortlisted) for row in result.scalars().all()}


async def rematch_persisted_matches(
    db: AsyncSession,
    jd_id: UUID | str,
    *,
    min_similarity_pct: float,
) -> Dict[str, Any]:
    """Recompute rankings, replace saved rows, keep shortlist flags for survivors."""
    jd = await db.get(JD, jd_id)
    if not jd:
        raise ValueError(f"Job Description with id '{jd_id}' not found.")

    bar = max(0.0, min(100.0, float(min_similarity_pct)))
    ranking = await rank_candidates_for_jd(jd_id, db)
    kept_shortlist = await _shortlist_map(db, jd_id)

    passing = [
        row
        for row in ranking.get("rankings") or []
        if float(row.get("similarity_percentage") or 0) + 1e-9 >= bar
    ]

    await db.execute(delete(JdResumeMatch).where(JdResumeMatch.jd_id == jd_id))

    now = datetime.now(timezone.utc)
    for row in passing:
        resume_id = row["resume_id"]
        resume = await db.get(Resume, resume_id)
        match = JdResumeMatch(
            jd_id=jd_id,
            resume_id=resume_id,
            candidate_id=resume.candidate_id if resume else row.get("candidate_id"),
            similarity_percentage=float(row["similarity_percentage"]),
            rank=int(row.get("rank") or 0),
            shortlisted=kept_shortlist.get(str(resume_id), False),
            created_at=now,
            updated_at=now,
        )
        db.add(match)

    jd.match_similarity_bar = int(round(bar))
    await db.commit()

    return await list_persisted_matches(db, jd_id)


async def list_persisted_matches(db: AsyncSession, jd_id: UUID | str) -> Dict[str, Any]:
    jd = await db.get(JD, jd_id)
    if not jd:
        raise ValueError(f"Job Description with id '{jd_id}' not found.")

    result = await db.execute(
        select(JdResumeMatch, Resume)
        .join(Resume, Resume.id == JdResumeMatch.resume_id)
        .where(JdResumeMatch.jd_id == jd_id)
        .order_by(JdResumeMatch.rank.asc())
    )
    other_res = await db.execute(
        select(ResumeJdMatch).where(
            ResumeJdMatch.jd_id == jd_id,
            ResumeJdMatch.shortlisted.is_(True),
        )
    )
    shortlisted_from_candidate = {str(row.resume_id): row for row in other_res.scalars().all()}

    matches: List[Dict[str, Any]] = []
    for match, resume in result.all():
        data = match.to_dict()
        data["candidateName"] = resume.name
        data["resumeCode"] = resume.resume_code
        data["resumeVersion"] = resume.version_number
        data["domain"] = resume.domain
        data["yearsExperience"] = resume.years_experience
        other = shortlisted_from_candidate.get(str(match.resume_id))
        native = bool(data.get("shortlisted"))
        if other and native:
            data["shortlistOrigin"] = "both"
            data["crossMatchId"] = str(other.id)
        elif other:
            data["shortlisted"] = True
            data["shortlistOrigin"] = "candidate"
            data["crossMatchId"] = str(other.id)
        elif native:
            data["shortlistOrigin"] = "role"
        matches.append(data)

    in_results = {m["resumeId"] for m in matches}
    cross_res = await db.execute(
        select(ResumeJdMatch, Resume)
        .join(Resume, Resume.id == ResumeJdMatch.resume_id)
        .where(ResumeJdMatch.jd_id == jd_id, ResumeJdMatch.shortlisted.is_(True))
        .order_by(ResumeJdMatch.rank.asc())
    )
    cross_shortlist: List[Dict[str, Any]] = []
    for match, resume in cross_res.all():
        if str(match.resume_id) in in_results:
            continue
        data = match.to_dict()
        data["candidateName"] = resume.name
        data["resumeCode"] = resume.resume_code
        data["resumeVersion"] = resume.version_number
        data["domain"] = resume.domain
        data["yearsExperience"] = resume.years_experience
        data["llmScore"] = None
        data["llmBreakdown"] = None
        cross_shortlist.append(data)

    shortlisted_count = sum(1 for m in matches if m.get("shortlisted")) + len(cross_shortlist)
    return {
        "jd_id": str(jd.id),
        "job_title": jd.title,
        "company": jd.company,
        "jd_code": jd.jd_code,
        "role_id": jd.role_id,
        "match_similarity_bar": getattr(jd, "match_similarity_bar", None) or 50,
        "count": len(matches),
        "shortlisted_count": shortlisted_count,
        "matches": matches,
        "cross_shortlist": cross_shortlist,
    }


async def save_llm_scoring(db: AsyncSession, match_id: UUID | str) -> Dict[str, Any]:
    """Run LLM scoring for one saved match and store it on that row."""
    match = await db.get(JdResumeMatch, match_id)
    if not match:
        raise ValueError("Match not found.")

    jd = await db.get(JD, match.jd_id)
    bar = (getattr(jd, "match_similarity_bar", None) or 50) / 100.0
    result = await calculate_match(
        jd_id=match.jd_id,
        resume_id=match.resume_id,
        db=db,
        min_similarity=bar,
        perspective="candidate_for_role",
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


async def set_match_shortlisted(
    db: AsyncSession,
    match_id: UUID | str,
    *,
    shortlisted: bool,
) -> Dict[str, Any]:
    match = await db.get(JdResumeMatch, match_id)
    if not match:
        raise ValueError("Match not found.")
    match.shortlisted = shortlisted
    match.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(match)
    return match.to_dict()


async def list_shortlisted_for_resume(db: AsyncSession, resume_id: UUID | str) -> Dict[str, Any]:
    result = await db.execute(
        select(JdResumeMatch, JD)
        .join(JD, JD.id == JdResumeMatch.jd_id)
        .where(
            JdResumeMatch.resume_id == resume_id,
            JdResumeMatch.shortlisted.is_(True),
        )
        .order_by(JdResumeMatch.updated_at.desc())
    )
    items: List[Dict[str, Any]] = []
    for match, jd in result.all():
        items.append({
            **match.to_dict(),
            "jobTitle": jd.title,
            "company": jd.company,
            "jdCode": jd.jd_code,
            "roleId": jd.role_id,
            "domain": jd.domain,
        })
    resume = await db.get(Resume, resume_id)
    return {
        "resume_id": str(resume_id),
        "candidate_name": resume.name if resume else None,
        "count": len(items),
        "matches": items,
    }