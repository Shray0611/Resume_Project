"""
services/embedding.py
─────────────────────
Service for generating 768-dimensional vector embeddings using
Google Gemini.

JD requirements use task_type="RETRIEVAL_QUERY".
Resume chunks use task_type="RETRIEVAL_DOCUMENT".
"""

import logging
import math
import os
import time
from typing import List, Sequence

import load_env  # noqa: F401 — backend/.env
from google import genai
from google.genai import types

logger = logging.getLogger("embedding")

API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()

# text-embedding-004 / embedding-001 are not valid on AI Studio embed_content v1.
_LEGACY_MODEL_ALIASES = {
    "text-embedding-004": "gemini-embedding-001",
    "embedding-001": "gemini-embedding-001",
    "text-embedding-005": "gemini-embedding-001",
}

_DEFAULT_MODEL = "gemini-embedding-001"
EMBEDDING_DIM = 768
BATCH_SIZE = 32

_client: genai.Client | None = None


def _normalize_model_name(name: str) -> str:
    raw = (name or "").strip()
    if raw.startswith("models/"):
        raw = raw[len("models/") :]
    mapped = _LEGACY_MODEL_ALIASES.get(raw, raw)
    if mapped != raw:
        logger.warning("GEMINI_EMBEDDING_MODEL %s mapped to %s", raw, mapped)
    return mapped


def _embedding_model_candidates() -> List[str]:
    env_model = _normalize_model_name(os.getenv("GEMINI_EMBEDDING_MODEL") or "")
    primary = env_model or _DEFAULT_MODEL
    out: List[str] = []
    for name in (primary, "gemini-embedding-001", "gemini-embedding-2"):
        name = _normalize_model_name(name)
        if name and name not in out:
            out.append(name)
    return out


def get_genai_client() -> genai.Client:
    """Returns singleton genai.Client."""
    global _client
    if _client is None:
        if not API_KEY or API_KEY == "YOUR_GEMINI_API_KEY_HERE":
            raise RuntimeError(
                "GEMINI_API_KEY is missing. Set it in backend/.env or Render environment."
            )
        _client = genai.Client(api_key=API_KEY)
    return _client


def _is_quota_error(exc: BaseException) -> bool:
    text = str(exc).upper()
    return (
        "429" in text
        or "RESOURCE_EXHAUSTED" in text
        or "QUOTA" in text
        or "RATE LIMIT" in text
        or "RATE_LIMIT" in text
    )


def _is_location_blocked(exc: BaseException) -> bool:
    text = str(exc).lower()
    return "user location is not supported" in text or "failed_precondition" in text and "location" in text


def l2_normalize(vector: Sequence[float]) -> List[float]:
    values = [float(x) for x in vector]
    norm = math.sqrt(sum(x * x for x in values))
    if norm == 0:
        return values
    return [x / norm for x in values]


def _validate_vector(vector: Sequence[float], dimensions: int = EMBEDDING_DIM) -> List[float]:
    if vector is None:
        raise ValueError("Embedding API returned an empty vector.")
    values = [float(x) for x in vector]
    if len(values) != dimensions:
        raise ValueError(
            f"Expected {dimensions}-d embedding, received {len(values)} dimensions."
        )
    return l2_normalize(values)


def _embed_batch_with_model(
    texts: List[str],
    model: str,
    dimensions: int,
    task_type: str,
) -> List[List[float]]:
    client = get_genai_client()
    config = types.EmbedContentConfig(
        task_type=task_type,
        output_dimensionality=dimensions,
    )
    contents = [types.Content(parts=[types.Part.from_text(text=t)]) for t in texts]
    result = client.models.embed_content(
        model=model,
        contents=contents,
        config=config,
    )
    if not result.embeddings or len(result.embeddings) != len(texts):
        raise ValueError(
            f"Gemini returned {len(result.embeddings or [])} embeddings for {len(texts)} texts."
        )
    return [_validate_vector(emb.values, dimensions) for emb in result.embeddings]


def _embed_batch_with_retries(
    texts: List[str],
    models: List[str],
    dimensions: int,
    task_type: str,
) -> List[List[float]]:
    errors: list[str] = []
    for m in models:
        for attempt in range(4):
            try:
                return _embed_batch_with_model(texts, m, dimensions, task_type)
            except Exception as e:
                errors.append(f"{m} (attempt {attempt + 1}): {e}")
                if _is_quota_error(e) and attempt < 3:
                    delay = 1.5 * (attempt + 1)
                    logger.warning("Embedding quota/rate limit; retry in %.1fs", delay)
                    time.sleep(delay)
                    continue
                if _is_location_blocked(e):
                    raise RuntimeError(
                        "Gemini rejected this request because the server region is not supported "
                        "(Render Singapore and some other regions use outbound IPs Google blocks). "
                        "Fix: create a new Render Web Service in Oregon (US West), same env vars, "
                        "and use that API URL in Vercel. Your API key and model are fine."
                    ) from e
                break
    detail = "; ".join(errors[-5:])
    raise RuntimeError(
        "Failed to generate embeddings. "
        f"Use GEMINI_EMBEDDING_MODEL=gemini-embedding-001 (not text-embedding-004). "
        f"Tried {', '.join(models)}. {detail}"
    )


def embed_text(
    text: str,
    model: str | None = None,
    dimensions: int = EMBEDDING_DIM,
    task_type: str = "RETRIEVAL_QUERY",
) -> List[float]:
    vectors = embed_batch(
        texts=[text],
        model=model,
        dimensions=dimensions,
        task_type=task_type,
    )
    return vectors[0] if vectors else []


def embed_batch(
    texts: List[str],
    model: str | None = None,
    dimensions: int = EMBEDDING_DIM,
    task_type: str = "RETRIEVAL_QUERY",
) -> List[List[float]]:
    cleaned = [str(t).strip() or "." for t in texts]
    if not cleaned:
        return []

    models = _embedding_model_candidates()
    if model:
        explicit = _normalize_model_name(model)
        models = [explicit] + [m for m in models if m != explicit]

    all_vectors: List[List[float]] = []
    batch_size = BATCH_SIZE

    start = 0
    while start < len(cleaned):
        batch = cleaned[start : start + batch_size]
        try:
            all_vectors.extend(
                _embed_batch_with_retries(batch, models, dimensions, task_type)
            )
            start += len(batch)
        except RuntimeError:
            if batch_size > 1 and len(batch) > 1:
                batch_size = max(1, batch_size // 2)
                logger.warning("Reducing embedding batch size to %s", batch_size)
                continue
            raise

    if len(all_vectors) != len(cleaned):
        raise RuntimeError(
            f"Embedding count mismatch: expected {len(cleaned)}, got {len(all_vectors)}."
        )
    return all_vectors