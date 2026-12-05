"""
db/models.py
────────────
SQLAlchemy ORM models for the AI Resume Screening Engine.

Tables
──────
  jds                 – Complete Job Description metadata, scalar fields & suggested_flags (JSONB)
  jd_requirements     – Embeddable requirement vectors (768-d) linked to jds
  resumes             – Candidate metadata & raw parsed JSON (source for chunking)
  resume_chunks       – Isolated candidate resume chunks + 768-d embedding
  candidate_profiles  – Structured, validated, one current approved profile per candidate
"""

import uuid
from datetime import datetime, timezone
from typing import Dict, Any

from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import DeclarativeBase, relationship
from pgvector.sqlalchemy import Vector


class Base(DeclarativeBase):
    pass


class Country(Base):
    """Two-letter country code is the key. The dial code only builds the phone string."""

    __tablename__ = "countries"

    code = Column(String(2), primary_key=True)
    name = Column(String(80), nullable=False, unique=True)
    dial_code = Column(String(8), nullable=False, default="")


class State(Base):
    __tablename__ = "states"
    __table_args__ = (
        UniqueConstraint("country_code", "name", name="uq_states_country_code_name"),
    )

    code = Column(String(16), primary_key=True)
    country_code = Column(String(2), ForeignKey("countries.code"), nullable=False)
    name = Column(String(120), nullable=False)


class City(Base):
    __tablename__ = "cities"

    code = Column(String(32), primary_key=True)
    state_code = Column(String(16), ForeignKey("states.code"), nullable=True)
    country_code = Column(String(2), ForeignKey("countries.code"), nullable=False)
    name = Column(String(120), nullable=False)


