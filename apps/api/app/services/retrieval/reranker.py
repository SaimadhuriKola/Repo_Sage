"""
Re-ranking and deduplication module for RepoSage.

Deduplicates near-identical code blocks using MinHash/LSH and re-ranks
candidates using cross-encoder models or LLM-as-judge fallback.
"""

import asyncio
import json
import logging
import re
from typing import Optional

import networkx as nx
import psycopg2
from datasketch import MinHash, MinHashLSH

from .hybrid_retriever import HybridRetriever, RetrievedChunk

logger = logging.getLogger(__name__)

try:
    from sentence_transformers import CrossEncoder
    HAS_CROSS_ENCODER = True
except ImportError:
    HAS_CROSS_ENCODER = False

try:
    from langchain_groq import ChatGroq
    HAS_GROQ = True
except ImportError:
    HAS_GROQ = False

try:
    import google.generativeai as genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False


def _get_character_ngrams(text: str, n: int = 3) -> list[str]:
    """
    Generate character n-grams from text.

    Args:
        text: Input text
        n: N-gram size (default 3)

    Returns:
        List of character n-grams
    """
    # Normalize text: lowercase and remove extra whitespace
    text = " ".join(text.lower().split())

    # Generate n-grams
    ngrams = []
    for i in range(len(text) - n + 1):
        ngrams.append(text[i : i + n])

    return ngrams


def _create_minhash(text: str, num_perm: int = 128) -> MinHash:
    """
    Create MinHash signature from text content.

    Args:
        text: Text to hash
        num_perm: Number of permutations (default 128)

    Returns:
        MinHash object
    """
    mh = MinHash(num_perm=num_perm)

    # Generate 3-grams and add to MinHash
    ngrams = _get_character_ngrams(text, n=3)
    for ngram in ngrams:
        mh.update(ngram.encode("utf-8"))

    return mh


def deduplicate_chunks(
    chunks: list[RetrievedChunk],
    threshold: float = 0.85,
    num_perm: int = 128,
) -> list[RetrievedChunk]:
    """
    Deduplicate near-identical code chunks using MinHash/LSH.

    Uses Jaccard similarity to identify duplicates. When duplicates are found,
    keeps the chunk with higher importance score.

    Args:
        chunks: List of retrieved chunks
        threshold: Jaccard similarity threshold for deduplication
        num_perm: Number of MinHash permutations

    Returns:
        Deduplicated chunk list, preserving order of kept items
    """
    if len(chunks) <= 1:
        return chunks

    try:
        # Initialize LSH index
        lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)

        # Track kept chunks and their MinHash signatures
        kept_chunks = []
        chunk_minhashs = {}
        seen_indices = set()

        for i, chunk in enumerate(chunks):
            # Create MinHash for this chunk's content
            mh = _create_minhash(chunk.content, num_perm)
            chunk_minhashs[i] = mh

            # Check for similar chunks already in LSH
            similar_indices = lsh.query(mh)

            # If no duplicates found, add this chunk
            if not similar_indices:
                lsh.insert(str(i), mh)
                kept_chunks.append(chunk)
                seen_indices.add(i)
            else:
                # Found similar chunk(s)
                # Compare importance scores and keep the higher one
                best_idx = i
                best_chunk = chunk

                for sim_idx_str in similar_indices:
                    sim_idx = int(sim_idx_str)
                    if sim_idx in seen_indices:
                        # Get the kept chunk corresponding to this index
                        kept_chunk = next(
                            (c for c in kept_chunks if chunks.index(c) == sim_idx),
                            None,
                        )

                        if kept_chunk and chunk.importance > kept_chunk.importance:
                            best_idx = i
                            best_chunk = chunk

                            # Remove the old chunk from kept list
                            kept_chunks = [c for c in kept_chunks if c != kept_chunk]
                            lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)

                            # Rebuild LSH without the removed chunk
                            for kc in kept_chunks:
                                kc_mh = _create_minhash(kc.content, num_perm)
                                kc_idx = next(
                                    (j for j, c in enumerate(chunks) if c == kc),
                                    None,
                                )
                                if kc_idx is not None:
                                    lsh.insert(str(kc_idx), kc_mh)

                if best_idx not in seen_indices:
                    lsh.insert(str(best_idx), chunk_minhashs[best_idx])
                    kept_chunks.append(best_chunk)
                    seen_indices.add(best_idx)

        return kept_chunks

    except Exception:
        logger.exception("Deduplication error")
        # Return original list on error
        return chunks


