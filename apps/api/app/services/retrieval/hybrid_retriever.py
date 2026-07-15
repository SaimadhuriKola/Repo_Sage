"""
Hybrid retrieval module for RepoSage.

Combines BM25 sparse search, dense vector search, and graph expansion
using Reciprocal Rank Fusion for state-of-the-art code retrieval.
"""

import asyncio
import logging
import re
from typing import Optional

import networkx as nx
import psycopg2
from pydantic import BaseModel, Field
from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)


# Stopwords for tokenization
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for",
    "if", "in", "into", "is", "it", "no", "not", "of", "on", "or",
    "such", "that", "the", "then", "to", "too", "very", "was", "will",
    "with", "from", "this", "they", "them", "these", "those", "can",
    "could", "should", "would", "do", "does", "did", "have", "has", "had",
    "may", "might", "must", "shall", "which", "who", "what", "where", "when", "why",
}


class RetrievedChunk(BaseModel):
    """Retrieved chunk with metadata and scores."""

    chunk_id: str = Field(..., description="Unique chunk identifier")
    file_path: str = Field(..., description="Relative path to file")
    start_line: int = Field(..., description="Start line number")
    end_line: int = Field(..., description="End line number")
    symbol_name: Optional[str] = Field(None, description="Function/class name")
    content: str = Field(..., description="Chunk source code")
    language: str = Field(..., description="Programming language")
    importance: float = Field(..., description="PageRank importance score")
    retrieval_score: float = Field(..., description="Combined retrieval score")


def _tokenize(text: str) -> list[str]:
    """
    Tokenize text for BM25 indexing.

    Lowercase, split on non-alphanumeric, remove stopwords.

    Args:
        text: Text to tokenize

    Returns:
        List of normalized tokens
    """
    # Convert to lowercase
    text = text.lower()

    # Split on non-alphanumeric characters
    tokens = re.findall(r"\b[a-z0-9_]+\b", text)

    # Remove stopwords
    tokens = [t for t in tokens if t not in STOPWORDS]

    return tokens


