"""Retrieval services for RepoSage."""

from .hybrid_retriever import (
    HybridRetriever,
    RetrievedChunk,
    RetrieverManager,
    get_retriever_manager,
    set_retriever_manager,
)
from .reranker import (
    CrossEncoderReranker,
    deduplicate_chunks,
    get_reranker,
    retrieve_and_rerank,
)

__all__ = [
    "HybridRetriever",
    "RetrievedChunk",
    "RetrieverManager",
    "get_retriever_manager",
    "set_retriever_manager",
    "CrossEncoderReranker",
    "deduplicate_chunks",
    "get_reranker",
    "retrieve_and_rerank",
]
