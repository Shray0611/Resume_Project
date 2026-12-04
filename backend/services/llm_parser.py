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
from typing import Dict, Any, List, Optional, Tuple, Union
from dotenv import load_dotenv
from groq import Groq
import pypdf

from services.candidate_filters import apply_experience_duration_fields, experience_bounds
from services.geo_phone import nest_location, parse_period, place_label, with_extension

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
    "You are an expert resume parsing and candidate-profiling engine. "
    "Always return valid JSON only. Do not include markdown fences, comments, or explanatory text. "
    "Extract every verifiable fact. Never invent employers, degrees, dates, awards, or skills."
)

RESUME_PROMPT_TEMPLATE = """Extract a structured, validated candidate profile from the following resume text and return it as a JSON object.

Resume Text:
\"\"\"
{text}
\"\"\"

Return a JSON object with this exact structure:
{{
  "name": "Full legal or professional name",
  "contact": {{
    "phone": null,
    "email": "Email address or empty string",
    "linkedin": "LinkedIn URL or username/path if present, else empty string",
    "location": {{"country": null, "state": null, "city": null}}
  }},
  "professional_summary": "3-6 sentence professional summary grounded only in the resume. Cover seniority, domain, strongest skills, and notable outcomes. If the resume already has a summary, rewrite it cleanly without adding new facts.",
  "experience": [
    {{
      "company": "Company name",
      "role": "Job title/role",
      "period": {{"start_date": "2021-01", "end_date": "Present"}},
      "location": {{"country": null, "state": null, "city": null}},
      "bullets": [
        "Single verifiable achievement or responsibility",
        "Second isolated bullet"
      ]
    }}
  ],
  "skills": [
    "Skill 1", "Skill 2", "Skill 3"
  ],
  "education": [
    {{
      "institution": "School/University name",
      "degree": "Degree and field of study",
      "location": {{"country": null, "state": null, "city": null}},
      "period": {{"start_date": "2016", "end_date": "2020"}},
      "details": "GPA, honors, coursework only if present"
    }}
  ],
  "achievements_and_awards": [
    {{
      "title": "Award, honor, publication, or notable achievement",
      "issuer": "Issuing organization or empty string",
      "year": "Year or empty string",
      "description": "One-sentence context if available"
    }}
  ],
  "projects": [
    {{
      "name": "Project name",
      "tech": "Technologies used (comma-separated)",
      "description": "What was built and the outcome"
    }}
  ],
  "certifications": [
    {{
      "name": "Certification name",
      "issuer": "Issuing body",
      "year": "Year earned or empty string",
      "credential_id": "Credential id or empty string"
    }}
  ],
  "domain": "Technical",
  "headline": "Senior Product Manager"
}}

Rules:
1. professional_summary, experience, skills, education, achievements_and_awards, projects, and certifications are required keys. Use empty string / empty arrays when the resume has no evidence.
2. Combine honors, awards, scholarships, publications, competitions, and notable achievements into achievements_and_awards only. Do not duplicate them under experience unless they are job bullets.
3. Include projects ONLY if the resume lists real projects. Otherwise return [].
4. Always include a "certifications" array. Extract every certification, license, accreditation, or professional credential from sections named Certifications, Certificates, Licenses, or similar, and from lines such as "AWS Certified …" or "PMP". Do NOT put certifications in achievements_and_awards, education, or skills. If none exist, return [].
5. Every experience item must split responsibilities into individual `bullets` strings. Never leave multiple bullets in one string.
6. skills must be a flat array of distinct skill strings (languages, frameworks, tools, domains). Deduplicate.
7. Write each technology in one common form, in skills, bullets, and project tech. React.js, ReactJS, and React become React. Node and Node.js become Node.js. Postgres and PostgreSQL become PostgreSQL. k8s and Kubernetes become Kubernetes. JS as a language becomes JavaScript. TS becomes TypeScript. Apply that same pattern to other tools. Do not add a tool the resume does not mention, and do not rename companies or certifications.
8. "domain" is exactly one of Technical, Sales, or Marketing. Decide from the jobs and skills, not from one side word. Technical is engineering, software, data, or AI. Sales is quota, closing, pipeline, prospecting, or account management. Marketing is brand, campaign, content, or social. A sales resume that mentions a CRM stays Sales. An engineering resume that mentions revenue once stays Technical.
9. Do not invent facts, dates, employers, or credentials. If unknown, use an empty string, null, or empty array.
9a. contact.phone is the number printed on the resume, or null when there is no phone. Include a calling code only when that code is printed on the resume. Do not add +91, +1, or any other code. Do not add a separate extension field.
9b. contact.location is an object with country, state, and city. Each part is null unless that part is written on the resume. Do not guess a place from a school, an employer, a phone area code, or from this prompt.
9d. contact.linkedin is the LinkedIn profile URL or linkedin.com/in/… path from the resume only. Empty string if absent.
9c. experience.period and education.period are objects with start_date and end_date. Use Present when the role is current. Use null when a side is missing. Dates look like 2021-01 or 2020.
10. Also include "summary" as an exact copy of professional_summary for compatibility.
11. "headline" is only the current or most recent job title from the resume (no domain keywords, no years, no employers). Do not invent titles.
12. Only return valid JSON."""


