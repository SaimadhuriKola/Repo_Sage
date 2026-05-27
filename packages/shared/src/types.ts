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
