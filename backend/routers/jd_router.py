"""
routers/jd_router.py
────────────────────
FastAPI router for Job Description ingestion, LLM parsing, and embedding.

Endpoints:
  POST /api/v1/ingest-jd
    - Accepts complete JSON Job Description (27+ fields + flags + requirements)
    - Saves all scalar fields & suggested_flags into `jds`
    - Batch embeds `embeddable_requirements` via Gemini with task_type='RETRIEVAL_QUERY'
    - Saves 768-d vectors into `jd_requirements`
    - Returns the uploaded JD structure in JSON format
  POST /api/v1/parse-jd
    - Parses raw Job Description text into structured Groq-compatible JSON using Gemini
  GET /api/v1/jds/{jd_id}
    - Retrieves full JSON format of an ingested JD
"""

import logging
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from db.session import get_db
from db.models import JD, JDRequirement
from schemas.llm_schemas import JDIngestPayload, JDIngestResponse
from services.embedding import embed_batch
from services.llm_parser import parse_jd

logger = logging.getLogger("jd_ingestion")
router = APIRouter(prefix="/api/v1", tags=["Job Descriptions"])


@router.post(
    "/ingest-jd",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Ingest Job Description and embed strict requirements",
    description=(
        "Accepts a complete Groq-extracted Job Description payload, saves all core metadata "
        "and suggested flags, batch embeds embeddable_requirements using Google Gemini "
        "(model: gemini-embedding-2, 768-d, task_type: RETRIEVAL_QUERY), and saves the vectors "
        "to the database."
    ),
)
async def ingest_jd(
    payload: JDIngestPayload,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        # ── 2. Save Core Data & 3. Save Flags ────────────────────────
        jd = JD(
            title=payload.title,
            company=payload.company,
            industry=payload.industry,
            funding_stage=payload.fundingStage,
            company_size=payload.companySize,
            company_website=payload.companyWebsite,
            company_logo_url=payload.companyLogoUrl,
            status=payload.status,
            work_location=payload.workLocation,
            location=payload.location,
            salary_min=payload.salaryMin,
            salary_max=payload.salaryMax,
            currency=payload.currency,
            equity_min=payload.equityMin,
            equity_max=payload.equityMax,
            job_category=payload.jobCategory,
            employment_type=payload.employmentType,
            yoe=payload.yoe,
            positions=payload.positions,
            h1b_sponsorship=payload.h1bSponsorship,
            visa_sponsored=payload.h1bSponsorship,
            interview_stages=payload.interviewStages,
            responsibilities=payload.responsibilities,
            requirements=payload.requirements,
            benefits=payload.benefits,
            responsibilities_html=payload.responsibilitiesHtml,
            requirements_html=payload.requirementsHtml,
            benefits_html=payload.benefitsHtml,
            suggested_flags=payload.suggested_flags.model_dump(),
            raw_payload=payload.model_dump(by_alias=True),
        )

        db.add(jd)
        await db.flush()  # Generates jd.id

        # ── 4. Prepare Vector Targets ────────────────────────────────
        req_texts: List[str] = [
            req.strip()
            for req in payload.embeddable_requirements
            if req and req.strip()
        ]

        vectors_saved_count = 0

        # ── 5. Batch Embed & 6. Save Vectors ─────────────────────────
        if req_texts:
            logger.info(
                f"Batch embedding {len(req_texts)} requirements for JD '{jd.title}' with Gemini"
            )
            embeddings = embed_batch(
                texts=req_texts,
                model="gemini-embedding-2",
                dimensions=768,
                task_type="RETRIEVAL_QUERY",
            )

            # Insert vectors into jd_requirements table
            requirement_records = []
            for text_str, emb in zip(req_texts, embeddings):
                req_obj = JDRequirement(
                    jd_id=jd.id,
                    text=text_str,
                    req_type="requirement",
                    type="requirement",
                    weight=1.0,
                    embedding=emb,
                )
                requirement_records.append(req_obj)

            db.add_all(requirement_records)
            vectors_saved_count = len(requirement_records)

        # Commit entire transaction
        await db.commit()
        await db.refresh(jd)

        # Return full JSON format of JD after uploading
        uploaded_jd_json = jd.to_dict()

        return {
            "status": "success",
            "message": "Job Description ingested and embeddings generated successfully.",
            "jd_id": str(jd.id),
            "requirements_count": len(req_texts),
            "vectors_generated": vectors_saved_count,
            "data": uploaded_jd_json,
        }

    except Exception as e:
        await db.rollback()
        logger.error(f"Error ingesting Job Description: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest Job Description: {str(e)}",
        )


@router.post(
    "/parse-jd",
    response_model=Dict[str, Any],
    summary="Parse raw Job Description text into structured JSON",
)
async def parse_jd_endpoint(
    raw_text: str = Body(..., media_type="text/plain", embed=True),
) -> Dict[str, Any]:
    """Parses raw text of a Job Description into structured JSON via Gemini LLM."""
    try:
        structured_json = parse_jd(raw_text)
        return structured_json
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse Job Description text: {str(e)}",
        )


@router.get(
    "/jds/{jd_id}",
    response_model=Dict[str, Any],
    summary="Get single ingested Job Description",
)
async def get_jd(jd_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Retrieve full JSON format of an ingested JD by its ID."""
    result = await db.execute(select(JD).where(JD.id == jd_id))
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(status_code=404, detail="Job Description not found")
    return jd.to_dict()
