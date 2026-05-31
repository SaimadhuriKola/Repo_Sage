import { useState } from 'react';
import { Plus, Github, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';

interface Repository {
  id: string;
  name: string;
  url: string;
  description: string;
  stars: number;
  language: string;
}

export function DashboardPage() {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [isAddRepoOpen, setIsAddRepoOpen] = useState(false);
  const [repoUrl, setRepoUrl] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleAddRepository = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      // Validate GitHub URL format
      const urlPattern =
        /^https?:\/\/github\.com\/[\w-]+\/[\w.-]+\/?$/;
      if (!urlPattern.test(repoUrl)) {
        throw new Error('Please enter a valid GitHub repository URL');
      }

      const response = await fetch('/api/repos', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ url: repoUrl }),
      });

      if (!response.ok) {
        throw new Error('Failed to add repository');
      }

      const newRepo = await response.json();
      setRepos([...repos, newRepo]);
      setRepoUrl('');
      setIsAddRepoOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0a0a0a] p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-12">
          <h1 className="text-4xl font-bold text-white">Your Repositories</h1>
          <Button
            onClick={() => setIsAddRepoOpen(true)}
            className="bg-purple-600 hover:bg-purple-700 text-white transition-colors duration-150"
          >
            <Plus className="w-5 h-5 mr-2" />
            Add Repository
          </Button>
        </div>

        {/* Repositories Grid */}
        {repos.length === 0 ? (
          // Empty State
          <div className="flex flex-col items-center justify-center py-16">
            <div className="w-24 h-24 rounded-full bg-gradient-to-br from-purple-500 to-cyan-500 opacity-20 mb-6 flex items-center justify-center">
              <Github className="w-12 h-12 text-purple-400" />
            </div>
            <h2 className="text-2xl font-semibold text-white mb-2">
              No repositories yet
            </h2>
            <p className="text-gray-400 mb-6 max-w-sm text-center">
              Paste a GitHub repository URL to get started. RepoSage will analyze
              the codebase and let you chat with it.
            </p>
            <Button
              onClick={() => setIsAddRepoOpen(true)}
              className="bg-purple-600 hover:bg-purple-700 text-white transition-colors duration-150"
            >
              <Plus className="w-5 h-5 mr-2" />
              Add Your First Repository
            </Button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {repos.map((repo) => (
              <div
                key={repo.id}
                className="bg-[#111] border border-[#222] rounded-lg p-6 hover:border-purple-500 transition-colors duration-150 group"
              >
                <div className="flex items-start justify-between mb-4">
                  <div className="flex items-center gap-3">
                    <Github className="w-6 h-6 text-purple-400" />
                    <div>
                      <h3 className="font-semibold text-white text-lg">
                        {repo.name}
                      </h3>
                      <p className="text-sm text-gray-500">{repo.language}</p>
                    </div>
                  </div>
                  <a
                    href={repo.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="p-2 hover:bg-[#222] rounded-lg transition-colors duration-150"
                  >
                    <ExternalLink className="w-4 h-4 text-gray-400 group-hover:text-cyan-400" />
                  </a>
                </div>

                <p className="text-sm text-gray-400 mb-4 line-clamp-2">
                  {repo.description}
                </p>

                <div className="flex items-center justify-between pt-4 border-t border-[#222]">
                  <div className="flex items-center gap-1">
                    <span className="text-sm text-gray-500">
                      ⭐ {repo.stars}
                    </span>
                  </div>
                  <Button
                    className="bg-purple-600 hover:bg-purple-700 text-white text-sm transition-colors duration-150"
                    onClick={() => {
                      // Navigate to chat page - to be implemented with React Router
                      console.log(`Open chat for ${repo.id}`);
                    }}
                  >
                    Chat
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Add Repository Modal */}
        <Dialog open={isAddRepoOpen} onOpenChange={setIsAddRepoOpen}>
          <DialogContent className="bg-[#111] border-[#222] text-white">
            <DialogHeader>
              <DialogTitle className="text-2xl">Add Repository</DialogTitle>
              <DialogDescription className="text-gray-400">
                Paste a GitHub repository URL to analyze and chat with its
                codebase.
              </DialogDescription>
            </DialogHeader>

            <form onSubmit={handleAddRepository} className="space-y-4 mt-6">
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-2">
                  GitHub Repository URL
                </label>
                <Input
                  type="url"
                  placeholder="https://github.com/owner/repo"
                  value={repoUrl}
                  onChange={(e) => setRepoUrl(e.target.value)}
                  disabled={isSubmitting}
                  className="bg-[#222] border-[#333] text-white placeholder-gray-600 focus:border-purple-500 transition-colors duration-150"
                />
              </div>

              {error && (
                <div className="p-3 bg-red-500 bg-opacity-10 border border-red-500 border-opacity-30 rounded-lg text-red-400 text-sm">
                  {error}
                </div>
              )}

              <div className="flex gap-3 justify-end">
                <Button
                  type="button"
                  onClick={() => setIsAddRepoOpen(false)}
                  disabled={isSubmitting}
                  className="bg-[#222] hover:bg-[#333] text-white transition-colors duration-150"
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  disabled={isSubmitting || !repoUrl}
                  className="bg-purple-600 hover:bg-purple-700 text-white transition-colors duration-150"
                >
                  {isSubmitting ? 'Adding...' : 'Add Repository'}
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      </div>
    </div>
  );
}
