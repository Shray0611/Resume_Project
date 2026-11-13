"""
db/models.py
────────────
SQLAlchemy ORM models for the AI Resume Screening Engine.

Tables
──────
  jds              – Complete Job Description metadata, scalar fields & suggested_flags (JSONB)
  jd_requirements  – Embeddable requirement vectors (768-d) linked to jds
  resumes          – Candidate metadata & raw parsed JSON
  resume_chunks    – Isolated candidate resume chunks + 768-d embedding
"""

import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List

from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import DeclarativeBase, relationship
from pgvector.sqlalchemy import Vector


class Base(DeclarativeBase):
    pass


# ── 1. Job Descriptions ─────────────────────────────────────
class JD(Base):
    """
    Stores all 27+ company and position scalar fields, HTML metadata,
    and the suggested_flags (green/red) JSONB payload.
    Holds NO vector columns.
    """

    __tablename__ = "jds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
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
    employment_type = Column(String(100), nullable=True)
    yoe = Column(String(100), nullable=True)
    min_experience = Column(Integer, nullable=True)
    positions = Column(Integer, default=1, nullable=False)
    h1b_sponsorship = Column(Boolean, default=False, nullable=False)
    visa_sponsored = Column(Boolean, default=False, nullable=False)
    interview_stages = Column(Text, nullable=True)
    responsibilities = Column(Text, nullable=True)
    requirements = Column(Text, nullable=True)
    benefits = Column(Text, nullable=True)
    responsibilities_html = Column(Text, nullable=True)
    requirements_html = Column(Text, nullable=True)
    benefits_html = Column(Text, nullable=True)
    suggested_flags = Column(
        JSONB,
        default=lambda: {"green": [], "red": []},
        nullable=False,
    )
    raw_payload = Column(JSONB, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationship to embeddable requirement vectors
    requirements_rel = relationship(
        "JDRequirement",
        back_populates="jd",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self) -> Dict[str, Any]:
        """Serializes the JD to the expected JSON schema."""
        return {
            "id": str(self.id),
            "title": self.title,
            "company": self.company,
            "industry": self.industry,
            "fundingStage": self.funding_stage,
            "companySize": self.company_size,
            "companyWebsite": self.company_website,
            "companyLogoUrl": self.company_logo_url,
            "status": self.status,
            "workLocation": self.work_location,
            "location": self.location,
            "salaryMin": self.salary_min,
            "salaryMax": self.salary_max,
            "currency": self.currency,
            "equityMin": self.equity_min,
            "equityMax": self.equity_max,
            "jobCategory": self.job_category,
            "employmentType": self.employment_type,
            "yoe": self.yoe,
            "positions": self.positions,
            "h1bSponsorship": self.h1b_sponsorship,
            "interviewStages": self.interview_stages,
            "responsibilities": self.responsibilities,
            "requirements": self.requirements,
            "benefits": self.benefits,
            "responsibilitiesHtml": self.responsibilities_html,
            "requirementsHtml": self.requirements_html,
            "benefitsHtml": self.benefits_html,
            "suggested_flags": self.suggested_flags or {"green": [], "red": []},
            "embeddable_requirements": [r.text for r in (self.requirements_rel or [])],
            "created_at": self.created_at.isoformat() if self.created_at else None,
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


# ── 3. Resumes ───────────────────────────────────────────────
class Resume(Base):
    """
    Candidate-level record with raw parsed JSON.
    Holds NO vector columns.
    """

    __tablename__ = "resumes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(300), nullable=False)
    raw_parsed = Column(JSONB, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    chunks = relationship(
        "ResumeChunk", back_populates="resume", cascade="all, delete-orphan"
    )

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
