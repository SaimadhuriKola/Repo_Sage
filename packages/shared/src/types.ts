export interface Repository {
  id: string
  url: string
  name: string
  owner: string
  description?: string
  language?: string
  starCount: number
  indexedAt: Date
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
  repoId: string
}

export interface CodeContext {
  filePath: string
  startLine: number
  endLine: number
  content: string
  language: string
}

export interface SearchResult {
  filePath: string
  matchedText: string
  score: number
  context: CodeContext
}

// Supabase Database Types
export interface Database {
  public: {
    Tables: {
      repositories: {
        Row: {
          id: string
          created_at: string
          updated_at: string
          url: string
          name: string
          owner: string
          description: string | null
          language: string | null
          star_count: number
          indexed_at: string
          user_id: string
        }
        Insert: {
          id?: string
          created_at?: string
          updated_at?: string
          url: string
          name: string
          owner: string
          description?: string | null
          language?: string | null
          star_count: number
          indexed_at: string
          user_id: string
        }
        Update: {
          id?: string
          created_at?: string
          updated_at?: string
          url?: string
          name?: string
          owner?: string
          description?: string | null
          language?: string | null
          star_count?: number
          indexed_at?: string
          user_id?: string
        }
      }
      conversations: {
        Row: {
          id: string
          created_at: string
          updated_at: string
          repository_id: string
          user_id: string
          title: string
        }
        Insert: {
          id?: string
          created_at?: string
          updated_at?: string
          repository_id: string
          user_id: string
          title: string
        }
        Update: {
          id?: string
          created_at?: string
          updated_at?: string
          repository_id?: string
          user_id?: string
          title?: string
        }
      }
      messages: {
        Row: {
          id: string
          created_at: string
          conversation_id: string
          role: 'user' | 'assistant'
          content: string
        }
        Insert: {
          id?: string
          created_at?: string
          conversation_id: string
          role: 'user' | 'assistant'
          content: string
        }
        Update: {
          id?: string
          created_at?: string
          conversation_id?: string
          role?: 'user' | 'assistant'
          content?: string
        }
      }
    }
    Views: Record<string, never>
    Functions: Record<string, never>
    Enums: Record<string, never>
  }
}
