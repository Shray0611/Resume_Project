"""
Cross-encoder reranker.

Vector search only chooses which resume sections are worth reading.
This model reads a job requirement and a resume section together and
returns a relevance probability from 0 to 1. It does not use a skill list.
"""

from __future__ import annotations

import logging
import math
import os
import re
import threading
from typing import Sequence

logger = logging.getLogger("reranker")

RERANKER_MODEL = os.getenv("RERANKER_MODEL", "Xenova/ms-marco-MiniLM-L-6-v2")
MAX_CHARS = 1500

_init_lock = threading.Lock()
_reranker: "CrossEncoderReranker | None" = None


def _sigmoid(value: float) -> float:
    """Map an unbounded cross-encoder logit to a 0–1 probability."""
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)


def _clip(text: str) -> str:
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return "."
    if len(cleaned) <= MAX_CHARS:
        return cleaned
    return cleaned[:MAX_CHARS]


# Bare "Technical Skills: AWS, GCP" lists score near zero on a cross-encoder.
# The same tools, stated as a claim, score honestly. Both claims use the
# section's own tools; nothing is added from a skill dictionary.
_SKILL_CLAIMS = (
    "The candidate is proficient in {skills}.",
    "The candidate has experience with {skills}.",
)
# A job bullet that says React.js scores about zero until it is read as a claim.
# Only do that when the first score is this low. A real low score, such as MySQL
# against PostgreSQL, is kept.
_SILENT_RERANK = 0.05
# Once a section is already this sure, later readings of the same requirement
# cannot change the decision. 0.90 probability is the 90% shown in the product.
CLEAR_SECTION_SCORE = 0.90
# Long resume sections get slower in one large batch than in a few small ones.
# Eight sections per model call is the size that stays quick on CPU.
_SCORE_BATCH = 8

# One spelling on both sides, the same names the parser is asked to write.
# Longer forms are replaced first so PostgreSQL is not edited twice.
_TOOL_NAMES = (
    (re.compile(r"\breact\s*\.?\s*js\b", re.IGNORECASE), "React"),
    (re.compile(r"\breactjs\b", re.IGNORECASE), "React"),
    (re.compile(r"\bnode\s*\.?\s*js\b", re.IGNORECASE), "Node.js"),
    (re.compile(r"\bnodejs\b", re.IGNORECASE), "Node.js"),
    (re.compile(r"\bpostgresql\b", re.IGNORECASE), "PostgreSQL"),
    (re.compile(r"\bpostgres\b", re.IGNORECASE), "PostgreSQL"),
    (re.compile(r"\bk8s\b", re.IGNORECASE), "Kubernetes"),
    (re.compile(r"\bkubernetes\b", re.IGNORECASE), "Kubernetes"),
    (re.compile(r"\bjavascript\b", re.IGNORECASE), "JavaScript"),
    (re.compile(r"\btypescript\b", re.IGNORECASE), "TypeScript"),
)


def normalize_tool_names(text: str) -> str:
    """Use one name for a tool so Postgres and PostgreSQL score as the same skill."""
    normalized = text or ""
    for pattern, canonical in _TOOL_NAMES:
        normalized = pattern.sub(canonical, normalized)
    return normalized


def shared_tool_names(requirement: str, skills: str) -> list[str]:
    """Tools named in both texts, after spelling is normalized."""
    requirement_text = normalize_tool_names(requirement)
    skill_text = normalize_tool_names(skills)
    found: list[str] = []
    for canonical in dict.fromkeys(name for _, name in _TOOL_NAMES):
        pattern = re.compile(rf"\b{re.escape(canonical)}\b")
        if pattern.search(requirement_text) and pattern.search(skill_text):
            found.append(canonical)
    return found


def as_question(requirement: str) -> str:
    """Ask the requirement as a question so a skill claim can answer it."""
    text = " ".join((requirement or "").split())
    if not text:
        return "Does the candidate meet the requirement?"
    if text.endswith("?"):
        return text
    if text.lower().startswith("has "):
        return f"Does the candidate have {text[4:].rstrip('.')}?"
    return f"Does the candidate meet this requirement: {text.rstrip('.')}?"


def is_skill_section(chunk_text: str, chunk_type: str | None = None) -> bool:
    if (chunk_type or "") == "skills":
        return True
    return (chunk_text or "").lstrip().lower().startswith("technical skills")


def _skill_names(chunk_text: str) -> str:
    text = " ".join((chunk_text or "").split())
    if ":" in text:
        text = text.split(":", 1)[1]
    return text.strip().strip(".") or "general skills"


def _section_is_skills(section: dict) -> bool:
    return is_skill_section(
        str(section.get("chunk_text") or ""),
        section.get("chunk_type"),
    )