class CrossEncoderReranker:
    """Re-ranker using cross-encoder model with LLM fallback."""

    def __init__(self, model_name: str = "BAAI/bge-reranker-base"):
        """
        Initialize cross-encoder reranker.

        Attempts to load the cross-encoder model. Falls back to LLM-as-judge
        if model loading fails.

        Args:
            model_name: HuggingFace model name for cross-encoder
        """
        self.model_name = model_name
        self._cross_encoder = None
        self._use_llm_fallback = False

        # Try to load cross-encoder
        if HAS_CROSS_ENCODER:
            try:
                self._cross_encoder = CrossEncoder(model_name)
                logger.info("Loaded cross-encoder model: %s", model_name)
            except Exception:
                logger.exception(
                    "Failed to load cross-encoder; falling back to LLM-as-judge reranking"
                )
                self._use_llm_fallback = True
        else:
            logger.info("sentence-transformers not available, using LLM fallback")
            self._use_llm_fallback = True

    async def rerank(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        top_k: int = 10,
    ) -> list[RetrievedChunk]:
        """
        Re-rank chunks using cross-encoder or LLM fallback.

        Args:
            query: User query
            chunks: Candidate chunks to re-rank
            top_k: Number of top chunks to return

        Returns:
            Top-k re-ranked chunks

        Raises:
            RuntimeError: If re-ranking fails
        """
        if not chunks:
            return []

        if len(chunks) <= top_k:
            return chunks

        try:
            if not self._use_llm_fallback:
                # Use cross-encoder for re-ranking
                return await self._rerank_with_cross_encoder(query, chunks, top_k)
            else:
                # Use LLM-as-judge for re-ranking
                return await self._rerank_with_llm(query, chunks, top_k)

        except Exception:
            logger.exception("Re-ranking error")
            # Return chunks sorted by existing retrieval score
            return sorted(chunks, key=lambda x: x.retrieval_score, reverse=True)[:top_k]

    async def _rerank_with_cross_encoder(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        top_k: int,
    ) -> list[RetrievedChunk]:
        """
        Re-rank using cross-encoder model.

        Args:
            query: User query
            chunks: Candidate chunks
            top_k: Number to return

        Returns:
            Top-k re-ranked chunks
        """
        # Prepare pairs for cross-encoder
        pairs = [(query, chunk.content) for chunk in chunks]

        # Run prediction in executor to avoid blocking
        loop = asyncio.get_event_loop()
        scores = await loop.run_in_executor(
            None,
            lambda: self._cross_encoder.predict(pairs),
        )

        # Create (chunk, score) tuples
        scored_chunks = list(zip(chunks, scores))

        # Sort by cross-encoder score descending
        ranked = sorted(scored_chunks, key=lambda x: x[1], reverse=True)

        # Update retrieval scores with cross-encoder scores
        result = []
        for i, (chunk, score) in enumerate(ranked[:top_k]):
            # Normalize score if needed (cross-encoder outputs vary)
            normalized_score = float(score)
            if normalized_score > 1.0:
                # Likely logits, apply sigmoid
                normalized_score = 1.0 / (1.0 + (2.71828 ** -normalized_score))

            # Create new chunk with updated score
            reranked_chunk = RetrievedChunk(
                chunk_id=chunk.chunk_id,
                file_path=chunk.file_path,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
                symbol_name=chunk.symbol_name,
                content=chunk.content,
                language=chunk.language,
                importance=chunk.importance,
                retrieval_score=normalized_score,
            )
            result.append(reranked_chunk)

        return result

    async def _rerank_with_llm(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        top_k: int,
    ) -> list[RetrievedChunk]:
        """
        Re-rank using LLM-as-judge (Groq Llama-3.1-8b-instant).

        Args:
            query: User query
            chunks: Candidate chunks
            top_k: Number to return

        Returns:
            Top-k re-ranked chunks
        """
        if not HAS_GROQ:
            logger.warning("LangChain Groq not available, returning original ranking")
            return sorted(chunks, key=lambda x: x.retrieval_score, reverse=True)[:top_k]

        try:
            # Create numbered passages for LLM
            passages_text = ""
            for i, chunk in enumerate(chunks, 1):
                passages_text += f"\nPassage {i} (from {chunk.file_path}:{chunk.start_line}):\n{chunk.content[:500]}...\n"

            # Create prompt for LLM
            prompt = f"""Rate the relevance of each passage to the query on a scale 1-10 (10 being most relevant).

Query: {query}

{passages_text}

Return a JSON array with format: [{{"index": 1, "score": 8}}, ...]
Only return the JSON array, no other text."""

            # Call Groq API
            client = ChatGroq(model_name="llama-3.1-8b-instant", temperature=0)

            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: client.invoke(prompt),
            )

            # Parse JSON response
            response_text = response.content if hasattr(response, "content") else str(response)

            # Extract JSON from response
            json_match = re.search(r"\[.*\]", response_text, re.DOTALL)
            if not json_match:
                logger.warning("Failed to parse LLM reranking response")
                return sorted(chunks, key=lambda x: x.retrieval_score, reverse=True)[
                    :top_k
                ]

            scores_data = json.loads(json_match.group())

            # Create mapping of index to score
            scores_map = {item["index"] - 1: item["score"] for item in scores_data}

            # Create (chunk, score) tuples
            scored_chunks = [
                (chunk, scores_map.get(i, 0.0)) for i, chunk in enumerate(chunks)
            ]

            # Sort by LLM score descending
            ranked = sorted(scored_chunks, key=lambda x: x[1], reverse=True)

            # Update retrieval scores and return top-k
            result = []
            for chunk, score in ranked[:top_k]:
                # Normalize LLM score to [0, 1]
                normalized_score = min(float(score) / 10.0, 1.0)

                reranked_chunk = RetrievedChunk(
                    chunk_id=chunk.chunk_id,
                    file_path=chunk.file_path,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    symbol_name=chunk.symbol_name,
                    content=chunk.content,
                    language=chunk.language,
                    importance=chunk.importance,
                    retrieval_score=normalized_score,
                )
                result.append(reranked_chunk)

            return result

        except Exception:
            logger.exception("LLM reranking error")
            return sorted(chunks, key=lambda x: x.retrieval_score, reverse=True)[:top_k]


