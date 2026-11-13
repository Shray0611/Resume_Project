"""
routers/resume_router.py
────────────────────────
FastAPI router for Candidate Resume Ingestion, LLM Parsing, and Chunk Embedding.

Endpoints:
  POST /api/v1/ingest-resume
    - Ingests parsed resume JSON (or raw text with auto LLM parsing)
    - Performs strict Phase 3 chunking (Summary, Skills, Job bullets with context, Projects)
    - Batch embeds chunks via Gemini with task_type="RETRIEVAL_DOCUMENT" (768-d)
    - Saves to `resumes` and `resume_chunks` tables
  POST /api/v1/upload-resume
    - Accepts PDF or TXT file upload (multipart/form-data)
    - Automatically extracts text from PDF
    - Parses structured JSON via unified LLM service (with optional PII masking)
    - Automatically chunks, embeds, and saves to database
  POST /api/v1/parse-resume
    - Parses raw resume text into uniform structured JSON
  GET /api/v1/resumes/{resume_id}
    - Retrieves candidate metadata and all generated chunks
"""

import logging
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Body, UploadFile, File, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from db.session import get_db
from db.models import Resume, ResumeChunk
from schemas.llm_schemas import ResumeIngestPayload
from services.resume_chunker import chunk_resume, ChunkItem
from services.embedding import embed_batch
from services.llm_parser import (
    parse_resume,
    extract_text_from_pdf,
    mask_pii,
    normalize_resume_data,
)

logger = logging.getLogger("resume_router")
router = APIRouter(prefix="/api/v1", tags=["Resumes"])


@router.post(
    "/ingest-resume",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Ingest, chunk, and embed a candidate resume",
    description=(
        "Accepts structured parsed resume JSON (or raw text for auto-parsing). "
        "Splits into isolated contextual chunks (Professional Summary, Technical Skills, "
        "Job bullets with role/company context, and Projects), generates Gemini 768-d vectors "
        "with task_type='RETRIEVAL_DOCUMENT', and saves them to pgvector."
    ),
)
async def ingest_resume(
    payload: ResumeIngestPayload,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        parsed_dict = payload.model_dump(exclude_unset=True)

        # If only raw text was provided, parse with unified LLM parser
        if payload.raw_text and (not payload.name or (not payload.experience and not payload.skills)):
            logger.info("Auto-parsing raw resume text with LLM parser...")
            llm_parsed = parse_resume(payload.raw_text)
            parsed_dict.update(llm_parsed)

        parsed_dict = normalize_resume_data(parsed_dict)
        candidate_name = (parsed_dict.get("name") or payload.name or "Candidate").strip()

        # ── 1. Save Resume Record in `resumes` table ───────────
        resume_record = Resume(
            name=candidate_name,
            raw_parsed=parsed_dict,
        )
        db.add(resume_record)
        await db.flush()  # Generates resume_record.id

        # ── 2. Chunk Resume per Phase 3 Rules ────────────────
        chunks: List[ChunkItem] = chunk_resume(parsed_dict)
        if not chunks:
            chunks = [
                ChunkItem(
                    chunk_type="summary",
                    chunk_text=f"Professional Summary: Candidate {candidate_name}",
                )
            ]

        chunk_texts = [c.chunk_text for c in chunks]

        # ── 3. Batch Embed Chunks via Gemini RETRIEVAL_DOCUMENT
        logger.info(
            f"Batch embedding {len(chunk_texts)} chunks for candidate '{candidate_name}' "
            f"with Gemini task_type='RETRIEVAL_DOCUMENT'"
        )
        embeddings = embed_batch(
            texts=chunk_texts,
            model="gemini-embedding-2",
            dimensions=768,
            task_type="RETRIEVAL_DOCUMENT",
        )

        # ── 4. Save Chunks into `resume_chunks` table ─────────
        chunk_records = []
        for chunk_item, emb in zip(chunks, embeddings):
            c_row = ResumeChunk(
                resume_id=resume_record.id,
                chunk_type=chunk_item.chunk_type,
                chunk_text=chunk_item.chunk_text,
                embedding=emb,
            )
            chunk_records.append(c_row)

        db.add_all(chunk_records)
        await db.commit()
        await db.refresh(resume_record)

        return {
            "status": "success",
            "message": "Resume ingested, chunked, and embedded successfully.",
            "resume_id": str(resume_record.id),
            "candidate_name": candidate_name,
            "chunks_count": len(chunk_records),
            "chunks": [
                {
                    "chunk_type": c.chunk_type,
                    "chunk_text": c.chunk_text,
                }
                for c in chunks
            ],
            "raw_parsed": parsed_dict,
        }

    except Exception as e:
        await db.rollback()
        logger.error(f"Failed to ingest resume: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest resume: {str(e)}",
        )


@router.post(
    "/upload-resume",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Upload PDF or TXT resume: parse with LLM, chunk, and embed",
)
async def upload_resume_file(
    file: UploadFile = File(...),
    mask: bool = Query(default=False, description="Whether to mask PII (name, email, phone)"),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Direct file uploader endpoint:
    1. Reads PDF or text file
    2. Extracts structured JSON via unified LLM parser
    3. Optionally masks PII
    4. Chunks and embeds via Gemini RETRIEVAL_DOCUMENT
    5. Saves directly to Neon database
    """
    try:
        content_bytes = await file.read()
        filename = file.filename or ""

        if filename.lower().endswith(".pdf"):
            raw_text = extract_text_from_pdf(content_bytes)
        else:
            try:
                raw_text = content_bytes.decode("utf-8")
            except UnicodeDecodeError:
                raw_text = content_bytes.decode("latin-1")

        if not raw_text.strip():
            raise HTTPException(
                status_code=400,
                detail="Could not extract any text from the uploaded file.",
            )

        # Parse with unified LLM parser
        structured_data = parse_resume(raw_text, mask=mask)

        # Ingest, chunk, and embed
        payload = ResumeIngestPayload(**structured_data)
        return await ingest_resume(payload, db=db)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in upload_resume_file: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process uploaded resume: {str(e)}",
        )


@router.post(
    "/parse-resume",
    response_model=Dict[str, Any],
    summary="Parse raw resume text into structured JSON",
)
async def parse_resume_endpoint(
    raw_text: str = Body(..., media_type="text/plain", embed=True),
    mask: bool = Query(default=False, description="Whether to mask PII"),
) -> Dict[str, Any]:
    """Parses raw text of a resume into uniform structured JSON."""
    try:
        return parse_resume(raw_text, mask=mask)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse resume text: {str(e)}",
        )


@router.get(
    "/resumes/{resume_id}",
    response_model=Dict[str, Any],
    summary="Get candidate resume and all its chunks",
)
async def get_resume(resume_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Fetches candidate resume details and its generated chunks."""
    res = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = res.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Candidate resume not found")

    chunks_res = await db.execute(
        select(ResumeChunk).where(ResumeChunk.resume_id == resume_id)
    )
    chunks = chunks_res.scalars().all()

    return {
        "id": str(resume.id),
        "name": resume.name,
        "created_at": resume.created_at.isoformat() if resume.created_at else None,
        "raw_parsed": resume.raw_parsed,
        "chunks_count": len(chunks),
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
