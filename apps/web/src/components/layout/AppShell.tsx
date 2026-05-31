import { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuthStore } from '../../store/auth';
import {
  LayoutGrid,
  Folder,
  Settings,
  BookOpen,
  LogOut,
  User,
  Search,
  Menu,
  X,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

interface AppShellProps {
  children: React.ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, signOut } = useAuthStore();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const handleSignOut = async () => {
    await signOut();
    navigate('/login');
  };

  const navItems = [
    { label: 'Dashboard', icon: LayoutGrid, href: '/dashboard' },
    { label: 'Repositories', icon: Folder, href: '/repos' },
    { label: 'Settings', icon: Settings, href: '/settings' },
    { label: 'Documentation', icon: BookOpen, href: '/docs', external: true },
  ];

  const isActive = (href: string) => location.pathname.startsWith(href);

  return (
    <div className="h-screen bg-[#0a0a0a] text-white flex flex-col">
      {/* Top Bar */}
      <div className="h-16 bg-[#111] border-b border-[#222] flex items-center justify-between px-4">
        <div className="flex items-center gap-4">
          {/* Mobile Menu Toggle */}
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="lg:hidden p-2 hover:bg-[#222] rounded-lg transition-colors duration-150"
          >
            {mobileMenuOpen ? (
              <X className="w-5 h-5" />
            ) : (
              <Menu className="w-5 h-5" />
            )}
          </button>

          {/* Logo */}
          <h1 className="text-xl font-bold text-transparent bg-clip-text bg-gradient-to-r from-purple-400 to-cyan-400">
            RepoSage
          </h1>
        </div>

        <div className="flex items-center gap-4">
          {/* Search */}
          <div className="hidden sm:flex items-center gap-2 bg-[#222] rounded-lg px-3 py-2 text-sm text-gray-500 max-w-xs">
            <Search className="w-4 h-4" />
            <span>Search (cmd+K)</span>
          </div>

          {/* User Menu */}
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button className="w-10 h-10 rounded-full bg-gradient-to-r from-purple-500 to-cyan-500 flex items-center justify-center font-bold hover:opacity-90 transition-opacity duration-150">
                {user?.email?.[0].toUpperCase() ?? 'U'}
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56 bg-[#111] border-[#222]">
              <DropdownMenuItem className="text-gray-400 cursor-default">
                <User className="w-4 h-4 mr-2" />
                <div className="flex flex-col gap-1">
                  <span className="text-white text-sm">{user?.email}</span>
                  <span className="text-xs text-gray-500">
                    {user?.user_metadata?.name ?? 'User'}
                  </span>
                </div>
              </DropdownMenuItem>
              <DropdownMenuSeparator className="bg-[#222]" />
              <DropdownMenuItem
                onClick={() => navigate('/settings')}
                className="cursor-pointer"
              >
                <Settings className="w-4 h-4 mr-2" />
                Settings
              </DropdownMenuItem>
              <DropdownMenuSeparator className="bg-[#222]" />
              <DropdownMenuItem onClick={handleSignOut} className="cursor-pointer">
                <LogOut className="w-4 h-4 mr-2 text-red-400" />
                <span className="text-red-400">Sign out</span>
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar */}
        <div
          className={`${
            sidebarOpen ? 'w-60' : 'w-14'
          } hidden lg:flex flex-col bg-[#111] border-r border-[#222] transition-all duration-200 overflow-y-auto`}
        >
          {/* Sidebar Toggle */}
          <div className="h-16 flex items-center justify-between px-4 border-b border-[#222]">
            {sidebarOpen && (
              <span className="text-sm font-semibold text-gray-400">Menu</span>
            )}
            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="p-1.5 hover:bg-[#222] rounded-lg transition-colors duration-150"
            >
              <Menu className="w-4 h-4" />
            </button>
          </div>

          {/* Navigation Items */}
          <nav className="flex-1 px-3 py-6 space-y-2">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.href);

              if (item.external) {
                return (
                  <a
                    key={item.href}
                    href={item.href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-3 px-3 py-2 rounded-lg text-gray-400 hover:bg-[#222] hover:text-white transition-all duration-150"
                  >
                    <Icon className="w-5 h-5 flex-shrink-0" />
                    {sidebarOpen && <span className="text-sm">{item.label}</span>}
                  </a>
                );
              }

              return (
                <button
                  key={item.href}
                  onClick={() => navigate(item.href)}
                  className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-150 ${
                    active
                      ? 'bg-purple-600 text-white'
                      : 'text-gray-400 hover:bg-[#222] hover:text-white'
                  }`}
                >
                  <Icon className="w-5 h-5 flex-shrink-0" />
                  {sidebarOpen && <span className="text-sm">{item.label}</span>}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Mobile Sidebar Overlay */}
        {mobileMenuOpen && (
          <div
            className="lg:hidden fixed inset-0 bg-black bg-opacity-50 z-40"
            onClick={() => setMobileMenuOpen(false)}
          />
        )}

        {/* Mobile Sidebar */}
        {mobileMenuOpen && (
          <div className="lg:hidden absolute left-0 top-16 bottom-0 w-48 bg-[#111] border-r border-[#222] z-50 flex flex-col">
            <nav className="flex-1 px-3 py-6 space-y-2">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = isActive(item.href);

                if (item.external) {
                  return (
                    <a
                      key={item.href}
                      href={item.href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center gap-3 px-3 py-2 rounded-lg text-gray-400 hover:bg-[#222] hover:text-white transition-all duration-150"
                    >
                      <Icon className="w-5 h-5" />
                      <span className="text-sm">{item.label}</span>
                    </a>
                  );
                }

                return (
                  <button
                    key={item.href}
                    onClick={() => {
                      navigate(item.href);
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-150 ${
                      active
                        ? 'bg-purple-600 text-white'
                        : 'text-gray-400 hover:bg-[#222] hover:text-white'
                    }`}
                  >
                    <Icon className="w-5 h-5" />
                    <span className="text-sm">{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>
        )}

        {/* Main Content */}
        <main className="flex-1 overflow-auto">{children}</main>
      </div>
    </div>
  );
}
