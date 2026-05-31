import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '../../store/auth';
import { Button } from '@/components/ui/button';
import { Github } from 'lucide-react';

export function LoginPage() {
  const navigate = useNavigate();
  const { user, loading, signInWithGitHub } = useAuthStore();

  useEffect(() => {
    if (!loading && user) {
      navigate('/dashboard');
    }
  }, [user, loading, navigate]);

  const handleSignIn = async () => {
    await signInWithGitHub();
  };

  return (
    <div className="min-h-screen bg-[#0a0a0a] flex items-center justify-center px-4">
      <div className="w-full max-w-md">
        {/* Logo and Header */}
        <div className="text-center mb-12">
          {/* RepoSage Logo: Two Connected Nodes */}
          <svg
            className="w-16 h-16 mx-auto mb-6"
            viewBox="0 0 64 64"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            {/* Left Node */}
            <circle cx="20" cy="20" r="8" fill="#7c3aed" />
            {/* Right Node */}
            <circle cx="44" cy="44" r="8" fill="#06b6d4" />
            {/* Connection Line */}
            <line
              x1="26"
              y1="26"
              x2="38"
              y2="38"
              stroke="#7c3aed"
              strokeWidth="2"
              strokeDasharray="4"
              opacity="0.6"
            />
            {/* Center Glow */}
            <circle cx="32" cy="32" r="2" fill="#06b6d4" />
          </svg>

          <h1 className="text-4xl font-bold text-white mb-2">RepoSage</h1>
          <p className="text-lg text-gray-400">Talk to any codebase</p>
        </div>

        {/* Sign In Button */}
        <div className="space-y-4">
          <Button
            onClick={handleSignIn}
            disabled={loading}
            className="w-full h-12 text-base font-semibold bg-gradient-to-r from-purple-600 to-purple-700 hover:from-purple-700 hover:to-purple-800 text-white transition-all duration-150"
          >
            <Github className="w-5 h-5 mr-2" />
            {loading ? 'Signing in...' : 'Sign in with GitHub'}
          </Button>
        </div>

        {/* Footer */}
        <div className="mt-12 pt-8 border-t border-[#222] text-center">
          <div className="flex items-center justify-center gap-4 text-sm text-gray-500">
            <span>Open source</span>
            <span>·</span>
            <span>MIT</span>
            <span>·</span>
            <a
              href="https://github.com"
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-cyan-400 transition-colors duration-150"
            >
              GitHub
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
