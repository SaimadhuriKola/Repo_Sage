-- Enable pgvector extension for embeddings
CREATE EXTENSION IF NOT EXISTS pgvector SCHEMA public;

-- Enable uuid-ossp for UUID generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" SCHEMA public;

-- Repositories table
CREATE TABLE IF NOT EXISTS public.repos (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  github_url TEXT NOT NULL,
  owner TEXT,
  repo_name TEXT,
  branch TEXT DEFAULT 'main',
  status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'indexing', 'ready', 'error')),
  file_count INT DEFAULT 0,
  chunk_count INT DEFAULT 0,
  error_message TEXT,
  indexed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(user_id, github_url)
);

CREATE INDEX IF NOT EXISTS idx_repos_user_id ON public.repos(user_id);
CREATE INDEX IF NOT EXISTS idx_repos_status ON public.repos(status);
CREATE INDEX IF NOT EXISTS idx_repos_created_at ON public.repos(created_at DESC);

-- Chunks table (code snippets with embeddings)
CREATE TABLE IF NOT EXISTS public.chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  repo_id UUID NOT NULL REFERENCES public.repos(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  file_path TEXT NOT NULL,
  language TEXT,
  start_line INT NOT NULL,
  end_line INT NOT NULL,
  symbol_name TEXT,
  chunk_type TEXT NOT NULL DEFAULT 'other' CHECK (chunk_type IN ('function', 'class', 'module', 'comment', 'other')),
  content TEXT NOT NULL,
  embedding VECTOR(768),
  importance FLOAT NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(repo_id, file_path, start_line, end_line)
);

CREATE INDEX IF NOT EXISTS idx_chunks_repo_id ON public.chunks(repo_id);
CREATE INDEX IF NOT EXISTS idx_chunks_user_id ON public.chunks(user_id);
CREATE INDEX IF NOT EXISTS idx_chunks_file_path ON public.chunks(repo_id, file_path);
CREATE INDEX IF NOT EXISTS idx_chunks_language ON public.chunks(language);
CREATE INDEX IF NOT EXISTS idx_chunks_type ON public.chunks(chunk_type);
CREATE INDEX IF NOT EXISTS idx_chunks_importance ON public.chunks(importance DESC);

-- Vector index using ivfflat for similarity search
-- Note: Keep embedding index separate (see 003_vector_indexes.sql)

-- Graph edges table (call/import graph for dependency analysis)
CREATE TABLE IF NOT EXISTS public.graph_edges (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  repo_id UUID NOT NULL REFERENCES public.repos(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  source_file TEXT NOT NULL,
  target_file TEXT NOT NULL,
  edge_type TEXT NOT NULL DEFAULT 'import' CHECK (edge_type IN ('import', 'call', 'inherit')),
  weight FLOAT NOT NULL DEFAULT 1.0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(repo_id, source_file, target_file, edge_type)
);

CREATE INDEX IF NOT EXISTS idx_graph_edges_repo_id ON public.graph_edges(repo_id);
CREATE INDEX IF NOT EXISTS idx_graph_edges_user_id ON public.graph_edges(user_id);
CREATE INDEX IF NOT EXISTS idx_graph_edges_source ON public.graph_edges(repo_id, source_file);
CREATE INDEX IF NOT EXISTS idx_graph_edges_target ON public.graph_edges(repo_id, target_file);
CREATE INDEX IF NOT EXISTS idx_graph_edges_type ON public.graph_edges(edge_type);

-- Conversations table
CREATE TABLE IF NOT EXISTS public.conversations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  repo_id UUID NOT NULL REFERENCES public.repos(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  mode TEXT NOT NULL DEFAULT 'chat' CHECK (mode IN ('chat', 'onboarding', 'pr_review')),
  title TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_conversations_repo_id ON public.conversations(repo_id);
CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON public.conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON public.conversations(created_at DESC);

-- Messages table (conversation history)
CREATE TABLE IF NOT EXISTS public.messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
  content TEXT NOT NULL,
  citations JSONB DEFAULT '[]'::jsonb,
  langfuse_trace_id TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON public.messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_messages_user_id ON public.messages(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_created_at ON public.messages(created_at DESC);

-- Evaluations table (RAGAS evals for quality tracking)
CREATE TABLE IF NOT EXISTS public.evals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  repo_id UUID NOT NULL REFERENCES public.repos(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  run_id TEXT NOT NULL,
  question TEXT,
  expected_answer TEXT,
  generated_answer TEXT,
  faithfulness FLOAT,
  citation_precision FLOAT,
  citation_recall FLOAT,
  answer_relevance FLOAT,
  latency_ms INT,
  cost_usd FLOAT,
  config JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_evals_repo_id ON public.evals(repo_id);
CREATE INDEX IF NOT EXISTS idx_evals_user_id ON public.evals(user_id);
CREATE INDEX IF NOT EXISTS idx_evals_run_id ON public.evals(run_id);
CREATE INDEX IF NOT EXISTS idx_evals_created_at ON public.evals(created_at DESC);

-- Comments explaining schema
COMMENT ON TABLE public.repos IS 'GitHub repositories indexed by users. Multi-tenant with RLS.';
COMMENT ON TABLE public.chunks IS 'Code chunks extracted from files with vector embeddings (768-dim for Gemini).';
COMMENT ON TABLE public.graph_edges IS 'Dependency graph: imports, function calls, class inheritance for dependency analysis.';
COMMENT ON TABLE public.conversations IS 'Chat sessions scoped to a repository.';
COMMENT ON TABLE public.messages IS 'Conversation messages with LangFuse tracing support.';
COMMENT ON TABLE public.evals IS 'RAGAS evaluation metrics for answer quality tracking.';

COMMENT ON COLUMN public.repos.status IS 'Indexing status: queued, indexing, ready, or error.';
COMMENT ON COLUMN public.chunks.importance IS 'PageRank score computed during indexing for relevance ranking.';
COMMENT ON COLUMN public.chunks.embedding IS '768-dimensional vector for Gemini text-embedding-004 model.';
COMMENT ON COLUMN public.graph_edges.weight IS 'Edge weight for weighted graph traversal (1.0 default).';
COMMENT ON COLUMN public.messages.citations IS 'Array of {file_path, start_line, end_line, score} for source attribution.';
COMMENT ON COLUMN public.evals.langfuse_trace_id IS 'Trace ID linking to LangFuse for observability.';
