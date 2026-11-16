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
        docs = [_clip(doc) for doc in documents]
        if not docs:
            return []
        raw_scores = list(self._model.rerank(_clip(query), docs))
        if len(raw_scores) != len(docs):
            raise RuntimeError(
                f"Reranker returned {len(raw_scores)} scores for {len(docs)} sections."
            )
        return [round(_sigmoid(float(score)), 4) for score in raw_scores]

    def score_sections(
        self,
        requirement: str,
        sections: Sequence[dict],
    ) -> list[float]:
        """
        Score resume sections against one requirement.

        Prose is scored as written. A skill list is scored as two claims
        ("proficient in" and "experience with") and the higher probability
        is kept, because the cross-encoder otherwise misses tools that are
        sitting in a comma-separated list.
        """
        probabilities = [0.0] * len(sections)
        prose_indexes = [i for i, section in enumerate(sections) if not _section_is_skills(section)]
        skill_indexes = [i for i, section in enumerate(sections) if _section_is_skills(section)]

        if prose_indexes:
            documents = [str(sections[i].get("chunk_text") or "") for i in prose_indexes]
            for index, probability in zip(prose_indexes, self.score(requirement, documents)):
                probabilities[index] = probability

        if skill_indexes:
            names = [_skill_names(str(sections[i].get("chunk_text") or "")) for i in skill_indexes]
            question = as_question(requirement)
            best = [0.0] * len(skill_indexes)
            for template in _SKILL_CLAIMS:
                documents = [template.format(skills=name) for name in names]
                for offset, probability in enumerate(self.score(question, documents)):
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
