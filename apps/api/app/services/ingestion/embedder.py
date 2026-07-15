"""
Embedding module for RepoSage using Google Gemini text-embedding-004.

Provides semantic embeddings for code chunks with fallback to local models.
"""

import asyncio
import logging
from typing import Optional

from pydantic import BaseModel

from .ast_chunker import Chunk

logger = logging.getLogger(__name__)

try:
    import google.generativeai as genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

try:
    from sentence_transformers import SentenceTransformer
    HAS_SENTENCE_TRANSFORMERS = True
except ImportError:
    HAS_SENTENCE_TRANSFORMERS = False


class EmbeddingConfig(BaseModel):
    """Configuration for embedding service."""

    gemini_api_key: Optional[str] = None
    use_local_fallback: bool = True


# Global embedding model cache
_embedding_model = None
_embedding_model_lock = asyncio.Lock()

# In-memory cache for embeddings (avoid re-embedding same content)
_embedding_cache = {}


async def _get_local_embedding_model():
    """Lazy load local embedding model."""
    global _embedding_model

    async with _embedding_model_lock:
        if _embedding_model is None:
            if not HAS_SENTENCE_TRANSFORMERS:
                raise ImportError(
                    "sentence-transformers is required for local embeddings. "
                    "Install with: pip install sentence-transformers"
                )
            # Run in executor to avoid blocking
            loop = asyncio.get_event_loop()
            _embedding_model = await loop.run_in_executor(
                None,
                lambda: SentenceTransformer("all-MiniLM-L6-v2")
            )
        return _embedding_model


async def _get_gemini_embeddings(
    texts: list[str], api_key: str
) -> Optional[list[list[float]]]:
    """
    Get embeddings from Google Gemini API with retry logic.

    Args:
        texts: List of texts to embed
        api_key: Google API key

    Returns:
        List of embedding vectors or None if failed
    """
    if not HAS_GENAI:
        return None

    genai.configure(api_key=api_key)

    # Exponential backoff retry: 3 attempts, 2^n seconds
    max_attempts = 3
    base_delay = 2

    for attempt in range(max_attempts):
        try:
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: genai.embed_content(
                    model="models/text-embedding-004",
                    content=texts,
                    task_type="RETRIEVAL_DOCUMENT",
                )
            )

            # Extract embeddings from response
            if "embedding" in response:
                # Single text case
                return [response["embedding"]]
            elif "embeddings" in response:
                # Multiple texts case
                return response["embeddings"]
            else:
                return None

        except Exception as e:
            if attempt < max_attempts - 1:
                delay = base_delay ** (attempt + 1)
                logger.warning(
                    "Gemini API error on attempt %d, retrying in %ss: %s",
                    attempt + 1,
                    delay,
                    str(e),
                )
                await asyncio.sleep(delay)
            else:
                logger.exception(
                    "Gemini API failed after %d attempts", max_attempts
                )
                return None

    return None


async def _get_local_embeddings(texts: list[str]) -> Optional[list[list[float]]]:
    """
    Get embeddings from local sentence-transformers model.

    Args:
        texts: List of texts to embed

    Returns:
        List of embedding vectors (768-dim, padded)
    """
    try:
        model = await _get_local_embedding_model()
        loop = asyncio.get_event_loop()

        # Run embedding in executor to avoid blocking
        embeddings = await loop.run_in_executor(
            None,
            lambda: model.encode(texts, convert_to_numpy=True)
        )

        # Convert numpy arrays to lists
        embeddings_list = []
        for embedding in embeddings:
            # Pad 384-dim to 768-dim with zeros (for compatibility)
            if len(embedding) < 768:
                embedding = list(embedding) + [0.0] * (768 - len(embedding))
            else:
                embedding = list(embedding)[:768]
            embeddings_list.append(embedding)

        return embeddings_list

    except Exception:
        logger.exception("Local embedding failed")
        return None


def _prepare_chunk_text(chunk: Chunk) -> str:
    """
    Prepare chunk content for embedding.

    Adds metadata header to improve semantic understanding.

    Args:
        chunk: Chunk object

    Returns:
        Formatted text for embedding
    """
    header = f"File: {chunk.file_path}\n"
    if chunk.symbol_name:
        header += f"Symbol: {chunk.symbol_name}\n"
    header += f"Type: {chunk.chunk_type}\n\n"

    return header + chunk.content


async def embed_chunks(
    chunks: list[Chunk],
    config: Optional[EmbeddingConfig] = None,
) -> list[tuple[Chunk, list[float]]]:
    """
    Embed code chunks using Google Gemini with fallback to local model.

    Batches embeddings in groups of 100 (API limit). Uses exponential
    backoff for rate limiting. Caches results to avoid re-embedding.

    Args:
        chunks: List of Chunk objects to embed
        config: Optional EmbeddingConfig with API key and fallback settings

    Returns:
        List of (chunk, embedding_vector) tuples

    Raises:
        RuntimeError: If both Gemini and local embedding fail
    """
    if not chunks:
        return []

    if config is None:
        config = EmbeddingConfig()

    result = []
    chunk_texts = [(chunk, _prepare_chunk_text(chunk)) for chunk in chunks]

    # Batch embeddings in groups of 100
    batch_size = 100
    for batch_start in range(0, len(chunk_texts), batch_size):
        batch_end = min(batch_start + batch_size, len(chunk_texts))
        batch = chunk_texts[batch_start:batch_end]

        batch_chunks = [chunk for chunk, _ in batch]
        batch_texts = [text for _, text in batch]

        # Check cache first
        cached_embeddings = []
        uncached_indices = []
        uncached_texts = []

        for i, text in enumerate(batch_texts):
            text_hash = hash(text)
            if text_hash in _embedding_cache:
                cached_embeddings.append((i, _embedding_cache[text_hash]))
            else:
                uncached_indices.append(i)
                uncached_texts.append(text)

        embeddings = [None] * len(batch_texts)

        # Add cached embeddings
        for idx, embedding in cached_embeddings:
            embeddings[idx] = embedding

        # Get new embeddings for uncached items
        if uncached_texts:
            if config.gemini_api_key:
                new_embeddings = await _get_gemini_embeddings(
                    uncached_texts, config.gemini_api_key
                )
                if new_embeddings is None and config.use_local_fallback:
                    logger.info("Falling back to local embeddings...")
                    new_embeddings = await _get_local_embeddings(uncached_texts)
            else:
                if config.use_local_fallback:
                    new_embeddings = await _get_local_embeddings(uncached_texts)
                else:
                    raise RuntimeError(
                        "No Gemini API key provided and local fallback disabled"
                    )

            if new_embeddings is None:
                raise RuntimeError("All embedding methods failed")

            # Store new embeddings in cache and results
            for idx, embedding in zip(uncached_indices, new_embeddings):
                embeddings[idx] = embedding
                text_hash = hash(batch_texts[idx])
                _embedding_cache[text_hash] = embedding

        # Create result tuples
        for chunk, embedding in zip(batch_chunks, embeddings):
            if embedding is not None:
                result.append((chunk, embedding))

    return result


def clear_embedding_cache():
    """Clear the embedding cache."""
    global _embedding_cache
    _embedding_cache.clear()
