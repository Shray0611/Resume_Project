"""
routers/resume_router.py
────────────────────────
Resume parsing (Python LLM), candidate profile save, chunking, and embedding.
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, status, Body, UploadFile, File, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from db.session import get_db
from db.models import Resume, ResumeChunk, CandidateProfile
from services.candidate_registry import resolve_candidate_for_ingest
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
router = APIRouter(prefix="/api/v1", tags=["Resumes"])


def _latest_experience(
    resume: Resume,
    profile: Optional[CandidateProfile],
) -> Tuple[str, str]:
    """Most recent role line and a short years/domain meta line for the library table."""
    jobs: List[Any] = []
    if profile is not None and isinstance(profile.experience, list):
        jobs = profile.experience
    elif isinstance(resume.raw_parsed, dict):
        raw_jobs = resume.raw_parsed.get("experience")
        if isinstance(raw_jobs, list):
            jobs = raw_jobs
    latest = jobs[0] if jobs and isinstance(jobs[0], dict) else {}
    role = str(latest.get("role") or "").strip()
    company = str(latest.get("company") or "").strip()
    if role and company:
        primary = f"{role} @ {company}"
    else:
        primary = role or company or ""
    years = resume.years_experience
    if years is None and profile is not None:
        years = profile.years_experience
    domain = resume.domain or (profile.domain if profile is not None else None)
    meta_parts: List[str] = []
    if years is not None:
        meta_parts.append(f"{years} years")
    if domain:
        meta_parts.append(str(domain))
    return primary, " · ".join(meta_parts)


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


async def persist_resume_pipeline(
    parsed_dict: Dict[str, Any],
    db: AsyncSession,
    *,
    source_label: str = "Resume",
) -> Dict[str, Any]:
    """Save resume JSON, current candidate profile, chunks, and embeddings."""
    parsed_dict = normalize_resume_data(parsed_dict)
    profile_json = build_validated_profile(parsed_dict)
    candidate_name = (profile_json.get("name") or "Candidate").strip()
    candidate_row, version_number, code = await resolve_candidate_for_ingest(db, parsed_dict)

    resume_record = Resume(
        candidate_id=candidate_row.id,
        version_number=version_number,
        resume_code=code,
        source_label=(source_label or "Resume").strip()[:120],
        headline=parsed_dict.get("headline"),
        name=candidate_name,
        raw_parsed=parsed_dict,
    )
    db.add(resume_record)
    await db.flush()

    profile = await upsert_candidate_profile(
        db=db,
        resume=resume_record,
        parsed=parsed_dict,
        status="approved",
    )

    # Chunk from validated profile JSON (existing resume_chunks table)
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
    logger.info(
        "Batch embedding %s chunks for candidate '%s' with RETRIEVAL_DOCUMENT",
        len(chunk_texts),
        candidate_name,
    )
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
        "chunks_count": len(chunk_records),
        "embeddings_generated": len(chunk_records),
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
            "data": structured,
            "profile": build_validated_profile(structured),
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse resume text: {str(e)}",
        )


@router.get(
    "/resumes",
    response_model=Dict[str, Any],
    summary="List saved resumes and their current candidate profiles",
)
async def list_resumes(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    result = await db.execute(select(Resume).order_by(Resume.created_at.desc()))
    resumes = result.scalars().all()
    items = []
    for resume in resumes:
        chunk_count_res = await db.execute(
            select(func.count(ResumeChunk.id)).where(ResumeChunk.resume_id == resume.id)
        )
        embedded_res = await db.execute(
            select(func.count(ResumeChunk.id)).where(
                ResumeChunk.resume_id == resume.id,
                ResumeChunk.embedding.is_not(None),
            )
        )
        current_profile = next((p for p in (resume.profiles or []) if p.is_current), None)
        years = resume.years_experience
        if years is None and current_profile is not None:
            years = current_profile.years_experience
        headline = resume.headline
        if not headline and resume.candidate is not None:
            headline = resume.candidate.headline
        if not headline and isinstance(resume.raw_parsed, dict):
            headline = resume.raw_parsed.get("headline")
        embedded_count = int(embedded_res.scalar() or 0)
        exp_primary, exp_meta = _latest_experience(resume, current_profile)
        items.append({
            "id": str(resume.id),
            "candidateId": resume.candidate_id,
            "resumeCode": resume.resume_code,
            "resumeVersion": resume.version_number,
            "sourceLabel": resume.source_label or "Resume",
            "headline": headline,
            "targetRoleHint": headline,
            "workExperience": exp_primary or None,
            "workExperienceMeta": exp_meta or None,
            "name": resume.name,
            "domain": resume.domain or (current_profile.domain if current_profile else None),
            "years_experience": years,
            "created_at": resume.created_at.isoformat() if resume.created_at else None,
            "ready": embedded_count > 0,
            "profile": current_profile.to_dict() if current_profile else None,
        })
    return {"count": len(items), "resumes": items}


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
    res = await db.execute(select(Resume).where(Resume.id == resume_id))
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
        "name": resume.name,
        "domain": resume.domain or (current_profile.domain if current_profile else None),
        "years_experience": resume.years_experience
        if resume.years_experience is not None
        else (current_profile.years_experience if current_profile else normalized.get("years_experience")),
        "created_at": resume.created_at.isoformat() if resume.created_at else None,
        "raw_parsed": normalized,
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
