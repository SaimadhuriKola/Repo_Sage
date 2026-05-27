-- Seed data for local development and testing
-- This file inserts demo data to help developers test the app locally

-- Note: We cannot directly insert into auth.users (managed by Supabase Auth).
-- Use the Supabase Auth UI or API to create a test user, then replace
-- the user_id below with the actual user UUID.
--
-- Example: After creating a user via Auth UI, get the UUID from:
-- supabase_cli@project> SELECT id FROM auth.users LIMIT 1;

-- Demo user ID - REPLACE WITH ACTUAL USER ID FROM YOUR AUTH INSTANCE
-- This UUID is a placeholder for documentation purposes
DO $$
DECLARE
  demo_user_id UUID := '00000000-0000-0000-0000-000000000001';
  demo_repo_id UUID := gen_random_uuid();
BEGIN
  -- Check if we should seed (skip if data already exists for this user)
  IF NOT EXISTS (SELECT 1 FROM public.repos WHERE user_id = demo_user_id LIMIT 1) THEN

    -- Insert demo repository
    INSERT INTO public.repos (
      id,
      user_id,
      github_url,
      owner,
      repo_name,
      branch,
      status,
      file_count,
      chunk_count,
      indexed_at,
      created_at
    ) VALUES (
      demo_repo_id,
      demo_user_id,
      'https://github.com/anthropics/anthropic-sdk-python',
      'anthropics',
      'anthropic-sdk-python',
      'main',
      'ready',
      45,
      320,
      now(),
      now()
    );

    -- Insert demo chunks (code snippets)
    INSERT INTO public.chunks (
      id,
      repo_id,
      user_id,
      file_path,
      language,
      start_line,
      end_line,
      symbol_name,
      chunk_type,
      content,
      embedding,
      importance,
      created_at
    ) VALUES
    (
      gen_random_uuid(),
      demo_repo_id,
      demo_user_id,
      'src/anthropic/client.py',
      'python',
      1,
      50,
      'Anthropic.__init__',
      'function',
      'class Anthropic:
    """Anthropic API client."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")
        self.base_url = "https://api.anthropic.com"
        self._session = httpx.Client()',
      '[0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07]'::VECTOR(768),
      0.85,
      now()
    ),
    (
      gen_random_uuid(),
      demo_repo_id,
      demo_user_id,
      'src/anthropic/types.py',
      'python',
      1,
      30,
      'Message',
      'class',
      'class Message:
    """Represents a message from the Claude API."""

    id: str
    type: str
    role: str
    content: str
    model: str
    stop_reason: str | None
    usage: Usage',
      '[0.2, 0.15, 0.1, 0.12, 0.18, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07, 0.1, 0.2, 0.15, 0.08, 0.12, 0.18, 0.14, 0.09, 0.11, 0.13, 0.16, 0.19, 0.17, 0.07]'::VECTOR(768),
      0.72,
      now()
    );

    -- Insert demo graph edges
    INSERT INTO public.graph_edges (
      id,
      repo_id,
      user_id,
      source_file,
      target_file,
      edge_type,
      weight,
      created_at
    ) VALUES
    (
      gen_random_uuid(),
      demo_repo_id,
      demo_user_id,
      'src/anthropic/client.py',
      'src/anthropic/types.py',
      'import',
      1.0,
      now()
    ),
    (
      gen_random_uuid(),
      demo_repo_id,
      demo_user_id,
      'src/anthropic/client.py',
      'src/anthropic/api.py',
      'call',
      1.5,
      now()
    );

    -- Insert demo conversation
    INSERT INTO public.conversations (
      id,
      repo_id,
      user_id,
      mode,
      title,
      created_at
    ) VALUES (
      gen_random_uuid(),
      demo_repo_id,
      demo_user_id,
      'chat',
      'Understanding the Anthropic SDK',
      now()
    );

    RAISE NOTICE 'Demo data seeded successfully for user %', demo_user_id;
  ELSE
    RAISE NOTICE 'Demo data already exists for user %. Skipping seed.', demo_user_id;
  END IF;
END
$$;

-- =====================================================================
-- INSTRUCTIONS FOR LOCAL TESTING
-- =====================================================================
--
-- 1. Create a test user via Supabase Auth:
--    - Go to Supabase Dashboard > Authentication > Users
--    - Click "Add user" and create a test account (e.g., test@example.com)
--    - Copy the user UUID (Format: 00000000-0000-0000-0000-000000000001)
--
-- 2. Update the demo_user_id in this file:
--    Replace '00000000-0000-0000-0000-000000000001' with your test user UUID
--
-- 3. Run this migration:
--    supabase migration up
--
-- 4. Verify in Supabase Dashboard:
--    - Check repos, chunks, and graph_edges tables
--    - Verify RLS is working: data should only be visible when authenticated as the test user
--
-- 5. Test vector search in SQL Editor:
--    SELECT id, file_path, symbol_name, 1 - (embedding <=>
--      (SELECT embedding FROM chunks LIMIT 1)) as similarity
--    FROM chunks
--    WHERE user_id = auth.uid()
--    ORDER BY embedding <=> (SELECT embedding FROM chunks LIMIT 1)
--    LIMIT 5;
