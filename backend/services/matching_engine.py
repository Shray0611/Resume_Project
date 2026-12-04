"""
services/matching_engine.py
───────────────────────────
Retrieve, then score with one LLM call. No skill dictionary.

Rules
1. Retrieve. For each job requirement, pgvector returns the closest resume
   sections by cosine similarity. A section below the retrieval floor is not
   sent to the model.
2. Score. One Groq call reads the retrieved sections and scores every
   requirement and every green flag from 1 to 5. Cosine similarity does not
   change that score.
3. Aggregate. Requirements are averaged. With no green flags, that average is
   the final score. With green flags, the final score is the average of the
   two averages. The match percentage is that 1–5 score divided by 5.
4. Bar. A requirement is matched, and a candidate passes, at or above
   min_similarity. The default bar is 75%, which is 3.75 out of 5. Callers
   can lower it to 50% or raise it to 95%.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Sequence
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import CandidateProfile, JD, JDRequirement, Resume
from services.candidate_filters import (
    canonical_domain,
    domains_match,
    experience_rejection,
    infer_domain,
    job_requirement_total_months,
    resolve_experience_total_months,
)
from services.llm_match import (
    EVIDENCE_PACKET_LIMIT,
    EVIDENCE_PER_REQUIREMENT,
    apply_judgement,
    build_user_prompt,
    green_flag_texts,
    pack_evidence,
    request_judgement,
)
# Sections farther than this are not sent to the model. This is not the pass bar.
RETRIEVAL_MIN_SIMILARITY = 0.30
# Skill groups are short, so the section that actually names a tool can sit
# outside a small neighbor list. Retrieve a wide set, then send the closest
# few of each requirement to the model.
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


async def calculate_match(
    jd_id: UUID | str,
    resume_id: UUID | str,
    db: AsyncSession,
    min_similarity: float | None = None,
    perspective: str = "candidate_for_role",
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

    prepared: List[Dict[str, Any]] = []

    for req in requirements:
        weight = float(req.weight if req.weight is not None else 1.0)
        shortlist: List[Dict[str, Any]] = []
        if req.embedding is not None:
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
            shortlist = shortlist_chunks(candidates)[:EVIDENCE_PER_REQUIREMENT]
        prepared.append({
            "requirement_id": str(req.id),
            "text": req.text,
            "weight": weight,
            "evidence": shortlist,
        })

    flags = green_flag_texts(jd.suggested_flags)
    packet = pack_evidence(
        [row["evidence"] for row in prepared],
        per_limit=EVIDENCE_PER_REQUIREMENT,
        total_limit=EVIDENCE_PACKET_LIMIT,
    )
    if packet:
        user_prompt = build_user_prompt(prepared, flags, packet)

        def _judge() -> Dict[str, Any]:
            return request_judgement(user_prompt, perspective=perspective)

        model_json = await asyncio.to_thread(_judge)
    else:
        model_json = {}
    judged = apply_judgement(prepared, flags, packet, model_json, bar)

    return {
        **identity,
        "raw_average": judged["raw_average"],
        "match_percentage": judged["match_percentage"],
        "passed": judged["passed"],
        "requirements_average": judged["requirements_average"],
        "green_flags_average": judged["green_flags_average"],
        "final_score": judged["final_score"],
        "total_requirements": len(requirements),
        "matched_requirements": judged["matched_requirements"],
        "matches": judged["matches"],
        "green_flag_matches": judged["green_flag_matches"],
    }


def _current_profile(resume: Resume) -> CandidateProfile | None:
    profiles = list(resume.profiles or [])
    for profile in profiles:
        if profile.is_current:
            return profile
    return profiles[0] if profiles else None


def _resume_facts(resume: Resume) -> Dict[str, Any]:
    profile = _current_profile(resume)
    parsed = resume.raw_parsed if isinstance(resume.raw_parsed, dict) else {}
    profile_json = profile.profile_json if profile and isinstance(profile.profile_json, dict) else {}
    experience = None
    if profile and isinstance(profile.experience, list) and profile.experience:
        experience = profile.experience
    elif isinstance(parsed.get("experience"), list):
        experience = parsed.get("experience")
    domain = canonical_domain(
        (profile.domain if profile else None)
        or resume.domain
        or profile_json.get("domain")
        or parsed.get("domain")
    )
    if domain is None:
        skills = profile.skills if profile and isinstance(profile.skills, list) else parsed.get("skills") or []
        roles = " ".join(str((job or {}).get("role") or "") for job in (experience or []) if isinstance(job, dict))
        domain = infer_domain(f"{roles} {' '.join(str(skill) for skill in skills)}")
    total_months = None
    if profile and profile.experience_total_months is not None:
        total_months = int(profile.experience_total_months)
    elif resume.experience_total_months is not None:
        total_months = int(resume.experience_total_months)
    else:
        total_months = resolve_experience_total_months(
            {
                "years_experience": (profile.years_experience if profile else None)
                or resume.years_experience
                or parsed.get("years_experience"),
                "experience_months": (profile.experience_months if profile else None)
                or resume.experience_months
                or parsed.get("experience_months"),
                "experience_total_months": parsed.get("experience_total_months"),
            },
            experience,
        )
    years = total_months // 12 if total_months is not None else None
    months = total_months % 12 if total_months is not None else None
    return {
        "resume_id": str(resume.id),
        "candidate_name": (profile.full_name if profile else None) or resume.name,
        "candidate_email": profile.email if profile else None,
        "domain": domain,
        "years_experience": years,
        "experience_months": months,
        "experience_total_months": total_months,
    }


def _job_facts(jd: JD) -> Dict[str, Any]:
    payload = jd.raw_payload if isinstance(jd.raw_payload, dict) else {}
    domain = canonical_domain(jd.domain or payload.get("domain"))
    if domain is None:
        requirement_text = " ".join(item.text or "" for item in (jd.requirements_rel or []))
        domain = infer_domain(f"{jd.title or ''} {jd.job_category or ''} {requirement_text}")
    floor_m, ceiling_m = job_requirement_total_months(
        jd.min_experience,
        jd.min_experience_months,
        jd.max_experience,
        jd.max_experience_months,
        jd.yoe,
    )
    floor = jd.min_experience
    ceiling = jd.max_experience
    if floor is None and floor_m is not None:
        floor = floor_m // 12
    if ceiling is None and ceiling_m is not None:
        ceiling = ceiling_m // 12
    return {
        "domain": domain,
        "min_years": floor,
        "max_years": ceiling,
        "min_total_months": floor_m,
        "max_total_months": ceiling_m,
    }


async def _similarity_by_resume(db: AsyncSession, jd_id: UUID | str) -> Dict[str, float]:
    """Average, across requirements, of each resume's closest section."""
    query = text(
        """
        SELECT resume_id::text AS resume_id,
               AVG(best_similarity) AS similarity
        FROM (
            SELECT rc.resume_id,
                   MAX(1 - (rc.embedding <=> jr.embedding)) AS best_similarity
            FROM jd_requirements jr
            JOIN resume_chunks rc ON rc.embedding IS NOT NULL
            WHERE jr.jd_id = :jd_id AND jr.embedding IS NOT NULL
            GROUP BY rc.resume_id, jr.id
        ) per_requirement
        GROUP BY resume_id
        """
    )
    result = await db.execute(query, {"jd_id": str(jd_id)})
    scores: Dict[str, float] = {}
    for row in result.mappings():
        scores[str(row["resume_id"])] = round(float(row["similarity"]) * 100.0, 1)
    return scores


