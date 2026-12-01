"""
services/resume_chunker.py
──────────────────────────
Converts structured resume / candidate-profile JSON into isolated embedding chunks.

Chunking Rules:
1. Summary:
   "Professional Summary: [summary]"
2. Skills:
   "Technical Skills: [skill 1], [skill 2]"
3. Experience (CRITICAL):
   For EVERY bullet: "Experience as [Role] at [Company]: [Bullet point text]"
4. Education:
   "Education: [degree] from [institution] ([period])"
5. Achievements and awards (combined):
   "Achievement: [title] — [description]"
6. Projects (only if present):
   "Project [Name] ([Tech stack]): [Description]"
7. Certifications (only if present):
   "Certification: [name] issued by [issuer]"

Existing resumes.raw_parsed / profile_json JSON is the source of truth.
"""

import re
from typing import Dict, Any, List
from pydantic import BaseModel, Field

from services.geo_phone import format_period


class ChunkItem(BaseModel):
    chunk_type: str = Field(
        ...,
        description="summary | skills | experience | education | achievement | project | certification",
    )
    chunk_text: str = Field(..., description="Formatted contextual string ready for embedding")


def _clean_str(val: Any) -> str:
    """Helper to convert to stripped string."""
    if val is None:
        return ""
    return str(val).strip()


def _extract_bullets(bullets_val: Any) -> List[str]:
    """Extract individual bullet point strings from various representations."""
    if isinstance(bullets_val, list):
        bullets = []
        for b in bullets_val:
            s = _clean_str(b)
            # Remove leading bullet symbols if present
            s = re.sub(r"^[\s•\-\*\u2022\u25E6\u2043\u2219]+", "", s).strip()
            if s:
                bullets.append(s)
        return bullets

    if isinstance(bullets_val, str):
        raw_lines = bullets_val.replace("\r\n", "\n").split("\n")
        bullets = []
        for line in raw_lines:
            s = _clean_str(line)
            s = re.sub(r"^[\s•\-\*\u2022\u25E6\u2043\u2219]+", "", s).strip()
            if s:
                bullets.append(s)
        return bullets

    return []