class CrossEncoderReranker:
    def __init__(self, model_name: str = RERANKER_MODEL):
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        logger.info("Loading reranker %s", model_name)
        self.model_name = model_name
        self._model = TextCrossEncoder(model_name=model_name)

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        """Relevance probability for each document, in the same order."""
        docs = [_clip(normalize_tool_names(doc)) for doc in documents]
        if not docs:
            return []
        query_text = _clip(normalize_tool_names(query))
        raw_scores: list[float] = []
        for start in range(0, len(docs), _SCORE_BATCH):
            raw_scores.extend(
                self._model.rerank(query_text, docs[start:start + _SCORE_BATCH])
            )
        if len(raw_scores) != len(docs):
            raise RuntimeError(
                f"Reranker returned {len(raw_scores)} scores for {len(docs)} sections."
            )
        return [round(_sigmoid(float(score)), 4) for score in raw_scores]

    def _claim_scores(self, requirement: str, documents: Sequence[str]) -> list[float]:
        """Score the original bullet as a claim. Only the tool's spelling is normalized."""
        if not documents:
            return []
        question = as_question(requirement)
        claims: list[str] = []
        owners: list[int] = []
        for template in _SKILL_CLAIMS:
            for offset, document in enumerate(documents):
                claims.append(template.format(skills=document))
                owners.append(offset)
        best = [0.0] * len(documents)
        for offset, probability in zip(owners, self.score(question, claims)):
            best[offset] = max(best[offset], probability)
        return best

    def score_sections(
        self,
        requirement: str,
        sections: Sequence[dict],
    ) -> list[float]:
        """
        Score resume sections against one requirement.

        Prose is scored as written. A bullet the model leaves near zero is scored
        again as a claim, using that same bullet, unless some section is already
        a clear match. A skill list is scored as two claims ("proficient in" and
        "experience with") in one pass, and the higher probability is kept.
        Postgres and PostgreSQL, and the other tool spellings, are written as one
        name first. A tool that is named in both the requirement and a long skill
        list is also scored on its own, so the list does not hide it. Those
        single-tool sentences are scored together.
        """
        probabilities = [0.0] * len(sections)
        prose_indexes = [i for i, section in enumerate(sections) if not _section_is_skills(section)]
        skill_indexes = [i for i, section in enumerate(sections) if _section_is_skills(section)]

        if prose_indexes:
            documents = [str(sections[i].get("chunk_text") or "") for i in prose_indexes]
            raw_scores = self.score(requirement, documents)
            claim_by_offset: dict[int, float] = {}
            # A section already at 90% is the requirement score. Near-zero bullets
            # are still reread when nothing has reached that yet, which is how a
            # React.js line is found.
            if max(raw_scores) < CLEAR_SECTION_SCORE:
                silent = [
                    offset
                    for offset, probability in enumerate(raw_scores)
                    if probability < _SILENT_RERANK
                ]
                claimed = self._claim_scores(
                    requirement, [documents[offset] for offset in silent]
                )
                claim_by_offset = dict(zip(silent, claimed))
            for offset, index in enumerate(prose_indexes):
                probabilities[index] = max(raw_scores[offset], claim_by_offset.get(offset, 0.0))

        if skill_indexes and max(probabilities, default=0.0) < CLEAR_SECTION_SCORE:
            names = [_skill_names(str(sections[i].get("chunk_text") or "")) for i in skill_indexes]
            question = as_question(requirement)
            claims: list[str] = []
            owners: list[int] = []
            for template in _SKILL_CLAIMS:
                for offset, name in enumerate(names):
                    claims.append(template.format(skills=name))
                    owners.append(offset)
            best = [0.0] * len(skill_indexes)
            for offset, probability in zip(owners, self.score(question, claims)):
                best[offset] = max(best[offset], probability)
            # A long comma-separated list hides PostgreSQL. Score the shared
            # tools together when the full list is not already a clear match.
            if max(best, default=0.0) < CLEAR_SECTION_SCORE:
                tool_claims: list[str] = []
                tool_owners: list[int] = []
                for offset, name in enumerate(names):
                    for tool in shared_tool_names(requirement, name):
                        for template in _SKILL_CLAIMS:
                            tool_claims.append(template.format(skills=tool))
                            tool_owners.append(offset)
                if tool_claims:
                    for offset, probability in zip(tool_owners, self.score(question, tool_claims)):
                        best[offset] = max(best[offset], probability)
            for index, probability in zip(skill_indexes, best):
                probabilities[index] = probability

        return probabilities


def get_reranker() -> CrossEncoderReranker:
    global _reranker
    if _reranker is None:
        with _init_lock:
            if _reranker is None:
                _reranker = CrossEncoderReranker()
    return _reranker
