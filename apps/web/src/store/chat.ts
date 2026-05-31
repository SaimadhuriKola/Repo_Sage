import { create } from 'zustand';
import type { Message, AgentStep, Citation } from '../types/chat';

interface ChatState {
  messages: Message[];
  currentAgentSteps: AgentStep[];
  isStreaming: boolean;
  error: string | null;
  currentStreamingContent: string;
  currentStreamingCitations: Citation[];
  currentStreamingConfidence?: number;
  currentStreamingLangfuseUrl?: string;
  sendMessage: (
    conversationId: string,
    repoId: string,
    text: string
  ) => Promise<void>;
  clearError: () => void;
  clearMessages: () => void;
}

export const useChatStore = create<ChatState>((set, get) => ({
  messages: [],
  currentAgentSteps: [],
  isStreaming: false,
  error: null,
  currentStreamingContent: '',
  currentStreamingCitations: [],

  sendMessage: async (conversationId: string, repoId: string, text: string) => {
    set({
      isStreaming: true,
      error: null,
      currentStreamingContent: '',
      currentAgentSteps: [],
      currentStreamingCitations: [],
    });

    // Add user message immediately
    const userMessage: Message = {
      id: `msg_${Date.now()}`,
      role: 'user',
      content: text,
      citations: [],
      timestamp: new Date(),
    };

    set((state) => ({
      messages: [...state.messages, userMessage],
    }));

    try {
      const eventSource = new EventSource(
        `/api/repos/${repoId}/conversations/${conversationId}/messages/stream?message=${encodeURIComponent(text)}`
      );

      eventSource.addEventListener('message', (event) => {
        const message = event.data;

        try {
          const parsed = JSON.parse(message);

          switch (parsed.type) {
            case 'token': {
              const token = parsed.data;
              set((state) => ({
                currentStreamingContent: state.currentStreamingContent + token,
              }));
              break;
            }

            case 'agent_step': {
              const step = parsed.data;
              const agentStep: AgentStep = {
                agent: step.agent,
                status: step.status,
                timestamp: new Date(),
              };

              set((state) => {
                // If step is completed, keep it; if started, update or add
                const existingIndex = state.currentAgentSteps.findIndex(
                  (s) => s.agent === step.agent
                );

                if (existingIndex >= 0) {
                  const updated = [...state.currentAgentSteps];
                  updated[existingIndex] = agentStep;
                  return { currentAgentSteps: updated };
                }

                return {
                  currentAgentSteps: [...state.currentAgentSteps, agentStep],
                };
              });
              break;
            }

            case 'done': {
              const doneData = parsed.data;
              const assistantMessage: Message = {
                id: `msg_${Date.now()}`,
                role: 'assistant',
                content: get().currentStreamingContent,
                citations: doneData.citations || [],
                confidence: doneData.confidence,
                langfuse_trace_url: doneData.langfuse_trace_url,
                timestamp: new Date(),
              };

              set((state) => ({
                messages: [...state.messages, assistantMessage],
                isStreaming: false,
                currentStreamingContent: '',
                currentAgentSteps: [],
                currentStreamingCitations: doneData.citations || [],
                currentStreamingConfidence: doneData.confidence,
                currentStreamingLangfuseUrl: doneData.langfuse_trace_url,
              }));

              eventSource.close();
              break;
            }

            case 'error': {
              const errorData = parsed.data;
              set({
                error: errorData.message || 'An error occurred',
                isStreaming: false,
              });
              eventSource.close();
              break;
            }

            default:
              break;
          }
        } catch (parseError) {
          console.error('Failed to parse SSE message:', parseError);
        }
      });

      eventSource.addEventListener('error', () => {
        set({
          error: 'Connection lost',
          isStreaming: false,
        });
        eventSource.close();
      });
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : 'Failed to send message',
        isStreaming: false,
      });
    }
  },

  clearError: () => set({ error: null }),
  clearMessages: () => set({ messages: [], currentAgentSteps: [] }),
}));
