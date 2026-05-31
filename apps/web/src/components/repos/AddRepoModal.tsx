import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  GitBranch,
  Code2,
  Sparkles,
  Network,
  AlertCircle,
  X,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import toast from 'react-hot-toast';

interface AddRepoModalProps {
  isOpen: boolean;
  onClose: () => void;
}

interface ProgressEvent {
  stage: 'cloning' | 'parsing' | 'embeddings' | 'graph';
  progress: number;
  fileCount: number;
  chunkCount: number;
  error?: string;
}

const GITHUB_URL_PATTERN = /^https:\/\/github\.com\/([^\/]+)\/([^\/]+)\/?$/;

const getStageIcon = (
  stage: ProgressEvent['stage']
): React.ReactNode => {
  switch (stage) {
    case 'cloning':
      return <GitBranch size={16} />;
    case 'parsing':
      return <Code2 size={16} />;
    case 'embeddings':
      return <Sparkles size={16} />;
    case 'graph':
      return <Network size={16} />;
  }
};

const getStageLabel = (
  stage: ProgressEvent['stage'],
  fileCount: number
): string => {
  switch (stage) {
    case 'cloning':
      return 'Cloning repository...';
    case 'parsing':
      return `Parsing AST for ${fileCount.toLocaleString()} files...`;
    case 'embeddings':
      return 'Creating embeddings...';
    case 'graph':
      return 'Building knowledge graph...';
  }
};

const getStageProgress = (stage: ProgressEvent['stage'], progress: number): number => {
  const stageRanges: Record<ProgressEvent['stage'], [number, number]> = {
    cloning: [0, 10],
    parsing: [10, 40],
    embeddings: [40, 90],
    graph: [90, 100],
  };

  const [min, max] = stageRanges[stage];
  return min + (progress / 100) * (max - min);
};