# ── 1. Roles (HS-001 …) ────────────────────────────────────
class Role(Base):
    """A hiring opening. Each saved JD version belongs to one role."""

    __tablename__ = "roles"

    id = Column(String(16), primary_key=True)
    title = Column(String(300), nullable=False)
    company = Column(String(300), nullable=False)
    company_type = Column(String(32), default="Client", nullable=False)
    hiring_contact = Column(JSONB, nullable=True)
    status = Column(String(50), default="open", nullable=False)
    scoring_jd_id = Column(
        UUID(as_uuid=True),
        ForeignKey("jds.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        nullable=False,
    )

    jds = relationship(
        "JD",
        back_populates="role",
        foreign_keys="JD.role_id",
        lazy="selectin",
    )
    scoring_jd = relationship(
        "JD",
        foreign_keys=[scoring_jd_id],
        uselist=False,
        lazy="selectin",
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "roleId": self.id,
            "title": self.title,
            "company": self.company,
            "companyType": self.company_type,
            "hiringContact": self.hiring_contact if isinstance(self.hiring_contact, dict) else None,
            "status": self.status,
            "scoringJdId": str(self.scoring_jd_id) if self.scoring_jd_id else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ── 2. Job Descriptions (HS-001-01 …) ──────────────────────
class JD(Base):
    """
    Stores company and position fields, domain, the years floor,
    and the suggested_flags (green/red) JSONB payload.
    Holds NO vector columns.
    """

    __tablename__ = "jds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role_id = Column(String(16), ForeignKey("roles.id", ondelete="CASCADE"), nullable=True)
    version_number = Column(Integer, default=1, nullable=False)
    jd_code = Column(String(32), unique=True, nullable=True)
    title = Column(String(300), nullable=False)
    company = Column(String(300), nullable=False)
    industry = Column(String(150), nullable=True)
    funding_stage = Column(String(100), nullable=True)
    company_size = Column(String(100), nullable=True)
    company_website = Column(String(500), nullable=True)
    company_logo_url = Column(String(500), nullable=True)
    status = Column(String(50), default="active", nullable=False)
    work_location = Column(String(100), nullable=True)
    location = Column(String(300), nullable=True)
    salary_min = Column(Float, nullable=True)
    salary_max = Column(Float, nullable=True)
    currency = Column(String(10), default="USD", nullable=False)
    equity_min = Column(Float, nullable=True)
    equity_max = Column(Float, nullable=True)
    job_category = Column(String(150), nullable=True)
    domain = Column(String(50), nullable=True)
    employment_type = Column(String(100), nullable=True)
    yoe = Column(String(100), nullable=True)
    min_experience = Column(Integer, nullable=True)
    min_experience_months = Column(Integer, default=0, nullable=False)
    max_experience = Column(Integer, nullable=True)
    max_experience_months = Column(Integer, default=0, nullable=False)
    country_code = Column(String(2), ForeignKey("countries.code", ondelete="SET NULL"), nullable=True)
    state_code = Column(String(16), ForeignKey("states.code", ondelete="SET NULL"), nullable=True)
    city_code = Column(String(32), ForeignKey("cities.code", ondelete="SET NULL"), nullable=True)
    positions = Column(Integer, default=1, nullable=False)
    h1b_sponsorship = Column(Boolean, default=False, nullable=False)
    visa_sponsored = Column(Boolean, default=False, nullable=False)
    interview_stages = Column(Text, nullable=True)
    role_summary = Column(Text, nullable=True)
    company_summary = Column(Text, nullable=True)
    responsibilities = Column(Text, nullable=True)
    requirements = Column(Text, nullable=True)
    benefits = Column(Text, nullable=True)
    suggested_flags = Column(
        JSONB,
        default=lambda: {"green": [], "red": []},
        nullable=False,
    )
    raw_payload = Column(JSONB, nullable=True)
    match_similarity_bar = Column(Integer, default=50, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    role = relationship(
        "Role",
        back_populates="jds",
        foreign_keys=[role_id],
        lazy="selectin",
    )
    requirements_rel = relationship(
        "JDRequirement",
        back_populates="jd",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self) -> Dict[str, Any]:
        """Serializes the JD to the expected JSON schema."""
        raw = self.raw_payload if isinstance(self.raw_payload, dict) else {}
        hiring_contact = raw.get("hiringContact")
        if not hiring_contact and (raw.get("contactName") or raw.get("contactEmail")):
            hiring_contact = {
                "name": raw.get("contactName"),
                "email": raw.get("contactEmail"),
            }
        return {
            "id": str(self.id),
            "roleId": self.role_id,
            "jdCode": self.jd_code,
            "jdVersion": self.version_number,
            "title": self.title,
            "company": self.company,
            "companyType": raw.get("companyType") or "Client",
            "contactName": raw.get("contactName"),
            "contactEmail": raw.get("contactEmail"),
            "hiringContact": hiring_contact,
            "industry": self.industry,
            "fundingStage": self.funding_stage,
            "companySize": self.company_size,
            "companyWebsite": self.company_website,
            "companyLogoUrl": self.company_logo_url,
            "status": self.status,
            "workLocation": self.work_location,
            "location": _stored_place(self.raw_payload, self.location),
            "salaryMin": self.salary_min,
            "salaryMax": self.salary_max,
            "currency": self.currency,
            "equityMin": self.equity_min,
            "equityMax": self.equity_max,
            "jobCategory": self.job_category,
            "domain": self.domain or (
                (self.raw_payload or {}).get("domain") if isinstance(self.raw_payload, dict) else None
            ),
            "employmentType": self.employment_type,
            "yoe": self.yoe,
            "minExperience": self.min_experience,
            "maxExperience": self.max_experience,
            "minExperienceMonths": self.min_experience_months,
            "maxExperienceMonths": self.max_experience_months,
            "positions": self.positions,
            "h1bSponsorship": self.h1b_sponsorship,
            "interviewStages": self.interview_stages,
            "roleSummary": self.role_summary or raw.get("roleSummary"),
            "companySummary": self.company_summary or raw.get("companySummary"),
            "responsibilities": self.responsibilities,
            "requirements": self.requirements,
            "benefits": self.benefits,
            "suggested_flags": self.suggested_flags or {"green": [], "red": []},
            "embeddable_requirements": [r.text for r in (self.requirements_rel or [])],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "roleStatus": _posting_status_label(self.status),
            "roleKey": self.role_id,
        }

    def __repr__(self) -> str:
        return f"<JD {self.title!r} @ {self.company!r}>"


# ── 2. JD Requirements ──────────────────────────────────────
class JDRequirement(Base):
    """
    Individual requirement vector record.
    req_type = 'requirement'
    embedding = 768-dimensional vector (Gemini embedding-2)
    weight = 1.0 numeric
    """

    __tablename__ = "jd_requirements"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    jd_id = Column(
        UUID(as_uuid=True),
        ForeignKey("jds.id", ondelete="CASCADE"),
        nullable=False,
    )
    text = Column(Text, nullable=False)
    req_type = Column(String(50), nullable=False, default="requirement")
    type = Column(String(50), nullable=False, default="requirement")  # backward compat
    weight = Column(Float, nullable=False, default=1.0)
    embedding = Column(Vector(768), nullable=True)

    jd = relationship("JD", back_populates="requirements_rel")

    def __repr__(self) -> str:
        return f"<JDRequirement {self.req_type!r}: {self.text[:40]!r}>"


# ── 2b. Candidates (HS-C-001 …) ─────────────────────────────
class Candidate(Base):
    """Logical person; each ingested resume row is a version under one candidate."""

    __tablename__ = "candidates"

    id = Column(String(16), primary_key=True)
    candidate_key = Column(String(500), unique=True, nullable=False)
    display_name = Column(String(300), nullable=False)
    headline = Column(Text, nullable=True)
    scoring_resume_id = Column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        nullable=False,
    )

    resumes = relationship(
        "Resume",
        back_populates="candidate",
        foreign_keys="Resume.candidate_id",
        lazy="selectin",
    )
    scoring_resume = relationship(
        "Resume",
        foreign_keys=[scoring_resume_id],
        uselist=False,
        lazy="selectin",
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "candidateId": self.id,
            "displayName": self.display_name,
            "headline": self.headline,
            "scoringResumeId": str(self.scoring_resume_id) if self.scoring_resume_id else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ── 3. Resumes ───────────────────────────────────────────────
class Resume(Base):
    """
    Candidate-level record with raw parsed JSON.
    Holds NO vector columns.
    """

    __tablename__ = "resumes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id = Column(String(16), ForeignKey("candidates.id", ondelete="SET NULL"), nullable=True)
    version_number = Column(Integer, default=1, nullable=False)
    resume_code = Column(String(32), unique=True, nullable=True)
    source_label = Column(String(120), default="Resume", nullable=False)
    headline = Column(Text, nullable=True)
    style = Column(String(32), default="traditional", nullable=False)
    name = Column(String(300), nullable=False)
    domain = Column(String(50), nullable=True)
    years_experience = Column(Integer, nullable=True)
    experience_months = Column(Integer, default=0, nullable=False)
    experience_total_months = Column(Integer, nullable=True)
    match_similarity_bar = Column(Integer, default=50, nullable=False)
    raw_parsed = Column(JSONB, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    candidate = relationship(
        "Candidate",
        back_populates="resumes",
        foreign_keys=[candidate_id],
        lazy="selectin",
    )
    chunks = relationship(
        "ResumeChunk", back_populates="resume", cascade="all, delete-orphan"
    )
    profiles = relationship(
        "CandidateProfile",
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self, include_chunks: bool = False) -> Dict[str, Any]:
        current_profile = next(
            (p for p in (self.profiles or []) if p.is_current),
            (self.profiles[0] if self.profiles else None),
        )
        data: Dict[str, Any] = {
            "id": str(self.id),
            "candidateId": self.candidate_id,
            "resumeCode": self.resume_code,
            "resumeVersion": self.version_number,
            "sourceLabel": self.source_label,
            "headline": self.headline,
            "name": self.name,
            "domain": self.domain,
            "years_experience": self.years_experience,
            "experience_months": self.experience_months or 0,
            "experience_total_months": self.experience_total_months,
            "raw_parsed": self.raw_parsed,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "profile": current_profile.to_dict() if current_profile else None,
        }
        if include_chunks:
            data["chunks"] = [
                {
                    "id": str(c.id),
                    "chunk_type": c.chunk_type,
                    "chunk_text": c.chunk_text,
                    "has_embedding": c.embedding is not None,
                }
                for c in (self.chunks or [])
            ]
            data["chunks_count"] = len(self.chunks or [])
        return data

    def __repr__(self) -> str:
        return f"<Resume {self.name!r}>"


# ── 4. Resume Chunks ────────────────────────────────────────
class ResumeChunk(Base):
    """
    Isolated candidate resume chunk + 768-d vector embedding.
    """

    __tablename__ = "resume_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_type = Column(String(100), nullable=False)
    chunk_text = Column(Text, nullable=False)
    embedding = Column(Vector(768), nullable=True)

    resume = relationship("Resume", back_populates="chunks")

    def __repr__(self) -> str:
        return f"<ResumeChunk {self.chunk_type!r}: {self.chunk_text[:40]!r}>"


# ── 4b. Persisted JD ↔ resume matches (vector gate; shortlist) ──
class JdResumeMatch(Base):
    """Saved match for one JD version and one resume version."""

    __tablename__ = "jd_resume_matches"
    __table_args__ = (UniqueConstraint("jd_id", "resume_id", name="ux_jd_resume_matches_pair"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    jd_id = Column(UUID(as_uuid=True), ForeignKey("jds.id", ondelete="CASCADE"), nullable=False)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    candidate_id = Column(String(16), nullable=True)
    similarity_percentage = Column(Float, nullable=False)
    rank = Column(Integer, nullable=False, default=0)
    shortlisted = Column(Boolean, default=False, nullable=False)
    llm_score = Column(Float, nullable=True)
    llm_breakdown = Column(JSONB, nullable=True)
    llm_scored_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "jdId": str(self.jd_id),
            "resumeId": str(self.resume_id),
            "candidateId": self.candidate_id,
            "similarityPercentage": self.similarity_percentage,
            "rank": self.rank,
            "shortlisted": self.shortlisted,
            "origin": "role",
            "llmScore": self.llm_score,
            "llmBreakdown": self.llm_breakdown,
            "llmScoredAt": self.llm_scored_at.isoformat() if self.llm_scored_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ResumeJdMatch(Base):
    """Saved match from one resume version to one JD version. Separate from role→candidate matches."""

    __tablename__ = "resume_jd_matches"
    __table_args__ = (UniqueConstraint("resume_id", "jd_id", name="ux_resume_jd_matches_pair"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    jd_id = Column(UUID(as_uuid=True), ForeignKey("jds.id", ondelete="CASCADE"), nullable=False)
    candidate_id = Column(String(16), nullable=True)
    similarity_percentage = Column(Float, nullable=False)
    rank = Column(Integer, nullable=False, default=0)
    shortlisted = Column(Boolean, default=False, nullable=False)
    llm_score = Column(Float, nullable=True)
    llm_breakdown = Column(JSONB, nullable=True)
    llm_scored_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "resumeId": str(self.resume_id),
            "jdId": str(self.jd_id),
            "candidateId": self.candidate_id,
            "similarityPercentage": self.similarity_percentage,
            "rank": self.rank,
            "shortlisted": self.shortlisted,
            "llmScore": self.llm_score,
            "llmBreakdown": self.llm_breakdown,
            "llmScoredAt": self.llm_scored_at.isoformat() if self.llm_scored_at else None,
            "origin": "candidate",
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ── 5. Candidate Profiles ───────────────────────────────────
class CandidateProfile(Base):
    """
    Structured and validated candidate profile.
    Exactly one current approved profile is kept per candidate_key.
    Existing resumes.raw_parsed JSON remains the chunking source.
    """

    __tablename__ = "candidate_profiles"
    __table_args__ = (
        Index(
            "ux_candidate_profiles_one_current",
            "candidate_key",
            unique=True,
            postgresql_where=text("is_current IS TRUE"),
        ),
        Index("ix_candidate_profiles_resume_id", "resume_id"),
        Index("ix_candidate_profiles_candidate_key", "candidate_key"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
    )
    candidate_key = Column(String(500), nullable=False)
    full_name = Column(String(300), nullable=False)
    email = Column(String(300), nullable=True)
    phone = Column(String(100), nullable=True)
    linkedin = Column(String(500), nullable=True)
    location = Column(String(300), nullable=True)
    country_code = Column(String(2), ForeignKey("countries.code", ondelete="SET NULL"), nullable=True)
    state_code = Column(String(16), ForeignKey("states.code", ondelete="SET NULL"), nullable=True)
    city_code = Column(String(32), ForeignKey("cities.code", ondelete="SET NULL"), nullable=True)
    domain = Column(String(50), nullable=True)
    years_experience = Column(Integer, nullable=True)
    experience_months = Column(Integer, default=0, nullable=False)
    experience_total_months = Column(Integer, nullable=True)
    status = Column(String(50), nullable=False, default="approved")
    is_current = Column(Boolean, nullable=False, default=True)
    professional_summary = Column(Text, nullable=True)
    experience = Column(JSONB, nullable=False, default=list)
    skills = Column(JSONB, nullable=False, default=list)
    education = Column(JSONB, nullable=False, default=list)
    achievements_and_awards = Column(JSONB, nullable=False, default=list)
    projects = Column(JSONB, nullable=True)
    certifications = Column(JSONB, nullable=True)
    profile_json = Column(JSONB, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    resume = relationship("Resume", back_populates="profiles")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "resume_id": str(self.resume_id),
            "candidate_key": self.candidate_key,
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "linkedin": self.linkedin,
            "location": _profile_place(self),
            "domain": self.domain,
            "years_experience": self.years_experience,
            "experience_months": self.experience_months or 0,
            "experience_total_months": self.experience_total_months,
            "status": self.status,
            "is_current": self.is_current,
            "professional_summary": self.professional_summary or "",
            "experience": self.experience or [],
            "skills": self.skills or [],
            "education": self.education or [],
            "achievements_and_awards": self.achievements_and_awards or [],
            "projects": self.projects,
            "certifications": self.certifications,
            "profile_json": self.profile_json,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<CandidateProfile {self.full_name!r} current={self.is_current}>"


def _posting_status_label(value: Any) -> str:
    text = str(value or "open").strip().lower()
    if text in {"closed", "close"}:
        return "closed"
    if text in {"active", "open"}:
        return "open"
    return text or "open"


def _stored_place(payload: Any, fallback: Any) -> Dict[str, Any]:
    from services.geo_phone import nest_location

    body = payload if isinstance(payload, dict) else {}
    place = body.get("place")
    if isinstance(place, dict):
        return nest_location(place)
    location = body.get("location")
    if isinstance(location, dict):
        return nest_location(location)
    return nest_location(fallback or location)


def _profile_place(profile: "CandidateProfile") -> Dict[str, Any]:
    from services.geo_phone import nest_location

    body = profile.profile_json if isinstance(profile.profile_json, dict) else {}
    contact = body.get("contact") if isinstance(body.get("contact"), dict) else {}
    location = contact.get("location")
    if isinstance(location, dict):
        return nest_location(location)
    return nest_location(profile.location)
