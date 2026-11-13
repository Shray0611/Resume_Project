"""
services/matching_engine.py
───────────────────────────
Phase 4: Core Matching Engine.

Calculates candidate match percentage against a Job Description by:
1. Evaluating each JD requirement individually using pgvector cosine distance (<=>).
2. Finding the single best matching sentence in the candidate's resume_chunks.
3. Converting distance to similarity (1 - distance).
4. Computing weighted raw average.
5. Rescaling to 0-100% curve:
   - 0.45 raw score = 0%
   - 0.80 raw score = 100%
   - Capped between 0.0% and 100.0%
6. Returning match percentage, pass/fail status (>= 50%), and requirement breakdown.
"""

from typing import Dict, Any, List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from db.models import JD, JDRequirement, Resume, ResumeChunk


async def calculate_match(
    jd_id: UUID | str,
    resume_id: UUID | str,
    db: AsyncSession,
) -> Dict[str, Any]:
    """
    Executes the Phase 4 Core Matching algorithm for a candidate resume
    against a Job Description.
    """
    # ── 1. Fetch JD and candidate resume ──────────────────────
    jd_res = await db.execute(select(JD).where(JD.id == jd_id))
    jd = jd_res.scalar_one_or_none()
    if not jd:
        raise ValueError(f"Job Description with id '{jd_id}' not found.")

    resume_res = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = resume_res.scalar_one_or_none()
    if not resume:
        raise ValueError(f"Resume with id '{resume_id}' not found.")

    # Fetch all requirements for this JD
    reqs_res = await db.execute(
        select(JDRequirement).where(JDRequirement.jd_id == jd_id)
    )
    requirements = reqs_res.scalars().all()

    if not requirements:
        return {
            "jd_id": str(jd_id),
            "resume_id": str(resume_id),
            "candidate_name": resume.name,
            "job_title": jd.title,
            "company": jd.company,
            "raw_average": 0.0,
            "match_percentage": 0.0,
            "passed": False,
            "total_requirements": 0,
            "matches": [],
            "message": "No embeddable requirements found for this Job Description.",
        }

    # ── 2. For EVERY requirement, find the best matching chunk ─
    # Cosine distance operator in pgvector is <=>
    # distance = 0 means exact match, 2 means opposite.
    # similarity = 1 - distance.
    running_total = 0.0
    total_weights = 0.0
    matches_breakdown: List[Dict[str, Any]] = []

    for req in requirements:
        weight = float(req.weight if req.weight is not None else 1.0)
        total_weights += weight

        if req.embedding is None:
            # If requirement vector is missing, score is 0
            matches_breakdown.append({
                "requirement_id": str(req.id),
                "requirement_text": req.text,
                "weight": weight,
                "best_chunk_text": "No requirement embedding available",
                "best_chunk_type": None,
                "cosine_distance": 1.0,
                "similarity_score": 0.0,
            })
            continue

        # Cosine distance search using pgvector operator <=>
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
            LIMIT 1;
            """
        )

        # Convert embedding to pgvector string format '[0.1, 0.2, ...]'
        emb_str = f"[{','.join(str(float(x)) for x in req.embedding)}]"

        best_res = await db.execute(
            query,
            {"resume_id": str(resume_id), "req_embedding": emb_str},
        )
        best_row = best_res.mappings().first()

        if best_row is not None:
            distance = float(best_row["distance"])
            similarity_score = max(0.0, 1.0 - distance)
            best_chunk_text = best_row["chunk_text"]
            best_chunk_type = best_row["chunk_type"]
        else:
            distance = 1.0
            similarity_score = 0.0
            best_chunk_text = "No candidate resume chunks available"
            best_chunk_type = None

        running_total += similarity_score * weight

        matches_breakdown.append({
            "requirement_id": str(req.id),
            "requirement_text": req.text,
            "weight": weight,
            "best_chunk_text": best_chunk_text,
            "best_chunk_type": best_chunk_type,
            "cosine_distance": round(distance, 4),
            "similarity_score": round(similarity_score, 4),
        })

    # ── 6. Calculate Raw Average ─────────────────────────────
    raw_average = (running_total / total_weights) if total_weights > 0 else 0.0

    # ── 7. Rescale Raw Average to 0-100% curve ───────────────
    # Curve assumption: 0.45 raw score = 0%, 0.80 raw score = 100%
    # Linear rescaling: ((raw_average - 0.45) / (0.80 - 0.45)) * 100
    if raw_average <= 0.45:
        match_percentage = 0.0
    elif raw_average >= 0.80:
        match_percentage = 100.0
    else:
        scaled = ((raw_average - 0.45) / (0.80 - 0.45)) * 100.0
        match_percentage = round(min(max(scaled, 0.0), 100.0), 2)

    # ── 8. Return final results ──────────────────────────────
    passed = bool(match_percentage >= 50.0)

    return {
        "jd_id": str(jd_id),
        "resume_id": str(resume_id),
        "candidate_name": resume.name,
        "job_title": jd.title,
        "company": jd.company,
        "raw_average": round(raw_average, 4),
        "match_percentage": match_percentage,
        "passed": passed,
        "total_requirements": len(requirements),
        "matches": matches_breakdown,
    }