async def rank_candidates_for_jd(
    jd_id: UUID | str,
    db: AsyncSession,
    min_similarity: float | None = None,
) -> Dict[str, Any]:
    """
    Years, then domain, then vector closeness.

    This does not call the scorer. min_similarity is ignored here; the
    similarity bar is applied by the caller when it displays the list.
    """
    del min_similarity
    jd_res = await db.execute(select(JD).where(JD.id == jd_id))
    jd = jd_res.scalar_one_or_none()
    if not jd:
        raise ValueError(f"Job Description with id '{jd_id}' not found.")

    from services.scoring_versions import scoring_resume_id_by_candidate

    facts = _job_facts(jd)
    all_resumes = (await db.execute(select(Resume).order_by(Resume.created_at.desc()))).scalars().all()
    scoring_by_candidate = await scoring_resume_id_by_candidate(db)
    scoring_resume_ids = {str(v) for v in scoring_by_candidate.values()}
    resumes = [r for r in all_resumes if str(r.id) in scoring_resume_ids]
    closeness = await _similarity_by_resume(db, jd.id)
    kept: List[Dict[str, Any]] = []
    filtered_out: List[Dict[str, Any]] = []
    for resume in resumes:
        row = _resume_facts(resume)
        total_months = row.get("experience_total_months")
        reason = experience_rejection(
            total_months,
            facts["min_total_months"],
            facts["max_total_months"],
        )
        if reason:
            filtered_out.append({**row, "reason": reason})
            continue
        if not domains_match(facts["domain"], row["domain"]):
            filtered_out.append({
                **row,
                "reason": f"{row['domain']} does not match {facts['domain']}.",
            })
            continue
        if row["resume_id"] not in closeness:
            filtered_out.append({**row, "reason": "No embedded resume sections."})
            continue
        kept.append({**row, "similarity_percentage": closeness[row["resume_id"]]})

    kept.sort(key=lambda item: item["similarity_percentage"], reverse=True)
    for index, row in enumerate(kept, start=1):
        row["rank"] = index

    return {
        "jd_id": str(jd.id),
        "job_title": jd.title,
        "company": jd.company,
        "domain": facts["domain"],
        "min_years": facts["min_years"],
        "max_years": facts["max_years"],
        "candidates_evaluated": len(resumes),
        "kept_count": len(kept),
        "passed_count": len(kept),
        "rankings": kept,
        "filtered_out": filtered_out,
    }


