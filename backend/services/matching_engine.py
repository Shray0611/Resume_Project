"""
services/matching_engine.py
───────────────────────────
Two-stage match. No skill dictionary.

Rules
1. Retrieve. For each job requirement, pgvector returns the closest resume
   sections by cosine similarity. A wide set is kept, because the section
   that names a tool can sit just outside a short neighbor list. A section
   below the retrieval floor never reaches the reranker.
2. Rerank. A cross-encoder reads the requirement and each remaining section
   together. Sections are scored in small batches, because one large batch of
   long resume text is slower on CPU. Extra readings stop once a section is
   already a clear match. Skill lists are phrased as claims first, because a
   bare comma-separated list is invisible to the model. The section with the
   highest probability is the evidence. That probability is the requirement
   score. Cosine similarity does not change it.
3. Aggregate. The match percentage is the weighted average of those
   probabilities, expressed as 0–100. Nothing is stretched.
4. Bar. A requirement is matched, and a candidate passes, at or above
   min_similarity. The default bar is 75%. Callers can lower it to 50%
   or raise it to 95%.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Sequence
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import CandidateProfile, JD, JDRequirement, Resume
from services.reranker import get_reranker


# Sections farther than this are not worth reranking. This is not the pass bar.
RETRIEVAL_MIN_SIMILARITY = 0.30
# Skill groups are short, so the section that actually names a tool can sit
# outside a small neighbor list. Rerank a wide set and let the model choose.
TOP_K_CHUNKS = 32

DEFAULT_MIN_SIMILARITY = 0.75
MIN_SIMILARITY_LOW = 0.50
MIN_SIMILARITY_HIGH = 0.95


def clamp_min_similarity(value: float | None) -> float:
    """Keep the pass bar inside 50%–95%. Missing values use 75%."""
    if value is None:
        return DEFAULT_MIN_SIMILARITY
    numeric = float(value)
    if numeric < MIN_SIMILARITY_LOW:
        return MIN_SIMILARITY_LOW
    if numeric > MIN_SIMILARITY_HIGH:
        return MIN_SIMILARITY_HIGH
    return numeric


def cosine_similarity(distance: float) -> float:
    return max(0.0, 1.0 - float(distance))


def shortlist_chunks(candidates: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Sections close enough, by cosine, to be read by the reranker."""
    shortlist: List[Dict[str, Any]] = []
    for row in candidates:
        similarity = cosine_similarity(row.get("distance", 1.0))
        if similarity >= RETRIEVAL_MIN_SIMILARITY:
            shortlist.append(row)
    return shortlist


def score_shortlist(
    shortlist: Sequence[Dict[str, Any]],
    probabilities: Sequence[float],
    min_similarity: float,
) -> Dict[str, Any]:
    """
    The reranker picks the winning section.

    probabilities line up with shortlist. The highest one is the requirement
    score. A high cosine similarity cannot raise a low reranker score.
    """
    bar = clamp_min_similarity(min_similarity)

    if not shortlist:
        return {
            "raw_similarity": 0.0,
            "similarity_score": 0.0,
            "rerank_score": 0.0,
            "cosine_distance": 1.0,
            "best_chunk_text": "No resume section was close enough to score",
            "best_chunk_type": None,
            "matched": False,
            "evidence": (
                "No resume section cleared the retrieval floor, so the reranker was not used."
            ),
        }

    if len(probabilities) != len(shortlist):
        raise ValueError(
            f"Expected {len(shortlist)} reranker scores, received {len(probabilities)}."
        )

    best_index = max(range(len(probabilities)), key=lambda index: float(probabilities[index]))
    best = shortlist[best_index]
    probability = round(float(probabilities[best_index]), 4)
    distance = float(best.get("distance", 1.0))
    retrieval = round(cosine_similarity(distance), 4)
    matched = probability + 1e-9 >= bar
    bar_pct = round(bar * 100)
    score_pct = round(probability * 100)
    chunk_type = best.get("chunk_type") or "section"

    if matched:
        evidence = (
            f"Reranker scored the {chunk_type} section at {score_pct}%, "
            f"which clears the {bar_pct}% bar."
        )
    else:
        evidence = (
            f"Reranker scored the closest {chunk_type} section at {score_pct}%, "
            f"under the {bar_pct}% bar."
        )

    return {
        "raw_similarity": retrieval,
        "similarity_score": probability,
        "rerank_score": probability,
        "cosine_distance": round(distance, 4),
        "best_chunk_text": best.get("chunk_text") or "",
        "best_chunk_type": best.get("chunk_type"),
        "matched": matched,
        "evidence": evidence,
    }


