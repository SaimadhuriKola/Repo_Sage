"""Unit tests for the embedder (chunk text prep, caching, fallback behavior)."""

import pytest

from app.services.ingestion.ast_chunker import Chunk
from app.services.ingestion.embedder import (
    EmbeddingConfig,
    _prepare_chunk_text,
    clear_embedding_cache,
    embed_chunks,
)


def _chunk(content="def f(): pass", symbol="f", ctype="function") -> Chunk:
    return Chunk(
        repo_id="r1",
        file_path="a.py",
        language="python",
        start_line=1,
        end_line=1,
        symbol_name=symbol,
        chunk_type=ctype,
        content=content,
    )


class TestPrepareChunkText:
    def test_includes_metadata_header(self):
        text = _prepare_chunk_text(_chunk())
        assert "File: a.py" in text
        assert "Symbol: f" in text
        assert "Type: function" in text
        assert "def f(): pass" in text

    def test_omits_symbol_when_absent(self):
        text = _prepare_chunk_text(_chunk(symbol=None, ctype="module"))
        assert "Symbol:" not in text


class TestEmbedChunks:
    def setup_method(self):
        clear_embedding_cache()

    async def test_empty_chunks(self):
        assert await embed_chunks([]) == []

    async def test_no_key_and_no_fallback_raises(self):
        config = EmbeddingConfig(gemini_api_key=None, use_local_fallback=False)
        with pytest.raises(RuntimeError):
            await embed_chunks([_chunk()], config)

    async def test_uses_gemini_when_key_present(self, monkeypatch):
        async def fake_gemini(texts, api_key):
            return [[0.1, 0.2, 0.3] for _ in texts]

        monkeypatch.setattr("app.services.ingestion.embedder._get_gemini_embeddings", fake_gemini)
        config = EmbeddingConfig(gemini_api_key="fake-key")
        result = await embed_chunks([_chunk()], config)
        assert len(result) == 1
        chunk, vector = result[0]
        assert vector == [0.1, 0.2, 0.3]

    async def test_cache_avoids_second_call(self, monkeypatch):
        calls = {"n": 0}

        async def fake_gemini(texts, api_key):
            calls["n"] += 1
            return [[0.5] * 3 for _ in texts]

        monkeypatch.setattr("app.services.ingestion.embedder._get_gemini_embeddings", fake_gemini)
        config = EmbeddingConfig(gemini_api_key="fake-key")
        chunk = _chunk()
        await embed_chunks([chunk], config)
        await embed_chunks([chunk], config)
        assert calls["n"] == 1  # second call served from cache

    async def test_falls_back_to_local_when_gemini_fails(self, monkeypatch):
        async def fake_gemini(texts, api_key):
            return None

        async def fake_local(texts):
            return [[0.9] * 3 for _ in texts]

        monkeypatch.setattr("app.services.ingestion.embedder._get_gemini_embeddings", fake_gemini)
        monkeypatch.setattr("app.services.ingestion.embedder._get_local_embeddings", fake_local)
        config = EmbeddingConfig(gemini_api_key="fake-key", use_local_fallback=True)
        result = await embed_chunks([_chunk()], config)
        assert result[0][1] == [0.9, 0.9, 0.9]
