"""Unit tests for reranker helpers: n-grams, MinHash, and deduplication."""

from app.services.retrieval.hybrid_retriever import RetrievedChunk
from app.services.retrieval.reranker import (
    _create_minhash,
    _get_character_ngrams,
    deduplicate_chunks,
)


def _chunk(chunk_id: str, content: str, importance: float = 0.5) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        file_path=f"{chunk_id}.py",
        start_line=1,
        end_line=10,
        symbol_name=None,
        content=content,
        language="python",
        importance=importance,
        retrieval_score=1.0,
    )


class TestCharacterNgrams:
    def test_basic_ngrams(self):
        assert _get_character_ngrams("abcd", n=3) == ["abc", "bcd"]

    def test_normalizes_whitespace_and_case(self):
        # Collapses whitespace and lowercases before generating n-grams.
        assert _get_character_ngrams("A  B", n=3) == ["a b"]

    def test_short_text_returns_empty(self):
        assert _get_character_ngrams("ab", n=3) == []


class TestCreateMinhash:
    def test_identical_text_high_similarity(self):
        a = _create_minhash("def foo(): return 1")
        b = _create_minhash("def foo(): return 1")
        assert a.jaccard(b) == 1.0

    def test_different_text_low_similarity(self):
        a = _create_minhash("def foo(): return 1")
        b = _create_minhash("class Bar: pass and totally different content here")
        assert a.jaccard(b) < 0.5


class TestDeduplicateChunks:
    def test_single_chunk_passthrough(self):
        chunks = [_chunk("a", "hello")]
        assert deduplicate_chunks(chunks) == chunks

    def test_removes_near_duplicates(self):
        text = "def compute(values): return sum(values) / len(values)"
        chunks = [_chunk("a", text), _chunk("b", text)]
        result = deduplicate_chunks(chunks, threshold=0.8)
        assert len(result) == 1

    def test_keeps_distinct_chunks(self):
        chunks = [
            _chunk("a", "def add(a, b): return a + b"),
            _chunk("b", "class Database: connection_string = 'postgres://localhost'"),
        ]
        result = deduplicate_chunks(chunks, threshold=0.85)
        assert len(result) == 2
