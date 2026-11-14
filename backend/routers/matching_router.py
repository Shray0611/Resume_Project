"""
routers/matching_router.py
──────────────────────────
FastAPI router for Phase 4: Core Matching Engine.

Endpoints:
  POST /api/v1/match
    - Accepts { "jd_id": "...", "resume_id": "..." }
    - Runs individual requirement vector search against candidate chunks using pgvector <=>
    - Computes cosine similarity (1 - distance), weighted raw average, and 0-100% curve rescaling
    - Returns match percentage, pass/fail status (>= 50%), and requirement match breakdown
  GET /api/v1/match/{jd_id}/{resume_id}
    - Convenience GET endpoint for candidate match calculation
"""

import logging
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import get_db
from schemas.llm_schemas import MatchRequest, MatchResponse, RankCandidatesResponse, MatchJdRequest
from services.matching_engine import calculate_match, rank_candidates_for_jd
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
        "Evaluates a candidate's resume_chunks against every requirement in the given JD "
        "using pgvector cosine distance (<=>). Computes the weighted average of best-matching "
        "chunks, applies keyword evidence checks, and rescales honest scores to 0-100%."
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
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Calculates candidate match score for given JD and Resume IDs."""
    try:
        result = await calculate_match(
            jd_id=jd_id,
            resume_id=resume_id,
            db=db,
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
        return await rank_candidates_for_jd(jd_id=payload.jd_id, db=db)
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
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return await rank_candidates_for_jd(jd_id=jd_id, db=db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Error ranking candidates: %s", e, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Matching calculation failed: {str(e)}",
        )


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