def _certification_entries(parsed_resume: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Collect certification objects from any of the usual resume JSON keys."""
    sources = (
        parsed_resume.get("certifications"),
        parsed_resume.get("certificates"),
        parsed_resume.get("licenses"),
        parsed_resume.get("licences"),
        parsed_resume.get("professional_certifications"),
        parsed_resume.get("licenses_and_certifications"),
    )
    entries: List[Dict[str, Any]] = []
    seen = set()

    def add(name: str, issuer: str = "", year: str = "", credential_id: str = "") -> None:
        cleaned = _clean_str(name)
        if not cleaned:
            return
        key = cleaned.lower()
        if key in seen:
            return
        seen.add(key)
        entries.append({
            "name": cleaned,
            "issuer": _clean_str(issuer),
            "year": _clean_str(year),
            "credential_id": _clean_str(credential_id),
        })

    def ingest(raw: Any) -> None:
        if raw in (None, "", [], {}):
            return
        if isinstance(raw, str):
            add(raw)
            return
        if isinstance(raw, dict):
            nested = raw.get("certifications") or raw.get("items") or raw.get("values")
            if isinstance(nested, list):
                ingest(nested)
                return
            add(
                raw.get("name") or raw.get("title") or raw.get("certification") or raw.get("certificate") or "",
                issuer=raw.get("issuer") or raw.get("organization") or raw.get("authority") or "",
                year=raw.get("year") or raw.get("date") or raw.get("issued") or "",
                credential_id=raw.get("credential_id") or raw.get("credentialId") or raw.get("id") or "",
            )
            return
        if isinstance(raw, list):
            for item in raw:
                ingest(item)

    for source in sources:
        ingest(source)
    return entries


def _format_certification_chunk(cert: Dict[str, Any]) -> str:
    text = f"Certification: {cert['name']}"
    if cert.get("issuer"):
        text += f" issued by {cert['issuer']}"
    if cert.get("year"):
        text += f" ({cert['year']})"
    if cert.get("credential_id"):
        text += f" [ID: {cert['credential_id']}]"
    return text


def chunk_resume(parsed_resume: Dict[str, Any]) -> List[ChunkItem]:
    """
    Parses a candidate's structured JSON resume into isolated, contextual chunks
    according to strict Phase 3 chunking rules.
    """
    chunks: List[ChunkItem] = []

    # ── 1. Summary ───────────────────────────────────────────
    summary_text = (
        _clean_str(parsed_resume.get("summary"))
        or _clean_str(parsed_resume.get("professional_summary"))
        or _clean_str(parsed_resume.get("about"))
        or _clean_str(parsed_resume.get("overview"))
    )
    if summary_text:
        chunks.append(
            ChunkItem(
                chunk_type="summary",
                chunk_text=f"Professional Summary: {summary_text}",
            )
        )

    # ── 2. Skills ────────────────────────────────────────────
    raw_skills = (
        parsed_resume.get("skills")
        or parsed_resume.get("technical_skills")
        or parsed_resume.get("skills_list")
    )
    skills_list: List[str] = []

    if isinstance(raw_skills, list):
        for item in raw_skills:
            if isinstance(item, str):
                s = _clean_str(item)
                if s:
                    skills_list.append(s)
            elif isinstance(item, dict):
                # e.g. {"name": "Python"} or {"category": "Languages", "skills": ["Python", "JS"]}
                if "skills" in item and isinstance(item["skills"], list):
                    skills_list.extend([_clean_str(x) for x in item["skills"] if _clean_str(x)])
                elif "name" in item:
                    s = _clean_str(item["name"])
                    if s:
                        skills_list.append(s)
    elif isinstance(raw_skills, dict):
        for cat_skills in raw_skills.values():
            if isinstance(cat_skills, list):
                skills_list.extend([_clean_str(x) for x in cat_skills if _clean_str(x)])
            elif isinstance(cat_skills, str):
                skills_list.extend([_clean_str(x) for x in cat_skills.split(",") if _clean_str(x)])
    elif isinstance(raw_skills, str) and raw_skills.strip():
        skills_list = [_clean_str(s) for s in raw_skills.split(",") if _clean_str(s)]

    if skills_list:
        # Small groups so "Python" cannot hide inside a 80-skill marketing blob.
        group_size = 6
        for i in range(0, len(skills_list), group_size):
            group = skills_list[i:i + group_size]
            chunks.append(
                ChunkItem(
                    chunk_type="skills",
                    chunk_text=f"Technical Skills: {', '.join(group)}",
                )
            )

    # ── 3. Experience (CRITICAL) ─────────────────────────────
    # Loop through jobs. For every single bullet point, create an isolated string:
    # "Experience as [Role] at [Company]: [Bullet point text]"
    jobs = (
        parsed_resume.get("experience")
        or parsed_resume.get("work_experience")
        or parsed_resume.get("employment_history")
        or []
    )

    if isinstance(jobs, list):
        for job in jobs:
            if not isinstance(job, dict):
                continue

            role = (
                _clean_str(job.get("role"))
                or _clean_str(job.get("title"))
                or _clean_str(job.get("job_title"))
                or _clean_str(job.get("position"))
                or "Professional"
            )

            company = (
                _clean_str(job.get("company"))
                or _clean_str(job.get("company_name"))
                or _clean_str(job.get("organization"))
                or _clean_str(job.get("employer"))
                or "Organization"
            )

            # Extract bullets from various possible keys
            bullets_raw = (
                job.get("bullets")
                or job.get("bullet_points")
                or job.get("highlights")
                or job.get("responsibilities")
                or job.get("description")
                or []
            )

            bullets = _extract_bullets(bullets_raw)

            for bullet in bullets:
                chunk_str = f"Experience as {role} at {company}: {bullet}"
                chunks.append(
                    ChunkItem(
                        chunk_type="experience",
                        chunk_text=chunk_str,
                    )
                )

    # ── 4. Projects ──────────────────────────────────────────
    # Format: "Project [Name] ([Tech stack]): [Description]"
    projects = (
        parsed_resume.get("projects")
        or parsed_resume.get("portfolio")
        or parsed_resume.get("personal_projects")
        or []
    )

    if isinstance(projects, list):
        for proj in projects:
            if not isinstance(proj, dict):
                continue

            name = (
                _clean_str(proj.get("name"))
                or _clean_str(proj.get("title"))
                or _clean_str(proj.get("project_name"))
                or "Project"
            )

            tech_stack_raw = (
                proj.get("tech_stack")
                or proj.get("techStack")
                or proj.get("technologies")
                or proj.get("tools")
                or proj.get("stack")
                or "Technologies"
            )

            if isinstance(tech_stack_raw, list):
                tech_stack = ", ".join([_clean_str(t) for t in tech_stack_raw if _clean_str(t)])
            else:
                tech_stack = _clean_str(tech_stack_raw) or "Technologies"

            desc_raw = (
                proj.get("description")
                or proj.get("details")
                or proj.get("summary")
                or proj.get("bullets")
                or ""
            )

            if isinstance(desc_raw, list):
                desc = " ".join([_clean_str(d) for d in desc_raw if _clean_str(d)])
            else:
                desc = _clean_str(desc_raw)

            chunk_str = f"Project {name} ({tech_stack}): {desc}"
            chunks.append(
                ChunkItem(
                    chunk_type="project",
                    chunk_text=chunk_str,
                )
            )

    # ── 5. Education ─────────────────────────────────────────
    education = parsed_resume.get("education") or []
    if isinstance(education, list):
        for edu in education:
            if not isinstance(edu, dict):
                continue
            degree = _clean_str(edu.get("degree"))
            institution = _clean_str(edu.get("institution") or edu.get("school"))
            period = format_period(edu.get("period")) or _clean_str(edu.get("year"))
            details = _clean_str(edu.get("details") or edu.get("gpa"))
            if not degree and not institution:
                continue
            parts = ["Education:"]
            if degree:
                parts.append(degree)
            if institution:
                parts.append(f"from {institution}")
            if period:
                parts.append(f"({period})")
            text = " ".join(parts)
            if details:
                text = f"{text}. {details}"
            chunks.append(ChunkItem(chunk_type="education", chunk_text=text))

    # ── 6. Achievements and awards (combined) ────────────────
    achievements = (
        parsed_resume.get("achievements_and_awards")
        or parsed_resume.get("awards")
        or parsed_resume.get("achievements")
        or []
    )
    if isinstance(achievements, list):
        for item in achievements:
            if isinstance(item, str) and _clean_str(item):
                chunks.append(
                    ChunkItem(chunk_type="achievement", chunk_text=f"Achievement: {_clean_str(item)}")
                )
                continue
            if not isinstance(item, dict):
                continue
            title = _clean_str(item.get("title") or item.get("name") or item.get("award"))
            issuer = _clean_str(item.get("issuer") or item.get("organization"))
            year = _clean_str(item.get("year") or item.get("date"))
            desc = _clean_str(item.get("description") or item.get("details"))
            if not title:
                continue
            text = f"Achievement: {title}"
            if issuer:
                text += f" — {issuer}"
            if year:
                text += f" ({year})"
            if desc:
                text += f": {desc}"
            chunks.append(ChunkItem(chunk_type="achievement", chunk_text=text))

    # ── 7. Certifications (one embedding chunk per credential) ──
    for cert in _certification_entries(parsed_resume):
        chunks.append(
            ChunkItem(chunk_type="certification", chunk_text=_format_certification_chunk(cert))
        )

    return chunks

