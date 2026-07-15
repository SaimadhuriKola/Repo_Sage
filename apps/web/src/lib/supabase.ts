import { createClient } from '@supabase/supabase-js';

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string | undefined;
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined;

if (!supabaseUrl || !supabaseAnonKey) {
  // Surface a clear message during local development instead of a cryptic
  // runtime failure deep inside the auth store.
  console.warn(
    '[RepoSage] Missing VITE_SUPABASE_URL or VITE_SUPABASE_ANON_KEY. ' +
      'Authentication will not work until these are set in apps/web/.env.'
  );
}

export const supabase = createClient(supabaseUrl ?? '', supabaseAnonKey ?? '', {
  auth: {
    persistSession: true,
    autoRefreshToken: true,
    detectSessionInUrl: true,
  },
});
