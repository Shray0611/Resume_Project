"""
services/matching_engine.py
───────────────────────────
Core matching with hybrid evidence:

1. pgvector cosine similarity finds the best resume chunk per JD requirement.
2. Distinctive tech/skill terms in the requirement MUST appear in the resume.
   Cosine-only matching is too generous (marketing skills often score ~0.65
   against "Python / AWS / ML" because embeddings share a professional tone).
3. Weak semantic hits below a noise floor do not count.
4. Honest per-requirement scores are averaged, then scaled 0→0.80 raw = 0→100%.
"""

from __future__ import annotations

import json
import re
from typing import Dict, Any, List, Sequence, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from db.models import JD, JDRequirement, Resume, ResumeChunk, CandidateProfile


# Gemini retrieval embeddings of unrelated professional text cluster around 0.60–0.68.
SEMANTIC_NOISE_FLOOR = 0.69
KEYWORD_BACKED_FLOOR = 0.55
TRUE_MATCH_THRESHOLD = 0.69
SCALE_MAX = 0.80
TOP_K_CHUNKS = 8
MEGA_SKILLS_CHARS = 420

# Longer phrases first so "machine learning" wins over "ml".
EVIDENCE_TERMS: Tuple[str, ...] = (
    "agent harness",
    "ai agents",
    "ai agent",
    "artificial intelligence",
    "machine learning",
    "deep learning",
    "data pipelines",
    "data pipeline",
    "computer vision",
    "natural language",
    "large language",
    "vector database",
    "distributed systems",
    "distributed system",
    "scikit-learn",
    "scikit learn",
    "huggingface",
    "langgraph",
    "langchain",
    "tensorflow",
    "pytorch",
    "keras",
    "xgboost",
    "fastapi",
    "django",
    "flask",
    "spring boot",
    "node.js",
    "nodejs",
    "typescript",
    "javascript",
    "postgresql",
    "postgres",
    "mongodb",
    "dynamodb",
    "bigquery",
    "redshift",
    "snowflake",
    "kubernetes",
    "terraform",
    "graphql",
    "rest api",
    "microservices",
    "mlops",
    "devops",
    "ci/cd",
    "github actions",
    "sklearn",
    "pandas",
    "numpy",
    "spark",
    "airflow",
    "kafka",
    "redis",
    "docker",
    "python",
    "golang",
    "rust",
    "java",
    "kotlin",
    "scala",
    "ruby",
    "php",
    "c++",
    "cuda",
    "llm",
    "nlp",
    "aws",
    "gcp",
    "azure",
    "ml",
    "ai",
    "apis",
    "api",
    "sql",
)

# JD text often lists examples ("AWS and GCP"). One family member is enough.
TERM_FAMILIES: Tuple[frozenset[str], ...] = (
    frozenset({"aws", "gcp", "azure"}),
    frozenset({"ml", "machine learning", "deep learning", "pytorch", "tensorflow", "keras", "sklearn", "scikit-learn", "scikit learn", "xgboost"}),
    frozenset({"ai", "ai agent", "ai agents", "artificial intelligence", "llm", "agent harness", "langchain", "langgraph"}),
    frozenset({"api", "apis", "rest api", "fastapi", "graphql"}),
    frozenset({"data pipeline", "data pipelines", "airflow", "spark", "kafka"}),
    frozenset({"python"}),
    frozenset({"docker", "kubernetes"}),
    frozenset({"postgresql", "postgres", "mysql", "mongodb", "sql", "redis", "snowflake", "bigquery", "redshift", "dynamodb"}),
)


def _word_pattern(term: str) -> re.Pattern[str]:
    escaped = re.escape(term.lower())
    return re.compile(rf"(?<![a-z0-9_+#]){escaped}(?![a-z0-9_+#])")


_TERM_PATTERNS = {term: _word_pattern(term) for term in EVIDENCE_TERMS}


def _normalize_corpus(*parts: Any) -> str:
    chunks: List[str] = []
    for part in parts:
        if part is None:
            continue
        if isinstance(part, (dict, list)):
            chunks.append(json.dumps(part))
        else:
            chunks.append(str(part))
    return " ".join(chunks).lower()


def extract_required_terms(requirement_text: str) -> List[str]:
    """Distinctive tools/skills the requirement is actually asking for."""
    text = (requirement_text or "").lower()
    found: List[str] = []
    for term in EVIDENCE_TERMS:
        if term in found:
            continue
        if _TERM_PATTERNS[term].search(text):
            # Avoid double-counting stems (ml vs machine learning).
            if term == "ml" and "machine learning" in found:
                continue
            if term == "ai" and any(t in found for t in ("ai agent", "artificial intelligence")):
                continue
            if term == "api" and any(t in found for t in ("apis", "rest api", "fastapi", "graphql")):
                continue
            found.append(term)
    return found


