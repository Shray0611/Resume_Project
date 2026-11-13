"""
services/llm_parser.py
──────────────────────
Unified LLM parsing service for both Job Descriptions and Resumes.

Uses Groq (with Gemini/OpenAI fallbacks) to produce structured JSON:
  1. parse_resume(source, mask=False) -> Structured Resume JSON
  2. parse_jd(raw_text) -> Complete 27+ field Groq-schema JD JSON
  3. extract_text_from_pdf(pdf_bytes) -> Plain text from PDF files
  4. mask_pii(data) -> Anonymized candidate data (name, email, phone)
"""

import os
import io
import re
import json
import logging
from typing import Dict, Any, List, Optional, Union
from dotenv import load_dotenv
from groq import Groq
import pypdf

load_dotenv()

logger = logging.getLogger("llm_parser")

GROQ_API_KEY = os.getenv("GROQ_API_KEY") or os.getenv("VITE_GROQ_API_KEY")
DEFAULT_MODEL = os.getenv("GROQ_MODEL") or os.getenv("VITE_GROQ_MODEL") or "openai/gpt-oss-20b"

_groq_client: Optional[Groq] = None


def get_groq_client() -> Groq:
    """Singleton factory for Groq client."""
    global _groq_client
    if _groq_client is None:
        if not GROQ_API_KEY:
            raise RuntimeError("GROQ_API_KEY is not set in the .env file.")
        _groq_client = Groq(api_key=GROQ_API_KEY)
    return _groq_client


# ─────────────────────────────────────────────────────────────
# 1. PDF Text Extraction
# ─────────────────────────────────────────────────────────────

def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extracts plain text from PDF bytes using pypdf."""
    try:
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        pages_text = []
        for page in reader.pages:
            t = page.extract_text()
            if t:
                pages_text.append(t)
        return "\n\n".join(pages_text).strip()
    except Exception as e:
        logger.error(f"Error extracting PDF text: {e}")
        raise ValueError(f"Failed to parse PDF document: {str(e)}")


# ─────────────────────────────────────────────────────────────
# 2. Prompts
# ─────────────────────────────────────────────────────────────

RESUME_PROMPT_SYSTEM = (
    "You are an expert resume parsing engine. Always return valid JSON only. "
    "Do not include markdown fences, comments, or explanatory text."
)

RESUME_PROMPT_TEMPLATE = """Extract structured candidate information from the following resume text and return it as a JSON object.

Resume Text:
\"\"\"
{text}
\"\"\"

Return a JSON object with this exact structure:
{{
  "name": "Full Name",
  "contact": {{
    "phone": "Phone number or empty string",
    "email": "Email address or empty string",
    "location": "City, State/Country or empty string"
  }},
  "summary": "Professional summary or objective statement",
  "education": [
    {{
      "institution": "School/University name",
      "degree": "Degree earned",
      "location": "Location",
      "period": "Start - End year"
    }}
  ],
  "skills": [
    "Skill 1", "Skill 2", "Skill 3"
  ],
  "experience": [
    {{
      "company": "Company name",
      "role": "Job title/role",
      "period": "Start - End year",
      "bullets": [
        "Single verifiable achievement or responsibility bullet point",
        "Second bullet point"
      ]
    }}
  ],
  "projects": [
    {{
      "name": "Project name",
      "tech": "Technologies used (comma-separated)",
      "description": "Project overview"
    }}
  ],
  "awards": []
}}

Rules:
1. Every job's bullets must be split into individual strings in the `bullets` array.
2. If any field is not found, use an empty string for single values, empty array for lists.
3. Only return valid JSON."""


JD_PROMPT_SYSTEM = (
    "You are an expert Technical Recruiter AI and Data Extraction Engine. "
    "Always return valid JSON only matching the schema exactly."
)

JD_PROMPT_TEMPLATE = """Process the raw Job Description text and output STRICTLY as a JSON object matching this schema:

Raw Job Description:
\"\"\"
{text}
\"\"\"