JD_PROMPT_SYSTEM = (
    "You are an expert job-description analyst. "
    "You separate core capabilities, desirable background, and narrative context summaries. "
    "Always return valid JSON only, matching the schema exactly. "
    "Base every item on the job text. Do not invent a skill, a tool, or an expectation."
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
  "location": {{"country": null, "state": null, "city": null}},
  "salaryMin": 100000,
  "salaryMax": 150000,
  "currency": "USD",
  "equityMin": null,
  "equityMax": null,
  "jobCategory": "Engineering",
  "domain": "Technical",
  "employmentType": "Full-time",
  "yoe": "e.g. 3-5 years",
  "minYears": 3,
  "maxYears": 5,
  "positions": 1,
  "h1bSponsorship": false,
  "interviewStages": null,
  "roleSummary": "Plain-text summary of what the role is and what the person will do.",
  "companySummary": "Plain-text summary of the company, product, and stage.",
  "benefits": "Plain text benefits",
  "embeddable_requirements": [
    "Strong proficiency in Python"
  ],
  "suggested_flags": {{
    "green": [
      "Prior experience at a venture-backed startup"
    ],
    "red": []
  }}
}}

CRITICAL EXTRACTION RULES:
1. "embeddable_requirements" are the core capabilities, written as normal phrases. Do not start them with "Has". "Strong proficiency in Python" is right. "Has strong proficiency in Python" is wrong. Read both the responsibilities and the qualifications. Merge two lines that describe the same capability. Keep distinct skills as separate items. Before you finish, check this list and add an item whenever the job text mentions that theme: the named language or framework; building and deploying production systems; machine learning models; AI agents or agent harnesses; data pipelines; APIs and cloud infrastructure; production performance, latency, cost, or reliability; evaluation, monitoring, or observability; end-to-end ownership or product collaboration. Skip a theme only when the job never mentions it.
2. Preserve the strength of the wording. Knowledge of a tool is not experience shipping it. "Familiarity with deployment" is not "has deployed production systems" unless the job says the stronger version.
3. Do not put these in embeddable_requirements: company facts, benefits, salary, interview steps, branding, header years, visa, or location. Put header years in "yoe" only. Put company and role narrative in roleSummary and companySummary instead.
4. "suggested_flags.green" holds desirable background, not the core skill. When the job states them, include each of these as its own item: prior venture-backed or startup experience, work at a small or fast-paced team, frontier or advanced AI as a signal of interest, and founder-like initiative. Do not copy a core capability into green.
5. Leave "suggested_flags.red" empty unless the job explicitly states a disqualifier.
5b. "roleSummary" is 2–4 sentences on what the role is, responsibilities, and team context, in plain text. "companySummary" is 2–4 sentences on the company mission, product, customers, and stage. Use only facts from the JD. Do not copy embeddable_requirements verbatim.
6b. "interviewStages" must capture the full hiring pipeline when the JD mentions it (e.g. "Recruiter screen → HM → onsite"). Use " → " between steps. Do not put interview steps inside embeddable_requirements.
7. Do not infer a personality from vague praise. Include a trait only when the job gives a concrete action, and then put employer-style traits in green, not in the core list. Skip commentary about past candidates, "keep reading", and sentences that only describe the company's bar.
8. Use one common name for each technology. React.js, ReactJS, and React become React. Node and Node.js become Node.js. Postgres and PostgreSQL become PostgreSQL. k8s and Kubernetes become Kubernetes. JS as a language becomes JavaScript. TS becomes TypeScript. Do not add a tool the job does not mention.
9. "domain" is exactly one of Technical, Sales, or Marketing. Judge the role, not one side word. Technical is engineering, software, data, or AI. Sales is quota, closing, pipeline, prospecting, or account management. Marketing is brand, campaign, content, or social. A sales job that mentions a CRM stays Sales. An engineering job that mentions revenue once stays Technical.
10. Do not return a responsibilities list, a second copy of the requirements, or any HTML. The core list and the green flags already hold that information.
11. "location" is an object with country, state, and city. Use null when a part is absent. "yoe" stays the words from the posting. "minYears" and "maxYears" are integers. A range such as 2-6 years sets both. A plus such as 3+ sets minYears and leaves maxYears null. One number such as 5 years sets both to that number. When the posting gives no years, leave both null.
12. Return ONLY valid JSON."""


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
                max_tokens=8192,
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
    normalized = normalize_resume_data(data, raw_text=raw_text)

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
    normalized = normalize_jd_data(data)
    return _ensure_interview_stages(normalized, text_content)


def _ensure_interview_stages(out: Dict[str, Any], raw_text: str) -> Dict[str, Any]:
    existing = out.get("interviewStages")
    if existing and str(existing).strip():
        out["interviewStages"] = str(existing).strip()
        return out
    text = str(raw_text or "")
    patterns = (
        r"(?is)interview\s*(?:process|stages?)\s*[:\-]\s*(.+?)(?:\n\s*\n|\Z)",
        r"(?is)hiring\s+process\s*[:\-]\s*(.+?)(?:\n\s*\n|\Z)",
        r"(?is)interview\s+process\s*\n\s*(.+?)(?:\n\s*\n|\Z)",
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        line = re.sub(r"\s+", " ", match.group(1).strip())
        line = re.sub(r"\s*[-–—>]\s*", " → ", line)
        line = re.sub(r"\s*,\s*", " → ", line)
        if len(line) > 12:
            out["interviewStages"] = line[:800]
            break
    return out


# ─────────────────────────────────────────────────────────────
# 5. Normalization & Masking
# ─────────────────────────────────────────────────────────────

def _as_string_list(value: Any) -> List[str]:
    if isinstance(value, list):
        items = []
        for item in value:
            if isinstance(item, dict):
                name = item.get("name") or item.get("skill") or item.get("title") or ""
                s = str(name).strip()
            else:
                s = str(item).strip()
            if s:
                items.append(s)
        return items
    if isinstance(value, str) and value.strip():
        return [s.strip() for s in re.split(r"[,;\n]", value) if s.strip()]
    return []


def _normalize_experience(raw_exp: Any) -> List[Dict[str, Any]]:
    clean_exp: List[Dict[str, Any]] = []
    if not isinstance(raw_exp, list):
        return clean_exp
    for job in raw_exp:
        if not isinstance(job, dict):
            continue
        bullets_raw = (
            job.get("bullets")
            or job.get("bullet_points")
            or job.get("highlights")
            or job.get("responsibilities")
            or job.get("description")
            or []
        )
        if isinstance(bullets_raw, list):
            bullets = [str(b).strip() for b in bullets_raw if str(b).strip()]
        elif isinstance(bullets_raw, str):
            bullets = [b.strip() for b in re.split(r"[\n•]", bullets_raw) if b.strip()]
        else:
            bullets = []
        clean_exp.append({
            "company": str(job.get("company") or job.get("company_name") or "Company").strip(),
            "role": str(job.get("role") or job.get("title") or job.get("position") or "Role").strip(),
            "period": parse_period(
                job.get("period") or job.get("dates"),
                job.get("start_date") or job.get("startDate") or job.get("start"),
                job.get("end_date") or job.get("endDate") or job.get("end"),
            ),
            "location": nest_location(job.get("location")),
            "bullets": bullets,
        })
    return clean_exp


def _normalize_education(raw_edu: Any) -> List[Dict[str, Any]]:
    clean: List[Dict[str, Any]] = []
    if not isinstance(raw_edu, list):
        return clean
    for item in raw_edu:
        if not isinstance(item, dict):
            continue
        institution = str(item.get("institution") or item.get("school") or item.get("university") or "").strip()
        degree = str(item.get("degree") or item.get("field") or "").strip()
        if not institution and not degree:
            continue
        clean.append({
            "institution": institution or "Institution",
            "degree": degree,
            "location": nest_location(item.get("location")),
            "period": parse_period(
                item.get("period") or item.get("year"),
                item.get("start_date") or item.get("startDate") or item.get("start"),
                item.get("end_date") or item.get("endDate") or item.get("end"),
            ),
            "details": str(item.get("details") or item.get("gpa") or "").strip(),
        })
    return clean


def _normalize_achievements(raw: Any) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    if raw is None:
        return items
    if isinstance(raw, str) and raw.strip():
        return [{"title": raw.strip(), "issuer": "", "year": "", "description": ""}]
    if not isinstance(raw, list):
        return items
    for item in raw:
        if isinstance(item, str) and item.strip():
            items.append({"title": item.strip(), "issuer": "", "year": "", "description": ""})
        elif isinstance(item, dict):
            title = str(
                item.get("title")
                or item.get("name")
                or item.get("award")
                or item.get("achievement")
                or ""
            ).strip()
            if not title:
                continue
            items.append({
                "title": title,
                "issuer": str(item.get("issuer") or item.get("organization") or "").strip(),
                "year": str(item.get("year") or item.get("date") or "").strip(),
                "description": str(item.get("description") or item.get("details") or "").strip(),
            })
    return items


def _normalize_projects(raw_proj: Any) -> List[Dict[str, Any]]:
    clean_proj: List[Dict[str, Any]] = []
    if not isinstance(raw_proj, list):
        return clean_proj
    for p in raw_proj:
        if not isinstance(p, dict):
            continue
        name = str(p.get("name") or p.get("title") or p.get("project_name") or "").strip()
        description = str(p.get("description") or p.get("details") or p.get("summary") or "").strip()
        tech = p.get("tech") or p.get("tech_stack") or p.get("technologies") or ""
        if isinstance(tech, list):
            tech = ", ".join([str(t).strip() for t in tech if str(t).strip()])
        else:
            tech = str(tech).strip()
        if not name and not description:
            continue
        clean_proj.append({
            "name": name or "Project",
            "tech": tech,
            "tech_stack": tech,
            "description": description,
        })
    return clean_proj


_CERT_SOURCE_KEYS = (
    "certifications",
    "certificates",
    "certificate",
    "licenses",
    "licences",
    "professional_certifications",
    "licenses_and_certifications",
    "certifications_and_licenses",
    "accreditations",
)

_CERT_HINT = re.compile(
    r"(?i)\b("
    r"certifi(?:ed|cation|cate)s?|"
    r"licen[cs]e[ds]?|"
    r"accreditation|"
    r"aws\s+certified|microsoft\s+certified|google\s+certified|"
    r"comptia|pmp\b|cissp|ccna|ccnp|cka\b|ckad\b|cfa\b|cpa\b|"
    r"scrum\s+master|professional\s+scrum|"
    r"coursera|udacity"
    r")\b"
)
_NOT_CERT = re.compile(
    r"(?i)\b(certificate of (appreciation|participation)|high school|"
    r"birth certificate|employee of the year)\b"
)
_CERT_SECTION_HEADING = re.compile(
    r"(?im)^\s*(?:professional\s+)?(?:certifications?|certificates?|"
    r"licenses?(?:\s+(?:and|&)\s+certifications?)?|licences?|accreditations?)\s*:?\s*(.*)$"
)
_OTHER_SECTION_HEADING = re.compile(
    r"(?im)^\s*(?:professional\s+summary|summary|objective|"
    r"work\s+experience|professional\s+experience|experience|employment(?:\s+history)?|"
    r"education|academic(?:\s+background)?|"
    r"skills|technical\s+skills|core\s+competencies|"
    r"projects|personal\s+projects|"
    r"awards|achievements|honors(?:\s+and\s+awards)?|"
    r"publications|languages|interests|references)\s*:?\s*$"
)


def _looks_like_certification(text: str) -> bool:
    value = (text or "").strip()
    if not value or _NOT_CERT.search(value):
        return False
    return bool(_CERT_HINT.search(value))


def _split_cert_line(text: str) -> List[str]:
    value = re.sub(r"^[\s•\-\*\u2022]+", "", (text or "").strip())
    if not value:
        return []
    parts = re.split(r"\s*[;|]\s*|\s{2,}|\s+/\s+", value)
    cleaned = [re.sub(r"^[\s•\-\*,]+", "", p).strip(" .") for p in parts]
    return [p for p in cleaned if p]


def _cert_from_text(text: str, issuer: str = "", year: str = "", credential_id: str = "") -> Optional[Dict[str, Any]]:
    name = re.sub(r"^[\s•\-\*\u2022]+", "", (text or "").strip()).strip(" .")
    name = re.sub(r"(?i)^(certifications?|certificates?|licenses?)\s*:\s*", "", name).strip()
    if not name:
        return None
    return {
        "name": name,
        "issuer": str(issuer or "").strip(),
        "year": str(year or "").strip(),
        "credential_id": str(credential_id or "").strip(),
    }


def _cert_key(item: Dict[str, Any]) -> str:
    return re.sub(r"\s+", " ", str(item.get("name") or "").strip().lower())


def _merge_certifications(*groups: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    merged: List[Dict[str, Any]] = []
    seen = set()
    for group in groups:
        for item in group or []:
            key = _cert_key(item)
            if not key or key in seen:
                continue
            seen.add(key)
            merged.append(item)
    return merged


def _collect_raw_cert_sources(data: Dict[str, Any]) -> Any:
    collected: List[Any] = []
    for key in _CERT_SOURCE_KEYS:
        value = data.get(key)
        if value in (None, "", [], {}):
            continue
        if isinstance(value, list):
            collected.extend(value)
        else:
            collected.append(value)
    return collected


def _extract_certifications_from_text(raw_text: str) -> List[Dict[str, Any]]:
    """Pull lines under a Certifications/Licenses heading if the LLM skipped them."""
    if not raw_text or not str(raw_text).strip():
        return []
    found: List[Dict[str, Any]] = []
    in_section = False
    for raw_line in str(raw_text).splitlines():
        line = raw_line.strip()
        if not line:
            if in_section:
                continue
            continue
        heading = _CERT_SECTION_HEADING.match(line)
        if heading:
            in_section = True
            trailing = (heading.group(1) or "").strip()
            if trailing:
                for part in _split_cert_line(trailing):
                    cert = _cert_from_text(part)
                    if cert:
                        found.append(cert)
            continue
        if in_section and _OTHER_SECTION_HEADING.match(line):
            in_section = False
            continue
        if in_section:
            for part in _split_cert_line(line):
                cert = _cert_from_text(part)
                if cert:
                    found.append(cert)
    return found


def _normalize_certifications(raw: Any) -> List[Dict[str, Any]]:
    clean: List[Dict[str, Any]] = []
    if raw in (None, "", []):
        return clean
    if isinstance(raw, str):
        for part in _split_cert_line(raw):
            cert = _cert_from_text(part)
            if cert:
                clean.append(cert)
        return _merge_certifications(clean)
    if isinstance(raw, dict):
        nested = None
        for key in (*_CERT_SOURCE_KEYS, "items", "values", "data"):
            if isinstance(raw.get(key), list):
                nested = raw.get(key)
                break
        if nested is not None:
            return _normalize_certifications(nested)
        cert = _cert_from_text(
            str(raw.get("name") or raw.get("title") or raw.get("certification") or raw.get("certificate") or ""),
            issuer=str(raw.get("issuer") or raw.get("organization") or raw.get("authority") or ""),
            year=str(raw.get("year") or raw.get("date") or raw.get("issued") or ""),
            credential_id=str(raw.get("credential_id") or raw.get("credentialId") or raw.get("id") or ""),
        )
        return [cert] if cert else []
    if not isinstance(raw, list):
        return clean
    for item in raw:
        if isinstance(item, str) and item.strip():
            for part in _split_cert_line(item):
                cert = _cert_from_text(part)
                if cert:
                    clean.append(cert)
            continue
        if not isinstance(item, dict):
            continue
        name = str(
            item.get("name")
            or item.get("title")
            or item.get("certification")
            or item.get("certificate")
            or item.get("license")
            or ""
        ).strip()
        cert = _cert_from_text(
            name,
            issuer=str(item.get("issuer") or item.get("organization") or item.get("authority") or "").strip(),
            year=str(item.get("year") or item.get("date") or item.get("issued") or "").strip(),
            credential_id=str(
                item.get("credential_id") or item.get("credentialId") or item.get("license_number") or item.get("id") or ""
            ).strip(),
        )
        if cert:
            clean.append(cert)
    return _merge_certifications(clean)


def _salvage_certs_from_achievements(
    achievements: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    kept: List[Dict[str, Any]] = []
    salvaged: List[Dict[str, Any]] = []
    for item in achievements or []:
        blob = " ".join(
            str(item.get(k) or "") for k in ("title", "name", "issuer", "description")
        )
        if _looks_like_certification(blob):
            cert = _cert_from_text(
                str(item.get("title") or item.get("name") or ""),
                issuer=str(item.get("issuer") or ""),
                year=str(item.get("year") or ""),
            )
            if cert:
                salvaged.append(cert)
                continue
        kept.append(item)
    return kept, salvaged


def build_validated_profile(data: Dict[str, Any]) -> Dict[str, Any]:
    """Canonical structured profile used for CANDIDATE_PROFILES and chunking JSON."""
    normalized = normalize_resume_data(data)
    projects = normalized.get("projects") or []
    certifications = normalized.get("certifications") or []
    return {
        "name": normalized["name"],
        "domain": normalized.get("domain"),
        "contact": normalized["contact"],
        "professional_summary": normalized["professional_summary"],
        "summary": normalized["professional_summary"],
        "years_experience": normalized.get("years_experience"),
        "experience_months": normalized.get("experience_months"),
        "experience_total_months": normalized.get("experience_total_months"),
        "experience": normalized["experience"],
        "skills": normalized["skills"],
        "education": normalized["education"],
        "achievements_and_awards": normalized["achievements_and_awards"],
        "projects": projects,
        "certifications": certifications,
    }


def reshape_saved_resume(data: Dict[str, Any]) -> Dict[str, Any]:
    """Add the phone code and nested dates without rewriting the rest of a saved resume."""
    out = dict(data or {})
    contact = out.get("contact") if isinstance(out.get("contact"), dict) else {}
    place = nest_location(contact.get("location") or out.get("location"))
    out["contact"] = {
        "phone": with_extension(contact.get("phone") or out.get("phone"), place.get("country")),
        "email": str(contact.get("email") or out.get("email") or "").strip(),
        "linkedin": str(contact.get("linkedin") or out.get("linkedin") or "").strip(),
        "location": place,
    }
    out["experience"] = _normalize_experience(
        out.get("experience") or out.get("work_experience") or []
    )
    out["education"] = _normalize_education(out.get("education") or [])
    apply_experience_duration_fields(out, experience=out["experience"])
    return out


def make_candidate_key(data: Dict[str, Any]) -> str:
    """Stable identity for 'one current approved profile per candidate'."""
    contact = data.get("contact") if isinstance(data.get("contact"), dict) else {}
    email = str(contact.get("email") or data.get("email") or "").strip().lower()
    if email:
        return f"email:{email}"
    name = re.sub(r"\s+", " ", str(data.get("name") or "unknown").strip().lower())
    location = place_label(contact.get("location") or data.get("location")).lower()
    if location:
        return f"name:{name}|loc:{location}"
    return f"name:{name}"


def normalize_resume_data(data: Dict[str, Any], raw_text: Optional[str] = None) -> Dict[str, Any]:
    """Ensures uniform schema for downstream chunking, profiles, and embedding."""
    out = dict(data or {})

    out["name"] = str(out.get("name") or "Candidate").strip()

    contact = out.get("contact")
    if not isinstance(contact, dict):
        contact = {}
    place = nest_location(contact.get("location") or out.get("location"))
    out["contact"] = {
        "phone": with_extension(contact.get("phone") or out.get("phone"), place.get("country")),
        "email": str(contact.get("email") or out.get("email") or "").strip(),
        "linkedin": str(contact.get("linkedin") or out.get("linkedin") or "").strip(),
        "location": place,
    }

    summary = str(
        out.get("professional_summary")
        or out.get("summary")
        or out.get("about")
        or out.get("overview")
        or ""
    ).strip()
    out["professional_summary"] = summary
    out["summary"] = summary

    raw_skills = out.get("skills") or out.get("technical_skills") or out.get("skills_list") or []
    seen = set()
    skills: List[str] = []
    for skill in _as_string_list(raw_skills):
        key = skill.lower()
        if key not in seen:
            seen.add(key)
            skills.append(skill)
    out["skills"] = skills

    out["experience"] = _normalize_experience(
        out.get("experience") or out.get("work_experience") or out.get("employment_history") or []
    )
    out["education"] = _normalize_education(out.get("education") or [])
    apply_experience_duration_fields(out, experience=out["experience"])

    if raw_text is not None and str(raw_text).strip():
        out["raw_text"] = str(raw_text).strip()
    elif data.get("raw_text"):
        out["raw_text"] = str(data.get("raw_text")).strip()

    awards_raw = out.get("achievements_and_awards")
    if not awards_raw:
        combined = []
        for key in ("awards", "achievements", "honors", "accomplishments"):
            val = out.get(key)
            if isinstance(val, list):
                combined.extend(val)
            elif isinstance(val, str) and val.strip():
                combined.append(val.strip())
        awards_raw = combined
    out["achievements_and_awards"] = _normalize_achievements(awards_raw)

    out["projects"] = _normalize_projects(
        out.get("projects") or out.get("portfolio") or out.get("personal_projects") or []
    )
    certifications = _normalize_certifications(_collect_raw_cert_sources(out))
    if raw_text:
        certifications = _merge_certifications(
            certifications,
            _extract_certifications_from_text(raw_text),
        )
    achievements, salvaged_certs = _salvage_certs_from_achievements(
        out.get("achievements_and_awards") or []
    )
    out["achievements_and_awards"] = achievements
    out["certifications"] = _merge_certifications(certifications, salvaged_certs)
    out["domain"] = _canonical_domain(out.get("domain"))
    out["headline"] = _resume_headline(out)

    return out


def _resume_headline(data: Dict[str, Any]) -> str:
    explicit = str(data.get("headline") or "").strip()
    if explicit:
        return explicit.split("·")[0].strip() or explicit
    experience = data.get("experience") if isinstance(data.get("experience"), list) else []
    for job in experience:
        if not isinstance(job, dict):
            continue
        title = str(job.get("role") or "").strip()
        if title:
            return title
    return ""


def _to_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any, default: int = 1) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _canonical_domain(value: Any) -> str:
    """One of Technical, Sales, or Marketing. The work decides, not a side word."""
    text = str(value or "").strip().lower()
    if "market" in text:
        return "Marketing"
    if "sale" in text:
        return "Sales"
    return "Technical"


def _plain_requirement(value: str) -> str:
    """Requirements stay as normal phrases. Drop a leading 'Has'."""
    cleaned = " ".join(str(value or "").split())
    if cleaned.lower().startswith("has "):
        cleaned = cleaned[4:].strip()
    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def _optional_year(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _optional_month(value: Any) -> int:
    if value is None or value == "":
        return 0
    try:
        month = int(float(value))
    except (TypeError, ValueError):
        return 0
    return max(0, min(11, month))


def _to_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def normalize_jd_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Ensures uniform schema for JD ingestion and embedding."""
    out = dict(data)

    out["title"] = str(out.get("title") or "Job Title").strip()
    out["company"] = str(out.get("company") or "Company").strip()
    out["industry"] = out.get("industry") or None
    out["fundingStage"] = out.get("fundingStage") or None
    out["companySize"] = out.get("companySize") or None
    out["companyWebsite"] = out.get("companyWebsite") or None
    out["companyLogoUrl"] = out.get("companyLogoUrl") or None
    out["status"] = str(out.get("status") or "active").strip()
    out["workLocation"] = str(out.get("workLocation") or "Remote").strip()
    place = nest_location(out.get("location"))
    out["place"] = place
    out["location"] = place_label(place)
    out["salaryMin"] = _to_float(out.get("salaryMin"))
    out["salaryMax"] = _to_float(out.get("salaryMax"))
    out["currency"] = str(out.get("currency") or "USD").strip() or "USD"
    out["equityMin"] = _to_float(out.get("equityMin"))
    out["equityMax"] = _to_float(out.get("equityMax"))
    out["jobCategory"] = str(out.get("jobCategory") or "Engineering").strip()
    out["domain"] = _canonical_domain(out.get("domain"))
    out["employmentType"] = str(out.get("employmentType") or "Full-time").strip()
    out["yoe"] = str(out.get("yoe") or "").strip()
    low, high = experience_bounds(out["yoe"])
    explicit_min = _optional_year(out.get("minYears"))
    explicit_max = _optional_year(out.get("maxYears"))
    out["minYears"] = low if low is not None else explicit_min
    out["maxYears"] = high if high is not None else explicit_max
    out["minExperienceMonths"] = _optional_month(out.get("minExperienceMonths"))
    out["maxExperienceMonths"] = _optional_month(out.get("maxExperienceMonths"))
    out["positions"] = _to_int(out.get("positions"), 1)
    out["h1bSponsorship"] = _to_bool(out.get("h1bSponsorship"), False)
    out["interviewStages"] = out.get("interviewStages") or None
    role_summary = str(out.get("roleSummary") or "").strip()
    company_summary = str(out.get("companySummary") or "").strip()
    out["roleSummary"] = role_summary or None
    out["companySummary"] = company_summary or None
    out["responsibilities"] = ""
    out["requirements"] = ""
    out["benefits"] = str(out.get("benefits") or "")
    out.pop("responsibilitiesHtml", None)
    out.pop("requirementsHtml", None)
    out.pop("benefitsHtml", None)

    # Ensure embeddable_requirements is a list of strings
    reqs = out.get("embeddable_requirements", [])
    if isinstance(reqs, list):
        pieces = reqs
    elif isinstance(reqs, str) and reqs.strip():
        pieces = [line for line in reqs.split("\n") if line.strip()]
    else:
        pieces = []
    plain = []
    for item in pieces:
        cleaned = _plain_requirement(item)
        if cleaned:
            plain.append(cleaned)
    out["embeddable_requirements"] = plain

    # Ensure suggested_flags
    flags = out.get("suggested_flags")
    if not isinstance(flags, dict):
        flags = {"green": [], "red": []}
    out["suggested_flags"] = {
        "green": [str(x).strip() for x in (flags.get("green") or []) if str(x).strip()],
        "red": [str(x).strip() for x in (flags.get("red") or []) if str(x).strip()],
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

        phone = str(contact.get("phone") or "")
        if phone:
            code = re.match(r"^(\+\d+)\s*(.*)$", phone.strip())
            if code:
                national = re.sub(r"\D", "", code.group(2))
                tail = national[-4:] if national else ""
                hidden = "*" * max(len(national) - 4, 0)
                contact["phone"] = f"{code.group(1)} {hidden}{tail}".strip()
            else:
                digits = re.sub(r"\D", "", phone)
                if len(digits) > 4:
                    last4 = digits[-4:]
                    masked_len = min(len(digits) - 4, 6)
                    contact["phone"] = f"{'*' * masked_len}{last4}"
                else:
                    contact["phone"] = "***-***-****"

    return masked