class HybridRetriever:
    """Hybrid retriever combining BM25, dense search, and graph expansion."""

    def __init__(
        self,
        repo_id: str,
        user_id: str,
        db_conn: psycopg2.extensions.connection,
        graph: Optional[nx.DiGraph] = None,
    ):
        """
        Initialize hybrid retriever.

        Args:
            repo_id: Repository identifier
            user_id: User identifier
            db_conn: Database connection
            graph: Optional NetworkX graph for expansion
        """
        self.repo_id = repo_id
        self.user_id = user_id
        self.db_conn = db_conn
        self.graph = graph or nx.DiGraph()

        # BM25 index cache
        self._bm25: Optional[BM25Okapi] = None
        self._chunk_ids: list[str] = []
        self._chunk_texts: list[str] = []

    async def build_bm25_index(self) -> None:
        """
        Build BM25 index from all chunks in the repository.

        Loads chunks from PostgreSQL, tokenizes content, and builds
        an efficient BM25Okapi index for fast sparse search.

        Raises:
            RuntimeError: If index building fails
        """
        try:
            cur = self.db_conn.cursor()

            # Load all chunks for this repository
            sql = """
                SELECT id, content
                FROM chunks
                WHERE repo_id = %s AND user_id = %s
                ORDER BY importance DESC, start_line ASC
            """

            cur.execute(sql, (self.repo_id, self.user_id))
            rows = cur.fetchall()

            if not rows:
                logger.info("No chunks found for repo %s", self.repo_id)
                self._bm25 = BM25Okapi([])
                self._chunk_ids = []
                self._chunk_texts = []
                return

            self._chunk_ids = []
            self._chunk_texts = []

            for chunk_id, content in rows:
                self._chunk_ids.append(chunk_id)
                self._chunk_texts.append(content)

            # Tokenize all chunk content
            tokenized_chunks = [_tokenize(text) for text in self._chunk_texts]

            # Build BM25 index
            self._bm25 = BM25Okapi(tokenized_chunks)

            logger.info("Built BM25 index with %d chunks", len(self._chunk_ids))

        except Exception as e:
            logger.exception("Failed to build BM25 index")
            raise RuntimeError(f"Failed to build BM25 index: {str(e)}") from e
        finally:
            cur.close()

    async def dense_search(
        self,
        query_embedding: list[float],
        top_k: int = 20,
    ) -> list[tuple[str, float]]:
        """
        Search using dense vector similarity via pgvector.

        Uses Euclidean distance operator (<=> in pgvector) to find
        semantically similar chunks.

        Args:
            query_embedding: Query embedding vector
            top_k: Number of top results to return

        Returns:
            List of (chunk_id, cosine_similarity_score) tuples

        Raises:
            RuntimeError: If search fails
        """
        try:
            cur = self.db_conn.cursor()

            # Use pgvector's <=> operator for distance (lowest is best)
            # Convert similarity: 1 - distance for [0,1] range
            sql = """
                SELECT id, 1 - (embedding <=> %s::vector) as similarity_score
                FROM chunks
                WHERE repo_id = %s AND user_id = %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
            """

            embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

            cur.execute(
                sql,
                (embedding_str, self.repo_id, self.user_id, embedding_str, top_k),
            )

            results = cur.fetchall()
            return [(str(chunk_id), float(score)) for chunk_id, score in results]

        except Exception:
            logger.exception("Dense search error")
            return []
        finally:
            cur.close()

    def bm25_search(
        self,
        query: str,
        top_k: int = 20,
    ) -> list[tuple[str, float]]:
        """
        Search using BM25 sparse retrieval.

        Tokenizes the query and scores chunks using BM25 algorithm.

        Args:
            query: Search query string
            top_k: Number of top results to return

        Returns:
            List of (chunk_id, normalized_score) tuples normalized to [0,1]
        """
        if self._bm25 is None or not self._chunk_ids:
            return []

        try:
            # Tokenize query
            tokenized_query = _tokenize(query)

            if not tokenized_query:
                return []

            # Get BM25 scores for all chunks
            scores = self._bm25.get_scores(tokenized_query)

            # Get indices of top-k
            if len(scores) > 0:
                max_score = max(scores)
                if max_score > 0:
                    # Normalize to [0, 1]
                    normalized_scores = [s / max_score for s in scores]
                else:
                    normalized_scores = scores

                # Create list of (chunk_id, score, index)
                scored_chunks = [
                    (self._chunk_ids[i], normalized_scores[i])
                    for i in range(len(normalized_scores))
                ]

                # Sort by score descending and take top-k
                ranked = sorted(scored_chunks, key=lambda x: x[1], reverse=True)
                return ranked[:top_k]

            return []

        except Exception:
            logger.exception("BM25 search error")
            return []

    def reciprocal_rank_fusion(
        self,
        *ranked_lists: list[tuple[str, float]],
        k: int = 60,
    ) -> list[tuple[str, float]]:
        """
        Merge multiple ranked lists using Reciprocal Rank Fusion.

        RRF formula: score(d) = sum(1 / (k + rank_i(d)))

        Args:
            ranked_lists: Variable number of ranked lists, each containing
                         (item_id, score) tuples
            k: RRF parameter (constant added to rank)

        Returns:
            Merged list sorted by RRF score descending
        """
        if not ranked_lists:
            return []

        # Build RRF scores
        rrf_scores: dict[str, float] = {}

        for ranked_list in ranked_lists:
            for rank, (item_id, _) in enumerate(ranked_list, 1):
                if item_id not in rrf_scores:
                    rrf_scores[item_id] = 0.0
                rrf_scores[item_id] += 1.0 / (k + rank)

        # Sort by RRF score descending
        merged = sorted(
            rrf_scores.items(),
            key=lambda x: x[1],
            reverse=True,
        )

        return merged

    async def graph_expand(
        self,
        chunk_ids: list[str],
        top_k: int = 10,
    ) -> list[str]:
        """
        Expand search results using graph-based relationships.

        For a given set of chunks, find related files through the import
        graph and return top chunks from those files ordered by importance.

        Args:
            chunk_ids: Initial chunk IDs to expand from
            top_k: Maximum number of additional chunks to return

        Returns:
            List of additional chunk IDs from related files
        """
        if not chunk_ids or not self.graph or len(self.graph) == 0:
            return []

        try:
            cur = self.db_conn.cursor()

            # Get file paths for initial chunks
            placeholders = ",".join(["%s"] * len(chunk_ids))
            sql = f"""
                SELECT DISTINCT file_path
                FROM chunks
                WHERE id IN ({placeholders})
            """

            cur.execute(sql, chunk_ids)
            seed_files = [row[0] for row in cur.fetchall()]

            if not seed_files:
                return []

            # Get related files from graph
            from ..graph import get_related_files

            related_files = get_related_files(
                self.graph,
                seed_files,
                hops=1,
                max_results=20,
            )

            if not related_files:
                return []

            # Fetch top chunks from related files ordered by importance
            related_placeholders = ",".join(["%s"] * len(related_files))
            sql = f"""
                SELECT id
                FROM chunks
                WHERE repo_id = %s AND user_id = %s
                  AND file_path IN ({related_placeholders})
                ORDER BY importance DESC, start_line ASC
                LIMIT %s
            """

            cur.execute(
                sql,
                (self.repo_id, self.user_id, *related_files, top_k),
            )

            related_chunk_ids = [row[0] for row in cur.fetchall()]
            return related_chunk_ids

        except Exception:
            logger.exception("Graph expansion error")
            return []
        finally:
            cur.close()

    async def retrieve(
        self,
        query: str,
        query_embedding: list[float],
        top_k: int = 10,
    ) -> list[RetrievedChunk]:
        """
        Retrieve most relevant chunks using hybrid approach.

        Orchestrates BM25 search, dense search, RRF merging, graph expansion,
        and final ranking.

        Pipeline:
        1. Run BM25 and dense search in parallel
        2. Merge using Reciprocal Rank Fusion → top 30 candidates
        3. Graph expand → add up to 10 more candidates
        4. Fetch full content for all candidates
        5. Return top-k ranked by combined score

        Args:
            query: User search query
            query_embedding: Query embedding vector
            top_k: Number of top results to return

        Returns:
            List of RetrievedChunk objects

        Raises:
            RuntimeError: If retrieval fails
        """
        try:
            # Step 1: Run BM25 and dense search in parallel
            bm25_results, dense_results = await asyncio.gather(
                asyncio.to_thread(self.bm25_search, query, 30),
                self.dense_search(query_embedding, 30),
            )

            # Step 2: Reciprocal Rank Fusion merge
            rrf_results = self.reciprocal_rank_fusion(bm25_results, dense_results, k=60)

            if not rrf_results:
                return []

            # Take top 30 candidates
            top_candidates = [chunk_id for chunk_id, _ in rrf_results[:30]]

            # Step 3: Graph expansion
            expanded_chunks = await self.graph_expand(top_candidates, top_k=10)

            # Combine: initial candidates + expanded
            all_chunk_ids = list(dict.fromkeys(top_candidates + expanded_chunks))

            # Step 4: Fetch full chunk content from database
            if not all_chunk_ids:
                return []

            cur = self.db_conn.cursor()

            placeholders = ",".join(["%s"] * len(all_chunk_ids))
            sql = f"""
                SELECT id, file_path, start_line, end_line, symbol_name,
                       content, language, importance
                FROM chunks
                WHERE id IN ({placeholders})
            """

            cur.execute(sql, all_chunk_ids)
            rows = cur.fetchall()
            cur.close()

            # Build RetrievedChunk objects with combined scores
            # Map chunk IDs to RRF scores
            rrf_score_map = {chunk_id: score for chunk_id, score in rrf_results}

            retrieved_chunks = []
            for (
                chunk_id,
                file_path,
                start_line,
                end_line,
                symbol_name,
                content,
                language,
                importance,
            ) in rows:
                # Get RRF score, or use lower score for expanded chunks
                rrf_score = rrf_score_map.get(chunk_id, 0.1)

                # Combine RRF score with importance score
                combined_score = (rrf_score * 0.7) + (importance * 0.3)

                chunk = RetrievedChunk(
                    chunk_id=str(chunk_id),
                    file_path=file_path,
                    start_line=start_line,
                    end_line=end_line,
                    symbol_name=symbol_name,
                    content=content,
                    language=language,
                    importance=importance,
                    retrieval_score=combined_score,
                )

                retrieved_chunks.append(chunk)

            # Step 5: Sort by combined score and return top-k
            ranked = sorted(
                retrieved_chunks,
                key=lambda x: x.retrieval_score,
                reverse=True,
            )

            return ranked[:top_k]

        except Exception as e:
            logger.exception("Retrieval failed")
            raise RuntimeError(f"Retrieval failed: {str(e)}") from e

    async def retrieve_with_context(
        self,
        query: str,
        query_embedding: list[float],
        top_k: int = 10,
    ) -> dict:
        """
        Retrieve chunks with additional context.

        Returns both the top-k chunks and metadata about the retrieval
        process (number of candidates evaluated, expansion count, etc).

        Args:
            query: Search query
            query_embedding: Query embedding
            top_k: Number of results to return

        Returns:
            Dictionary with 'chunks' (list of RetrievedChunk) and 'metadata'
        """
        try:
            chunks = await self.retrieve(query, query_embedding, top_k)

            return {
                "chunks": chunks,
                "metadata": {
                    "total_retrieved": len(chunks),
                    "repo_id": self.repo_id,
                    "user_id": self.user_id,
                },
            }

        except Exception as e:
            logger.exception("Error in retrieve_with_context")
            return {"chunks": [], "metadata": {"error": str(e)}}


