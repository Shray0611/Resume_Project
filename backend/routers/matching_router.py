"""
routers/matching_router.py
──────────────────────────
FastAPI router for Phase 4: Core Matching Engine.

Endpoints:
  POST /api/v1/match
    - Accepts { "jd_id": "...", "resume_id": "...", "min_similarity": 0.75 }
    - Ranking filters by years, then domain, then orders by vector closeness
    - Scoring one resume is a separate call. Groq scores each requirement
      and each green flag from 1 to 5
  GET /api/v1/match/{jd_id}/{resume_id}
    - Convenience GET endpoint for candidate match calculation
"""

import logging
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status, Body
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import get_db
from schemas.llm_schemas import (
    MatchRequest,
    MatchResponse,
    RankCandidatesResponse,
    RankJobsResponse,
    MatchJdRequest,
    MatchResumeRequest,
)
from services.matching_engine import calculate_match, rank_candidates_for_jd, rank_jds_for_candidate
from services.match_store import (
    list_persisted_matches,
    list_shortlisted_for_resume,
    rematch_persisted_matches,
    save_llm_scoring,
    set_match_shortlisted,
)
from services.resume_job_store import (
    list_jobs_for_resume,
    rematch_jobs_for_resume,
    save_resume_job_llm,
    set_resume_job_shortlisted,
)
from sqlalchemy import select, func
from db.models import Resume, JD, ResumeChunk, JDRequirement, CandidateProfile

logger = logging.getLogger("matching_router")
router = APIRouter(prefix="/api/v1", tags=["Matching Engine"])


@router.post(
    "/match",
    response_model=MatchResponse,
    status_code=status.HTTP_200_OK,
    summary="Calculate candidate match against Job Description",
    description=(
        "Scores one resume against one job. Vector search supplies the sections, "
        "then each requirement and green flag is scored from 1 to 5."
    ),
)
async def match_candidate(
    payload: MatchRequest,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        result = await calculate_match(
            jd_id=payload.jd_id,
            resume_id=payload.resume_id,
            db=db,
            min_similarity=payload.min_similarity,
        )
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error calculating match: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Matching calculation failed: {str(e)}",
        )


