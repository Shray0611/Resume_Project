"""
services/resume_chunker.py
──────────────────────────
Implements the strict Phase 3 resume chunking parser.

Chunking Rules:
1. Summary:
   Extract summary and prepend "Professional Summary: [summary]"
2. Skills:
   Extract skills array and join into "Technical Skills: [skill 1], [skill 2]"
3. Experience (CRITICAL):
   Loop through jobs. For EVERY single bullet point, create an isolated string:
   "Experience as [Role] at [Company]: [Bullet point text]"
4. Projects:
   For each project:
   "Project [Name] ([Tech stack]): [Description]"
"""

import re
from typing import Dict, Any, List
from pydantic import BaseModel, Field


class ChunkItem(BaseModel):
    chunk_type: str = Field(..., description="'summary', 'skills', 'experience', or 'project'")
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
        joined_skills = ", ".join(skills_list)
        chunks.append(
            ChunkItem(
                chunk_type="skills",
                chunk_text=f"Technical Skills: {joined_skills}",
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

    return chunks

