import { useState } from 'react';
import { Save, AlertCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { useAuthStore } from '../store/auth';

export function SettingsPage() {
  const { user } = useAuthStore();
  const [displayName, setDisplayName] = useState(user?.user_metadata?.name ?? '');
  const [isSaving, setIsSaving] = useState(false);
  const [message, setMessage] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setMessage(null);

    try {
      // Placeholder for actual settings update
      await new Promise((resolve) => setTimeout(resolve, 500));
      setMessage({
        type: 'success',
        text: 'Settings saved successfully',
      });
    } catch (error) {
      setMessage({
        type: 'error',
        text: 'Failed to save settings',
      });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0a0a0a] p-8">
      <div className="max-w-2xl mx-auto">
        <h1 className="text-3xl font-bold text-white mb-8">Settings</h1>

        {/* Account Section */}
        <div className="bg-[#111] border border-[#222] rounded-lg p-6 mb-6">
          <h2 className="text-xl font-semibold text-white mb-6">Account</h2>

          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-2">
                Email
              </label>
              <Input
                type="email"
                value={user?.email ?? ''}
                disabled
                className="bg-[#222] border-[#333] text-gray-400 cursor-not-allowed"
              />
              <p className="text-xs text-gray-500 mt-1">
                Your email is managed by GitHub and cannot be changed here.
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-2">
                Display Name
              </label>
              <Input
                type="text"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="Enter your display name"
                className="bg-[#222] border-[#333] text-white placeholder-gray-600 focus:border-purple-500 transition-colors duration-150"
              />
            </div>
          </div>
        </div>

        {/* Preferences Section */}
        <div className="bg-[#111] border border-[#222] rounded-lg p-6 mb-6">
          <h2 className="text-xl font-semibold text-white mb-6">Preferences</h2>

          <div className="space-y-4">
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                defaultChecked
                className="w-4 h-4 rounded bg-[#222] border-[#333] text-purple-600"
              />
              <span className="text-gray-300">
                Email me when conversations get responses
              </span>
            </label>

            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                defaultChecked
                className="w-4 h-4 rounded bg-[#222] border-[#333] text-purple-600"
              />
              <span className="text-gray-300">
                Save conversation history
              </span>
            </label>

            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                className="w-4 h-4 rounded bg-[#222] border-[#333] text-purple-600"
              />
              <span className="text-gray-300">
                Allow sharing of anonymous analytics
              </span>
            </label>
          </div>
        </div>

        {/* Danger Zone */}
        <div className="bg-red-500 bg-opacity-5 border border-red-500 border-opacity-20 rounded-lg p-6 mb-6">
          <div className="flex items-start gap-4">
            <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
            <div>
              <h3 className="text-lg font-semibold text-red-400 mb-2">
                Danger Zone
              </h3>
              <p className="text-gray-400 mb-4">
                Deleting your account is permanent and cannot be undone. All your
                repositories and conversations will be deleted.
              </p>
              <Button className="bg-red-600 hover:bg-red-700 text-white transition-colors duration-150">
                Delete Account
              </Button>
            </div>
          </div>
        </div>

        {/* Save Button */}
        <div className="flex gap-3 justify-end">
          {message && (
            <div
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm ${
                message.type === 'success'
                  ? 'bg-green-500 bg-opacity-10 text-green-400'
                  : 'bg-red-500 bg-opacity-10 text-red-400'
              }`}
            >
              {message.text}
            </div>
          )}
          <Button
            onClick={handleSaveSettings}
            disabled={isSaving}
            className="bg-purple-600 hover:bg-purple-700 text-white transition-colors duration-150"
          >
            <Save className="w-5 h-5 mr-2" />
            {isSaving ? 'Saving...' : 'Save Settings'}
          </Button>
        </div>
      </div>
    </div>
  );
}
