"""
routers/jd_router.py
────────────────────
Job Description parse (Python LLM), save, list, and embedding.
"""

import asyncio
import logging
import uuid
from typing import Dict, Any, List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, status, Body, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete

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


def _role_meta(payload: JDIngestPayload, existing: Optional[JD] = None) -> Tuple[str, int]:
    dump = payload.model_dump()
    role_key = dump.get("roleKey")
    jd_version = dump.get("jdVersion")
    if existing and isinstance(existing.raw_payload, dict):
        if not role_key:
            role_key = existing.raw_payload.get("roleKey") or str(existing.id)
        if jd_version is None:
            jd_version = existing.raw_payload.get("jdVersion", 1)
    if not role_key:
        role_key = str(uuid.uuid4())
    if jd_version is None:
        jd_version = 1
    return str(role_key), int(jd_version)


def _apply_jd_fields(
    jd: JD,
    payload: JDIngestPayload,
    place: Dict[str, Any],
    ids: Dict[str, Optional[str]],
    role_key: str,
    jd_version: int,
) -> None:
    jd.title = payload.title
    jd.company = payload.company
    jd.industry = payload.industry
    jd.funding_stage = payload.fundingStage
    jd.company_size = payload.companySize
    jd.company_website = payload.companyWebsite
    jd.company_logo_url = payload.companyLogoUrl
    jd.status = payload.status
    jd.work_location = payload.workLocation
    jd.location = place_label(place) or None
    jd.country_code = ids["country_code"]
    jd.state_code = ids["state_code"]
    jd.city_code = ids["city_code"]
    jd.salary_min = payload.salaryMin
    jd.salary_max = payload.salaryMax
    jd.currency = payload.currency
    jd.equity_min = payload.equityMin
    jd.equity_max = payload.equityMax
    jd.job_category = payload.jobCategory
    jd.domain = canonical_domain(payload.domain)
    jd.employment_type = payload.employmentType
    jd.yoe = payload.yoe or None
    jd.min_experience = payload.minYears
    jd.max_experience = payload.maxYears
    jd.positions = payload.positions
    jd.h1b_sponsorship = payload.h1bSponsorship
    jd.visa_sponsored = payload.h1bSponsorship
    jd.interview_stages = payload.interviewStages
    jd.responsibilities = payload.responsibilities
    jd.requirements = payload.requirements
    jd.benefits = payload.benefits
    jd.suggested_flags = payload.suggested_flags.model_dump()
    jd.raw_payload = {
        **payload.model_dump(by_alias=True),
        "place": place,
        "location": place_label(place),
        "roleKey": role_key,
        "jdVersion": jd_version,
    }


async def _embed_requirements(
    jd: JD,
    payload: JDIngestPayload,
    db: AsyncSession,
    replace_existing: bool = False,
) -> Tuple[List[str], int]:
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

    vectors_saved_count = 0
    if replace_existing:
        await db.execute(delete(JDRequirement).where(JDRequirement.jd_id == jd.id))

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

    return req_texts, vectors_saved_count


async def _prepare_jd_payload(payload: JDIngestPayload, db: AsyncSession):
    payload = JDIngestPayload(**normalize_jd_data(payload.model_dump()))
    place = nest_location(payload.place or payload.location)
    ids = await remember_place(db, place)
    return payload, place, ids


async def persist_jd_pipeline(payload: JDIngestPayload, db: AsyncSession) -> Dict[str, Any]:
    payload, place, ids = await _prepare_jd_payload(payload, db)
    role_key, jd_version = _role_meta(payload)
    jd = JD()
    _apply_jd_fields(jd, payload, place, ids, role_key, jd_version)

    db.add(jd)
    await db.flush()

    req_texts, vectors_saved_count = await _embed_requirements(jd, payload, db)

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


async def update_jd_pipeline(jd_id: str, payload: JDIngestPayload, db: AsyncSession) -> Dict[str, Any]:
    result = await db.execute(select(JD).where(JD.id == jd_id))
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(status_code=404, detail="Job Description not found")

    payload, place, ids = await _prepare_jd_payload(payload, db)
    role_key, jd_version = _role_meta(payload, jd)
    _apply_jd_fields(jd, payload, place, ids, role_key, jd_version)

    req_texts, vectors_saved_count = await _embed_requirements(jd, payload, db, replace_existing=True)

    await db.commit()
    await db.refresh(jd)

    return {
        "status": "success",
        "message": "Job Description updated and requirement embeddings regenerated.",
        "jd_id": str(jd.id),
        "requirements_count": len(req_texts),
        "vectors_generated": vectors_saved_count,
        "data": jd.to_dict(),
    }


async def create_jd_version_pipeline(
    parent_id: str,
    payload: JDIngestPayload,
    db: AsyncSession,
) -> Dict[str, Any]:
    result = await db.execute(select(JD).where(JD.id == parent_id))
    parent = result.scalar_one_or_none()
    if not parent:
        raise HTTPException(status_code=404, detail="Job Description not found")

    payload, place, ids = await _prepare_jd_payload(payload, db)
    parent_version = 1
    role_key = str(parent.id)
    if isinstance(parent.raw_payload, dict):
        parent_version = int(parent.raw_payload.get("jdVersion") or 1)
        role_key = parent.raw_payload.get("roleKey") or role_key

    dump = payload.model_dump()
    jd_version = int(dump.get("jdVersion") or parent_version + 1)
    if dump.get("roleKey"):
        role_key = str(dump["roleKey"])

    jd = JD()
    _apply_jd_fields(jd, payload, place, ids, role_key, jd_version)

    db.add(jd)
    await db.flush()

    req_texts, vectors_saved_count = await _embed_requirements(jd, payload, db)

    await db.commit()
    await db.refresh(jd)

    return {
        "status": "success",
        "message": f"Job Description saved as version {jd_version}.",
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


@router.put(
    "/jds/{jd_id}",
    response_model=Dict[str, Any],
    summary="Update an existing Job Description version in place",
)
async def update_jd(
    jd_id: str,
    payload: JDIngestPayload,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return await update_jd_pipeline(jd_id, payload, db)
    except HTTPException:
        raise
    except Exception as e:
        await reset_session(db)
        logger.error("Error updating Job Description: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update Job Description: {str(e)}",
        )


@router.post(
    "/jds/{jd_id}/versions",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Save a new Job Description version (new row, shared role key)",
)
async def new_jd_version(
    jd_id: str,
    payload: JDIngestPayload,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return await create_jd_version_pipeline(jd_id, payload, db)
    except HTTPException:
        raise
    except Exception as e:
        await reset_session(db)
        logger.error("Error creating JD version: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create Job Description version: {str(e)}",
        )


@router.patch(
    "/jds/{jd_id}",
    response_model=Dict[str, Any],
    summary="Patch Job Description fields (e.g. open / closed status)",
)
async def patch_jd(
    jd_id: str,
    body: Dict[str, Any] = Body(...),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    result = await db.execute(select(JD).where(JD.id == jd_id))
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(status_code=404, detail="Job Description not found")
    if "status" in body and body["status"]:
        jd.status = str(body["status"])
    await db.commit()
    await db.refresh(jd)
    return jd.to_dict()