function AddRepoModal({ isOpen, onClose }: AddRepoModalProps): React.ReactElement | null {
  const [url, setUrl] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [progress, setProgress] = useState<ProgressEvent | null>(null);
  const [repoName, setRepoName] = useState<string | null>(null);
  const [repoOwner, setRepoOwner] = useState<string | null>(null);
  const navigate = useNavigate();
  const eventSourceRef = useRef<EventSource | null>(null);

  if (!isOpen) return null;

  const validateUrl = (urlValue: string): boolean => {
    return GITHUB_URL_PATTERN.test(urlValue.trim());
  };

  const handleSubmitUrl = async (
    e: React.FormEvent<HTMLFormElement>
  ): Promise<void> => {
    e.preventDefault();
    setError(null);

    if (!url.trim()) {
      setError('Please enter a GitHub repository URL');
      return;
    }

    if (!validateUrl(url)) {
      setError(
        'Invalid GitHub URL. Expected format: https://github.com/owner/repo'
      );
      return;
    }

    // Extract owner and repo from URL
    const match = url.trim().match(GITHUB_URL_PATTERN);
    if (!match) {
      setError('Failed to parse GitHub URL');
      return;
    }

    const owner = match[1];
    const repo = match[2];
    setRepoOwner(owner);
    setRepoName(repo);

    // Create repo and start progress streaming
    try {
      setIsLoading(true);

      const createResponse = await fetch('/api/repos', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: url.trim() }),
      });

      if (!createResponse.ok) {
        const errorData = await createResponse.json();
        throw new Error(errorData.detail || 'Failed to create repository');
      }

      const { repo_id } = await createResponse.json();

      // Open SSE connection for progress updates
      const eventSource = new EventSource(`/api/repos/${repo_id}/progress`);

      eventSourceRef.current = eventSource;

      eventSource.addEventListener('progress', (event: Event) => {
        if (event instanceof MessageEvent) {
          try {
            const data: ProgressEvent = JSON.parse(event.data);
            setProgress(data);

            if (data.error) {
              setError(data.error);
              eventSource.close();
              setIsLoading(false);
            }
          } catch (err) {
            console.error('Failed to parse progress event:', err);
          }
        }
      });

      eventSource.addEventListener('complete', () => {
        eventSource.close();
        setIsLoading(false);
        onClose();
        toast.success(`Repository "${repo}" indexed successfully!`);
        navigate(`/repos/${repo_id}`);
      });

      eventSource.addEventListener('error', () => {
        eventSource.close();
        setError('Connection lost. Please try again.');
        setIsLoading(false);
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create repository');
      setIsLoading(false);
    }
  };

  const handleClose = (): void => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }
    setUrl('');
    setError(null);
    setProgress(null);
    setRepoName(null);
    setRepoOwner(null);
    setIsLoading(false);
    onClose();
  };

  const handleRetry = (): void => {
    setProgress(null);
    setError(null);
    setRepoName(null);
    setRepoOwner(null);
    setUrl('');
  };

  // Render input screen
  if (!progress && !error) {
    return (
      <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
        <div className="bg-[#111] border border-[#333] rounded-lg w-full max-w-md shadow-xl">
          {/* Header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-[#333]">
            <h2 className="text-lg font-semibold text-white">Add Repository</h2>
            <button
              onClick={handleClose}
              className="text-gray-400 hover:text-white transition-colors"
            >
              <X size={20} />
            </button>
          </div>

          {/* Content */}
          <form onSubmit={handleSubmitUrl} className="p-6 space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-2">
                GitHub Repository URL
              </label>
              <input
                type="text"
                value={url}
                onChange={(e) => {
                  setUrl(e.target.value);
                  setError(null);
                }}
                placeholder="https://github.com/tiangolo/fastapi"
                className={`w-full px-4 py-2 rounded-lg bg-[#1a1a1a] border transition-colors focus:outline-none focus:ring-2 text-white placeholder-gray-500 ${
                  error
                    ? 'border-red-500 focus:ring-red-500'
                    : 'border-[#333] focus:ring-purple-600'
                }`}
                disabled={isLoading}
              />
              {error && (
                <div className="mt-2 flex items-center gap-2 text-sm text-red-400">
                  <AlertCircle size={16} />
                  <span>{error}</span>
                </div>
              )}
              <p className="mt-2 text-xs text-gray-500">
                Example: https://github.com/tiangolo/fastapi
              </p>
            </div>

            <div className="flex gap-2 pt-4">
              <Button
                type="button"
                onClick={handleClose}
                disabled={isLoading}
                className="flex-1 bg-[#1a1a1a] border border-[#333] text-gray-300 hover:bg-[#222]"
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={isLoading || !url.trim()}
                className="flex-1"
              >
                {isLoading ? 'Processing...' : 'Add Repository'}
              </Button>
            </div>
          </form>
        </div>
      </div>
    );
  }

  // Render progress screen
  if (progress || isLoading) {
    const currentProgress = progress ? getStageProgress(progress.stage, progress.progress) : 0;

    return (
      <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
        <div className="bg-[#111] border border-[#333] rounded-lg w-full max-w-md shadow-xl">
          {/* Header */}
          <div className="px-6 py-4 border-b border-[#333]">
            <div className="flex items-center justify-between mb-2">
              <h2 className="text-lg font-semibold text-white">Indexing Repository</h2>
              {!error && (
                <span className="text-xs text-gray-400">
                  {Math.round(currentProgress)}%
                </span>
              )}
            </div>
            {repoName && repoOwner && (
              <p className="text-sm text-gray-400">
                <span className="text-gray-300 font-medium">{repoOwner}</span>/
                <span className="text-gray-300 font-medium">{repoName}</span>
              </p>
            )}
          </div>

          {/* Content */}
          <div className="p-6 space-y-6">
            {/* Progress Bar */}
            {!error && (
              <div className="space-y-2">
                <div className="h-2 bg-[#1a1a1a] rounded-full overflow-hidden border border-[#333]">
                  <div
                    className="h-full bg-gradient-to-r from-purple-600 to-cyan-600 rounded-full transition-all duration-500"
                    style={{ width: `${currentProgress}%` }}
                  />
                </div>
              </div>
            )}

            {/* Stage Indicator */}
            {progress && !error && (
              <div className="bg-[#1a1a1a] rounded-lg p-4 border border-[#333]">
                <div className="flex items-center gap-3">
                  <div className="text-cyan-400">
                    {getStageIcon(progress.stage)}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-white">
                      {getStageLabel(progress.stage, progress.fileCount)}
                    </p>
                  </div>
                </div>
              </div>
            )}

            {/* File & Chunk Count */}
            {progress && !error && (
              <div className="grid grid-cols-2 gap-3">
                <div className="bg-[#1a1a1a] rounded-lg p-3 border border-[#333]">
                  <p className="text-xs text-gray-400 mb-1">Files</p>
                  <p className="text-lg font-semibold text-white">
                    {progress.fileCount.toLocaleString()}
                  </p>
                </div>
                <div className="bg-[#1a1a1a] rounded-lg p-3 border border-[#333]">
                  <p className="text-xs text-gray-400 mb-1">Chunks</p>
                  <p className="text-lg font-semibold text-white">
                    {progress.chunkCount.toLocaleString()}
                  </p>
                </div>
              </div>
            )}

            {/* Error State */}
            {error && (
              <div className="bg-red-950/30 border border-red-800 rounded-lg p-4">
                <div className="flex items-start gap-3">
                  <AlertCircle className="text-red-500 mt-0.5 flex-shrink-0" size={18} />
                  <div>
                    <p className="text-sm font-medium text-red-400">Error</p>
                    <p className="text-xs text-red-300 mt-1">{error}</p>
                  </div>
                </div>
              </div>
            )}

            {/* Action Buttons */}
            {error && (
              <div className="flex gap-2">
                <Button
                  onClick={handleClose}
                  className="flex-1 bg-[#1a1a1a] border border-[#333] text-gray-300 hover:bg-[#222]"
                >
                  Close
                </Button>
                <Button onClick={handleRetry} className="flex-1">
                  Try Again
                </Button>
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  return null;
}

export { AddRepoModal };