# Global reranker instance
_reranker: Optional[CrossEncoderReranker] = None


def get_reranker() -> CrossEncoderReranker:
    """Get or create global reranker."""
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoderReranker()
    return _reranker


async def retrieve_and_rerank(
    query: str,
    repo_id: str,
    user_id: str,
    db_conn: psycopg2.extensions.connection,
    graph: nx.DiGraph,
    top_k: int = 10,
    embedding_config: Optional[dict] = None,
) -> list[RetrievedChunk]:
    """
    Full retrieval and re-ranking pipeline.

    Orchestrates:
    1. Embed query using Gemini text-embedding-004
    2. Hybrid retrieval (BM25 + dense + graph expansion)
    3. Deduplication using MinHash/LSH
    4. Re-ranking using cross-encoder or LLM
    5. Return top-k

    Args:
        query: User query
        repo_id: Repository identifier
        user_id: User identifier
        db_conn: Database connection
        graph: Import/call graph for expansion
        top_k: Number of results to return
        embedding_config: Optional embedding configuration

    Returns:
        List of top-k RetrievedChunk objects

    Raises:
        RuntimeError: If pipeline fails
    """
    try:
        # Step 1: Embed query
        if not HAS_GENAI:
            raise RuntimeError("google-generativeai is required for query embedding")

        logger.info("Embedding query: %s", query)
        loop = asyncio.get_event_loop()

        query_embedding = await loop.run_in_executor(
            None,
            lambda: _embed_query(query),
        )

        # Step 2: Build retriever and get candidates
        logger.info("Building retriever and fetching candidates...")
        retriever = HybridRetriever(repo_id, user_id, db_conn, graph)
        await retriever.build_bm25_index()

        candidates = await retriever.retrieve(query, query_embedding, top_k=30)

        if not candidates:
            logger.info("No candidates found")
            return []

        logger.info("Retrieved %d candidates", len(candidates))

        # Step 3: Deduplicate
        logger.info("Deduplicating near-identical chunks...")
        deduped = deduplicate_chunks(candidates, threshold=0.85)
        logger.info("After deduplication: %d chunks", len(deduped))

        # Step 4: Re-rank
        logger.info("Re-ranking with cross-encoder...")
        reranker = get_reranker()
        reranked = await reranker.rerank(query, deduped, top_k=top_k)

        logger.info("Final results: %d chunks", len(reranked))
        return reranked

    except Exception as e:
        logger.exception("Retrieve and rerank failed")
        raise RuntimeError(f"Retrieve and rerank failed: {str(e)}") from e


def _embed_query(query: str) -> list[float]:
    """
    Embed query using Google Gemini.

    Args:
        query: Query string

    Returns:
        Embedding vector

    Raises:
        RuntimeError: If embedding fails
    """
    try:
        # Configure Gemini
        import os
        from dotenv import load_dotenv

        load_dotenv()
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("GOOGLE_API_KEY not set")

        genai.configure(api_key=api_key)

        # Embed query with task_type="RETRIEVAL_QUERY"
        response = genai.embed_content(
            model="models/text-embedding-004",
            content=[query],
            task_type="RETRIEVAL_QUERY",
        )

        if "embeddings" in response:
            return response["embeddings"][0]
        elif "embedding" in response:
            return response["embedding"]
        else:
            raise RuntimeError("Unexpected embedding response format")

    except Exception as e:
        logger.exception("Query embedding failed")
        raise RuntimeError(f"Query embedding failed: {str(e)}") from e
