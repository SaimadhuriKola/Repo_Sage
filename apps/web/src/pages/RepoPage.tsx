import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { Loader2, AlertCircle } from 'lucide-react';
import { ChatPage } from './ChatPage';
import { DependencyGraph } from '@/components/graph/DependencyGraph';
import { Button } from '@/components/ui/button';

type TabId = 'chat' | 'graph' | 'evals';

interface EvalRun {
  id: string;
  date: string;
  model_config: string;
  faithfulness: number;
  citation_precision: number;
  citation_recall: number;
  latency_ms: number;
  cost_cents: number;
}

interface FileDetail {
  filePath: string;
  language: string;
  lineCount: number;
  chunkCount: number;
}

const tabs: Array<{ id: TabId; label: string }> = [
  { id: 'chat', label: 'Chat' },
  { id: 'graph', label: 'Graph' },
  { id: 'evals', label: 'Evaluations' },
];

function RepoPage(): React.ReactElement {
  const { repoId, conversationId } = useParams<{
    repoId: string;
    conversationId: string;
  }>();
  const [activeTab, setActiveTab] = useState<TabId>('chat');
  const [selectedFile, setSelectedFile] = useState<FileDetail | null>(null);
  const [evalRuns, setEvalRuns] = useState<EvalRun[]>([]);
  const [isLoadingEvals, setIsLoadingEvals] = useState(false);
  const [evalError, setEvalError] = useState<string | null>(null);

  // Fetch evaluations when evals tab is opened
  useEffect(() => {
    if (activeTab !== 'evals' || !repoId) return;

    const fetchEvals = async (): Promise<void> => {
      try {
        setIsLoadingEvals(true);
        setEvalError(null);
        const response = await fetch(`/api/repos/${repoId}/evals`);

        if (!response.ok) {
          throw new Error('Failed to fetch evaluations');
        }

        const data: EvalRun[] = await response.json();
        setEvalRuns(data);
      } catch (err) {
        setEvalError(
          err instanceof Error ? err.message : 'Failed to load evaluations'
        );
      } finally {
        setIsLoadingEvals(false);
      }
    };

    fetchEvals();
  }, [activeTab, repoId]);

  if (!repoId) {
    return (
      <div className="h-full bg-[#0a0a0a] flex items-center justify-center">
        <p className="text-gray-400">Invalid repository ID</p>
      </div>
    );
  }

  return (
    <div className="h-full bg-[#0a0a0a] flex flex-col">
      {/* Top Navigation */}
      <div className="h-16 bg-[#111] border-b border-[#222] flex items-center px-6">
        <h1 className="text-lg font-semibold text-white mr-8">{repoId}</h1>

        {/* Tab Navigation */}
        <div className="flex gap-1">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                activeTab === tab.id
                  ? 'bg-purple-600 text-white'
                  : 'text-gray-400 hover:text-white hover:bg-[#1a1a1a]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-hidden">
        {/* Chat Tab */}
        {activeTab === 'chat' && (
          <ChatPage />
        )}

        {/* Graph Tab */}
        {activeTab === 'graph' && (
          <div className="flex h-full">
            {/* Graph Component */}
            <div className="flex-1 overflow-hidden">
              <DependencyGraph
                repoId={repoId}
                onNodeClick={(filePath) => {
                  setSelectedFile({
                    filePath,
                    language: filePath.split('.').pop() || 'unknown',
                    lineCount: 0,
                    chunkCount: 0,
                  });
                }}
              />
            </div>

            {/* File Detail Panel */}
            {selectedFile && (
              <div className="w-80 border-l border-[#222] bg-[#0a0a0a] flex flex-col">
                {/* Panel Header */}
                <div className="h-16 border-b border-[#222] px-6 py-4 flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-white truncate">
                    {selectedFile.filePath.split('/').pop()}
                  </h3>
                  <button
                    onClick={() => setSelectedFile(null)}
                    className="text-gray-400 hover:text-white"
                  >
                    ✕
                  </button>
                </div>

                {/* Panel Content */}
                <div className="flex-1 overflow-y-auto p-6 space-y-4">
                  <div>
                    <p className="text-xs text-gray-500 mb-1">Full Path</p>
                    <p className="text-sm text-gray-300 break-all font-mono">
                      {selectedFile.filePath}
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="bg-[#111] border border-[#333] rounded-lg p-3">
                      <p className="text-xs text-gray-500 mb-1">Language</p>
                      <p className="text-sm font-semibold text-white capitalize">
                        {selectedFile.language}
                      </p>
                    </div>
                    <div className="bg-[#111] border border-[#333] rounded-lg p-3">
                      <p className="text-xs text-gray-500 mb-1">Chunks</p>
                      <p className="text-sm font-semibold text-white">
                        {selectedFile.chunkCount}
                      </p>
                    </div>
                  </div>

                  <Button className="w-full">View in Chat</Button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Evals Tab */}
        {activeTab === 'evals' && (
          <div className="p-6 overflow-auto">
            {isLoadingEvals ? (
              <div className="flex items-center justify-center py-12">
                <div className="text-center">
                  <Loader2 className="mx-auto mb-3 text-purple-600 animate-spin" size={32} />
                  <p className="text-gray-400">Loading evaluations...</p>
                </div>
              </div>
            ) : evalError ? (
              <div className="bg-red-950/30 border border-red-800 rounded-lg p-4 max-w-lg">
                <div className="flex items-start gap-3">
                  <AlertCircle className="text-red-500 mt-0.5 flex-shrink-0" size={18} />
                  <div>
                    <p className="text-sm font-medium text-red-400">Error</p>
                    <p className="text-xs text-red-300 mt-1">{evalError}</p>
                  </div>
                </div>
              </div>
            ) : evalRuns.length === 0 ? (
              <div className="text-center py-12">
                <p className="text-gray-400 mb-2">No evaluations found</p>
                <p className="text-sm text-gray-500">
                  Run benchmarks to see evaluation results
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                <h3 className="text-lg font-semibold text-white mb-4">
                  Evaluation Runs
                </h3>

                {/* Table */}
                <div className="overflow-x-auto rounded-lg border border-[#333]">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="bg-[#111] border-b border-[#333]">
                        <th className="px-4 py-3 text-left text-xs font-semibold text-gray-400">
                          Date
                        </th>
                        <th className="px-4 py-3 text-left text-xs font-semibold text-gray-400">
                          Model Config
                        </th>
                        <th className="px-4 py-3 text-center text-xs font-semibold text-gray-400">
                          Faithfulness
                        </th>
                        <th className="px-4 py-3 text-center text-xs font-semibold text-gray-400">
                          Citation P
                        </th>
                        <th className="px-4 py-3 text-center text-xs font-semibold text-gray-400">
                          Citation R
                        </th>
                        <th className="px-4 py-3 text-center text-xs font-semibold text-gray-400">
                          Latency (ms)
                        </th>
                        <th className="px-4 py-3 text-center text-xs font-semibold text-gray-400">
                          Cost (¢)
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {evalRuns.map((run, idx) => (
                        <tr
                          key={run.id}
                          className={`border-b border-[#333] hover:bg-[#111] transition-colors ${
                            idx % 2 === 0 ? '' : 'bg-[#0a0a0a]/50'
                          }`}
                        >
                          <td className="px-4 py-3 text-gray-300 whitespace-nowrap">
                            {new Date(run.date).toLocaleDateString()}
                          </td>
                          <td className="px-4 py-3 text-gray-300 font-mono text-xs truncate max-w-xs">
                            {run.model_config}
                          </td>
                          <td className="px-4 py-3 text-center">
                            <ScoreChip score={run.faithfulness} />
                          </td>
                          <td className="px-4 py-3 text-center">
                            <ScoreChip score={run.citation_precision} />
                          </td>
                          <td className="px-4 py-3 text-center">
                            <ScoreChip score={run.citation_recall} />
                          </td>
                          <td className="px-4 py-3 text-center text-gray-400">
                            {run.latency_ms.toLocaleString()}
                          </td>
                          <td className="px-4 py-3 text-center text-gray-400">
                            {(run.cost_cents / 100).toFixed(2)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Summary Stats */}
                {evalRuns.length > 0 && (
                  <div className="mt-8 grid grid-cols-2 md:grid-cols-5 gap-4 pt-4 border-t border-[#333]">
                    <div className="bg-[#111] border border-[#333] rounded-lg p-4">
                      <p className="text-xs text-gray-500 mb-1">Avg Faithfulness</p>
                      <p className="text-lg font-semibold text-white">
                        {(
                          evalRuns.reduce((sum, r) => sum + r.faithfulness, 0) /
                          evalRuns.length
                        ).toFixed(3)}
                      </p>
                    </div>
                    <div className="bg-[#111] border border-[#333] rounded-lg p-4">
                      <p className="text-xs text-gray-500 mb-1">Avg Citation P</p>
                      <p className="text-lg font-semibold text-white">
                        {(
                          evalRuns.reduce((sum, r) => sum + r.citation_precision, 0) /
                          evalRuns.length
                        ).toFixed(3)}
                      </p>
                    </div>
                    <div className="bg-[#111] border border-[#333] rounded-lg p-4">
                      <p className="text-xs text-gray-500 mb-1">Avg Citation R</p>
                      <p className="text-lg font-semibold text-white">
                        {(
                          evalRuns.reduce((sum, r) => sum + r.citation_recall, 0) /
                          evalRuns.length
                        ).toFixed(3)}
                      </p>
                    </div>
                    <div className="bg-[#111] border border-[#333] rounded-lg p-4">
                      <p className="text-xs text-gray-500 mb-1">Avg Latency</p>
                      <p className="text-lg font-semibold text-white">
                        {(
                          evalRuns.reduce((sum, r) => sum + r.latency_ms, 0) /
                          evalRuns.length
                        ).toFixed(0)}
                        ms
                      </p>
                    </div>
                    <div className="bg-[#111] border border-[#333] rounded-lg p-4">
                      <p className="text-xs text-gray-500 mb-1">Total Cost</p>
                      <p className="text-lg font-semibold text-white">
                        ${(
                          evalRuns.reduce((sum, r) => sum + r.cost_cents, 0) / 100
                        ).toFixed(2)}
                      </p>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// Helper component for score display
function ScoreChip({ score }: { score: number }): React.ReactElement {
  const getColor = (s: number): string => {
    if (s >= 0.8) return 'bg-green-950/30 text-green-400';
    if (s >= 0.6) return 'bg-yellow-950/30 text-yellow-400';
    return 'bg-red-950/30 text-red-400';
  };

  return (
    <span
      className={`px-2 py-1 rounded text-xs font-semibold ${getColor(score)}`}
    >
      {score.toFixed(3)}
    </span>
  );
}

export { RepoPage };