def summarize_match(
    requirement_scores: Sequence[Dict[str, Any]],
    min_similarity: float,
) -> Dict[str, Any]:
    """Weighted average of reranker probabilities. 0.75 probability is 75%."""
    bar = clamp_min_similarity(min_similarity)
    running = 0.0
    total_weight = 0.0
    for row in requirement_scores:
        weight = float(row.get("weight") if row.get("weight") is not None else 1.0)
        total_weight += weight
        running += float(row.get("similarity_score") or 0.0) * weight

    raw_average = (running / total_weight) if total_weight > 0 else 0.0
    match_percentage = round(raw_average * 100.0, 2)
    bar_percentage = round(bar * 100.0, 2)
    return {
        "raw_average": round(raw_average, 4),
        "match_percentage": match_percentage,
        "passed": match_percentage + 1e-9 >= bar_percentage,
        "matched_requirements": sum(1 for row in requirement_scores if row.get("matched")),
        "min_similarity": bar,
    }


def _empty_requirement(requirement: JDRequirement, reason: str) -> Dict[str, Any]:
    weight = float(requirement.weight if requirement.weight is not None else 1.0)
    return {
        "requirement_id": str(requirement.id),
        "requirement_text": requirement.text,
        "weight": weight,
        "best_chunk_text": reason,
        "best_chunk_type": None,
        "cosine_distance": 1.0,
        "raw_similarity": 0.0,
        "similarity_score": 0.0,
        "rerank_score": 0.0,
        "matched": False,
        "evidence": reason,
    }


async def _score_requirement_sections(
    requirement_text: str,
    shortlist: Sequence[Dict[str, Any]],
) -> List[float]:
    sections = [dict(row) for row in shortlist]

    def _run() -> List[float]:
        return get_reranker().score_sections(requirement_text, sections)

    return await asyncio.to_thread(_run)


async def calculate_match(
    jd_id: UUID | str,
    resume_id: UUID | str,
    db: AsyncSession,
    min_similarity: float | None = None,
) -> Dict[str, Any]:
    bar = clamp_min_similarity(min_similarity)

    jd_res = await db.execute(select(JD).where(JD.id == jd_id))
    jd = jd_res.scalar_one_or_none()
    if not jd:
        raise ValueError(f"Job Description with id '{jd_id}' not found.")

    resume_res = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = resume_res.scalar_one_or_none()
    if not resume:
        raise ValueError(f"Resume with id '{resume_id}' not found.")

    reqs_res = await db.execute(
        select(JDRequirement).where(JDRequirement.jd_id == jd_id)
    )
    requirements = reqs_res.scalars().all()

    profile_res = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.resume_id == resume_id,
            CandidateProfile.is_current.is_(True),
        )
    )
    profile = profile_res.scalar_one_or_none()
    identity = {
        "jd_id": str(jd_id),
        "resume_id": str(resume_id),
        "profile_id": str(profile.id) if profile else None,
        "candidate_name": (profile.full_name if profile else resume.name),
        "candidate_email": (profile.email if profile else None),
        "job_title": jd.title,
        "company": jd.company,
        "min_similarity": bar,
    }

    if not requirements:
        return {
            **identity,
            "raw_average": 0.0,
            "match_percentage": 0.0,
            "passed": False,
            "total_requirements": 0,
            "matched_requirements": 0,
            "matches": [],
            "message": "No embeddable requirements found for this Job Description.",
        }

    matches_breakdown: List[Dict[str, Any]] = []

    for req in requirements:
        weight = float(req.weight if req.weight is not None else 1.0)

        if req.embedding is None:
            matches_breakdown.append(
                _empty_requirement(req, "No requirement embedding available")
            )
            continue

        query = text(
            """
            SELECT
                id,
                chunk_type,
                chunk_text,
                (embedding <=> :req_embedding) AS distance
            FROM resume_chunks
            WHERE resume_id = :resume_id AND embedding IS NOT NULL
            ORDER BY embedding <=> :req_embedding ASC
            LIMIT :top_k;
            """
        )
        emb_str = f"[{','.join(str(float(x)) for x in req.embedding)}]"
        best_res = await db.execute(
            query,
            {
                "resume_id": str(resume_id),
                "req_embedding": emb_str,
                "top_k": TOP_K_CHUNKS,
            },
        )
        candidates = [dict(row) for row in best_res.mappings().all()]
        shortlist = shortlist_chunks(candidates)
        if shortlist:
            probabilities = await _score_requirement_sections(req.text, shortlist)
        else:
            probabilities = []
        scored = score_shortlist(shortlist, probabilities, bar)
        matches_breakdown.append({
            "requirement_id": str(req.id),
            "requirement_text": req.text,
            "weight": weight,
            **scored,
        })

    summary = summarize_match(matches_breakdown, bar)
    return {
        **identity,
        **summary,
        "total_requirements": len(requirements),
        "matches": matches_breakdown,
    }