Return a JSON object with this exact structure:
{{
  "title": "Job Title",
  "company": "Company Name",
  "industry": "Industry or null",
  "fundingStage": "Funding stage or null",
  "companySize": "Company size or null",
  "companyWebsite": "Website URL or null",
  "companyLogoUrl": null,
  "status": "active",
  "workLocation": "Remote / Onsite / Hybrid",
  "location": "City, State or Country",
  "salaryMin": 100000,
  "salaryMax": 150000,
  "currency": "USD",
  "equityMin": null,
  "equityMax": null,
  "jobCategory": "Engineering",
  "employmentType": "Full-time",
  "yoe": "e.g. 3-5 years",
  "positions": 1,
  "h1bSponsorship": false,
  "interviewStages": null,
  "responsibilities": "Plain text responsibilities",
  "requirements": "Plain text requirements",
  "benefits": "Plain text benefits",
  "responsibilitiesHtml": "<p>Responsibilities HTML</p>",
  "requirementsHtml": "<p>Requirements HTML</p>",
  "benefitsHtml": "<p>Benefits HTML</p>",
  "embeddable_requirements": [
    "Has shipped backend code to production users",
    "Uses AI coding tools daily"
  ],
  "suggested_flags": {{
    "green": [
      "Has experience with distributed systems (Responsibility)",
      "Has built AI or LLM-based systems"
    ],
    "red": [
      "No backend or full-stack experience"
    ]
  }}
}}

CRITICAL EXTRACTION RULES:
1. "embeddable_requirements": Translate requirements into single, verifiable, resume-style sentences phrased as past-tense achievements or skills (e.g. "Has built applications using React").
2. "suggested_flags.green": Take responsibilities, "what you will do", and nice-to-haves and label them here.
3. "suggested_flags.red": Infer 1-2 obvious dealbreakers based on must-haves.
4. Preserve all original facts and HTML fields. Return ONLY valid JSON."""


# ─────────────────────────────────────────────────────────────
# 3. Helpers
# ─────────────────────────────────────────────────────────────

def _clean_json_string(raw: str) -> str:
    """Strips markdown code fences and whitespace."""
    s = raw.strip()
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    return s.strip()


def _call_groq_json(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    """Invokes Groq chat completion in JSON mode with fallback models."""
    client = get_groq_client()
    models = [DEFAULT_MODEL, "openai/gpt-oss-120b", "llama-3.3-70b-versatile"]

    last_err = None
    for m in models:
        try:
            res = client.chat.completions.create(
                model=m,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=4096,
                response_format={"type": "json_object"},
            )
            content = res.choices[0].message.content or "{}"
            cleaned = _clean_json_string(content)
            return json.loads(cleaned)
        except Exception as e:
            logger.warning(f"Groq model {m} attempt failed: {e}")
            last_err = e
            continue

    raise RuntimeError(f"All Groq models failed. Last error: {last_err}")


# ─────────────────────────────────────────────────────────────
# 4. Main Parsing Services
# ─────────────────────────────────────────────────────────────

def parse_resume(
    source: Union[str, bytes],
    mask: bool = False,
) -> Dict[str, Any]:
    """
    Parses resume plain text (or PDF bytes) into uniform structured JSON.
    Optionally applies PII masking (names, emails, phone numbers).
    """
    if isinstance(source, bytes):
        raw_text = extract_text_from_pdf(source)
    else:
        raw_text = str(source).strip()

    if not raw_text:
        raise ValueError("Resume text is empty or could not be extracted.")

    user_prompt = RESUME_PROMPT_TEMPLATE.format(text=raw_text)
    data = _call_groq_json(RESUME_PROMPT_SYSTEM, user_prompt)
    normalized = normalize_resume_data(data)

    if mask:
        return mask_pii(normalized)
    return normalized


def parse_jd(raw_text: str) -> Dict[str, Any]:
    """
    Parses raw Job Description text into the complete Groq 27+ field schema.
    """
    text_content = str(raw_text).strip()
    if not text_content:
        raise ValueError("Job Description text is empty.")

    user_prompt = JD_PROMPT_TEMPLATE.format(text=text_content)
    data = _call_groq_json(JD_PROMPT_SYSTEM, user_prompt)
    return normalize_jd_data(data)


# ─────────────────────────────────────────────────────────────
# 5. Normalization & Masking
# ─────────────────────────────────────────────────────────────

def normalize_resume_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Ensures uniform schema for downstream chunking and embedding."""
    out = dict(data)

    out["name"] = str(out.get("name") or "Candidate").strip()

    if not isinstance(out.get("contact"), dict):
        out["contact"] = {"phone": "", "email": "", "location": ""}

    out["summary"] = str(out.get("summary") or "").strip()

    # Skills as clean list
    raw_skills = out.get("skills", [])
    if isinstance(raw_skills, list):
        out["skills"] = [str(s).strip() for s in raw_skills if str(s).strip()]
    elif isinstance(raw_skills, str):
        out["skills"] = [s.strip() for s in raw_skills.split(",") if s.strip()]
    else:
        out["skills"] = []

    # Experience list
    raw_exp = out.get("experience", [])
    clean_exp = []
    if isinstance(raw_exp, list):
        for job in raw_exp:
            if isinstance(job, dict):
                bullets_raw = job.get("bullets", [])
                if isinstance(bullets_raw, list):
                    bullets = [str(b).strip() for b in bullets_raw if str(b).strip()]
                elif isinstance(bullets_raw, str):
                    bullets = [b.strip() for b in bullets_raw.split("\n") if b.strip()]
                else:
                    bullets = []

                clean_exp.append({
                    "company": str(job.get("company") or "Company").strip(),
                    "role": str(job.get("role") or job.get("title") or "Role").strip(),
                    "period": str(job.get("period") or "").strip(),
                    "bullets": bullets,
                })
    out["experience"] = clean_exp

    # Projects list (normalizes 'tech' to 'tech_stack' for chunker)
    raw_proj = out.get("projects", [])
    clean_proj = []
    if isinstance(raw_proj, list):
        for p in raw_proj:
            if isinstance(p, dict):
                tech = str(p.get("tech") or p.get("tech_stack") or "").strip()
                clean_proj.append({
                    "name": str(p.get("name") or "Project").strip(),
                    "tech": tech,
                    "tech_stack": tech,
                    "description": str(p.get("description") or "").strip(),
                })
    out["projects"] = clean_proj

    return out


