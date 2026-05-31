import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  MoreVertical,
  Loader2,
  CheckCircle2,
  AlertCircle,
  Trash2,
} from 'lucide-react';
import toast from 'react-hot-toast';

interface LanguageStats {
  language: string;
  percentage: number;
  color: string;
}

interface RepoCardProps {
  repoId: string;
  name: string;
  owner: string;
  fileCount: number;
  chunkCount: number;
  languages: LanguageStats[];
  status: 'indexing' | 'ready' | 'error';
  onRefresh?: (repoId: string) => Promise<void>;
  onDelete?: (repoId: string) => Promise<void>;
}

const LANGUAGE_COLORS: Record<string, string> = {
  python: '#3776ab',
  typescript: '#3178c6',
  javascript: '#f7df1e',
  go: '#00add8',
  rust: '#dea584',
  java: '#f89820',
  cpp: '#00599c',
  csharp: '#239120',
  php: '#777bb4',
  ruby: '#cc342d',
  other: '#888888',
};

function RepoCard({
  repoId,
  name,
  owner,
  fileCount,
  chunkCount,
  languages,
  status,
  onRefresh,
  onDelete,
}: RepoCardProps): React.ReactElement {
  const navigate = useNavigate();
  const [showMenu, setShowMenu] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  const handleNavigate = (): void => {
    navigate(`/repos/${repoId}`);
  };

  const handleRefresh = async (e: React.MouseEvent): Promise<void> => {
    e.stopPropagation();
    if (!onRefresh) return;

    try {
      setIsRefreshing(true);
      await onRefresh(repoId);
      toast.success('Repository refresh started');
      setShowMenu(false);
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : 'Failed to refresh repository'
      );
    } finally {
      setIsRefreshing(false);
    }
  };

  const handleDelete = async (e: React.MouseEvent): Promise<void> => {
    e.stopPropagation();
    if (!onDelete) return;

    try {
      setIsDeleting(true);
      await onDelete(repoId);
      toast.success('Repository deleted');
      setShowDeleteConfirm(false);
      setShowMenu(false);
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : 'Failed to delete repository'
      );
    } finally {
      setIsDeleting(false);
    }
  };

  const avatarUrl = `https://github.com/${owner}.png?size=40`;

  return (
    <div
      onClick={handleNavigate}
      className="group relative bg-[#111] border border-[#333] rounded-lg p-4 cursor-pointer transition-all duration-300 hover:scale-105 hover:shadow-lg hover:shadow-purple-500/20 hover:border-[#444]"
    >
      {/* Header with Avatar and Menu */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-3 flex-1">
          <img
            src={avatarUrl}
            alt={owner}
            className="w-10 h-10 rounded-full ring-1 ring-[#333]"
            onError={(e) => {
              e.currentTarget.src = `https://ui-avatars.com/api/?name=${owner}&background=3b3b5e&color=fff&size=40`;
            }}
          />
          <div className="min-w-0">
            <h3 className="font-semibold text-white truncate">{name}</h3>
            <p className="text-xs text-gray-400 truncate">{owner}</p>
          </div>
        </div>

        {/* Menu Button */}
        <div className="relative">
          <button
            onClick={(e) => {
              e.stopPropagation();
              setShowMenu(!showMenu);
            }}
            className="p-1.5 hover:bg-[#1a1a1a] rounded-lg transition-colors opacity-0 group-hover:opacity-100"
          >
            <MoreVertical size={16} className="text-gray-400" />
          </button>

          {/* Dropdown Menu */}
          {showMenu && (
            <div
              onClick={(e) => e.stopPropagation()}
              className="absolute right-0 top-full mt-1 bg-[#1a1a1a] border border-[#333] rounded-lg shadow-lg z-10 min-w-max"
            >
              <button
                onClick={handleRefresh}
                disabled={isRefreshing}
                className="w-full text-left px-4 py-2 text-sm text-gray-300 hover:bg-[#222] hover:text-white transition-colors disabled:opacity-50 disabled:cursor-not-allowed first:rounded-t-lg"
              >
                {isRefreshing ? (
                  <span className="flex items-center gap-2">
                    <Loader2 size={14} className="animate-spin" />
                    Refreshing...
                  </span>
                ) : (
                  'Refresh'
                )}
              </button>
              <button
                onClick={() => setShowDeleteConfirm(true)}
                className="w-full text-left px-4 py-2 text-sm text-red-400 hover:bg-red-950/30 transition-colors last:rounded-b-lg"
              >
                Delete
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Language Breakdown Bar */}
      {languages.length > 0 && (
        <div className="mb-4 space-y-1.5">
          <p className="text-xs text-gray-500">Languages</p>
          <div className="flex h-2 rounded-full overflow-hidden bg-[#1a1a1a] border border-[#333]">
            {languages.map((lang, idx) => (
              <div
                key={idx}
                style={{
                  width: `${lang.percentage}%`,
                  backgroundColor: lang.color,
                }}
                className="transition-all hover:opacity-80"
                title={`${lang.language}: ${lang.percentage.toFixed(1)}%`}
              />
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            {languages.slice(0, 3).map((lang, idx) => (
              <span
                key={idx}
                className="text-xs text-gray-400 bg-[#1a1a1a] px-2 py-1 rounded"
              >
                <span
                  className="inline-block w-2 h-2 rounded-full mr-1"
                  style={{ backgroundColor: lang.color }}
                />
                {lang.language}
              </span>
            ))}
            {languages.length > 3 && (
              <span className="text-xs text-gray-400 bg-[#1a1a1a] px-2 py-1 rounded">
                +{languages.length - 3} more
              </span>
            )}
          </div>
        </div>
      )}

      {/* Stats Chips */}
      <div className="mb-4 flex gap-2">
        <div className="flex-1 bg-[#1a1a1a] border border-[#333] rounded-lg px-3 py-2 text-xs">
          <p className="text-gray-400 truncate">
            {chunkCount.toLocaleString()} chunks
          </p>
        </div>
        <div className="flex-1 bg-[#1a1a1a] border border-[#333] rounded-lg px-3 py-2 text-xs">
          <p className="text-gray-400 truncate">
            {fileCount.toLocaleString()} files
          </p>
        </div>
      </div>

      {/* Status Badge */}
      <div className="flex items-center gap-2">
        {status === 'indexing' && (
          <>
            <Loader2 size={16} className="text-yellow-500 animate-spin" />
            <span className="text-xs text-yellow-400">Indexing...</span>
          </>
        )}
        {status === 'ready' && (
          <>
            <CheckCircle2 size={16} className="text-green-500" />
            <span className="text-xs text-green-400">Ready</span>
          </>
        )}
        {status === 'error' && (
          <>
            <AlertCircle size={16} className="text-red-500" />
            <span className="text-xs text-red-400">Error</span>
          </>
        )}
      </div>

      {/* Delete Confirmation Dialog */}
      {showDeleteConfirm && (
        <div
          className="fixed inset-0 bg-black/50 flex items-center justify-center z-50"
          onClick={(e) => {
            e.stopPropagation();
            setShowDeleteConfirm(false);
          }}
        >
          <div
            className="bg-[#111] border border-[#333] rounded-lg p-6 max-w-sm shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <h3 className="text-lg font-semibold text-white mb-2">
              Delete Repository?
            </h3>
            <p className="text-sm text-gray-400 mb-6">
              Are you sure you want to delete <strong>{name}</strong>? This action
              cannot be undone.
            </p>
            <div className="flex gap-2">
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setShowDeleteConfirm(false);
                }}
                className="flex-1 px-4 py-2 rounded-lg border border-[#333] text-gray-300 hover:bg-[#1a1a1a] transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleDelete}
                disabled={isDeleting}
                className="flex-1 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
              >
                {isDeleting ? (
                  <>
                    <Loader2 size={14} className="animate-spin" />
                    Deleting...
                  </>
                ) : (
                  <>
                    <Trash2 size={14} />
                    Delete
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export { RepoCard };