def corpus_has_term(corpus: str, term: str) -> bool:
    text = corpus.lower()
    if term == "api":
        return bool(re.search(r"(?<![a-z0-9])apis?(?![a-z0-9])|fastapi|graphql", text))
    if term == "ml":
        return bool(_TERM_PATTERNS["ml"].search(text) or _TERM_PATTERNS["machine learning"].search(text))
    if term == "ai":
        return bool(
            _TERM_PATTERNS["ai"].search(text)
            or _TERM_PATTERNS["ai agent"].search(text)
            or _TERM_PATTERNS["artificial intelligence"].search(text)
        )
    return bool(_TERM_PATTERNS.get(term, _word_pattern(term)).search(text))


def _family_for(term: str) -> frozenset[str]:
    for family in TERM_FAMILIES:
        if term in family:
            return family
    return frozenset({term})


def coverage_for_terms(corpus: str, terms: Sequence[str]) -> Tuple[List[str], List[str], float]:
    """Family-aware coverage: AWS counts for an 'AWS and GCP' requirement."""
    if not terms:
        return [], [], 1.0
    present = [term for term in terms if corpus_has_term(corpus, term)]
    required_families = []
    for term in terms:
        fam = _family_for(term)
        if fam not in required_families:
            required_families.append(fam)
    hit_families = 0
    missing_families: List[str] = []
    for fam in required_families:
        if any(corpus_has_term(corpus, member) for member in fam):
            hit_families += 1
        else:
            missing_families.append("/".join(sorted(fam)[:4]))
    coverage = hit_families / len(required_families) if required_families else 1.0
    missing = [term for term in terms if not any(corpus_has_term(corpus, member) for member in _family_for(term))]
    return present, missing, coverage


def _is_generic_skills_blob(chunk_type: str | None, chunk_text: str | None) -> bool:
    if (chunk_type or "") != "skills":
        return False
    return len(chunk_text or "") >= MEGA_SKILLS_CHARS


