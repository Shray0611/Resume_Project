"""Map parsed resumes to HS-C-### candidates and versioned resume rows."""

from typing import Any, Dict, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Candidate
from services.candidate_ids import (
    is_valid_candidate_id,
    next_candidate_id,
    next_resume_version,
    normalize_candidate_id,
    resume_code,
    resume_version_exists,
)
from services.llm_parser import make_candidate_key


class CandidateIngestError(ValueError):
    pass


async def resolve_candidate_for_ingest(
    db: AsyncSession,
    parsed: Dict[str, Any],
    *,
    requested_candidate_id: Optional[str] = None,
    requested_version: Optional[int] = None,
) -> Tuple[Candidate, int, str]:
    """
    Find or create a Candidate and return the resume version to save.
    When requested_candidate_id is set, use that HS-C id (create or reuse row).
    """
    candidate_key = make_candidate_key(parsed)
    display_name = str(parsed.get("name") or "Candidate").strip()
    headline = str(parsed.get("headline") or "").strip() or None

    if requested_candidate_id:
        cid = normalize_candidate_id(requested_candidate_id)
        if not is_valid_candidate_id(cid):
            raise CandidateIngestError("Use format HS-C-### (e.g. HS-C-007).")

        result = await db.execute(select(Candidate).where(Candidate.id == cid))
        candidate = result.scalar_one_or_none()

        is_new_person = candidate is None
        if is_new_person:
            candidate = Candidate(
                id=cid,
                candidate_key=candidate_key,
                display_name=display_name,
                headline=headline,
            )
            db.add(candidate)
            await db.flush()
        else:
            candidate.display_name = display_name or candidate.display_name
            if headline:
                candidate.headline = headline

        if requested_version is not None:
            version_number = int(requested_version)
        elif is_new_person:
            version_number = 1
        else:
            version_number = await next_resume_version(db, cid)

        if version_number < 1:
            raise CandidateIngestError("Resume version must be at least 1.")
        if await resume_version_exists(db, cid, version_number):
            raise CandidateIngestError(f"{resume_code(cid, version_number)} already exists.")

        return candidate, version_number, resume_code(cid, version_number)

    result = await db.execute(
        select(Candidate).where(Candidate.candidate_key == candidate_key)
    )
    candidate = result.scalar_one_or_none()

    if candidate is None:
        candidate = Candidate(
            id=await next_candidate_id(db),
            candidate_key=candidate_key,
            display_name=display_name,
            headline=headline,
        )
        db.add(candidate)
        await db.flush()
    else:
        candidate.display_name = display_name or candidate.display_name
        if headline:
            candidate.headline = headline

    version_number = await next_resume_version(db, candidate.id)
    code = resume_code(candidate.id, version_number)
    return candidate, version_number, code