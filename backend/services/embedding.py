"""
services/embedding.py
─────────────────────
Service for generating 768-dimensional vector embeddings using
Google Gemini.

JD requirements use task_type="RETRIEVAL_QUERY".
Resume chunks use task_type="RETRIEVAL_DOCUMENT".

Vectors are L2-normalized so pgvector cosine distance (<=>) is stable
when output dimensionality is reduced to 768.
"""

import math
import os
from typing import List, Sequence

import load_env  # noqa: F401 — backend/.env
from google import genai
from google.genai import types

API_KEY = os.getenv("GEMINI_API_KEY")
# Google AI Studio: use gemini-embedding-001 (GA) or gemini-embedding-2.
# text-embedding-004 is not available on embedContent v1 (Vertex/legacy only).
_DEFAULT_MODEL = "gemini-embedding-001"
_env_model = (os.getenv("GEMINI_EMBEDDING_MODEL") or "").strip()
EMBEDDING_MODELS = []
for name in (_env_model or _DEFAULT_MODEL, "gemini-embedding-2", "gemini-embedding-001"):
    if name and name not in EMBEDDING_MODELS and name != "text-embedding-004":
        EMBEDDING_MODELS.append(name)
EMBEDDING_DIM = 768
BATCH_SIZE = 32

_client: genai.Client | None = None


def get_genai_client() -> genai.Client:
    """Returns singleton genai.Client."""
    global _client
    if _client is None:
        if API_KEY and API_KEY != "YOUR_GEMINI_API_KEY_HERE":
            _client = genai.Client(api_key=API_KEY)
        else:
            _client = genai.Client()
    return _client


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


def embed_text(
    text: str,
    model: str | None = None,
    dimensions: int = EMBEDDING_DIM,
    task_type: str = "RETRIEVAL_QUERY",
) -> List[float]:
    """Generate a strictly 768-dimensional L2-normalized embedding for a single string."""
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
    """
    Embed a list of strings as individual 768-d vectors.
    Batches requests to stay under Gemini content limits and retries
    with fallback embedding models if the primary model is unavailable.
    """
    cleaned = [str(t).strip() or "." for t in texts]
    if not cleaned:
        return []

    models = [model] if model else []
    for candidate in EMBEDDING_MODELS:
        if candidate and candidate not in models:
            models.append(candidate)

    last_err: Exception | None = None
    all_vectors: List[List[float]] = []

    for start in range(0, len(cleaned), BATCH_SIZE):
        batch = cleaned[start:start + BATCH_SIZE]
        embedded = False
        for m in models:
            try:
                all_vectors.extend(
                    _embed_batch_with_model(
                        texts=batch,
                        model=m,
                        dimensions=dimensions,
                        task_type=task_type,
                    )
                )
                embedded = True
                break
            except Exception as e:
                last_err = e
                continue
        if not embedded:
            raise RuntimeError(
                f"Failed to generate embeddings. Last error: {last_err}"
            )

    if len(all_vectors) != len(cleaned):
        raise RuntimeError(
            f"Embedding count mismatch: expected {len(cleaned)}, got {len(all_vectors)}."
        )
    return all_vectors