def score_requirement(
    requirement_text: str,
    resume_corpus: str,
    candidates: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Pick the best chunk, then apply keyword evidence and a noise floor.

    A marketing resume can cosine-match "Python / AWS" at ~0.67 against a
    2,000-character skills dump. That is embedding noise, not a skill match.
    """
    terms = extract_required_terms(requirement_text)
    present, missing, coverage = coverage_for_terms(resume_corpus, terms)

    usable_rows = []
    for row in candidates:
        chunk_text = row.get("chunk_text") or ""
        chunk_type = row.get("chunk_type")
        if _is_generic_skills_blob(chunk_type, chunk_text):
            # Only keep the mega-blob if it actually contains required terms.
            if terms and coverage_for_terms(chunk_text, terms)[2] <= 0:
                continue
        usable_rows.append(row)

    if not usable_rows and candidates:
        usable_rows = list(candidates)

    if usable_rows:
        best = min(usable_rows, key=lambda row: float(row["distance"]))
        distance = float(best["distance"])
        raw_similarity = max(0.0, 1.0 - distance)
        best_chunk_text = best.get("chunk_text") or ""
        best_chunk_type = best.get("chunk_type")
    else:
        distance = 1.0
        raw_similarity = 0.0
        best_chunk_text = "No candidate resume chunks available"
        best_chunk_type = None

    evidence = None
    effective = raw_similarity

    if terms and coverage <= 0:
        effective = 0.0
        evidence = "Required evidence not on resume: " + ", ".join(missing)
    elif terms:
        # One family hit (e.g. AWS when JD says AWS/GCP) keeps most of the semantic score.
        effective = raw_similarity * (0.7 + 0.3 * coverage)
        if effective < KEYWORD_BACKED_FLOOR:
            effective = 0.0
            evidence = (
                f"Too weak after keyword check "
                f"(found {', '.join(present) or 'none'}; missing {', '.join(missing) or 'none'})"
            )
        elif missing:
            evidence = f"Supported in part ({', '.join(present)}); missing {', '.join(missing)}"
        else:
            evidence = f"Supported by resume evidence: {', '.join(present)}"
    else:
        if raw_similarity < SEMANTIC_NOISE_FLOOR:
            effective = 0.0
            evidence = (
                f"Semantic similarity {raw_similarity:.2f} is in the noise range "
                f"for unrelated professional text"
            )
        else:
            evidence = "No hard-skill keywords; accepted as a stronger semantic match"

    matched = bool(effective >= TRUE_MATCH_THRESHOLD)

    return {
        "raw_similarity": round(raw_similarity, 4),
        "similarity_score": round(effective, 4),
        "cosine_distance": round(distance, 4),
        "best_chunk_text": best_chunk_text,
        "best_chunk_type": best_chunk_type,
        "matched": matched,
        "evidence": evidence,
        "required_terms": terms,
        "missing_terms": missing,
    }


def rescale_match_percentage(raw_average: float) -> float:
    """0.0 raw = 0%, 0.80 raw = 100%. Per-requirement scores are already de-noised."""
    if raw_average <= 0:
        return 0.0
    if raw_average >= SCALE_MAX:
        return 100.0
    return round(min(max((raw_average / SCALE_MAX) * 100.0, 0.0), 100.0), 2)


async def _resume_corpus(db: AsyncSession, resume: Resume) -> str:
    chunks_res = await db.execute(
        select(ResumeChunk.chunk_text).where(ResumeChunk.resume_id == resume.id)
    )
    chunk_texts = [row[0] for row in chunks_res.all() if row[0]]
    return _normalize_corpus(resume.name, resume.raw_parsed, *chunk_texts)


async def calculate_match(
    jd_id: UUID | str,
    resume_id: UUID | str,
    db: AsyncSession,
) -> Dict[str, Any]:
    jd_res = await db.execute(select(JD).where(JD.id == jd_id))
    jd = jd_res.scalar_one_or_none()
    if not jd:
        raise ValueError(f"Job Description with id '{jd_id}' not found.")

    resume_res = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = resume_res.scalar_one_or_none()
    if not resume:
        raise ValueError(f"Resume with id '{resume_id}' not found.")

    reqs_res = await db.execute(
        select(JDRequirement).where(JDRequirement.jd_id == jd_id)
    )
    requirements = reqs_res.scalars().all()

    if not requirements:
        return {
            "jd_id": str(jd_id),
            "resume_id": str(resume_id),
            "profile_id": None,
            "candidate_name": resume.name,
            "candidate_email": None,
            "job_title": jd.title,
            "company": jd.company,
            "raw_average": 0.0,
            "match_percentage": 0.0,
            "passed": False,
            "total_requirements": 0,
            "matched_requirements": 0,
            "matches": [],
            "message": "No embeddable requirements found for this Job Description.",
        }

    resume_corpus = await _resume_corpus(db, resume)

    running_total = 0.0
    total_weights = 0.0
    matches_breakdown: List[Dict[str, Any]] = []

    for req in requirements:
        weight = float(req.weight if req.weight is not None else 1.0)
        total_weights += weight

        if req.embedding is None:
            matches_breakdown.append({
                "requirement_id": str(req.id),
                "requirement_text": req.text,
                "weight": weight,
                "best_chunk_text": "No requirement embedding available",
                "best_chunk_type": None,
                "cosine_distance": 1.0,
                "raw_similarity": 0.0,
                "similarity_score": 0.0,
                "matched": False,
                "evidence": "No requirement embedding available",
                "required_terms": [],
                "missing_terms": [],
            })
            continue

        query = text(
            """
            SELECT
                id,
                chunk_type,
                chunk_text,
                (embedding <=> :req_embedding) AS distance
            FROM resume_chunks
            WHERE resume_id = :resume_id AND embedding IS NOT NULL
            ORDER BY embedding <=> :req_embedding ASC
            LIMIT :top_k;
            """
        )
        emb_str = f"[{','.join(str(float(x)) for x in req.embedding)}]"
        best_res = await db.execute(
            query,
            {
                "resume_id": str(resume_id),
                "req_embedding": emb_str,
                "top_k": TOP_K_CHUNKS,
            },
        )
        candidates = [dict(row) for row in best_res.mappings().all()]
        scored = score_requirement(req.text, resume_corpus, candidates)
        running_total += scored["similarity_score"] * weight

        matches_breakdown.append({
            "requirement_id": str(req.id),
            "requirement_text": req.text,
            "weight": weight,
            **scored,
        })

    raw_average = (running_total / total_weights) if total_weights > 0 else 0.0
    match_percentage = rescale_match_percentage(raw_average)
    passed = bool(match_percentage >= 50.0)

    profile_res = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.resume_id == resume_id,
            CandidateProfile.is_current.is_(True),
        )
    )
    profile = profile_res.scalar_one_or_none()

    return {
        "jd_id": str(jd_id),
        "resume_id": str(resume_id),
        "profile_id": str(profile.id) if profile else None,
        "candidate_name": (profile.full_name if profile else resume.name),
        "candidate_email": (profile.email if profile else None),
        "job_title": jd.title,
        "company": jd.company,
        "raw_average": round(raw_average, 4),
        "match_percentage": match_percentage,
        "passed": passed,
        "total_requirements": len(requirements),
        "matched_requirements": sum(1 for m in matches_breakdown if m.get("matched")),
        "matches": matches_breakdown,
    }


async def rank_candidates_for_jd(
    jd_id: UUID | str,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Score every saved resume against one Job Description."""
    jd_res = await db.execute(select(JD).where(JD.id == jd_id))
    jd = jd_res.scalar_one_or_none()
    if not jd:
        raise ValueError(f"Job Description with id '{jd_id}' not found.")

    resumes = (await db.execute(select(Resume).order_by(Resume.created_at.desc()))).scalars().all()
    rankings: List[Dict[str, Any]] = []
    for resume in resumes:
        result = await calculate_match(jd_id=jd.id, resume_id=resume.id, db=db)
        rankings.append(result)

    rankings.sort(key=lambda row: row.get("match_percentage", 0.0), reverse=True)
    for idx, row in enumerate(rankings, start=1):
        row["rank"] = idx

    return {
        "jd_id": str(jd.id),
        "job_title": jd.title,
        "company": jd.company,
        "candidates_evaluated": len(rankings),
        "passed_count": sum(1 for r in rankings if r.get("passed")),
        "rankings": rankings,
    }
