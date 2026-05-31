import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useChatStore } from '@/store/chat';
import { MessageList, ChatInput, CitationPanel } from '@/components/chat';
import type { Citation, ChatMode } from '@/types/chat';

export function ChatPage() {
  const { repoId, conversationId } = useParams<{
    repoId: string;
    conversationId: string;
  }>();
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const [chatMode, setChatMode] = useState<ChatMode>('chat');
  const { currentStreamingLangfuseUrl } = useChatStore();

  if (!repoId || !conversationId) {
    return (
      <div className="h-full bg-[#0a0a0a] flex items-center justify-center">
        <p className="text-gray-400">Invalid route parameters</p>
      </div>
    );
  }

  const modes: { id: ChatMode; label: string }[] = [
    { id: 'chat', label: 'Chat' },
    { id: 'onboard', label: 'Onboarding' },
    { id: 'pr_review', label: 'PR Review' },
  ];

  return (
    <div className="h-full bg-[#0a0a0a] flex flex-col">
      {/* Top Bar */}
      <div className="h-16 bg-[#111] border-b border-[#222] flex items-center justify-between px-6">
        <div className="flex items-center gap-6">
          <h1 className="text-lg font-semibold text-white">{repoId}</h1>

          {/* Mode Selector */}
          <div className="flex items-center gap-2 bg-[#222] rounded-lg p-1">
            {modes.map((mode) => (
              <button
                key={mode.id}
                onClick={() => setChatMode(mode.id)}
                className={`px-4 py-1.5 rounded-md text-sm font-medium transition-all duration-150 ${
                  chatMode === mode.id
                    ? 'bg-purple-600 text-white'
                    : 'text-gray-400 hover:text-white'
                }`}
              >
                {mode.label}
              </button>
            ))}
          </div>
        </div>

        {/* View Trace Button */}
        {currentStreamingLangfuseUrl && (
          <Button
            onClick={() => window.open(currentStreamingLangfuseUrl, '_blank')}
            className="bg-[#222] hover:bg-[#333] text-gray-300 hover:text-white transition-colors duration-150"
          >
            <ExternalLink className="w-4 h-4 mr-2" />
            View Trace
          </Button>
        )}
      </div>

      {/* Main Content Area */}
      <div className="flex-1 overflow-hidden flex">
        {/* Left Sidebar - File Tree/Graph (280px) - Hidden on mobile */}
        <div className="hidden lg:flex w-70 bg-[#111] border-r border-[#222] overflow-y-auto">
          <div className="w-full p-4">
            <h3 className="text-sm font-semibold text-gray-400 mb-4">Codebase</h3>
            <div className="space-y-2 text-xs text-gray-500">
              <p className="text-gray-600">File tree coming soon...</p>
            </div>
          </div>
        </div>

        {/* Center - Chat Area */}
        <div className="flex-1 flex flex-col min-w-0">
          <MessageList repoId={repoId} conversationId={conversationId} onCitationClick={setSelectedCitation} />
          <ChatInput repoId={repoId} conversationId={conversationId} chatMode={chatMode} />
        </div>

        {/* Right Sidebar - Citation Panel (320px) */}
        {selectedCitation && (
          <div className="w-80 bg-[#111] border-l border-[#222] overflow-y-auto">
            <CitationPanel citation={selectedCitation} onClose={() => setSelectedCitation(null)} />
          </div>
        )}
      </div>
    </div>
  );
}
