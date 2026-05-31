import { useEffect, useRef, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { useChatStore } from '@/store/chat';
import { CitationChip } from './CitationChip';
import { AgentThoughts } from './AgentThoughts';
import type { Citation } from '@/types/chat';

interface MessageListProps {
  repoId: string;
  conversationId: string;
  onCitationClick: (citation: Citation) => void;
}

const extractCitations = (text: string): Array<{ pattern: string; citation: Citation }> => {
  const citationRegex = /\[([^\[\]]+\.(?:py|ts|tsx|js|jsx|java|go|rb|rs))[:\s]+(\d+)(?:-(\d+))?\]/g;
  const citations: Array<{ pattern: string; citation: Citation }> = [];

  let match;
  while ((match = citationRegex.exec(text)) !== null) {
    const filePath = match[1];
    const startLine = parseInt(match[2], 10);
    const endLine = match[3] ? parseInt(match[3], 10) : startLine;

    citations.push({
      pattern: match[0],
      citation: {
        chunk_id: `${filePath}:${startLine}:${endLine}`,
        file_path: filePath,
        start_line: startLine,
        end_line: endLine,
        quote: `Lines ${startLine}-${endLine}`,
      },
    });
  }

  return citations;
};

const renderContentWithCitations = (
  text: string,
  onCitationClick: (citation: Citation) => void
): string => {
  const citations = extractCitations(text);
  if (citations.length === 0) {
    return text;
  }
  return text;
};

const renderCitationChips = (
  text: string,
  onCitationClick: (citation: Citation) => void
): JSX.Element[] => {
  const citations = extractCitations(text);
  if (citations.length === 0) {
    return [];
  }

  let lastIndex = 0;
  const parts: JSX.Element[] = [];

  citations.forEach(({ pattern, citation }) => {
    const index = text.indexOf(pattern, lastIndex);
    if (index >= lastIndex) {
      parts.push(
        <CitationChip
          key={`${citation.chunk_id}-${parts.length}`}
          citation={citation}
          onClick={() => onCitationClick(citation)}
        />
      );
      lastIndex = index + pattern.length;
    }
  });

  return parts;
};

export function MessageList({
  repoId,
  conversationId,
  onCitationClick,
}: MessageListProps) {
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const { messages, isStreaming, currentStreamingContent, currentAgentSteps } =
    useChatStore();

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, currentStreamingContent, scrollToBottom]);

  return (
    <div className="flex-1 overflow-y-auto p-6 space-y-4">
      {messages.length === 0 && !isStreaming && (
        <div className="h-full flex items-center justify-center">
          <div className="text-center">
            <h2 className="text-2xl font-semibold text-white mb-2">
              Start a conversation
            </h2>
            <p className="text-gray-400">
              Ask questions about {repoId}. AI will analyze the code and provide
              answers.
            </p>
          </div>
        </div>
      )}

      {/* Render Messages */}
      {messages.map((message) => (
        <div
          key={message.id}
          className={`flex ${
            message.role === 'user' ? 'justify-end' : 'justify-start'
          }`}
        >
          {message.role === 'user' ? (
            // User Message
            <div className="max-w-2xl bg-gradient-to-r from-purple-600 to-purple-700 rounded-lg px-4 py-3 text-white">
              <p className="text-sm">{message.content}</p>
            </div>
          ) : (
            // Assistant Message
            <div className="max-w-4xl bg-[#222] rounded-lg px-6 py-4 border border-[#333] text-gray-100">
              <ReactMarkdown
                components={{
                  code({ inline, className, children, ...props }: any) {
                    const match = /language-(\w+)/.exec(className || '');
                    const language = match ? match[1] : 'text';
                    const code = String(children).replace(/\n$/, '');

                    if (inline) {
                      return (
                        <code className="bg-[#333] rounded px-2 py-1 text-xs font-mono text-cyan-400">
                          {code}
                        </code>
                      );
                    }

                    return (
                      <div className="my-4 rounded-lg overflow-hidden">
                        <SyntaxHighlighter
                          language={language}
                          style={{
                            'hljs': { background: '#1a1a1a', color: '#e0e0e0' },
                            'hljs-attr': { color: '#7c3aed' },
                            'hljs-string': { color: '#06b6d4' },
                            'hljs-number': { color: '#a3e635' },
                            'hljs-literal': { color: '#a3e635' },
                            'hljs-built_in': { color: '#7c3aed' },
                            'hljs-title': { color: '#fbbf24' },
                            'hljs-title.function_': { color: '#fbbf24' },
                            'hljs-params': { color: '#e0e0e0' },
                            'hljs-keyword': { color: '#7c3aed' },
                            'hljs-comment': { color: '#6b7280' },
                          }}
                          customStyle={{ padding: '12px', fontSize: '13px' }}
                        >
                          {code}
                        </SyntaxHighlighter>
                      </div>
                    );
                  },
                  p({ children }) {
                    return <p className="mb-3 leading-relaxed">{children}</p>;
                  },
                  ul({ children }) {
                    return (
                      <ul className="list-disc list-inside mb-3 space-y-1">
                        {children}
                      </ul>
                    );
                  },
                  ol({ children }) {
                    return (
                      <ol className="list-decimal list-inside mb-3 space-y-1">
                        {children}
                      </ol>
                    );
                  },
                  h1({ children }) {
                    return (
                      <h1 className="text-2xl font-bold mb-3 mt-4">{children}</h1>
                    );
                  },
                  h2({ children }) {
                    return (
                      <h2 className="text-xl font-bold mb-2 mt-3">{children}</h2>
                    );
                  },
                  blockquote({ children }) {
                    return (
                      <blockquote className="border-l-4 border-purple-600 pl-4 italic mb-3 text-gray-400">
                        {children}
                      </blockquote>
                    );
                  },
                  a({ href, children }) {
                    return (
                      <a
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-cyan-400 hover:underline"
                      >
                        {children}
                      </a>
                    );
                  },
                }}
              >
                {renderContentWithCitations(message.content, onCitationClick)}
              </ReactMarkdown>

              {/* Citation Chips */}
              {renderCitationChips(message.content, onCitationClick).length > 0 && (
                <div className="flex flex-wrap gap-2 mt-3">
                  {renderCitationChips(message.content, onCitationClick)}
                </div>
              )}

              {/* Metadata */}
              {(message.confidence || message.langfuse_trace_url) && (
                <div className="mt-4 pt-3 border-t border-[#444] text-xs text-gray-500 space-y-1">
                  {message.confidence && (
                    <p>Confidence: {(message.confidence * 100).toFixed(0)}%</p>
                  )}
                  {message.langfuse_trace_url && (
                    <a
                      href={message.langfuse_trace_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-cyan-400 hover:underline"
                    >
                      View trace →
                    </a>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      ))}

      {/* Streaming Content */}
      {isStreaming && (
        <div className="space-y-4">
          {currentAgentSteps.length > 0 && (
            <AgentThoughts steps={currentAgentSteps} />
          )}

          {currentStreamingContent && (
            <div className="max-w-4xl bg-[#222] rounded-lg px-6 py-4 border border-[#333] text-gray-100">
              <ReactMarkdown
                components={{
                  code({ inline, className, children, ...props }: any) {
                    const match = /language-(\w+)/.exec(className || '');
                    const language = match ? match[1] : 'text';
                    const code = String(children).replace(/\n$/, '');

                    if (inline) {
                      return (
                        <code className="bg-[#333] rounded px-2 py-1 text-xs font-mono text-cyan-400">
                          {code}
                        </code>
                      );
                    }

                    return (
                      <div className="my-4 rounded-lg overflow-hidden">
                        <SyntaxHighlighter
                          language={language}
                          style={{}}
                          customStyle={{
                            background: '#1a1a1a',
                            padding: '12px',
                            fontSize: '13px',
                          }}
                        >
                          {code}
                        </SyntaxHighlighter>
                      </div>
                    );
                  },
                  p({ children }) {
                    return <p className="mb-3 leading-relaxed">{children}</p>;
                  },
                }}
              >
                {currentStreamingContent}
              </ReactMarkdown>
            </div>
          )}
        </div>
      )}

      <div ref={messagesEndRef} />
    </div>
  );
}
