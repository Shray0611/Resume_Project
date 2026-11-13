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
from schemas.llm_schemas import MatchRequest, MatchResponse
from services.matching_engine import calculate_match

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
        "chunks and rescales to 0-100% (where 0.45 raw = 0% and 0.80 raw = 100%)."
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

