import { useRef, useState, useEffect } from 'react';
import { Send, Mic } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useChatStore } from '@/store/chat';
import type { ChatMode } from '@/types/chat';

interface ChatInputProps {
  repoId: string;
  conversationId: string;
  chatMode: ChatMode;
}

export function ChatInput({
  repoId,
  conversationId,
  chatMode,
}: ChatInputProps) {
  const [input, setInput] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const { sendMessage, isStreaming } = useChatStore();

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        144
      )}px`;
    }
  }, [input]);

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isStreaming) return;

    const message = input;
    setInput('');

    await sendMessage(conversationId, repoId, message);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage(e as any);
    }
  };

  const handleVoiceInput = async () => {
    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
      alert('Speech recognition not supported in this browser');
      return;
    }

    const SpeechRecognition = (window as any).webkitSpeechRecognition || (window as any).SpeechRecognition;
    const recognition = new SpeechRecognition();

    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = 'en-US';

    recognition.onstart = () => {
      setIsRecording(true);
    };

    recognition.onresult = (event: any) => {
      const transcript = Array.from(event.results)
        .map((result: any) => result[0].transcript)
        .join('');

      setInput((prev) => `${prev} ${transcript}`.trim());
    };

    recognition.onerror = () => {
      setIsRecording(false);
    };

    recognition.onend = () => {
      setIsRecording(false);
    };

    recognition.start();
  };

  const characterCount = input.length;
  const maxCharacters = 2000;

  return (
    <div className="bg-[#111] border-t border-[#222] px-6 py-4">
      <form onSubmit={handleSendMessage} className="space-y-3">
        <div className="flex gap-3">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about the code... (Shift+Enter for newline)"
            maxLength={maxCharacters}
            disabled={isStreaming}
            className="flex-1 min-h-12 max-h-36 px-4 py-3 bg-[#222] border border-[#333] rounded-lg text-white placeholder-gray-600 focus:border-purple-500 focus:outline-none transition-colors duration-150 resize-none disabled:opacity-50"
          />

          <div className="flex flex-col gap-2">
            <Button
              type="submit"
              disabled={isStreaming || !input.trim()}
              className="h-12 bg-purple-600 hover:bg-purple-700 text-white transition-colors duration-150 disabled:opacity-50"
            >
              <Send className="w-5 h-5" />
            </Button>

            <button
              type="button"
              onClick={handleVoiceInput}
              disabled={isStreaming || isRecording}
              className={`h-12 px-3 rounded-lg transition-all duration-150 ${
                isRecording
                  ? 'bg-red-600 hover:bg-red-700'
                  : 'bg-[#222] hover:bg-[#333]'
              } text-white disabled:opacity-50`}
              title="Voice input (experimental)"
            >
              <Mic className={`w-5 h-5 ${isRecording ? 'animate-pulse' : ''}`} />
            </button>
          </div>
        </div>

        {/* Character Count */}
        <div className="flex justify-between items-center">
          <div className="text-xs text-gray-500">
            {characterCount}/{maxCharacters}
          </div>

          {/* Mode Pills */}
          <div className="flex items-center gap-2 text-xs">
            <span className="text-gray-500">Mode:</span>
            <div className="bg-[#222] rounded-full px-3 py-1">
              <span className="text-purple-400 font-medium capitalize">
                {chatMode === 'pr_review' ? 'PR Review' : chatMode}
              </span>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
}
