import { useState } from 'react';
import { MessageCircle, ChevronDown, ChevronRight } from 'lucide-react';
import type { AgentStep } from '@/types/chat';

interface AgentThoughtsProps {
  steps: AgentStep[];
}

const agentIcons: Record<string, string> = {
  planner: '🔍',
  retriever: '📚',
  code_walker: '🔗',
  synthesizer: '✍️',
};

const agentLabels: Record<string, string> = {
  planner: 'Planner',
  retriever: 'Retriever',
  code_walker: 'CodeWalker',
  synthesizer: 'Synthesizer',
};

export function AgentThoughts({ steps }: AgentThoughtsProps) {
  const [isExpanded, setIsExpanded] = useState(true);

  return (
    <div className="max-w-4xl bg-[#1a1a1a] rounded-lg border border-[#333] overflow-hidden">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full px-6 py-3 flex items-center gap-3 hover:bg-[#222] transition-colors duration-150"
      >
        <div className="flex items-center gap-2 flex-1">
          {isExpanded ? (
            <ChevronDown className="w-4 h-4 text-purple-400" />
          ) : (
            <ChevronRight className="w-4 h-4 text-purple-400" />
          )}
          <MessageCircle className="w-4 h-4 text-purple-400" />
          <span className="text-sm font-medium text-gray-300">
            Agent Thoughts
          </span>
        </div>
      </button>

      {isExpanded && (
        <div className="px-6 py-4 space-y-2 border-t border-[#333]">
          {steps.map((step) => (
            <div
              key={`${step.agent}-${step.timestamp.getTime()}`}
              className="flex items-center gap-3 text-sm"
            >
              <span className="text-lg">
                {agentIcons[step.agent] || '⚙️'}
              </span>
              <span className="text-gray-400">
                {agentLabels[step.agent] || step.agent}
              </span>
              <span
                className={`ml-auto text-xs font-medium ${
                  step.status === 'completed'
                    ? 'text-green-400'
                    : 'text-cyan-400'
                }`}
              >
                {step.status === 'completed' ? '✓ Done' : 'Running...'}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
