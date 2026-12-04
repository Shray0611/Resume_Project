"""
Score one resume against one job from retrieved chunks.

Vector search picks the sections. Groq scores each requirement and each green
flag from 1 to 5. The requirements are averaged. When the job has green flags,
the final score is the average of that and the green-flag average. When it
does not, the final score is the requirements average. The model summary is
not trusted; the averages are computed here.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional, Sequence

from services.llm_parser import DEFAULT_MODEL, _clean_json_string, get_groq_client

logger = logging.getLogger("llm_match")

EVIDENCE_PER_REQUIREMENT = 4
EVIDENCE_PACKET_LIMIT = 16

ROLE_FOR_CANDIDATE_PROMPT = """You are matching open roles to one candidate for HeroScouter.

You receive one job's requirements and green flags, plus resume sections retrieved for that candidate. Decide how well this role fits the candidate. Score only from the resume text. Do not invent experience. Do not use the vector similarity number as the score.

Score every requirement from 1 to 5. Use only these whole numbers.

1. Not shown on the resume. Nothing states the requirement or a real part of it.
2. Weak fit. Only a minor or neighboring detail appears. A related tool in a skills list, without the work itself, is a 2.
3. Partial fit. One essential part is on the resume, or the skill is only named when the role asks for hands-on work.
4. Strong fit. Most of the requirement is on the resume in experience or a project. One qualifier is missing.
5. Complete fit. The resume states the requirement directly, including the important qualifiers.

A skills-list mention proves the candidate lists that skill. It does not by itself prove production deployment, hands-on depth, or a full score of 5.

Score every green flag from 1 to 5 with the same meanings. A green flag is desirable, not mandatory.

Evidence rules:
- Use only the supplied chunk_id values.
- Copy the resume text exactly.
- A score of 1 has an empty matched_resume_chunks list.
- A score of 2 or higher has at least one supporting resume section.
- Explain what on the resume supports this role. Do not say "chunk".

Averages:
- requirements_average = sum of the requirement scores divided by the number of requirements.
- If there are no green flags, final_score = requirements_average.
- If there are green flags, green_flags_average = sum of the green flag scores divided by the number of green flags, and final_score = (requirements_average + green_flags_average) / 2.
- Round every average to one decimal place.

Return JSON only:
{
  "requirement_matches": [
    {
      "requirement_id": "",
      "requirement": "",
      "score": 1,
      "matched_resume_chunks": [
        {"chunk_id": "", "section": "", "text": "", "matched_evidence": ""}
      ],
      "explanation": ""
    }
  ],
  "green_flag_matches": [
    {
      "green_flag_id": "",
      "green_flag": "",
      "score": 1,
      "matched_resume_chunks": [],
      "explanation": ""
    }
  ],
  "summary": {
    "requirements_average": 0,
    "green_flags_average": null,
    "final_score": 0
  }
}
"""

SYSTEM_PROMPT = """You are an evidence-based resume evaluator for HeroScouter.

You receive job requirements, green flags, and resume chunks retrieved by vector search. Score the resume only from those chunks. Do not invent experience. Do not use the vector similarity number as the score.

Score every requirement from 1 to 5. Use only these whole numbers.

1. Not shown. No chunk states the requirement or a real part of it.
2. Weak. Only a minor or neighboring detail appears. A related tool in a skills list, without the work itself, is a 2.
3. Partial. One essential part is shown, or the skill is only named in a skills list when the requirement asks for hands-on work.
4. Strong. Most of the requirement is shown in experience or a project. One qualifier is missing.
5. Complete. A chunk states the requirement directly, including the important qualifiers.

A skills-list mention proves the candidate lists that skill. It does not by itself prove production deployment, hands-on depth, or a full score of 5. A compound requirement needs every essential part before it can be a 5.

Score every green flag from 1 to 5 with the same meanings. A green flag is desirable, not mandatory. Do not infer one from unrelated work. Working at a startup does not prove a demanding schedule.

