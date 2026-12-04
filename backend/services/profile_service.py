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

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import CandidateProfile, Resume
from services.candidate_filters import (
    apply_experience_duration_fields,
    canonical_domain,
    resolve_experience_total_months,
)
from services.geo_phone import nest_location, place_label
from services.llm_parser import build_validated_profile, make_candidate_key, normalize_resume_data
from services.places import remember_place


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
    place = nest_location(contact.get("location"))
    ids = await remember_place(db, place)
    domain = canonical_domain(profile_json.get("domain") or normalized.get("domain"))
    apply_experience_duration_fields(
        profile_json,
        experience=profile_json.get("experience") or [],
    )
    total_months = resolve_experience_total_months(
        profile_json,
        profile_json.get("experience") or [],
    )
    years = profile_json.get("years_experience")
    exp_remainder = int(profile_json.get("experience_months") or 0)
    resume.domain = domain
    resume.years_experience = years
    resume.experience_months = exp_remainder
    resume.experience_total_months = total_months

    await db.execute(
        update(CandidateProfile)
        .where(
            CandidateProfile.is_current.is_(True),
            or_(
                CandidateProfile.candidate_key == candidate_key,
                CandidateProfile.resume_id == resume.id,
            ),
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
        linkedin=contact.get("linkedin") or None,
        location=place_label(place) or None,
        country_code=ids["country_code"],
        state_code=ids["state_code"],
        city_code=ids["city_code"],
        domain=domain,
        years_experience=years,
        experience_months=exp_remainder,
        experience_total_months=total_months,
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
