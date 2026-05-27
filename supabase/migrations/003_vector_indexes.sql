-- Vector similarity index on chunks.embedding using ivfflat
-- ivfflat: fast approximate nearest neighbor for similarity search
-- Recommended for most use cases; good balance of speed and accuracy

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_class WHERE relname = 'idx_chunks_embedding_ivfflat'
  ) THEN
    CREATE INDEX idx_chunks_embedding_ivfflat ON public.chunks USING ivfflat (embedding vector_cosine_ops)
      WITH (lists = 100);
    RAISE NOTICE 'Created ivfflat index on chunks.embedding with lists=100';
  END IF;
END
$$;

-- Alternative: HNSW index (Hierarchical Navigable Small World)
-- HNSW is more accurate than ivfflat but slower to build and update
-- Uncomment below if you prefer higher accuracy at the cost of build time
-- Use m=16, ef_construction=64 for balanced performance
--
-- DO $$
-- BEGIN
--   IF NOT EXISTS (
--     SELECT 1 FROM pg_class WHERE relname = 'idx_chunks_embedding_hnsw'
--   ) THEN
--     CREATE INDEX idx_chunks_embedding_hnsw ON public.chunks USING hnsw (embedding vector_cosine_ops)
--       WITH (m = 16, ef_construction = 64);
--     RAISE NOTICE 'Created HNSW index on chunks.embedding';
--   END IF;
-- END
-- $$;

-- Composite index: repo_id + importance for ranked retrieval
-- Allows fast filtering by repo + sorting by importance before vector search
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_class WHERE relname = 'idx_chunks_repo_importance'
  ) THEN
    CREATE INDEX idx_chunks_repo_importance ON public.chunks(repo_id, importance DESC);
    RAISE NOTICE 'Created composite index on chunks(repo_id, importance DESC)';
  END IF;
END
$$;

-- Composite index: repo_id + language for filtered vector search
-- Useful for language-specific code analysis
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_class WHERE relname = 'idx_chunks_repo_language'
  ) THEN
    CREATE INDEX idx_chunks_repo_language ON public.chunks(repo_id, language);
    RAISE NOTICE 'Created composite index on chunks(repo_id, language)';
  END IF;
END
$$;

-- =====================================================================
-- VECTOR SEARCH QUERY EXAMPLES
-- =====================================================================
--
-- 1. Simple similarity search in a repo:
--    SELECT id, file_path, content, 1 - (embedding <=> query_vector) as similarity
--    FROM chunks
--    WHERE repo_id = $1 AND user_id = auth.uid()
--    ORDER BY embedding <=> query_vector
--    LIMIT 10;
--
-- 2. Filtered search by language + importance ranking:
--    SELECT id, file_path, language, importance, content,
--           1 - (embedding <=> query_vector) as similarity
--    FROM chunks
--    WHERE repo_id = $1 AND user_id = auth.uid() AND language = 'python'
--    ORDER BY importance DESC, embedding <=> query_vector
--    LIMIT 20;
--
-- 3. Hybrid search (vector + keyword):
--    SELECT id, file_path, symbol_name, content,
--           1 - (embedding <=> query_vector) as vector_sim
--    FROM chunks
--    WHERE repo_id = $1 AND user_id = auth.uid()
--      AND (content ILIKE '%function_name%' OR symbol_name ILIKE '%function_name%')
--    ORDER BY embedding <=> query_vector
--    LIMIT 15;
--
-- =====================================================================
-- PERFORMANCE NOTES
-- =====================================================================
--
-- - ivfflat index: good for datasets < 1M vectors, low memory overhead
-- - HNSW index: better accuracy, more memory, slower build time
-- - Vector cosine_ops: suitable for normalized embeddings from text models
-- - lists=100: good default; tune based on dataset size and latency requirements
--   Lower lists (e.g., 10) = faster build, lower accuracy
--   Higher lists (e.g., 200) = slower build, higher accuracy
-- - For 768-dim Gemini embeddings: expect ~100MB per 100k chunks with ivfflat
-- - Monitor query performance with EXPLAIN ANALYZE
