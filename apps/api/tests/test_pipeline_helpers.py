"""Unit tests for pipeline pure helpers and routing logic."""

from app.agents.pipeline import (
    Citation,
    _extract_citations_from_text,
    _format_chunks_for_context,
    _should_route_to_synthesizer,
)
from app.services.retrieval.hybrid_retriever import RetrievedChunk


def _chunk(file_path="app/main.py", start=40, end=60) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="c1",
        file_path=file_path,
        start_line=start,
        end_line=end,
        symbol_name="handler",
        content="line\n" * 30,
        language="python",
        importance=0.7,
        retrieval_score=0.9,
    )


class TestExtractCitations:
    def test_matches_citation_marker(self):
        text = "The handler is defined in [app/main.py:42-58]."
        citations = _extract_citations_from_text(text, [_chunk()])
        assert len(citations) == 1
        assert isinstance(citations[0], Citation)
        assert citations[0].chunk_id == "c1"
        assert citations[0].start_line == 42

    def test_no_marker_returns_empty(self):
        assert _extract_citations_from_text("no citations here", [_chunk()]) == []

    def test_marker_without_matching_chunk(self):
        text = "See [other/file.py:1-5]."
        assert _extract_citations_from_text(text, [_chunk()]) == []


class TestFormatChunksForContext:
    def test_includes_metadata_and_fence(self):
        out = _format_chunks_for_context([_chunk()])
        assert "app/main.py:40-60" in out
        assert "Language: python" in out
        assert "```python" in out

    def test_empty_chunks(self):
        out = _format_chunks_for_context([])
        assert "Code Snippets" in out


class TestShouldRouteToSynthesizer:
    def test_routes_to_end_when_confident(self):
        state = {"confidence": 0.9, "iteration_count": 1}
        assert _should_route_to_synthesizer(state) == "end"

    def test_loops_back_when_low_confidence(self):
        state = {"confidence": 0.2, "iteration_count": 1}
        assert _should_route_to_synthesizer(state) == "synthesizer"

    def test_stops_after_max_iterations(self):
        state = {"confidence": 0.1, "iteration_count": 5}
        assert _should_route_to_synthesizer(state) == "end"