@router.get(
    "/match/{jd_id}/{resume_id}",
    response_model=MatchResponse,
    summary="Calculate candidate match via GET",
)
async def match_candidate_get(
    jd_id: str,
    resume_id: str,
    min_similarity: float = Query(0.75, ge=0.5, le=0.95),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Calculates candidate match score for given JD and Resume IDs."""
    try:
        result = await calculate_match(
            jd_id=jd_id,
            resume_id=resume_id,
            db=db,
            min_similarity=min_similarity,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error calculating match: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Matching calculation failed: {str(e)}",
        )


@router.post(
    "/match-jd",
    response_model=RankCandidatesResponse,
    summary="Rank every saved candidate against one Job Description",
)
async def match_all_candidates(
    payload: MatchJdRequest,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return await rank_candidates_for_jd(
            jd_id=payload.jd_id,
            db=db,
            min_similarity=payload.min_similarity,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Error ranking candidates: %s", e, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Matching calculation failed: {str(e)}",
        )


@router.get(
    "/jds/{jd_id}/rankings",
    response_model=RankCandidatesResponse,
    summary="Rank every saved candidate against one Job Description",
)
async def match_all_candidates_get(
    jd_id: str,
    min_similarity: float = Query(0.75, ge=0.5, le=0.95),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return await rank_candidates_for_jd(
            jd_id=jd_id,
            db=db,
            min_similarity=min_similarity,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Error ranking candidates: %s", e, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Matching calculation failed: {str(e)}",
        )


@router.post(
    "/match-resume",
    response_model=RankJobsResponse,
    summary="Rank every saved Job Description against one candidate",
)
async def match_all_jobs(
    payload: MatchResumeRequest,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return await rank_jds_for_candidate(
            resume_id=payload.resume_id,
            db=db,
            min_similarity=payload.min_similarity,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Error ranking jobs: %s", e, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Matching calculation failed: {str(e)}",
        )


@router.get(
    "/resumes/{resume_id}/job-rankings",
    response_model=RankJobsResponse,
    summary="Rank every saved Job Description against one candidate",
)
async def match_all_jobs_get(
    resume_id: str,
    min_similarity: float = Query(0.75, ge=0.5, le=0.95),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return await rank_jds_for_candidate(
            resume_id=resume_id,
            db=db,
            min_similarity=min_similarity,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Error ranking jobs: %s", e, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Matching calculation failed: {str(e)}",
        )


@router.get("/jds/{jd_id}/matches", summary="List saved vector matches for one JD version")
async def get_jd_saved_matches(jd_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    try:
        return await list_persisted_matches(db, jd_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/jds/{jd_id}/matches/rematch", summary="Replace saved matches for the similarity bar")
async def rematch_jd_matches(
    jd_id: str,
    body: Dict[str, Any] = Body(default_factory=dict),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    bar = body.get("min_similarity_pct", 50)
    try:
        return await rematch_persisted_matches(db, jd_id, min_similarity_pct=float(bar))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Rematch failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Rematch failed: {e}")


@router.post("/jds/{jd_id}/matches/sync", summary="Sync saved matches to the similarity bar")
async def sync_jd_matches(
    jd_id: str,
    body: Dict[str, Any] = Body(default_factory=dict),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await rematch_jd_matches(jd_id, body, db)


@router.patch("/jd-resume-matches/{match_id}", summary="Update shortlist on a saved match")
async def patch_jd_resume_match(
    match_id: str,
    body: Dict[str, Any] = Body(...),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    if "shortlisted" not in body:
        raise HTTPException(status_code=400, detail="shortlisted is required.")
    try:
        return await set_match_shortlisted(db, match_id, shortlisted=bool(body["shortlisted"]))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post(
    "/jd-resume-matches/{match_id}/llm-score",
    summary="Score one saved match with the LLM and store it",
)
async def score_saved_match(match_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    try:
        return await save_llm_scoring(db, match_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("LLM score save failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"LLM scoring failed: {e}")


@router.get("/resumes/{resume_id}/job-matches", summary="Saved role matches for one resume version")
async def get_resume_job_matches(resume_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    try:
        return await list_jobs_for_resume(db, resume_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/resumes/{resume_id}/job-matches/rematch", summary="Replace saved role matches for a resume")
async def rematch_resume_jobs(
    resume_id: str,
    body: Dict[str, Any] = Body(default_factory=dict),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    bar = body.get("min_similarity_pct", 50)
    try:
        return await rematch_jobs_for_resume(db, resume_id, min_similarity_pct=float(bar))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Candidate rematch failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Rematch failed: {e}")


@router.patch("/resume-jd-matches/{match_id}", summary="Update shortlist on a candidate→role match")
async def patch_resume_jd_match(
    match_id: str,
    body: Dict[str, Any] = Body(...),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    if "shortlisted" not in body:
        raise HTTPException(status_code=400, detail="shortlisted is required.")
    try:
        return await set_resume_job_shortlisted(db, match_id, shortlisted=bool(body["shortlisted"]))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/resume-jd-matches/{match_id}/llm-score", summary="Score one saved role match for a candidate")
async def score_resume_job_match(match_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    try:
        return await save_resume_job_llm(db, match_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Candidate LLM score failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"LLM scoring failed: {e}")


@router.get(
    "/resumes/{resume_id}/shortlisted-matches",
    summary="Roles where this resume version is shortlisted",
)
async def get_resume_shortlisted_matches(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await list_shortlisted_for_resume(db, resume_id)


@router.get(
    "/dashboard",
    response_model=Dict[str, Any],
    summary="Overview counts for dashboards",
)
async def dashboard_stats(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    resumes = await db.execute(select(func.count(Resume.id)))
    jds = await db.execute(select(func.count(JD.id)))
    profiles = await db.execute(
        select(func.count(CandidateProfile.id)).where(CandidateProfile.is_current.is_(True))
    )
    chunks = await db.execute(select(func.count(ResumeChunk.id)))
    chunk_emb = await db.execute(
        select(func.count(ResumeChunk.id)).where(ResumeChunk.embedding.is_not(None))
    )
    reqs = await db.execute(select(func.count(JDRequirement.id)))
    req_emb = await db.execute(
        select(func.count(JDRequirement.id)).where(JDRequirement.embedding.is_not(None))
    )
    return {
        "resumes": int(resumes.scalar() or 0),
        "jds": int(jds.scalar() or 0),
        "current_profiles": int(profiles.scalar() or 0),
        "resume_chunks": int(chunks.scalar() or 0),
        "chunks_with_embeddings": int(chunk_emb.scalar() or 0),
        "jd_requirements": int(reqs.scalar() or 0),
        "requirements_with_embeddings": int(req_emb.scalar() or 0),
    }

