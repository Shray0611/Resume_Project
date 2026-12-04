"""Map parsed resumes to HS-C-### candidates and versioned resume rows."""

from typing import Any, Dict, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Candidate, Resume
from services.candidate_ids import next_candidate_id, next_resume_version, resume_code
from services.llm_parser import make_candidate_key


async def resolve_candidate_for_ingest(
    db: AsyncSession,
    parsed: Dict[str, Any],
) -> Tuple[Candidate, int, str]:
    """
    Find or create a Candidate for this identity key and return the next resume version.
    """
    candidate_key = make_candidate_key(parsed)
    display_name = str(parsed.get("name") or "Candidate").strip()
    headline = str(parsed.get("headline") or "").strip() or None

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