async def rank_candidates_for_jd(
    jd_id: UUID | str,
    db: AsyncSession,
    min_similarity: float | None = None,
) -> Dict[str, Any]:
    """Score every saved resume against one Job Description."""
    bar = clamp_min_similarity(min_similarity)
    jd_res = await db.execute(select(JD).where(JD.id == jd_id))
    jd = jd_res.scalar_one_or_none()
    if not jd:
        raise ValueError(f"Job Description with id '{jd_id}' not found.")

    resumes = (await db.execute(select(Resume).order_by(Resume.created_at.desc()))).scalars().all()
    rankings: List[Dict[str, Any]] = []
    for resume in resumes:
        result = await calculate_match(
            jd_id=jd.id,
            resume_id=resume.id,
            db=db,
            min_similarity=bar,
        )
        rankings.append(result)

    rankings.sort(key=lambda row: row.get("match_percentage", 0.0), reverse=True)
    for idx, row in enumerate(rankings, start=1):
        row["rank"] = idx

    return {
        "jd_id": str(jd.id),
        "job_title": jd.title,
        "company": jd.company,
        "min_similarity": bar,
        "candidates_evaluated": len(rankings),
        "passed_count": sum(1 for row in rankings if row.get("passed")),
        "rankings": rankings,
    }


async def rank_jds_for_candidate(
    resume_id: UUID | str,
    db: AsyncSession,
    min_similarity: float | None = None,
) -> Dict[str, Any]:
    """Score every saved Job Description against one candidate."""
    bar = clamp_min_similarity(min_similarity)
    resume_res = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = resume_res.scalar_one_or_none()
    if not resume:
        raise ValueError(f"Resume with id '{resume_id}' not found.")

    profile_res = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.resume_id == resume_id,
            CandidateProfile.is_current.is_(True),
        )
    )
    profile = profile_res.scalar_one_or_none()
    jds = (await db.execute(select(JD).order_by(JD.created_at.desc()))).scalars().all()
    rankings: List[Dict[str, Any]] = []
    for jd in jds:
        result = await calculate_match(
            jd_id=jd.id,
            resume_id=resume.id,
            db=db,
            min_similarity=bar,
        )
        rankings.append(result)

    rankings.sort(key=lambda row: row.get("match_percentage", 0.0), reverse=True)
    for idx, row in enumerate(rankings, start=1):
        row["rank"] = idx

    return {
        "resume_id": str(resume.id),
        "candidate_name": profile.full_name if profile else resume.name,
        "candidate_email": profile.email if profile else None,
        "min_similarity": bar,
        "jobs_evaluated": len(rankings),
        "passed_count": sum(1 for row in rankings if row.get("passed")),
        "rankings": rankings,
    }
