-- Enable Row-Level Security on all tables
ALTER TABLE public.repos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.graph_edges ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evals ENABLE ROW LEVEL SECURITY;

-- =====================================================================
-- REPOS TABLE POLICIES
-- =====================================================================

-- Users can SELECT only their own repos
CREATE POLICY "Users can view own repos" ON public.repos
  FOR SELECT
  USING (user_id = auth.uid());

-- Users can INSERT repos (created_at set automatically)
CREATE POLICY "Users can create repos" ON public.repos
  FOR INSERT
  WITH CHECK (user_id = auth.uid());

-- Users can UPDATE their own repos
CREATE POLICY "Users can update own repos" ON public.repos
  FOR UPDATE
  USING (user_id = auth.uid())
  WITH CHECK (user_id = auth.uid());

-- Users can DELETE their own repos
CREATE POLICY "Users can delete own repos" ON public.repos
  FOR DELETE
  USING (user_id = auth.uid());

-- =====================================================================
-- CHUNKS TABLE POLICIES
-- =====================================================================

-- Users can SELECT chunks from their repos
CREATE POLICY "Users can view chunks from own repos" ON public.chunks
  FOR SELECT
  USING (user_id = auth.uid());

-- Users can INSERT chunks into their repos
CREATE POLICY "Users can create chunks in own repos" ON public.chunks
  FOR INSERT
  WITH CHECK (user_id = auth.uid());

-- Users can UPDATE chunks in their repos
CREATE POLICY "Users can update chunks in own repos" ON public.chunks
  FOR UPDATE
  USING (user_id = auth.uid())
  WITH CHECK (user_id = auth.uid());

-- Users can DELETE chunks from their repos
CREATE POLICY "Users can delete chunks from own repos" ON public.chunks
  FOR DELETE
  USING (user_id = auth.uid());

-- =====================================================================
-- GRAPH_EDGES TABLE POLICIES
-- =====================================================================

-- Users can SELECT graph edges from their repos
CREATE POLICY "Users can view graph edges from own repos" ON public.graph_edges
  FOR SELECT
  USING (user_id = auth.uid());

-- Users can INSERT graph edges for their repos
CREATE POLICY "Users can create graph edges in own repos" ON public.graph_edges
  FOR INSERT
  WITH CHECK (user_id = auth.uid());

-- Users can UPDATE graph edges in their repos
CREATE POLICY "Users can update graph edges in own repos" ON public.graph_edges
  FOR UPDATE
  USING (user_id = auth.uid())
  WITH CHECK (user_id = auth.uid());

-- Users can DELETE graph edges from their repos
CREATE POLICY "Users can delete graph edges from own repos" ON public.graph_edges
  FOR DELETE
  USING (user_id = auth.uid());

-- =====================================================================
-- CONVERSATIONS TABLE POLICIES
-- =====================================================================

-- Users can SELECT conversations they own
CREATE POLICY "Users can view own conversations" ON public.conversations
  FOR SELECT
  USING (user_id = auth.uid());

-- Users can INSERT conversations for their repos
CREATE POLICY "Users can create conversations in own repos" ON public.conversations
  FOR INSERT
  WITH CHECK (user_id = auth.uid());

-- Users can UPDATE their own conversations
CREATE POLICY "Users can update own conversations" ON public.conversations
  FOR UPDATE
  USING (user_id = auth.uid())
  WITH CHECK (user_id = auth.uid());

-- Users can DELETE their own conversations
CREATE POLICY "Users can delete own conversations" ON public.conversations
  FOR DELETE
  USING (user_id = auth.uid());

-- =====================================================================
-- MESSAGES TABLE POLICIES
-- =====================================================================

-- Users can SELECT messages from their conversations
CREATE POLICY "Users can view messages from own conversations" ON public.messages
  FOR SELECT
  USING (user_id = auth.uid());

-- Users can INSERT messages into their conversations
CREATE POLICY "Users can create messages in own conversations" ON public.messages
  FOR INSERT
  WITH CHECK (user_id = auth.uid());

-- Users can UPDATE messages they authored
CREATE POLICY "Users can update own messages" ON public.messages
  FOR UPDATE
  USING (user_id = auth.uid())
  WITH CHECK (user_id = auth.uid());

-- Users can DELETE messages they authored
CREATE POLICY "Users can delete own messages" ON public.messages
  FOR DELETE
  USING (user_id = auth.uid());

-- =====================================================================
-- EVALS TABLE POLICIES
-- =====================================================================

-- Users can SELECT evaluations from their repos
CREATE POLICY "Users can view evals from own repos" ON public.evals
  FOR SELECT
  USING (user_id = auth.uid());

-- Users can INSERT evaluations for their repos
CREATE POLICY "Users can create evals for own repos" ON public.evals
  FOR INSERT
  WITH CHECK (user_id = auth.uid());

-- Users can UPDATE evaluations for their repos
CREATE POLICY "Users can update evals for own repos" ON public.evals
  FOR UPDATE
  USING (user_id = auth.uid())
  WITH CHECK (user_id = auth.uid());

-- Users can DELETE evaluations for their repos
CREATE POLICY "Users can delete evals for own repos" ON public.evals
  FOR DELETE
  USING (user_id = auth.uid());

-- =====================================================================
-- SERVICE ROLE BYPASS
-- =====================================================================
-- Note: Service role (with service_role key) bypasses all RLS policies.
-- Use service role for background workers (ingestion, embedding computation)
-- that need to write data on behalf of users without user auth context.
--
-- Example in Python with Supabase client:
--   supabase_admin = create_client(url, service_role_key)
--   supabase_admin.table('chunks').insert({...}).execute()  # Bypasses RLS
