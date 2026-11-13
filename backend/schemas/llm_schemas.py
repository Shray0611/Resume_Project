"""
schemas/llm_schemas.py
──────────────────────
Structured schemas matching the LLM extraction outputs.
These align 1:1 with the database models so parsed LLM outputs
can be validated, embedded, and inserted cleanly.
"""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────
# 1. Job Description LLM Output Schemas
# ─────────────────────────────────────────────────────────────

class JDRequirementItem(BaseModel):
    """
    Individual requirement or responsibility extracted from JD.
    """
    text: str = Field(
        ...,
        description="The exact text of the requirement or responsibility."
    )
    type: Literal["requirement", "responsibility"] = Field(
        ...,
        description="Type: 'requirement' for mandatory/preferred qualifications, 'responsibility' for daily duties."
    )
    weight: float = Field(
        default=1.0,
        ge=0.1,
        le=5.0,
        description="Importance weight between 0.1 and 5.0 (e.g. 1.0 = standard, 2.0 = critical requirement)."
    )


class JDParsedOutput(BaseModel):
    """
    Structured output schema for LLM Job Description extraction.
    Maps directly to `jds` and `jd_requirements` tables.
    """
    title: str = Field(..., description="Job title, e.g. 'Senior Python Backend Engineer'")
    company: str = Field(..., description="Company name, e.g. 'Acme Corp'")
    min_experience: Optional[int] = Field(
        None,
        description="Minimum years of experience required (e.g. 3, 5). Null if not specified."
    )
    location: Optional[str] = Field(
        None,
        description="Job location or 'Remote' / 'Hybrid'."
    )
    visa_sponsored: bool = Field(
        default=False,
        description="True if visa sponsorship is explicitly mentioned as available."
    )
    requirements: List[JDRequirementItem] = Field(
        default_factory=list,
        description="Extracted list of requirements and responsibilities."
    )


# ─────────────────────────────────────────────────────────────
# 2. Candidate Resume LLM Output Schemas
# ─────────────────────────────────────────────────────────────

class ResumeChunkItem(BaseModel):
    """
    An isolated semantic chunk from the candidate's resume to be embedded.
    """
    chunk_type: str = Field(
        ...,
        description="Section or type: e.g. 'experience', 'education', 'skills', 'projects', 'certifications'."
    )
    chunk_text: str = Field(
        ...,
        description="Concise, contextual text block representing this chunk."
    )


class ResumeParsedOutput(BaseModel):
    """
    Structured output schema for LLM Resume extraction.
    Maps directly to `resumes` and `resume_chunks` tables.
    """
    name: str = Field(..., description="Candidate's full name.")
    raw_parsed: dict = Field(
        default_factory=dict,
        description="Full raw structured JSON of the candidate's resume (contact, history, skills, etc.)."
    )
    chunks: List[ResumeChunkItem] = Field(
        default_factory=list,
        description="Isolated chunks generated for vector similarity search."
    )

