"""
routers/jd_router.py
────────────────────
Job Description parse (Python LLM), save, list, and embedding.
"""

import asyncio
import logging
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Body, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from db.session import get_db, is_disconnect_error, reset_session
from db.models import JD, JDRequirement
from schemas.llm_schemas import JDIngestPayload
from services.candidate_filters import canonical_domain
from services.embedding import embed_batch
from services.geo_phone import nest_location, place_label
from services.llm_parser import parse_jd, extract_text_from_pdf, normalize_jd_data
from services.places import remember_place

logger = logging.getLogger("jd_ingestion")
router = APIRouter(prefix="/api/v1", tags=["Job Descriptions"])


async def _extract_upload_text(file: UploadFile) -> str:
    content_bytes = await file.read()
    filename = (file.filename or "").lower()
    content_type = (file.content_type or "").lower()
    if filename.endswith(".pdf") or "pdf" in content_type:
        return await asyncio.to_thread(extract_text_from_pdf, content_bytes)
    try:
        return content_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return content_bytes.decode("latin-1")


async def persist_jd_pipeline(payload: JDIngestPayload, db: AsyncSession) -> Dict[str, Any]:
    payload = JDIngestPayload(**normalize_jd_data(payload.model_dump()))
    place = nest_location(payload.place or payload.location)
    ids = await remember_place(db, place)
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
        location=place_label(place) or None,
        country_code=ids["country_code"],
        state_code=ids["state_code"],
        city_code=ids["city_code"],
        salary_min=payload.salaryMin,
        salary_max=payload.salaryMax,
        currency=payload.currency,
        equity_min=payload.equityMin,
        equity_max=payload.equityMax,
        job_category=payload.jobCategory,
        domain=canonical_domain(payload.domain),
        employment_type=payload.employmentType,
        yoe=payload.yoe or None,
        min_experience=payload.minYears,
        max_experience=payload.maxYears,
        positions=payload.positions,
        h1b_sponsorship=payload.h1bSponsorship,
        visa_sponsored=payload.h1bSponsorship,
        interview_stages=payload.interviewStages,
        responsibilities=payload.responsibilities,
        requirements=payload.requirements,
        benefits=payload.benefits,
        suggested_flags=payload.suggested_flags.model_dump(),
        raw_payload={
            **payload.model_dump(by_alias=True),
            "place": place,
            "location": place_label(place),
        },
    )
    req_texts: List[str] = [
        req.strip()
        for req in payload.embeddable_requirements
        if req and req.strip()
    ]
    embeddings: List[List[float]] = []
    if req_texts:
        logger.info(
            "Batch embedding %s JD requirements for '%s' with RETRIEVAL_QUERY",
            len(req_texts),
            jd.title,
        )
        embeddings = await asyncio.to_thread(
            embed_batch,
            req_texts,
            None,
            768,
            "RETRIEVAL_QUERY",
        )
        if len(embeddings) != len(req_texts):
            raise RuntimeError(
                f"Embedding count mismatch: {len(embeddings)} vectors for {len(req_texts)} requirements."
            )

    db.add(jd)
    await db.flush()

    vectors_saved_count = 0
    if embeddings:
        requirement_records = [
            JDRequirement(
                jd_id=jd.id,
                text=text_str,
                req_type="requirement",
                type="requirement",
                weight=1.0,
                embedding=emb,
            )
            for text_str, emb in zip(req_texts, embeddings)
        ]
        db.add_all(requirement_records)
        vectors_saved_count = len(requirement_records)

    await db.commit()
    await db.refresh(jd)

    return {
        "status": "success",
        "message": "Job Description saved and requirement embeddings generated.",
        "jd_id": str(jd.id),
        "requirements_count": len(req_texts),
        "vectors_generated": vectors_saved_count,
        "data": jd.to_dict(),
    }


@router.post(
    "/parse-jd-file",
    response_model=Dict[str, Any],
    summary="Parse a JD PDF/TXT with the Python LLM parser (does not save)",
)
async def parse_jd_file(file: UploadFile = File(...)) -> Dict[str, Any]:
    try:
        raw_text = await _extract_upload_text(file)
        if not raw_text.strip():
            raise HTTPException(status_code=400, detail="Could not extract any text from the uploaded file.")
        structured = await asyncio.to_thread(parse_jd, raw_text)
        return {
            "status": "parsed",
            "saved": False,
            "file_name": file.filename,
            "data": structured,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("parse-jd-file failed: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse Job Description: {str(e)}",
        )


@router.post(
    "/ingest-jd",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Save Job Description and embed strict requirements",
)
async def ingest_jd(
    payload: JDIngestPayload,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        try:
            return await persist_jd_pipeline(payload, db)
        except Exception as first_error:
            if not is_disconnect_error(first_error):
                raise
            logger.warning("Database connection was closed. Retrying JD save once.")
            await reset_session(db)
            return await persist_jd_pipeline(payload, db)
    except Exception as e:
        await reset_session(db)
        logger.error("Error ingesting Job Description: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest Job Description: {str(e)}",
        )


@router.post(
    "/parse-jd",
    response_model=Dict[str, Any],
    summary="Parse raw Job Description text into structured JSON (Python LLM)",
)
async def parse_jd_endpoint(
    raw_text: str = Body(..., embed=True),
) -> Dict[str, Any]:
    try:
        structured_json = await asyncio.to_thread(parse_jd, raw_text)
        return {
            "status": "parsed",
            "saved": False,
            "data": structured_json,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse Job Description text: {str(e)}",
        )


@router.get(
    "/jds",
    response_model=Dict[str, Any],
    summary="List saved Job Descriptions",
)
async def list_jds(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    result = await db.execute(select(JD).order_by(JD.created_at.desc()))
    jds = result.scalars().all()
    items = []
    for jd in jds:
        req_count = await db.execute(
            select(func.count(JDRequirement.id)).where(JDRequirement.jd_id == jd.id)
        )
        emb_count = await db.execute(
            select(func.count(JDRequirement.id)).where(
                JDRequirement.jd_id == jd.id,
                JDRequirement.embedding.is_not(None),
            )
        )
        data = jd.to_dict()
        data["requirements_count"] = int(req_count.scalar() or 0)
        data["embeddings_count"] = int(emb_count.scalar() or 0)
        items.append(data)
    return {"count": len(items), "jds": items}


@router.get(
    "/jds/{jd_id}",
    response_model=Dict[str, Any],
    summary="Get single ingested Job Description",
)
async def get_jd(jd_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    result = await db.execute(select(JD).where(JD.id == jd_id))
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(status_code=404, detail="Job Description not found")
    data = jd.to_dict()
    reqs = (await db.execute(select(JDRequirement).where(JDRequirement.jd_id == jd.id))).scalars().all()
    data["requirements_count"] = len(reqs)
    data["embeddings_count"] = sum(1 for r in reqs if r.embedding is not None)
    data["embeddable_requirements"] = [r.text for r in reqs]
    return data
