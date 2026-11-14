"""
services/profile_service.py
───────────────────────────
Creates and maintains CANDIDATE_PROFILES.

Rules:
  - Structured, validated profile JSON
  - Exactly one current approved profile per candidate_key
  - Previous current rows are superseded (is_current=False)
  - Existing resumes / resume_chunks tables are left intact
"""

from datetime import datetime, timezone
from typing import Dict, Any, Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import CandidateProfile, Resume
from services.llm_parser import build_validated_profile, make_candidate_key, normalize_resume_data


def _optional_list(items: list) -> Optional[list]:
    return items if items else None


async def upsert_candidate_profile(
    db: AsyncSession,
    resume: Resume,
    parsed: Dict[str, Any],
    status: str = "approved",
) -> CandidateProfile:
    """Persist a validated current profile for this candidate."""
    normalized = normalize_resume_data(parsed)
    profile_json = build_validated_profile(normalized)
    candidate_key = make_candidate_key(profile_json)
    contact = profile_json.get("contact") or {}

    await db.execute(
        update(CandidateProfile)
        .where(
            CandidateProfile.candidate_key == candidate_key,
            CandidateProfile.is_current.is_(True),
        )
        .values(
            is_current=False,
            status="superseded",
            updated_at=datetime.now(timezone.utc),
        )
    )

    profile = CandidateProfile(
        resume_id=resume.id,
        candidate_key=candidate_key,
        full_name=profile_json["name"],
        email=contact.get("email") or None,
        phone=contact.get("phone") or None,
        location=contact.get("location") or None,
        status=status,
        is_current=True,
        professional_summary=profile_json.get("professional_summary") or "",
        experience=profile_json.get("experience") or [],
        skills=profile_json.get("skills") or [],
        education=profile_json.get("education") or [],
        achievements_and_awards=profile_json.get("achievements_and_awards") or [],
        projects=_optional_list(profile_json.get("projects") or []),
        certifications=_optional_list(profile_json.get("certifications") or []),
        profile_json=profile_json,
    )
    db.add(profile)
    await db.flush()
    return profile


async def get_current_profile_for_resume(
    db: AsyncSession,
    resume_id: UUID | str,
) -> Optional[CandidateProfile]:
    result = await db.execute(
        select(CandidateProfile)
        .where(
            CandidateProfile.resume_id == resume_id,
            CandidateProfile.is_current.is_(True),
        )
        .order_by(CandidateProfile.created_at.desc())
    )
    return result.scalar_one_or_none()