async def rank_jds_for_candidate(
    resume_id: UUID | str,
    db: AsyncSession,
    min_similarity: float | None = None,
) -> Dict[str, Any]:
    """Years, then domain, then vector closeness. Does not call the scorer."""
    del min_similarity
    resume_res = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = resume_res.scalar_one_or_none()
    if not resume:
        raise ValueError(f"Resume with id '{resume_id}' not found.")

    from services.scoring_versions import scoring_jd_id_by_role

    candidate = _resume_facts(resume)
    all_jds = (await db.execute(select(JD).order_by(JD.created_at.desc()))).scalars().all()
    scoring_by_role = await scoring_jd_id_by_role(db)
    scoring_jd_ids = {str(v) for v in scoring_by_role.values()}
    jds = [j for j in all_jds if str(j.id) in scoring_jd_ids]
    kept: List[Dict[str, Any]] = []
    filtered_out: List[Dict[str, Any]] = []
    for jd in jds:
        facts = _job_facts(jd)
        label = {
            "jd_id": str(jd.id),
            "job_title": jd.title,
            "company": jd.company,
            "domain": facts["domain"],
            "min_years": facts["min_years"],
            "max_years": facts["max_years"],
        }
        reason = experience_rejection(
            candidate.get("experience_total_months"),
            facts["min_total_months"],
            facts["max_total_months"],
        )
        if reason:
            filtered_out.append({**label, "reason": reason})
            continue
        if not domains_match(facts["domain"], candidate["domain"]):
            filtered_out.append({
                **label,
                "reason": f"{candidate['domain'] or 'Unknown domain'} does not match {facts['domain']}.",
            })
            continue
        closeness = await _similarity_by_resume(db, jd.id)
        similarity = closeness.get(str(resume.id))
        if similarity is None:
            filtered_out.append({**label, "reason": "No embedded resume sections."})
            continue
        kept.append({**label, "similarity_percentage": similarity})

    kept.sort(key=lambda item: item["similarity_percentage"], reverse=True)
    for index, row in enumerate(kept, start=1):
        row["rank"] = index

    return {
        "resume_id": str(resume.id),
        "candidate_name": candidate["candidate_name"],
        "candidate_email": candidate["candidate_email"],
        "domain": candidate["domain"],
        "years_experience": candidate["years_experience"],
        "jobs_evaluated": len(all_jds),
        "kept_count": len(kept),
        "passed_count": len(kept),
        "rankings": kept,
        "filtered_out": filtered_out,
    }
