"""
schemas/llm_schemas.py
──────────────────────
Pydantic schemas matching the Groq extraction schema for Job Descriptions,
candidate resumes, and the Phase 4 Core Matching Engine.
"""

from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field, ConfigDict, model_validator

from services.geo_phone import nest_location, place_label


# ─────────────────────────────────────────────────────────────
# 1. Job Description Schemas
# ─────────────────────────────────────────────────────────────

class SuggestedFlags(BaseModel):
    """
    Green flags (responsibilities, nice-to-haves, inferred bonus traits)
    and Red flags (dealbreakers, anti-patterns).
    No vectors are generated for these.
    """
    model_config = ConfigDict(extra="allow")

    green: List[str] = Field(
        default_factory=list,
        description="Responsibilities and nice-to-haves treated as green flags."
    )
    red: List[str] = Field(
        default_factory=list,
        description="Inferred disqualifying traits or anti-patterns."
    )

    @model_validator(mode="before")
    @classmethod
    def _drop_legacy_confirm(cls, data: Any) -> Any:
        if isinstance(data, dict) and "confirm" in data:
            data = dict(data)
            data.pop("confirm", None)
        return data


class JDIngestPayload(BaseModel):
    """
    Complete Job Description ingestion payload matching the Groq extraction schema.
    Contains all 27+ company/role fields, embeddable requirements, and suggested flags.
    """
    model_config = ConfigDict(extra="allow")

    title: str = Field(..., description="Job title, e.g. 'Senior Full-Stack Engineer'")
    company: str = Field(..., description="Company name, e.g. 'Acme Corp'")
    companyType: Optional[str] = Field(default="Client", description="Client or Prospect")
    contactName: Optional[str] = Field(default=None, description="Hiring contact name")
    contactEmail: Optional[str] = Field(default=None, description="Hiring contact email")
    industry: Optional[str] = Field(default=None, description="Industry domain")
    fundingStage: Optional[str] = Field(default=None, description="e.g. 'Series A', 'Bootstrapped'")
    companySize: Optional[str] = Field(default=None, description="e.g. '11-50 employees'")
    companyWebsite: Optional[str] = Field(default=None, description="URL to company site")
    companyLogoUrl: Optional[str] = Field(default=None, description="URL to company logo")
    status: str = Field(default="active", description="Job posting status")
    workLocation: str = Field(default="Remote", description="e.g. 'Remote', 'Onsite', 'Hybrid'")
    location: str = Field(default="", description="Readable place, such as City, State, Country")
    place: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Nested country, state, and city. Missing parts are null.",
    )
    salaryMin: Optional[float] = Field(default=None, description="Minimum base salary")
    salaryMax: Optional[float] = Field(default=None, description="Maximum base salary")
    currency: str = Field(default="USD", description="Currency symbol/code, e.g. 'USD'")
    equityMin: Optional[float] = Field(default=None, description="Min equity percentage")
    equityMax: Optional[float] = Field(default=None, description="Max equity percentage")
    jobCategory: str = Field(default="Engineering", description="e.g. 'Software Development'")
    domain: str = Field(default="Technical", description="Technical, Sales, or Marketing")
    employmentType: str = Field(default="Full-time", description="e.g. 'Full-time', 'Contract'")
    yoe: str = Field(default="", description="Years of experience as written, e.g. '3-5 years'")
    minYears: Optional[int] = Field(default=None, description="Minimum years when the posting states one")
    minExperienceMonths: Optional[int] = Field(
        default=0,
        description="Extra months on the minimum (0–11)",
    )
    maxYears: Optional[int] = Field(default=None, description="Maximum years when the posting states one")
    maxExperienceMonths: Optional[int] = Field(
        default=0,
        description="Extra months on the maximum (0–11)",
    )
    positions: int = Field(default=1, description="Number of open positions")
    h1bSponsorship: bool = Field(default=False, description="Visa / H1B sponsorship availability")
    interviewStages: Optional[str] = Field(default=None, description="Overview of interview stages")
    roleSummary: Optional[str] = Field(
        default=None,
        description="Plain-text narrative summary of the role; context only, not embedded.",
    )
    companySummary: Optional[str] = Field(
        default=None,
        description="Plain-text narrative summary of the company; context only, not embedded.",
    )
    responsibilities: str = Field(default="", description="Unused. Requirements already hold the work.")
    requirements: str = Field(default="", description="Unused. Embeddable requirements hold the work.")
    benefits: str = Field(default="", description="Plain text benefits")

    embeddable_requirements: List[str] = Field(
        default_factory=list,
        description="Single verifiable, resume-style past-tense achievements or skills to embed."
    )

    roleId: Optional[str] = Field(
        default=None,
        description="Optional opening code HS-001 when creating a new role. Auto-assigned if omitted.",
    )

    suggested_flags: SuggestedFlags = Field(
        default_factory=SuggestedFlags,
        description="Green (responsibilities & nice-to-haves) and red flags."
    )

    @model_validator(mode="before")
    @classmethod
    def _fold_location(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        location = data.get("location")
        if isinstance(location, dict) and not data.get("place"):
            data = dict(data)
            data["place"] = nest_location(location)
            data["location"] = place_label(data["place"])
        return data


class JDIngestResponse(BaseModel):
    status: str = "success"
    message: str = "Job Description ingested and embeddings generated successfully."
    jd_id: str
    requirements_count: int
    vectors_generated: int
    data: Dict[str, Any]


# ─────────────────────────────────────────────────────────────
# 2. Candidate Resume Schemas (Phase 3)
# ─────────────────────────────────────────────────────────────

class JobExperience(BaseModel):
    model_config = ConfigDict(extra="allow")

    role: str = Field(..., description="Job role/title, e.g. 'Senior Software Engineer'")
    company: str = Field(..., description="Company name, e.g. 'Stripe'")
    startDate: Optional[str] = Field(default=None)
    endDate: Optional[str] = Field(default=None)
    bullets: List[str] = Field(
        default_factory=list,
        description="List of verifiable achievement bullet points."
    )


class ProjectItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = Field(..., description="Project name")
    tech_stack: Optional[str] = Field(default=None, description="Tech stack used")
    description: str = Field(default="", description="Project description")


class ResumeIngestPayload(BaseModel):
    """
    Parsed resume payload for Phase 3 chunking and embedding.
    Accepts complete structured JSON, or raw_text to be parsed via LLM.
    """
    model_config = ConfigDict(extra="allow")

    name: Optional[str] = Field(default=None, description="Candidate name")
    email: Optional[str] = Field(default=None)
    phone: Optional[str] = Field(default=None)
    contact: Optional[Dict[str, Any]] = Field(default=None)
    summary: Optional[str] = Field(default=None, description="Professional summary")
    professional_summary: Optional[str] = Field(default=None)
    skills: Optional[Union[List[str], Dict[str, Any], str]] = Field(default=None)
    experience: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    education: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    achievements_and_awards: Optional[List[Any]] = Field(default_factory=list)
    awards: Optional[List[Any]] = Field(default=None)
    projects: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    certifications: Optional[List[Any]] = Field(default_factory=list)
    candidateId: Optional[str] = Field(default=None, description="HS-C-### for create flow")
    resumeVersion: Optional[int] = Field(default=None, description="Resume version number under candidate")
    source_label: Optional[str] = Field(default=None)
    domain: Optional[str] = Field(default=None)
    headline: Optional[str] = Field(default=None)
    years_experience: Optional[float] = Field(default=None)
    experience_months: Optional[int] = Field(
        default=None,
        description="Month remainder (0–11) with years_experience",
    )
    experience_total_months: Optional[int] = Field(
        default=None,
        description="Total career months; preferred when set",
    )
    raw_text: Optional[str] = Field(
        default=None,
        description="Optional raw resume text to auto-parse with LLM if structured fields are absent."
    )


class ResumeIngestResponse(BaseModel):
    status: str = "success"
    message: str = "Resume ingested, chunked, and embedded successfully."
    resume_id: str
    candidate_name: str
    chunks_count: int
    chunks: List[Dict[str, Any]]


# ─────────────────────────────────────────────────────────────
# 3. Matching Engine Schemas (Phase 4)
# ─────────────────────────────────────────────────────────────

class MatchRequest(BaseModel):
    jd_id: str = Field(..., description="UUID of the ingested Job Description")
    resume_id: str = Field(..., description="UUID of the candidate resume")
    min_similarity: float = Field(
        0.75,
        ge=0.5,
        le=0.95,
        description="Pass bar as a fraction. 0.75 means 75%. Lower it to include weaker matches.",
    )


class MatchJdRequest(BaseModel):
    jd_id: str = Field(..., description="UUID of the ingested Job Description")
    min_similarity: float = Field(
        0.75,
        ge=0.5,
        le=0.95,
        description="Pass bar as a fraction. 0.75 means 75%. Lower it to include weaker matches.",
    )


class MatchResumeRequest(BaseModel):
    resume_id: str = Field(..., description="UUID of the candidate resume")
    min_similarity: float = Field(
        0.75,
        ge=0.5,
        le=0.95,
        description="Pass bar as a fraction. 0.75 means 75%. Lower it to include weaker matches.",
    )


class RequirementMatchDetail(BaseModel):
    model_config = ConfigDict(extra="allow")

    requirement_id: str
    requirement_text: str
    weight: float
    best_chunk_text: str
    best_chunk_type: Optional[str]
    cosine_distance: float
    similarity_score: float
    raw_similarity: Optional[float] = None
    rerank_score: Optional[float] = None
    matched: bool = False
    evidence: Optional[str] = None
    required_terms: List[str] = Field(default_factory=list)
    missing_terms: List[str] = Field(default_factory=list)


class MatchResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    jd_id: str
    resume_id: str
    profile_id: Optional[str] = None
    candidate_name: str
    candidate_email: Optional[str] = None
    job_title: str
    company: str
    raw_average: float
    match_percentage: float
    min_similarity: float = 0.75
    passed: bool
    total_requirements: int
    matched_requirements: int = 0
    matches: List[RequirementMatchDetail]
    message: Optional[str] = None
    rank: Optional[int] = None


class ShortlistCandidate(BaseModel):
    model_config = ConfigDict(extra="allow")

    resume_id: str
    candidate_name: str
    candidate_email: Optional[str] = None
    domain: Optional[str] = None
    years_experience: Optional[int] = None
    similarity_percentage: float = 0
    rank: Optional[int] = None
    reason: Optional[str] = None


class ShortlistJob(BaseModel):
    model_config = ConfigDict(extra="allow")

    jd_id: str
    job_title: str
    company: str
    domain: Optional[str] = None
    min_years: Optional[int] = None
    max_years: Optional[int] = None
    similarity_percentage: float = 0
    rank: Optional[int] = None
    reason: Optional[str] = None


class RankCandidatesResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    jd_id: str
    job_title: str
    company: str
    domain: Optional[str] = None
    min_years: Optional[int] = None
    max_years: Optional[int] = None
    candidates_evaluated: int
    kept_count: int = 0
    passed_count: int = 0
    rankings: List[ShortlistCandidate]
    filtered_out: List[ShortlistCandidate] = Field(default_factory=list)


class RankJobsResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    resume_id: str
    candidate_name: str
    candidate_email: Optional[str] = None
    domain: Optional[str] = None
    years_experience: Optional[int] = None
    jobs_evaluated: int
    kept_count: int = 0
    passed_count: int = 0
    rankings: List[ShortlistJob]
    filtered_out: List[ShortlistJob] = Field(default_factory=list)
