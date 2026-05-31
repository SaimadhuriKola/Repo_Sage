# RepoSage Web App

A modern React + TypeScript web application for analyzing and chatting with GitHub repositories using AI.

## Tech Stack

- **React 18** - UI library
- **Vite** - Build tool & dev server
- **TypeScript** - Type-safe development
- **TailwindCSS** - Utility-first styling
- **shadcn/ui** - Component library
- **Zustand** - State management
- **React Router v6** - Client-side routing
- **Supabase** - Backend & authentication
- **Lucide React** - Icon library

## Project Structure

```
src/
├── components/
│   ├── auth/
│   │   └── LoginPage.tsx          # GitHub OAuth login
│   ├── layout/
│   │   └── AppShell.tsx           # Main layout with sidebar
│   └── ui/                        # shadcn/ui components
├── lib/
│   └── supabase.ts                # Supabase client
├── pages/
│   ├── DashboardPage.tsx          # Repository listing & management
│   ├── ChatPage.tsx               # Chat interface
│   ├── RepoPage.tsx               # Repository conversations
│   └── SettingsPage.tsx           # User settings
├── store/
│   └── auth.ts                    # Zustand auth store
├── App.tsx                        # Routes & auth initialization
└── main.tsx                       # Entry point
```

## Setup

### Prerequisites

- Node.js 16+ (or use nvm)
- pnpm (or npm/yarn)

### Environment Variables

Copy `.env.example` to `.env.local`:

```bash
cp .env.example .env.local
```

Fill in your Supabase credentials:

```
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your_anon_key_here
```

### Installation

```bash
# From workspace root
pnpm install

# From apps/web directory
cd apps/web
pnpm install
```

### Development

```bash
# From apps/web
pnpm dev
```

Opens at `http://localhost:5173`

### Build

```bash
pnpm build
```

Outputs to `dist/`

## Features

### Authentication
- GitHub OAuth integration via Supabase
- Automatic session management with Zustand
- Protected routes with auth state checking

### Dashboard
- Browse indexed repositories
- Add new repositories via GitHub URL
- Quick access to conversations

### Chat Interface
- Ask questions about repository code
- View AI-generated responses with code context
- Save conversation history

### Settings
- Manage profile information
- Configure preferences
- Account management

## Component Architecture

### AppShell
Main layout wrapper with:
- Collapsible sidebar (240px expanded, 56px collapsed)
- Top navigation bar with search & user menu
- Mobile-responsive hamburger menu
- Main content area

### Protected Routes
Auth state automatically redirects:
- Unauthenticated users → `/login`
- Authenticated users → `/dashboard`
- Root path `/` → redirects based on auth state

### State Management
**Zustand Store** (`store/auth.ts`):
- `user` - Current authenticated user
- `session` - Supabase session
- `loading` - Auth initialization state
- Actions: `signInWithGitHub()`, `signOut()`, `initialize()`

## Design System

### Colors (Dark Mode)
- **Background**: `#0a0a0a` (near-black)
- **Surface**: `#111` (dark gray)
- **Border**: `#222` (lighter gray)
- **Primary**: `#7c3aed` (purple)
- **Accent**: `#06b6d4` (cyan)

### Typography
- **Font**: Inter (loaded from Google Fonts)
- **Weights**: 400, 500, 600, 700, 800

### Spacing & Transitions
- Smooth 150ms transitions on interactive elements
- 4px base unit spacing
- Consistent rounded corners (8px)

## API Integration

### Endpoints

The app proxies API calls to a backend server (default: `http://localhost:8000`):

```
GET    /api/repos              - List repositories
POST   /api/repos              - Add repository
GET    /api/repos/:repoId      - Get repository details
GET    /api/repos/:repoId/conversations
POST   /api/repos/:repoId/conversations
POST   /api/repos/:repoId/chat/:conversationId/messages
```

Configure API URL in `.env`:

```
VITE_API_URL=http://localhost:8000
```

## Performance

- **Code Splitting**: Lazy-loaded pages (Dashboard, Chat, Settings)
- **Full-Screen Loader**: Shows during auth initialization
- **Optimized Images**: SVG inline icons
- **Tree Shaking**: Unused code removed during build

## TypeScript

Strict mode enabled:
- No `any` types
- All types explicitly defined
- Full type safety across components

## Mobile Responsive

- Desktop: Full sidebar + content
- Tablet: Collapsible sidebar
- Mobile: Hamburger menu overlay

## Browser Support

- Chrome/Edge: Latest 2 versions
- Firefox: Latest 2 versions
- Safari: Latest 2 versions
- Mobile browsers: iOS Safari, Chrome Mobile

## Development Tips

### Adding a New Page

1. Create file in `src/pages/PageName.tsx`
2. Export as named export
3. Add lazy import in `App.tsx`
4. Add route in Routes config

### Adding a UI Component

1. Create in `src/components/ui/component-name.tsx`
2. Export from `src/components/ui/index.ts`
3. Use with `import { Component } from '@/components/ui'`

### Debugging

- Enable React DevTools extension
- Use Redux DevTools for Zustand inspection
- Check Network tab for API calls
- Console for Supabase auth events

## Troubleshooting

### Supabase Connection Issues
- Verify environment variables are set
- Check Supabase project is active
- Review browser console for CORS errors

### Route Not Working
- Verify route path in App.tsx
- Check protected route wrapper
- Ensure component is exported correctly

### Styling Issues
- Clear Tailwind cache: `pnpm clean`
- Rebuild: `pnpm build`
- Check class names are spelled correctly

## Production Deployment

1. Set production environment variables
2. Run `pnpm build`
3. Deploy `dist/` folder to hosting
4. Configure CORS in Supabase
5. Update redirect URLs in GitHub OAuth app

## License

MIT