class RetrieverManager:
    """Manager for creating and caching retrievers."""

    def __init__(self):
        """Initialize retriever manager."""
        self.retrievers: dict[tuple[str, str], HybridRetriever] = {}

    async def get_retriever(
        self,
        repo_id: str,
        user_id: str,
        db_conn: psycopg2.extensions.connection,
        graph: Optional[nx.DiGraph] = None,
        rebuild_index: bool = False,
    ) -> HybridRetriever:
        """
        Get or create a retriever for a repository.

        Caches retrievers to avoid rebuilding BM25 indexes.

        Args:
            repo_id: Repository identifier
            user_id: User identifier
            db_conn: Database connection
            graph: Optional graph for expansion
            rebuild_index: Force rebuild of BM25 index

        Returns:
            HybridRetriever instance

        Raises:
            RuntimeError: If retriever creation fails
        """
        key = (repo_id, user_id)

        # Return cached retriever if available and index is built
        if key in self.retrievers and not rebuild_index:
            retriever = self.retrievers[key]
            if retriever._bm25 is not None:
                return retriever

        # Create new retriever
        retriever = HybridRetriever(repo_id, user_id, db_conn, graph)

        # Build BM25 index
        await retriever.build_bm25_index()

        # Cache it
        self.retrievers[key] = retriever

        return retriever

    def clear_cache(self, repo_id: Optional[str] = None, user_id: Optional[str] = None):
        """
        Clear cached retrievers.

        Args:
            repo_id: Optional repo to clear. If None, clears all.
            user_id: Optional user to clear (used with repo_id)
        """
        if repo_id and user_id:
            key = (repo_id, user_id)
            self.retrievers.pop(key, None)
        elif repo_id:
            # Clear all for repo
            keys_to_remove = [k for k in self.retrievers if k[0] == repo_id]
            for k in keys_to_remove:
                self.retrievers.pop(k)
        else:
            # Clear all
            self.retrievers.clear()


# Global retriever manager instance
_retriever_manager: Optional[RetrieverManager] = None


def get_retriever_manager() -> RetrieverManager:
    """Get or create global retriever manager."""
    global _retriever_manager
    if _retriever_manager is None:
        _retriever_manager = RetrieverManager()
    return _retriever_manager


def set_retriever_manager(manager: RetrieverManager):
    """Set global retriever manager."""
    global _retriever_manager
    _retriever_manager = manager
