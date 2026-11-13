"""
services/embedding.py
─────────────────────
Service for generating 768-dimensional vector embeddings using
Google Gemini (model: 'gemini-embedding-2').

Uses the official `google-genai` SDK and pulls GEMINI_API_KEY from .env.
"""

import os
from typing import List
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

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


def embed_text(
    text: str,
    model: str = "gemini-embedding-2",
    dimensions: int = 768,
    task_type: str = "RETRIEVAL_QUERY",
) -> List[float]:
    """
    Generate a strictly 768-dimensional embedding for a single string.
    """
    client = get_genai_client()
    config = types.EmbedContentConfig(
        task_type=task_type,
        output_dimensionality=dimensions,
    )

    result = client.models.embed_content(
        model=model,
        contents=text,
        config=config,
    )
    if result.embeddings:
        return result.embeddings[0].values
    return []


def embed_batch(
    texts: List[str],
    model: str = "gemini-embedding-2",
    dimensions: int = 768,
    task_type: str = "RETRIEVAL_QUERY",
) -> List[List[float]]:
    """
    Send a specific list of requirement strings to the Google Gemini API
    in a single batch request to prevent rate limits.
    Each string is mapped to a Content object so Gemini returns 1 embedding per string.
    Strictly sets output_dimensionality=768 and task_type="RETRIEVAL_QUERY".
    """
    if not texts:
        return []

    client = get_genai_client()
    config = types.EmbedContentConfig(
        task_type=task_type,
        output_dimensionality=dimensions,
    )

    # In google-genai SDK, passing a list of Content objects treats each as a distinct item in the batch
    contents = [
        types.Content(parts=[types.Part.from_text(text=t)])
        for t in texts
    ]

    result = client.models.embed_content(
        model=model,
        contents=contents,
        config=config,
    )

    if result.embeddings:
        return [emb.values for emb in result.embeddings]
    return []
