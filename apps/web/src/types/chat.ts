export interface Citation {
  chunk_id: string;
  file_path: string;
  start_line: number;
  end_line: number;
  quote: string;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations: Citation[];
  confidence?: number;
  langfuse_trace_url?: string;
  timestamp: Date;
}

export interface AgentStep {
  agent: string;
  status: 'started' | 'completed';
  timestamp: Date;
}

export interface SSEEvent {
  type: 'token' | 'agent_step' | 'done' | 'error';
  data: string | Record<string, unknown>;
}

export type ChatMode = 'chat' | 'onboard' | 'pr_review';
