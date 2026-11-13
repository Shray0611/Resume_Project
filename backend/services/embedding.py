"""
services/embedding.py
─────────────────────
Service for generating 768-dimensional vector embeddings using
Google Gemini (model: 'gemini-embedding-2' or 'text-embedding-004').

Uses the official `google-genai` SDK and pulls GEMINI_API_KEY from .env.
"""

import os
from typing import List, Union
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

# Gemini automatically reads GEMINI_API_KEY from environment, but we also pass explicitly if set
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
) -> List[float]:
    """
    Generate a strictly 768-dimensional embedding for a single string.
    """
    client = get_genai_client()
    config = types.EmbedContentConfig(output_dimensionality=dimensions)
    
    result = client.models.embed_content(
        model=model,
        contents=text,
        config=config,
    )
    # result.embeddings is a list of ContentEmbedding objects
    # Each has a .values attribute (list of floats)
    if result.embeddings:
        return result.embeddings[0].values
    return []


def embed_batch(
    texts: List[str],
    model: str = "gemini-embedding-2",
    dimensions: int = 768,
) -> List[List[float]]:
    """
    Generate strictly 768-dimensional embeddings for a batch of strings.
    """
    client = get_genai_client()
    config = types.EmbedContentConfig(output_dimensionality=dimensions)

    result = client.models.embed_content(
        model=model,
        contents=texts,
        config=config,
    )
    if result.embeddings:
        return [emb.values for emb in result.embeddings]
    return []

