import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Plus, MessageSquare } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useState } from 'react';

interface Conversation {
  id: string;
  title: string;
  createdAt: string;
  messageCount: number;
}

export function RepoPage() {
  const { repoId } = useParams<{ repoId: string }>();
  const navigate = useNavigate();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [isCreating, setIsCreating] = useState(false);

  const handleCreateConversation = async () => {
    setIsCreating(true);
    try {
      const response = await fetch(`/api/repos/${repoId}/conversations`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ title: 'New Conversation' }),
      });

      if (!response.ok) {
        throw new Error('Failed to create conversation');
      }

      const newConversation = await response.json();
      navigate(`/repos/${repoId}/chat/${newConversation.id}`);
    } catch (error) {
      console.error('Error creating conversation:', error);
    } finally {
      setIsCreating(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0a0a0a] p-8">
      <div className="max-w-4xl mx-auto">
        {/* Header with Back Button */}
        <div className="flex items-center gap-4 mb-8">
          <button
            onClick={() => navigate('/dashboard')}
            className="p-2 hover:bg-[#222] rounded-lg transition-colors duration-150"
          >
            <ArrowLeft className="w-5 h-5 text-gray-400" />
          </button>
          <h1 className="text-3xl font-bold text-white">Repository: {repoId}</h1>
        </div>

        {/* Actions */}
        <div className="mb-8">
          <Button
            onClick={handleCreateConversation}
            disabled={isCreating}
            className="bg-purple-600 hover:bg-purple-700 text-white transition-colors duration-150"
          >
            <Plus className="w-5 h-5 mr-2" />
            {isCreating ? 'Creating...' : 'New Conversation'}
          </Button>
        </div>

        {/* Conversations List */}
        <div className="space-y-4">
          {conversations.length === 0 ? (
            <div className="text-center py-12">
              <MessageSquare className="w-12 h-12 text-gray-600 mx-auto mb-4" />
              <h2 className="text-lg font-semibold text-gray-400 mb-2">
                No conversations yet
              </h2>
              <p className="text-gray-500 mb-6">
                Start a new conversation to ask questions about this repository.
              </p>
              <Button
                onClick={handleCreateConversation}
                disabled={isCreating}
                className="bg-purple-600 hover:bg-purple-700 text-white transition-colors duration-150"
              >
                <Plus className="w-5 h-5 mr-2" />
                Start Conversation
              </Button>
            </div>
          ) : (
            conversations.map((conversation) => (
              <button
                key={conversation.id}
                onClick={() =>
                  navigate(`/repos/${repoId}/chat/${conversation.id}`)
                }
                className="w-full bg-[#111] border border-[#222] rounded-lg p-4 hover:border-purple-500 transition-colors duration-150 text-left"
              >
                <h3 className="font-semibold text-white mb-1">
                  {conversation.title}
                </h3>
                <p className="text-sm text-gray-500">
                  {conversation.messageCount} messages ·{' '}
                  {new Date(conversation.createdAt).toLocaleDateString()}
                </p>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
