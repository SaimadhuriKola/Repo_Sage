"""Unit tests for AST-based chunking and import extraction."""

from app.services.ingestion.ast_chunker import (
    Chunk,
    ImportEdge,
    _create_fallback_chunks,
    _merge_overlapping_chunks,
    extract_imports,
    parse_file,
)
from app.services.ingestion.repo_walker import FileInfo


def _py_file(content: str) -> FileInfo:
    return FileInfo(
        repo_id="r1",
        file_path="sample.py",
        language="python",
        content=content,
        size_bytes=len(content),
    )


PYTHON_SRC = """import os
from typing import List

def hello(name):
    return f"hi {name}"

class Foo:
    def bar(self):
        return 1
"""


class TestParseFile:
    def test_extracts_python_functions(self):
        chunks = parse_file(_py_file(PYTHON_SRC))
        assert chunks, "expected at least one chunk"
        symbols = {c.symbol_name for c in chunks}
        assert "hello" in symbols
        assert all(isinstance(c, Chunk) for c in chunks)

    def test_chunks_have_valid_line_ranges(self):
        for c in parse_file(_py_file(PYTHON_SRC)):
            assert c.start_line >= 1
            assert c.end_line >= c.start_line

    def test_unsupported_language_uses_fallback(self):
        content = "\n".join(f"line {i}" for i in range(200))
        fi = FileInfo(
            repo_id="r1",
            file_path="notes.txt",
            language="plaintext",
            content=content,
            size_bytes=len(content),
        )
        chunks = parse_file(fi)
        assert chunks
        assert any(c.chunk_type in ("other", "module") for c in chunks)

    def test_empty_file(self):
        # Should not raise even with empty content.
        chunks = parse_file(_py_file(""))
        assert isinstance(chunks, list)


class TestExtractImports:
    def test_extracts_import_edges(self):
        edges = extract_imports(_py_file(PYTHON_SRC))
        targets = {(e.target_file, e.edge_type) for e in edges}
        assert ("os", "import") in targets
        assert ("typing", "from_import") in targets
        assert all(isinstance(e, ImportEdge) for e in edges)

    def test_no_imports(self):
        edges = extract_imports(_py_file("x = 1\n"))
        assert edges == []


class TestMergeOverlappingChunks:
    def test_empty(self):
        assert _merge_overlapping_chunks([]) == []

    def test_keeps_most_specific(self):
        # A container (1-10) and a nested member (2-4): the smaller wins.
        chunks = [(1, 10, "class", "Foo"), (2, 4, "function", "bar")]
        merged = _merge_overlapping_chunks(chunks)
        spans = {(s, e) for s, e, _, _ in merged}
        assert (2, 4) in spans

    def test_deduplicates_identical_spans(self):
        chunks = [(1, 5, "module", None), (1, 5, "function", "f")]
        merged = _merge_overlapping_chunks(chunks)
        assert len([1 for s, e, _, _ in merged if (s, e) == (1, 5)]) == 1

    def test_single_line_chunk_does_not_crash(self):
        merged = _merge_overlapping_chunks([(3, 3, "other", None)])
        assert merged == [(3, 3, "other", None)]


class TestFallbackChunks:
    def test_sliding_window(self):
        content = "\n".join(str(i) for i in range(100))
        fi = FileInfo(
            repo_id="r", file_path="a.txt", language="txt", content=content, size_bytes=len(content)
        )
        chunks = _create_fallback_chunks(fi)
        assert len(chunks) >= 1
        assert chunks[0][0] == 1
