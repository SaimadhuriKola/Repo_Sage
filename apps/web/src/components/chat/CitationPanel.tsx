import { FileText, ExternalLink } from 'lucide-react';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { Button } from '@/components/ui/button';
import type { Citation } from '@/types/chat';

interface CitationPanelProps {
  citation: Citation;
  onClose: () => void;
}

export function CitationPanel({ citation, onClose }: CitationPanelProps) {
  const fileExtension = citation.file_path.split('.').pop() || 'text';

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="h-14 bg-[#222] border-b border-[#333] px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2 min-w-0">
          <FileText className="w-4 h-4 text-gray-500 flex-shrink-0" />
          <div className="min-w-0">
            <p className="text-xs font-medium text-gray-400 truncate">
              {citation.file_path}
            </p>
            <p className="text-xs text-gray-600">
              Lines {citation.start_line}–{citation.end_line}
            </p>
          </div>
        </div>
        <button
          onClick={onClose}
          className="p-1 hover:bg-[#333] rounded transition-colors"
        >
          <span className="text-gray-400">×</span>
        </button>
      </div>

      {/* Code Block */}
      <div className="flex-1 overflow-auto p-4">
        <div className="bg-[#1a1a1a] rounded-lg overflow-hidden">
          <SyntaxHighlighter
            language={fileExtension}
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
            customStyle={{
              padding: '12px',
              fontSize: '12px',
              margin: 0,
            }}
            showLineNumbers
            lineNumberStyle={{
              color: '#6b7280',
              paddingRight: '16px',
              userSelect: 'none',
            }}
            startingLineNumber={citation.start_line}
          >
            {citation.quote}
          </SyntaxHighlighter>
        </div>
      </div>

      {/* Footer */}
      <div className="bg-[#222] border-t border-[#333] p-4">
        <Button className="w-full bg-purple-600 hover:bg-purple-700 text-white transition-colors duration-150">
          <ExternalLink className="w-4 h-4 mr-2" />
          View in Graph
        </Button>
      </div>
    </div>
  );
}
