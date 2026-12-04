"""
routers/resume_router.py
────────────────────────
Resume parsing (Python LLM), candidate profile save, chunking, and embedding.
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Body, UploadFile, File, Query
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from sqlalchemy import delete, select, func
from sqlalchemy.orm import selectinload

from db.session import get_db
from db.models import Resume, ResumeChunk, CandidateProfile, Candidate
from services.scoring_versions import (
    build_scoring_resume_id_map,
    reassign_scoring_after_resume_delete,
)
from services.candidate_ids import (
    is_valid_candidate_id,
    next_candidate_id,
    next_resume_version,
    normalize_candidate_id,
    resume_code,
    resume_version_exists,
    candidate_id_exists,
)
from services.candidate_registry import CandidateIngestError, resolve_candidate_for_ingest
from schemas.llm_schemas import ResumeIngestPayload
from services.resume_chunker import chunk_resume, ChunkItem
from services.embedding import embed_batch
from services.profile_service import upsert_candidate_profile
from services.llm_parser import (
    parse_resume,
    extract_text_from_pdf,
    normalize_resume_data,
    build_validated_profile,
)

logger = logging.getLogger("resume_router")
router = APIRouter(prefix="/api/v1", tags=["Candidates"])


def _experience_jobs(
    resume: Resume,
    profile: Optional[CandidateProfile],
) -> List[Any]:
    if profile is not None and isinstance(profile.experience, list):
        return profile.experience
    if isinstance(resume.raw_parsed, dict):
        raw_jobs = resume.raw_parsed.get("experience")
        if isinstance(raw_jobs, list):
            return raw_jobs
    return []


def _target_role_name(
    headline: Optional[str],
    resume: Resume,
    profile: Optional[CandidateProfile],
) -> str:
    text = str(headline or "").strip()
    if text:
        return text.split("·")[0].strip() or text
    for job in _experience_jobs(resume, profile):
        if not isinstance(job, dict):
            continue
        title = str(job.get("role") or "").strip()
        if title:
            return title
    return ""


def _attr(row: Any, name: str) -> Any:
    if row is None:
        return None
    try:
        return getattr(row, name)
    except AttributeError:
        return None


def _experience_duration_values(
    resume: Resume,
    profile: Optional[CandidateProfile],
) -> Dict[str, Optional[int]]:
    raw = resume.raw_parsed if isinstance(resume.raw_parsed, dict) else {}
    total = _attr(resume, "experience_total_months")
    months = _attr(resume, "experience_months")
    years = _attr(resume, "years_experience")
    if profile is not None:
        if total is None:
            total = _attr(profile, "experience_total_months")
        if months is None and _attr(profile, "experience_months") is not None:
            months = _attr(profile, "experience_months")
        if years is None:
            years = _attr(profile, "years_experience")
    if total is None:
        total = raw.get("experience_total_months")
    if months is None:
        months = raw.get("experience_months")
    if years is None:
        years = raw.get("years_experience")
    if total is not None:
        total = int(total)
        years = total // 12
        months = total % 12
    elif years is not None:
        years = int(years)
        months = int(months or 0)
        total = years * 12 + months
    else:
        months = None
    return {
        "years_experience": years,
        "experience_months": months,
        "experience_total_months": total,
    }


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


async def _attach_chunks_and_embeddings(
    db: AsyncSession,
    resume_record: Resume,
    parsed_dict: Dict[str, Any],
    profile: Any,
) -> int:
    candidate_name = (parsed_dict.get("name") or resume_record.name or "Candidate").strip()
    chunk_source = dict(profile.profile_json or parsed_dict or {})
    if not chunk_source.get("certifications"):
        chunk_source["certifications"] = parsed_dict.get("certifications") or []
    chunks: List[ChunkItem] = chunk_resume(chunk_source)
    if not chunks:
        chunks = [
            ChunkItem(
                chunk_type="summary",
                chunk_text=f"Professional Summary: Candidate {candidate_name}",
            )
        ]
    chunk_texts = [c.chunk_text for c in chunks]
    embeddings = await asyncio.to_thread(
        embed_batch,
        chunk_texts,
        None,
        768,
        "RETRIEVAL_DOCUMENT",
    )
    if len(embeddings) != len(chunks):
        raise RuntimeError(
            f"Embedding count mismatch: {len(embeddings)} vectors for {len(chunks)} chunks."
        )
    chunk_records = [
        ResumeChunk(
            resume_id=resume_record.id,
            chunk_type=chunk_item.chunk_type,
            chunk_text=chunk_item.chunk_text,
            embedding=emb,
        )
        for chunk_item, emb in zip(chunks, embeddings)
    ]
    db.add_all(chunk_records)
    return len(chunk_records)


async def persist_resume_pipeline(
    parsed_dict: Dict[str, Any],
    db: AsyncSession,
    *,
    source_label: str = "Resume",
) -> Dict[str, Any]:
    """Save resume JSON, current candidate profile, chunks, and embeddings."""
    if parsed_dict.get("raw_text"):
        parsed_dict = normalize_resume_data(parsed_dict, raw_text=parsed_dict.get("raw_text"))
    else:
        parsed_dict = normalize_resume_data(parsed_dict)
    label_from_payload = str(parsed_dict.pop("source_label", "") or "").strip()
    effective_label = (label_from_payload or source_label or "Resume").strip()[:120]
    requested_cid = parsed_dict.pop("candidateId", None) or parsed_dict.pop("candidate_id", None)
    requested_ver = parsed_dict.pop("resumeVersion", None)
    profile_json = build_validated_profile(parsed_dict)
    candidate_name = (profile_json.get("name") or "Candidate").strip()
    try:
        candidate_row, version_number, code = await resolve_candidate_for_ingest(
            db,
            parsed_dict,
            requested_candidate_id=requested_cid,
            requested_version=int(requested_ver) if requested_ver is not None else None,
        )
    except CandidateIngestError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    resume_record = Resume(
        candidate_id=candidate_row.id,
        version_number=version_number,
        resume_code=code,
        source_label=effective_label,
        headline=parsed_dict.get("headline"),
        name=candidate_name,
        raw_parsed=parsed_dict,
    )
    db.add(resume_record)
    await db.flush()
    if not candidate_row.scoring_resume_id:
        candidate_row.scoring_resume_id = resume_record.id

    profile = await upsert_candidate_profile(
        db=db,
        resume=resume_record,
        parsed=parsed_dict,
        status="approved",
    )

    chunks_count = await _attach_chunks_and_embeddings(db, resume_record, parsed_dict, profile)
    await db.commit()
    await db.refresh(resume_record)
    await db.refresh(profile)

    return {
        "status": "success",
        "message": "Resume saved, candidate profile approved, chunks embedded.",
        "resume_id": str(resume_record.id),
        "profile_id": str(profile.id),
        "candidate_name": candidate_name,
        "candidate_id": candidate_row.id,
        "resume_code": code,
        "resume_version": version_number,
        "candidate_key": profile.candidate_key,
        "is_current": profile.is_current,
        "profile_status": profile.status,
        "chunks_count": chunks_count,
        "embeddings_generated": chunks_count,
        "chunks": [
            {"chunk_type": c.chunk_type, "chunk_text": c.chunk_text}
            for c in chunks
        ],
        "profile": profile.to_dict(),
        "raw_parsed": parsed_dict,
    }


@router.post(
    "/parse-resume-file",
    response_model=Dict[str, Any],
    summary="Parse a resume PDF/TXT with the Python LLM parser (does not save)",
)
async def parse_resume_file(
    file: UploadFile = File(...),
    mask: bool = Query(default=False, description="Whether to mask PII in the response"),
) -> Dict[str, Any]:
    try:
        raw_text = await _extract_upload_text(file)
        if not raw_text.strip():
            raise HTTPException(status_code=400, detail="Could not extract any text from the uploaded file.")
        structured = await asyncio.to_thread(parse_resume, raw_text, mask)
        profile = build_validated_profile(structured)
        return {
            "status": "parsed",
            "saved": False,
            "file_name": file.filename,
            "raw_text": raw_text,
            "data": structured,
            "profile": profile,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("parse-resume-file failed: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse resume: {str(e)}",
        )


@router.post(
    "/ingest-resume",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Save resume, approve current candidate profile, chunk, and embed",
)
async def ingest_resume(
    payload: ResumeIngestPayload,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        parsed_dict = payload.model_dump(exclude_none=True)
        if payload.raw_text and (not payload.name or (not payload.experience and not payload.skills)):
            logger.info("Auto-parsing raw resume text with Python LLM parser...")
            llm_parsed = await asyncio.to_thread(parse_resume, payload.raw_text)
            parsed_dict.update(llm_parsed)
        return await persist_resume_pipeline(parsed_dict, db)
    except Exception as e:
        await db.rollback()
        logger.error("Failed to ingest resume: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest resume: {str(e)}",
        )


@router.post(
    "/upload-resume",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Upload PDF/TXT, parse with Python LLM, save profile, chunk, and embed",
)
async def upload_resume_file(
    file: UploadFile = File(...),
    mask: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        raw_text = await _extract_upload_text(file)
        if not raw_text.strip():
            raise HTTPException(status_code=400, detail="Could not extract any text from the uploaded file.")
        structured_data = await asyncio.to_thread(parse_resume, raw_text, mask)
        label = (file.filename or "Resume").rsplit(".", 1)[0][:120]
        return await persist_resume_pipeline(structured_data, db, source_label=label)
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("upload-resume failed: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process uploaded resume: {str(e)}",
        )


@router.post(
    "/parse-resume",
    response_model=Dict[str, Any],
    summary="Parse raw resume text into structured JSON (Python LLM)",
)
async def parse_resume_endpoint(
    raw_text: str = Body(..., embed=True),
    mask: bool = Query(default=False),
) -> Dict[str, Any]:
    try:
        structured = await asyncio.to_thread(parse_resume, raw_text, mask)
        return {
            "status": "parsed",
            "saved": False,
            "raw_text": raw_text,
            "data": structured,
            "profile": build_validated_profile(structured),
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse resume text: {str(e)}",
        )


@router.get(
    "/candidates/next-id",
    response_model=Dict[str, Any],
    summary="Preview next candidate id and first resume code",
)
async def preview_next_candidate(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    candidate_id = await next_candidate_id(db)
    return {
        "candidateId": candidate_id,
        "resumeVersion": 1,
        "resumeCode": resume_code(candidate_id, 1),
    }


@router.get(
    "/candidates/check",
    response_model=Dict[str, Any],
    summary="Check candidate id and resume version availability",
)
async def check_candidate_id(
    candidate_id: str,
    resume_version: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    normalized = normalize_candidate_id(candidate_id)
    valid = is_valid_candidate_id(normalized) if normalized else False
    exists = False
    version = 1
    version_available = False
    code = None
    if valid:
        exists = await candidate_id_exists(db, normalized)
        if resume_version is not None:
            version = max(1, int(resume_version))
        elif exists:
            version = await next_resume_version(db, normalized)
        else:
            version = 1
        code = resume_code(normalized, version)
        version_available = not await resume_version_exists(db, normalized, version)
    return {
        "candidateId": normalized,
        "valid": valid,
        "exists": exists,
        "resumeVersion": version,
        "resumeCode": code,
        "versionAvailable": version_available,
    }


async def _list_candidate_versions(db: AsyncSession) -> List[Dict[str, Any]]:
    result = await db.execute(
        select(Resume)
        .options(selectinload(Resume.profiles), selectinload(Resume.candidate))
        .order_by(Resume.created_at.desc())
    )
    resumes = result.scalars().unique().all()

    embedded_by_resume: Dict[UUID, int] = {}
    if resumes:
        counts_res = await db.execute(
            select(ResumeChunk.resume_id, func.count(ResumeChunk.id).label("embedded_count"))
            .where(
                ResumeChunk.resume_id.in_([r.id for r in resumes]),
                ResumeChunk.embedding.is_not(None),
            )
            .group_by(ResumeChunk.resume_id)
        )
        embedded_by_resume = {
            row.resume_id: int(row.embedded_count or 0) for row in counts_res.all()
        }

    by_candidate: Dict[str, List[Resume]] = {}
    for resume in resumes:
        if resume.candidate_id:
            by_candidate.setdefault(resume.candidate_id, []).append(resume)

    scoring_map: Dict[str, UUID] = {}
    if by_candidate:
        cand_res = await db.execute(select(Candidate).where(Candidate.id.in_(by_candidate.keys())))
        scoring_map = build_scoring_resume_id_map(cand_res.scalars().all(), by_candidate)

    resume_codes = {str(r.id): r.resume_code for r in resumes}
    items: List[Dict[str, Any]] = []
    for resume in resumes:
        current_profile = next((p for p in (resume.profiles or []) if p.is_current), None)
        duration = _experience_duration_values(resume, current_profile)
        headline = resume.headline
        if not headline and resume.candidate is not None:
            headline = resume.candidate.headline
        if not headline and isinstance(resume.raw_parsed, dict):
            headline = resume.raw_parsed.get("headline")
        embedded_count = embedded_by_resume.get(resume.id, 0)
        domain = resume.domain or (current_profile.domain if current_profile else None)
        target_role = _target_role_name(headline, resume, current_profile)
        scoring_id = scoring_map.get(resume.candidate_id or "")
        scoring_id_str = str(scoring_id) if scoring_id else None
        items.append({
            "id": str(resume.id),
            "candidateId": resume.candidate_id,
            "resumeCode": resume.resume_code,
            "resumeVersion": resume.version_number,
            "scoringResumeId": scoring_id_str,
            "scoringResumeCode": resume_codes.get(scoring_id_str or "") if scoring_id_str else None,
            "isScoringVersion": scoring_id_str == str(resume.id) if scoring_id_str else False,
            "sourceLabel": resume.source_label or "Resume",
            "headline": headline,
            "targetRoleName": target_role or None,
            "name": resume.name,
            "domain": domain,
            **duration,
            "created_at": resume.created_at.isoformat() if resume.created_at else None,
            "ready": embedded_count > 0,
            "profile": current_profile.to_dict() if current_profile else None,
        })
    return items


@router.get(
    "/candidates",
    response_model=Dict[str, Any],
    summary="List saved candidate resume versions (library)",
)
async def list_candidates(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    items = await _list_candidate_versions(db)
    return {"count": len(items), "candidates": items}


@router.get(
    "/resumes",
    response_model=Dict[str, Any],
    summary="List saved resume versions (alias of /candidates)",
    include_in_schema=False,
)
async def list_resumes(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    items = await _list_candidate_versions(db)
    return {"count": len(items), "resumes": items, "candidates": items}


@router.get(
    "/candidate-profiles",
    response_model=Dict[str, Any],
    summary="List current approved candidate profiles",
)
async def list_candidate_profiles(
    current_only: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = select(CandidateProfile).order_by(CandidateProfile.updated_at.desc())
    if current_only:
        stmt = stmt.where(CandidateProfile.is_current.is_(True))
    result = await db.execute(stmt)
    profiles = result.scalars().all()
    return {
        "count": len(profiles),
        "profiles": [p.to_dict() for p in profiles],
    }


@router.get(
    "/candidate-profiles/{profile_id}",
    response_model=Dict[str, Any],
    summary="Get one candidate profile",
)
async def get_candidate_profile(profile_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    result = await db.execute(select(CandidateProfile).where(CandidateProfile.id == profile_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Candidate profile not found")
    return profile.to_dict()


@router.get(
    "/resumes/{resume_id}",
    response_model=Dict[str, Any],
    summary="Get candidate resume, current profile, and chunks",
)
async def get_resume(resume_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    res = await db.execute(
        select(Resume)
        .options(selectinload(Resume.profiles), selectinload(Resume.candidate))
        .where(Resume.id == resume_id)
    )
    resume = res.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Candidate resume not found")

    chunks_res = await db.execute(
        select(ResumeChunk).where(ResumeChunk.resume_id == resume_id)
    )
    chunks = chunks_res.scalars().all()
    current_profile = next((p for p in (resume.profiles or []) if p.is_current), None)
    normalized = normalize_resume_data(resume.raw_parsed or {})
    profile_dict = current_profile.to_dict() if current_profile else None
    if profile_dict:
        certs = (
            profile_dict.get("certifications")
            or (profile_dict.get("profile_json") or {}).get("certifications")
            or normalized.get("certifications")
            or []
        )
        profile_dict["certifications"] = certs
        if isinstance(profile_dict.get("profile_json"), dict):
            profile_dict["profile_json"]["certifications"] = certs

    return {
        "id": str(resume.id),
        "candidateId": resume.candidate_id,
        "resumeCode": resume.resume_code,
        "resumeVersion": resume.version_number,
        "sourceLabel": resume.source_label,
        "headline": resume.headline,
        "targetRoleName": _target_role_name(resume.headline, resume, current_profile) or None,
        "name": resume.name,
        "domain": resume.domain or (current_profile.domain if current_profile else None),
        **_experience_duration_values(resume, current_profile),
        "created_at": resume.created_at.isoformat() if resume.created_at else None,
        "raw_parsed": normalized,
        "sourceRawText": (normalized.get("raw_text") if isinstance(normalized, dict) else None) or "",
        "profile": profile_dict,
        "chunks_count": len(chunks),
        "embeddings_count": sum(1 for c in chunks if c.embedding is not None),
        "chunks": [
            {
                "id": str(c.id),
                "chunk_type": c.chunk_type,
                "chunk_text": c.chunk_text,
                "has_embedding": c.embedding is not None,
            }
            for c in chunks
        ],
    }


@router.put(
    "/resumes/{resume_id}",
    response_model=Dict[str, Any],
    summary="Update a saved resume version, profile, and re-embed chunks",
)
async def update_resume(
    resume_id: str,
    payload: ResumeIngestPayload,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    res = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = res.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Candidate resume not found")
    try:
        parsed_dict = payload.model_dump(exclude_none=True)
        parsed_dict.pop("candidateId", None)
        parsed_dict.pop("candidate_id", None)
        parsed_dict.pop("resumeVersion", None)
        parsed_dict.pop("source_label", None)
        if parsed_dict.get("raw_text"):
            parsed_dict = normalize_resume_data(parsed_dict, raw_text=parsed_dict.get("raw_text"))
        else:
            parsed_dict = normalize_resume_data(parsed_dict)
        profile_json = build_validated_profile(parsed_dict)
        candidate_name = (profile_json.get("name") or "Candidate").strip()
        resume.name = candidate_name
        resume.headline = parsed_dict.get("headline")
        resume.raw_parsed = parsed_dict
        profile = await upsert_candidate_profile(db=db, resume=resume, parsed=parsed_dict, status="approved")
        await db.execute(delete(ResumeChunk).where(ResumeChunk.resume_id == resume.id))
        chunks_count = await _attach_chunks_and_embeddings(db, resume, parsed_dict, profile)
        await db.commit()
        await db.refresh(resume)
        await db.refresh(profile)
        return {
            "status": "success",
            "message": "Resume updated and re-embedded.",
            "resume_id": str(resume.id),
            "chunks_count": chunks_count,
        }
    except Exception as e:
        await db.rollback()
        logger.error("Failed to update resume: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update resume: {str(e)}",
        )


@router.patch(
    "/candidates/{candidate_id}/scoring-resume",
    response_model=Dict[str, Any],
    summary="Choose which resume version is used for job matching",
)
async def set_scoring_resume(
    candidate_id: str,
    body: Dict[str, Any] = Body(...),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    normalized = normalize_candidate_id(candidate_id)
    if not is_valid_candidate_id(normalized):
        raise HTTPException(status_code=400, detail="Use format HS-C-### (e.g. HS-C-007).")
    resume_id = body.get("resume_id") or body.get("resumeId")
    if not resume_id:
        raise HTTPException(status_code=400, detail="resume_id is required.")

    candidate = await db.get(Candidate, normalized)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found.")

    res = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.candidate_id == normalized)
    )
    resume = res.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=400, detail="Resume does not belong to this candidate.")

    candidate.scoring_resume_id = resume.id
    await db.commit()
    return {
        "candidateId": normalized,
        "scoringResumeId": str(resume.id),
        "scoringResumeCode": resume.resume_code,
    }


@router.delete(
    "/resumes/{resume_id}",
    response_model=Dict[str, Any],
    summary="Delete one resume version (chunks and profiles cascade)",
)
async def delete_resume_version(resume_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    res = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = res.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Candidate resume not found.")

    candidate_id = resume.candidate_id
    code = resume.resume_code
    if candidate_id:
        await reassign_scoring_after_resume_delete(db, candidate_id, resume.id)
    await db.execute(delete(ResumeChunk).where(ResumeChunk.resume_id == resume.id))
    await db.execute(delete(CandidateProfile).where(CandidateProfile.resume_id == resume.id))
    await db.execute(delete(Resume).where(Resume.id == resume.id))
    await db.commit()
    return {"status": "deleted", "resume_id": resume_id, "resume_code": code, "candidate_id": candidate_id}


@router.delete(
    "/candidates/{candidate_id}",
    response_model=Dict[str, Any],
    summary="Delete a candidate and every resume version",
)
async def delete_candidate_profile(
    candidate_id: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    normalized = normalize_candidate_id(candidate_id)
    if not is_valid_candidate_id(normalized):
        raise HTTPException(status_code=400, detail="Use format HS-C-### (e.g. HS-C-007).")
    candidate = await db.get(Candidate, normalized)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found.")

    res = await db.execute(select(Resume).where(Resume.candidate_id == normalized))
    resumes = list(res.scalars().all())
    for resume in resumes:
        await db.execute(delete(ResumeChunk).where(ResumeChunk.resume_id == resume.id))
        await db.execute(delete(CandidateProfile).where(CandidateProfile.resume_id == resume.id))
    await db.execute(delete(Resume).where(Resume.candidate_id == normalized))
    await db.execute(delete(Candidate).where(Candidate.id == normalized))
    await db.commit()
    return {
        "status": "deleted",
        "candidate_id": normalized,
        "versions_removed": len(resumes),
    }