def normalize_jd_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Ensures uniform schema for JD ingestion and embedding."""
    out = dict(data)

    out["title"] = str(out.get("title") or "Job Title").strip()
    out["company"] = str(out.get("company") or "Company").strip()

    # Ensure embeddable_requirements is a list of strings
    reqs = out.get("embeddable_requirements", [])
    if isinstance(reqs, list):
        out["embeddable_requirements"] = [str(r).strip() for r in reqs if str(r).strip()]
    else:
        out["embeddable_requirements"] = []

    # Ensure suggested_flags
    flags = out.get("suggested_flags")
    if not isinstance(flags, dict):
        flags = {"green": [], "red": []}
    out["suggested_flags"] = {
        "green": [str(x).strip() for x in flags.get("green", []) if str(x).strip()],
        "red": [str(x).strip() for x in flags.get("red", []) if str(x).strip()],
    }

    return out


def mask_pii(data: Dict[str, Any]) -> Dict[str, Any]:
    """Masks name, email, and phone for anonymized screening."""
    masked = json.loads(json.dumps(data))

    name = masked.get("name", "")
    if name and len(name) > 2:
        parts = name.split(" ")
        masked_parts = []
        for part in parts:
            if len(part) > 2:
                masked_parts.append(part[0] + "*" * (len(part) - 2) + part[-1])
            else:
                masked_parts.append(part)
        masked["name"] = " ".join(masked_parts)

    contact = masked.get("contact")
    if isinstance(contact, dict):
        email = contact.get("email", "")
        if email and "@" in email:
            local, domain = email.split("@", 1)
            if len(local) > 2:
                contact["email"] = f"{local[0]}{'*' * (len(local) - 2)}{local[-1]}@{domain}"
            elif local:
                contact["email"] = f"***@{domain}"
            else:
                contact["email"] = "***@***"

        phone = contact.get("phone", "")
        if phone:
            digits = re.sub(r"\D", "", phone)
            if len(digits) > 4:
                last4 = digits[-4:]
                masked_len = min(len(digits) - 4, 6)
                contact["phone"] = f"{'*' * masked_len}{last4}"
            else:
                contact["phone"] = "***-***-****"

    return masked
