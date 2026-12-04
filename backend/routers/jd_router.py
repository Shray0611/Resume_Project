"""
routers/jd_router.py
────────────────────
Job Description parse (Python LLM), save, list, and embedding.
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, status, Body, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import noload, selectinload

from db.session import get_db, is_disconnect_error, reset_session
from db.models import JD, JDRequirement, Role
from schemas.llm_schemas import JDIngestPayload
from services.candidate_filters import canonical_domain
from services.embedding import embed_batch
from services.geo_phone import nest_location, place_label
from services.llm_parser import parse_jd, extract_text_from_pdf, normalize_jd_data
from services.places import remember_place
from services.scoring_versions import (
    reassign_scoring_after_jd_delete,
    scoring_jd_id_by_role,
)
from services.role_ids import (
    is_valid_role_id,
    jd_code,
    next_role_id,
    next_version_number,
    normalize_role_id,
    role_id_exists,
)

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


def _company_type(value: Optional[str]) -> str:
    text = str(value or "Client").strip()
    if text.lower() == "prospect":
        return "Prospect"
    return "Client"


def _hiring_contact(payload: JDIngestPayload) -> Optional[Dict[str, Any]]:
    name = (payload.contactName or "").strip() if payload.contactName else ""
    email = (payload.contactEmail or "").strip() if payload.contactEmail else ""
    if not name and not email:
        return None
    return {"name": name or None, "email": email or None}


def _sync_role_from_payload(role: Role, payload: JDIngestPayload, posting_status: str) -> None:
    role.title = payload.title
    role.company = payload.company
    role.status = posting_status
    role.company_type = _company_type(payload.companyType)
    role.hiring_contact = _hiring_contact(payload)


def _posting_status(value: Optional[str]) -> str:
    text = str(value or "open").strip().lower()
    if text in {"closed", "close"}:
        return "closed"
    if text in {"active", "open"}:
        return "open"
    return text or "open"


def _apply_jd_fields(
    jd: JD,
    payload: JDIngestPayload,
    place: Dict[str, Any],
    ids: Dict[str, Optional[str]],
    *,
    posting_status: Optional[str] = None,
) -> None:
    jd.title = payload.title
    jd.company = payload.company
    jd.industry = payload.industry
    jd.funding_stage = payload.fundingStage
    jd.company_size = payload.companySize
    jd.company_website = payload.companyWebsite
    jd.company_logo_url = payload.companyLogoUrl
    jd.status = posting_status or _posting_status(payload.status)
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
    jd.min_experience_months = int(payload.minExperienceMonths or 0)
    jd.max_experience = payload.maxYears
    jd.max_experience_months = int(payload.maxExperienceMonths or 0)
    jd.positions = payload.positions
    jd.h1b_sponsorship = payload.h1bSponsorship
    jd.visa_sponsored = payload.h1bSponsorship
    jd.interview_stages = payload.interviewStages
    jd.role_summary = (payload.roleSummary or "").strip() or None
    jd.company_summary = (payload.companySummary or "").strip() or None
    jd.responsibilities = payload.responsibilities
    jd.requirements = payload.requirements
    jd.benefits = payload.benefits
    jd.suggested_flags = payload.suggested_flags.model_dump()
    jd.raw_payload = {
        **payload.model_dump(by_alias=True),
        "place": place,
        "location": place_label(place),
        "roleId": jd.role_id,
        "jdCode": jd.jd_code,
        "jdVersion": jd.version_number,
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


async def _resolve_new_role_id(payload: JDIngestPayload, db: AsyncSession) -> str:
    requested = normalize_role_id(payload.roleId or "")
    if not requested:
        return await next_role_id(db)
    if not is_valid_role_id(requested):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Role ID must match HS-### (e.g. HS-005).",
        )
    if await role_id_exists(db, requested):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Role {requested} already exists. Choose another ID or leave blank for auto-assign.",
        )
    return requested


async def persist_jd_pipeline(payload: JDIngestPayload, db: AsyncSession) -> Dict[str, Any]:
    payload, place, ids = await _prepare_jd_payload(payload, db)
    posting_status = _posting_status(payload.status)
    role_id = await _resolve_new_role_id(payload, db)
    role = Role(
        id=role_id,
        title=payload.title,
        company=payload.company,
        company_type=_company_type(payload.companyType),
        hiring_contact=_hiring_contact(payload),
        status=posting_status,
    )
    db.add(role)
    await db.flush()

    jd = JD()
    jd.role_id = role_id
    jd.version_number = 1
    jd.jd_code = jd_code(role_id, 1)
    _apply_jd_fields(jd, payload, place, ids, posting_status=posting_status)

    db.add(jd)
    await db.flush()

    req_texts, vectors_saved_count = await _embed_requirements(jd, payload, db)

    await db.commit()
    await db.refresh(jd)

    return {
        "status": "success",
        "message": "Job Description saved and requirement embeddings generated.",
        "jd_id": str(jd.id),
        "role_id": role_id,
        "jd_code": jd.jd_code,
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
    posting_status = _posting_status(payload.status)
    _apply_jd_fields(jd, payload, place, ids, posting_status=posting_status)

    if jd.role_id:
        role_row = await db.get(Role, jd.role_id)
        if role_row:
            _sync_role_from_payload(role_row, payload, posting_status)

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
    if not parent.role_id:
        raise HTTPException(status_code=400, detail="Parent JD has no role_id; re-save after migration.")

    payload, place, ids = await _prepare_jd_payload(payload, db)
    role_id = parent.role_id
    version_number = await next_version_number(db, role_id)
    posting_status = _posting_status(payload.status)

    role_row = await db.get(Role, role_id)
    if role_row:
        role_row.title = payload.title
        role_row.company = payload.company
        if posting_status:
            role_row.status = posting_status

    jd = JD()
    jd.role_id = role_id
    jd.version_number = version_number
    jd.jd_code = jd_code(role_id, version_number)
    _apply_jd_fields(jd, payload, place, ids, posting_status=posting_status)

    db.add(jd)
    await db.flush()

    req_texts, vectors_saved_count = await _embed_requirements(jd, payload, db)

    await db.commit()
    await db.refresh(jd)

    return {
        "status": "success",
        "message": f"Job Description saved as {jd.jd_code}.",
        "jd_id": str(jd.id),
        "role_id": role_id,
        "jd_code": jd.jd_code,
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
            "raw_text": raw_text,
            "extracted_text": raw_text,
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
            "raw_text": raw_text,
            "data": structured_json,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse Job Description text: {str(e)}",
        )


@router.get(
    "/roles/next-id",
    response_model=Dict[str, Any],
    summary="Preview the next role code for a new opening",
)
async def preview_next_role_id(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    role_id = await next_role_id(db)
    return {
        "roleId": role_id,
        "jdCode": jd_code(role_id, 1),
        "jdVersion": 1,
    }


@router.get(
    "/roles/check",
    response_model=Dict[str, Any],
    summary="Check whether a role ID is valid and available",
)
async def check_role_id(role_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    normalized = normalize_role_id(role_id)
    valid = is_valid_role_id(normalized) if normalized else False
    available = False
    if valid:
        available = not await role_id_exists(db, normalized)
    return {
        "roleId": normalized,
        "valid": valid,
        "available": available,
        "jdCode": jd_code(normalized, 1) if valid else None,
    }


@router.get(
    "/jds",
    response_model=Dict[str, Any],
    summary="List saved Job Descriptions",
)
async def list_jds(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    result = await db.execute(
        select(JD)
        .options(selectinload(JD.role), noload(JD.requirements_rel))
        .order_by(JD.created_at.desc())
    )
    jds = result.scalars().all()

    counts_result = await db.execute(
        select(
            JDRequirement.jd_id,
            func.count(JDRequirement.id).label("requirements_count"),
            func.sum(case((JDRequirement.embedding.is_not(None), 1), else_=0)).label("embeddings_count"),
        ).group_by(JDRequirement.jd_id)
    )
    counts_by_jd = {
        row.jd_id: (int(row.requirements_count or 0), int(row.embeddings_count or 0))
        for row in counts_result.all()
    }

    scoring_map = await scoring_jd_id_by_role(db)
    jd_codes = {str(j.id): j.jd_code for j in jds}

    items = []
    for jd in jds:
        req_count, emb_count = counts_by_jd.get(jd.id, (0, 0))
        data = jd.to_dict()
        data["embeddable_requirements"] = []
        data["requirements_count"] = req_count
        data["embeddings_count"] = emb_count
        scoring_id = scoring_map.get(jd.role_id or "")
        scoring_id_str = str(scoring_id) if scoring_id else None
        data["scoringJdId"] = scoring_id_str
        data["scoringJdCode"] = jd_codes.get(scoring_id_str or "") if scoring_id_str else None
        data["isScoringVersion"] = scoring_id_str == str(jd.id) if scoring_id_str else False
        items.append(data)
    return {"count": len(items), "jds": items}


@router.get(
    "/jds/{jd_id}",
    response_model=Dict[str, Any],
    summary="Get single ingested Job Description",
)
async def get_jd(jd_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    result = await db.execute(
        select(JD)
        .where(JD.id == jd_id)
        .options(selectinload(JD.role), selectinload(JD.requirements_rel))
    )
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(status_code=404, detail="Job Description not found")
    reqs = list(jd.requirements_rel or [])
    data = jd.to_dict()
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
        posting_status = _posting_status(body["status"])
        jd.status = posting_status
        if jd.role_id:
            role_row = await db.get(Role, jd.role_id)
            if role_row:
                role_row.status = posting_status
    await db.commit()
    result = await db.execute(
        select(JD)
        .where(JD.id == jd_id)
        .options(selectinload(JD.role), selectinload(JD.requirements_rel))
    )
    jd = result.scalar_one()
    return jd.to_dict()


@router.patch(
    "/roles/{role_id}/scoring-jd",
    response_model=Dict[str, Any],
    summary="Choose which JD version is used for candidate matching",
)
async def set_scoring_jd(
    role_id: str,
    body: Dict[str, Any] = Body(...),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    normalized = normalize_role_id(role_id)
    if not is_valid_role_id(normalized):
        raise HTTPException(status_code=400, detail="Use format HS-### (e.g. HS-006).")

    jd_id = body.get("jd_id") or body.get("jdId")
    if not jd_id:
        raise HTTPException(status_code=400, detail="jd_id is required.")

    role = await db.get(Role, normalized)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")

    res = await db.execute(
        select(JD).where(JD.id == jd_id, JD.role_id == normalized)
    )
    jd = res.scalar_one_or_none()
    if not jd:
        raise HTTPException(status_code=400, detail="JD does not belong to this role.")

    role.scoring_jd_id = jd.id
    await db.commit()
    return {
        "roleId": normalized,
        "scoringJdId": str(jd.id),
        "scoringJdCode": jd.jd_code,
    }


@router.delete(
    "/roles/{role_id}",
    response_model=Dict[str, Any],
    summary="Delete a role opening and every JD version",
)
async def delete_role_opening(
    role_id: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    normalized = normalize_role_id(role_id)
    if not is_valid_role_id(normalized):
        raise HTTPException(status_code=400, detail="Use format HS-### (e.g. HS-006).")

    role = await db.get(Role, normalized)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")

    jd_res = await db.execute(select(JD.id).where(JD.role_id == normalized))
    jd_ids = [row[0] for row in jd_res.all()]

    await db.execute(delete(Role).where(Role.id == normalized))
    await db.commit()
    return {
        "status": "deleted",
        "roleId": normalized,
        "jdVersionsRemoved": len(jd_ids),
    }
