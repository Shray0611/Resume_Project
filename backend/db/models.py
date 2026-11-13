"""
db/models.py
────────────
SQLAlchemy ORM models for the AI Resume Screening Engine.

Tables
──────
  jds              – Job Description metadata & hard filters (no vectors)
  jd_requirements  – Individual JD requirements/responsibilities + 768-d embedding
  resumes          – Candidate metadata & raw parsed JSON (no vectors)
  resume_chunks    – Isolated resume chunks + 768-d embedding

Both embedding columns use HNSW indexes with vector_cosine_ops.
"""

import uuid
from datetime import datetime, timezone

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


# ── Base ────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


# ── 1. Job Descriptions ─────────────────────────────────────
class JD(Base):
    """
    Stores the UI-facing fields for a Job Description plus
    the hard filters a recruiter can toggle.
    No vector columns here.
    """

    __tablename__ = "jds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(300), nullable=False)
    company = Column(String(300), nullable=False)
    min_experience = Column(Integer, nullable=True)          # years
    location = Column(String(300), nullable=True)
    visa_sponsored = Column(Boolean, default=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # relationship → child requirements
    requirements = relationship(
        "JDRequirement", back_populates="jd", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<JD {self.title!r} @ {self.company!r}>"


# ── 2. JD Requirements ──────────────────────────────────────
class JDRequirement(Base):
    """
    One line-item from a Job Description.
    type = 'requirement' | 'responsibility'
    embedding = 768-dimensional vector (Google Gemini embedding-2)
    """

    __tablename__ = "jd_requirements"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    jd_id = Column(
        UUID(as_uuid=True),
        ForeignKey("jds.id", ondelete="CASCADE"),
        nullable=False,
    )
    text = Column(Text, nullable=False)
    type = Column(String(50), nullable=False)                # 'requirement' | 'responsibility'
    weight = Column(Float, nullable=False, default=1.0)
    embedding = Column(Vector(768), nullable=True)           # 768-d strictly

    jd = relationship("JD", back_populates="requirements")

    def __repr__(self) -> str:
        return f"<JDRequirement {self.type!r}: {self.text[:40]!r}>"


# ── 3. Resumes ───────────────────────────────────────────────
class Resume(Base):
    """
    Candidate-level record with raw parsed JSON.
    No vector columns here.
    """

    __tablename__ = "resumes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(300), nullable=False)
    raw_parsed = Column(JSONB, nullable=True)                # full parsed resume JSON
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # relationship → child chunks
    chunks = relationship(
        "ResumeChunk", back_populates="resume", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Resume {self.name!r}>"


# ── 4. Resume Chunks ────────────────────────────────────────
class ResumeChunk(Base):
    """
    An isolated piece of a candidate's resume.
    chunk_type examples: 'experience', 'education', 'skill', 'project', etc.
    embedding = 768-dimensional vector (Google Gemini embedding-2)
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
    embedding = Column(Vector(768), nullable=True)           # 768-d strictly

    resume = relationship("Resume", back_populates="chunks")

    def __repr__(self) -> str:
        return f"<ResumeChunk {self.chunk_type!r}: {self.chunk_text[:40]!r}>"

