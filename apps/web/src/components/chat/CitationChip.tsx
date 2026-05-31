import { useState } from 'react';
import type { Citation } from '@/types/chat';

interface CitationChipProps {
  citation: Citation;
  onClick: () => void;
}

export function CitationChip({ citation, onClick }: CitationChipProps) {
  const [showTooltip, setShowTooltip] = useState(false);

  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setShowTooltip(true)}
      onMouseLeave={() => setShowTooltip(false)}
      className="inline-flex items-center gap-1 px-2.5 py-1 mx-0.5 rounded-full bg-gradient-to-r from-purple-600 to-cyan-600 hover:from-purple-700 hover:to-cyan-700 text-white text-xs font-medium transition-all duration-150 cursor-pointer relative"
    >
      <span>📎</span>
      <span>{citation.file_path.split('/').pop()}</span>
      <span className="text-purple-200">:{citation.start_line}</span>

      {/* Tooltip */}
      {showTooltip && (
        <div className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-3 py-2 bg-[#1a1a1a] border border-[#333] rounded-lg text-gray-300 text-xs whitespace-nowrap z-50 shadow-lg pointer-events-none">
          {citation.quote.substring(0, 80)}
          {citation.quote.length > 80 ? '...' : ''}
        </div>
      )}
    </button>
  );
}