Evidence rules:
- Use only the supplied chunk_id values.
- Copy the chunk text exactly.
- A score of 1 has an empty matched_resume_chunks list.
- A score of 2 or higher has at least one supporting chunk.
- Do not include a chunk only because it was retrieved.

Averages:
- requirements_average = sum of the requirement scores divided by the number of requirements.
- If there are no green flags, final_score = requirements_average.
- If there are green flags, green_flags_average = sum of the green flag scores divided by the number of green flags, and final_score = (requirements_average + green_flags_average) / 2.
- Round every average to one decimal place.

Return JSON only:
{
  "requirement_matches": [
    {
      "requirement_id": "",
      "requirement": "",
      "score": 1,
      "matched_resume_chunks": [
        {"chunk_id": "", "section": "", "text": "", "matched_evidence": ""}
      ],
      "explanation": ""
    }
  ],
  "green_flag_matches": [
    {
      "green_flag_id": "",
      "green_flag": "",
      "score": 1,
      "matched_resume_chunks": [],
      "explanation": ""
    }
  ],
  "summary": {
    "requirements_average": 0,
    "green_flags_average": null,
    "final_score": 0
  }
}"""


def plain_requirement(value: str) -> str:
    """Drop a leading 'Has ' so the judge reads a normal phrase."""
    cleaned = " ".join(str(value or "").split())
    if cleaned.lower().startswith("has "):
        cleaned = cleaned[4:].strip()
    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def green_flag_texts(suggested_flags: Any) -> List[str]:
    if not isinstance(suggested_flags, dict):
        return []
    flags = suggested_flags.get("green") or []
    if isinstance(flags, str):
        flags = [flags]
    return [str(item).strip() for item in flags if str(item).strip()]


def pack_evidence(
    per_requirement: Sequence[Sequence[Dict[str, Any]]],
    per_limit: int = EVIDENCE_PER_REQUIREMENT,
    total_limit: int = EVIDENCE_PACKET_LIMIT,
) -> List[Dict[str, Any]]:
    """
    Keep the closest sections for every requirement, then a shared packet.

    Round-robin so the first section of each requirement is included before
    a second section of any requirement. Duplicate chunk ids are sent once.
    """
    trimmed = [list(rows)[:per_limit] for rows in per_requirement]
    packed: List[Dict[str, Any]] = []
    seen = set()
    depth = 0
    while len(packed) < total_limit:
        added = False
        for rows in trimmed:
            if depth >= len(rows):
                continue
            row = rows[depth]
            chunk_id = str(row.get("id") or "")
            if not chunk_id or chunk_id in seen:
                continue
            seen.add(chunk_id)
            packed.append(row)
            added = True
            if len(packed) >= total_limit:
                break
        if not added:
            break
        depth += 1
    return packed


def clamp_score(value: Any) -> int:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return 1
    if number < 1:
        return 1
    if number > 5:
        return 5
    return number


def _one_decimal(value: float) -> float:
    return round(float(value) + 1e-9, 1)


def _average(scores: Sequence[int]) -> Optional[float]:
    if not scores:
        return None
    return _one_decimal(sum(scores) / len(scores))


def _valid_chunks(
    raw_chunks: Any,
    by_label: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    if not isinstance(raw_chunks, list):
        return []
    cited: List[Dict[str, Any]] = []
    seen = set()
    for item in raw_chunks:
        if not isinstance(item, dict):
            continue
        label = str(item.get("chunk_id") or "").strip()
        source = by_label.get(label)
        if source is None or label in seen:
            continue
        seen.add(label)
        cited.append({
            "chunk_id": str(source.get("id") or label),
            "section": source.get("chunk_type"),
            "text": source.get("chunk_text") or "",
            "matched_evidence": str(item.get("matched_evidence") or "").strip(),
            "distance": float(source.get("distance", 1.0)),
        })
    return cited


def build_user_prompt(
    requirements: Sequence[Dict[str, Any]],
    green_flags: Sequence[str],
    packet: Sequence[Dict[str, Any]],
) -> str:
    labeled = []
    by_real_id = {}
    for index, chunk in enumerate(packet, start=1):
        label = f"C{index}"
        by_real_id[str(chunk.get("id"))] = label
        labeled.append(
            f"[{label}] section={chunk.get('chunk_type') or 'section'}\n"
            f"{chunk.get('chunk_text') or ''}"
        )

    requirement_lines = []
    for index, requirement in enumerate(requirements, start=1):
        retrieved = []
        for chunk in requirement.get("evidence") or []:
            label = by_real_id.get(str(chunk.get("id")))
            if label and label not in retrieved:
                retrieved.append(label)
        retrieved_text = ", ".join(retrieved) if retrieved else "none"
        requirement_lines.append(
            f"R{index}. {plain_requirement(requirement.get('text') or '')}\n"
            f"Retrieved chunks: {retrieved_text}"
        )

    if green_flags:
        green_lines = [
            f"G{index}. {text}" for index, text in enumerate(green_flags, start=1)
        ]
    else:
        green_lines = ["None."]

    chunks_text = "\n\n".join(labeled) if labeled else "None."
    return (
        "Requirements:\n"
        + "\n".join(requirement_lines)
        + "\n\nGreen flags:\n"
        + "\n".join(green_lines)
        + "\n\nResume chunks:\n"
        + chunks_text
    )


def apply_judgement(
    requirements: Sequence[Dict[str, Any]],
    green_flags: Sequence[str],
    packet: Sequence[Dict[str, Any]],
    model_json: Dict[str, Any],
    min_similarity: float,
) -> Dict[str, Any]:
    """Turn the model JSON into requirement rows and the 1–5 averages."""
    by_label: Dict[str, Dict[str, Any]] = {}
    for index, chunk in enumerate(packet, start=1):
        by_label[f"C{index}"] = chunk
        by_label[str(chunk.get("id"))] = chunk

    model_requirements = {
        str(item.get("requirement_id")): item
        for item in (model_json.get("requirement_matches") or [])
        if isinstance(item, dict) and item.get("requirement_id")
    }
    model_flags = {
        str(item.get("green_flag_id")): item
        for item in (model_json.get("green_flag_matches") or [])
        if isinstance(item, dict) and item.get("green_flag_id")
    }

    matches: List[Dict[str, Any]] = []
    for index, requirement in enumerate(requirements, start=1):
        item = model_requirements.get(f"R{index}") or {}
        score = clamp_score(item.get("score"))
        cited = _valid_chunks(item.get("matched_resume_chunks"), by_label)
        if score > 1 and not cited:
            score = 1
        fraction = score / 5.0
        best = cited[0] if cited else None
        closest = None
        evidence_rows = list(requirement.get("evidence") or [])
        if evidence_rows:
            closest = min(evidence_rows, key=lambda row: float(row.get("distance", 1.0)))
        distance_source = best or closest
        distance = float(distance_source.get("distance", 1.0)) if distance_source else 1.0
        explanation = str(item.get("explanation") or "").strip()
        if not explanation:
            explanation = (
                "No retrieved section supported this requirement."
                if score == 1
                else "Scored from the cited section."
            )
        weight = float(requirement.get("weight") if requirement.get("weight") is not None else 1.0)
        matches.append({
            "requirement_id": str(requirement.get("requirement_id")),
            "requirement_text": requirement.get("text") or "",
            "weight": weight,
            "llm_score": score,
            "best_chunk_text": (best or {}).get("text") or "No resume section supported this score",
            "best_chunk_type": (best or {}).get("section"),
            "cosine_distance": round(distance, 4),
            "raw_similarity": round(max(0.0, 1.0 - distance), 4),
            "similarity_score": round(fraction, 4),
            "rerank_score": None,
            "matched": fraction + 1e-9 >= float(min_similarity),
            "evidence": explanation,
            "explanation": explanation,
            "cited_chunks": [
                {key: chunk[key] for key in ("chunk_id", "section", "text", "matched_evidence")}
                for chunk in cited
            ],
        })

    green_rows: List[Dict[str, Any]] = []
    for index, flag in enumerate(green_flags, start=1):
        item = model_flags.get(f"G{index}") or {}
        score = clamp_score(item.get("score"))
        cited = _valid_chunks(item.get("matched_resume_chunks"), by_label)
        if score > 1 and not cited:
            score = 1
        explanation = str(item.get("explanation") or "").strip() or "No retrieved section supported this green flag."
        green_rows.append({
            "green_flag_id": f"G{index}",
            "green_flag": flag,
            "llm_score": score,
            "explanation": explanation,
            "cited_chunks": [
                {key: chunk[key] for key in ("chunk_id", "section", "text", "matched_evidence")}
                for chunk in cited
            ],
        })

    requirement_scores = [int(row["llm_score"]) for row in matches]
    requirements_average = _average(requirement_scores) or 0.0
    green_average = _average([int(row["llm_score"]) for row in green_rows]) if green_rows else None
    if green_average is None:
        final = requirements_average
    else:
        final = _one_decimal((requirements_average + green_average) / 2.0)
    fraction = final / 5.0
    return {
        "matches": matches,
        "green_flag_matches": green_rows,
        "requirements_average": requirements_average,
        "green_flags_average": green_average,
        "final_score": final,
        "raw_average": round(fraction, 4),
        "match_percentage": round(fraction * 100.0, 2),
        "passed": (fraction * 100.0) + 1e-9 >= float(min_similarity) * 100.0,
        "matched_requirements": sum(1 for row in matches if row["matched"]),
    }


def _rate_limited(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None)
    if status == 429:
        return True
    text = str(exc).lower()
    return "429" in text or "rate limit" in text or "rate_limit" in text


def _retry_after_seconds(exc: Exception) -> float:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) or {}
    try:
        raw = headers.get("retry-after")
        if raw is not None:
            return min(45.0, max(1.0, float(raw)))
    except (TypeError, ValueError):
        pass
    return 20.0


def request_judgement(user_prompt: str, perspective: str = "candidate_for_role") -> Dict[str, Any]:
    """One Groq JSON score. Retries when the free-tier minute cap is full."""
    system = ROLE_FOR_CANDIDATE_PROMPT if perspective == "role_for_candidate" else SYSTEM_PROMPT
    client = get_groq_client()
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_prompt},
    ]
    allow_reasoning = True
    for attempt in range(4):
        kwargs: Dict[str, Any] = {
            "model": DEFAULT_MODEL,
            "messages": messages,
            "temperature": 0,
            "max_tokens": 6000,
            "response_format": {"type": "json_object"},
        }
        if allow_reasoning:
            kwargs["reasoning_effort"] = "low"
        try:
            res = client.chat.completions.create(**kwargs)
            content = res.choices[0].message.content or "{}"
            usage = getattr(res, "usage", None)
            if usage is not None:
                logger.info(
                    "Match score tokens in=%s out=%s",
                    getattr(usage, "prompt_tokens", None),
                    getattr(usage, "completion_tokens", None),
                )
            return json.loads(_clean_json_string(content))
        except TypeError as exc:
            if allow_reasoning and "reasoning_effort" in str(exc):
                allow_reasoning = False
                continue
            raise
        except Exception as exc:
            if _rate_limited(exc) and attempt < 3:
                wait = _retry_after_seconds(exc)
                logger.warning("Groq rate limit on match score, waiting %.0fs", wait)
                time.sleep(wait)
                continue
            if allow_reasoning and "reasoning_effort" in str(exc).lower():
                allow_reasoning = False
                continue
            raise
    raise RuntimeError("Groq rate limit kept rejecting the match score.")
