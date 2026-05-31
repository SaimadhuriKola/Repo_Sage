# RepoSage Chat System Architecture

## Overview

The chat system provides real-time streaming conversations with AI agents analyzing code repositories. It uses Server-Sent Events (SSE) for real-time updates and displays agent thinking processes, code citations, and syntax-highlighted references.

## File Structure

```
src/
├── types/
│   └── chat.ts                    # Chat type definitions
├── store/
│   └── chat.ts                    # Zustand chat state management
├── pages/
│   └── ChatPage.tsx               # Main chat page layout
└── components/chat/
    ├── MessageList.tsx            # Message rendering with markdown & syntax highlighting
    ├── ChatInput.tsx              # Input textarea with voice support
    ├── CitationChip.tsx           # Inline citation pill component
    ├── CitationPanel.tsx          # Right sidebar citation details
    ├── AgentThoughts.tsx          # Collapsible agent step tracker
    └── index.ts                   # Component exports
```

## Type Definitions (types/chat.ts)

### Citation
References to code snippets in the repository:
```typescript
interface Citation {
  chunk_id: string;         // Unique identifier
  file_path: string;        // Path to file (e.g., "src/utils/helpers.ts")
  start_line: number;       // Starting line number
  end_line: number;         // Ending line number
  quote: string;            // Actual code snippet
}
```

### Message
Represents a single chat message:
```typescript
interface Message {
  id: string;                           // Unique ID (e.g., "msg_1234567890")
  role: 'user' | 'assistant';           // Message sender
  content: string;                      // Markdown content with citations
  citations: Citation[];                // Referenced code snippets
  confidence?: number;                  // AI confidence (0-1)
  langfuse_trace_url?: string;          // Link to debug trace
  timestamp: Date;                      // When message was created
}
```

### AgentStep
Tracks AI agent execution progress:
```typescript
interface AgentStep {
  agent: string;                        // Agent name (planner, retriever, etc.)
  status: 'started' | 'completed';      // Execution state
  timestamp: Date;                      // When step occurred
}
```

### ChatMode
```typescript
type ChatMode = 'chat' | 'onboard' | 'pr_review';
```

## State Management (store/chat.ts)

Zustand store managing chat state and SSE connection:

### State
```typescript
messages: Message[]                  // All messages in conversation
currentAgentSteps: AgentStep[]       // Active agent execution steps
isStreaming: boolean                 // Whether response is streaming
error: string | null                 // Error message if any
currentStreamingContent: string      // Partial response being built
currentStreamingCitations: Citation[]// Citations from current response
currentStreamingConfidence?: number  // AI confidence for current response
currentStreamingLangfuseUrl?: string // Debug trace URL
```

### Actions

#### sendMessage(conversationId, repoId, text)
Opens SSE connection and handles streaming events:

1. Creates user message and adds to state
2. Opens EventSource to `/api/repos/{repoId}/conversations/{conversationId}/messages/stream`
3. Listens for SSE events:
   - `token`: Appends text to streaming content
   - `agent_step`: Updates agent execution steps
   - `done`: Finalizes message, adds citations & metadata, closes connection
   - `error`: Sets error state

#### clearError()
Clears error message

#### clearMessages()
Resets conversation

## Components

### ChatPage (pages/ChatPage.tsx)

Main layout with 3-column responsive design:

**Desktop Layout:**
- Left: File tree/graph sidebar (280px, hidden on mobile)
- Center: Message list + input
- Right: Citation panel (320px, shown when citation selected)

**Features:**
- Mode selector (Chat / Onboarding / PR Review)
- "View Trace" button (opens Langfuse URL)
- Responsive: hides sidebars on mobile, stacks vertically

### MessageList (components/chat/MessageList.tsx)

Renders conversation messages with advanced formatting:

**Features:**
- Auto-scroll to bottom on new messages
- User messages: right-aligned, purple gradient
- Assistant messages: left-aligned, dark surface

**Content Rendering:**
- Markdown parsing via react-markdown
- Syntax highlighting: Prism.js with dark theme
- Inline code blocks (cyan text on dark background)
- Embedded citations parsed from `[file.py:42-58]` pattern
- Code blocks automatically highlighted based on language detection

**Streaming UI:**
- Shows "Agent Thoughts" collapsible section during streaming
- Renders partial content as it arrives
- Displays agent execution steps with icons

**Citation Parsing:**
- Regex: `\[([^\[\]]+\.(?:py|ts|tsx|js|jsx|java|go|rb|rs))[:\s]+(\d+)(?:-(\d+))?\]`
- Matches: `[filename.ext:startLine-endLine]` or `[filename.ext:line]`
- Converts to clickable CitationChip components

### ChatInput (components/chat/ChatInput.tsx)

Input area with advanced features:

**Features:**
- Auto-expanding textarea (max 6 rows / 144px)
- Send button (disabled while streaming)
- Character counter (max 2000)
- Voice input button (Web Speech API)
- Mode indicator pills (Chat / Onboarding / PR Review)

**Keyboard Shortcuts:**
- Enter: Send message
- Shift+Enter: New line

**Voice Input:**
- Uses Web Speech API (`webkitSpeechRecognition`)
- Appends recognized text to input
- Visual feedback (red pulse while recording)
- Graceful fallback if not supported

### CitationChip (components/chat/CitationChip.tsx)

Inline citation indicator:

**Design:**
- Purple-to-cyan gradient pill
- Shows file name and line number (e.g., "📎 helpers.ts:42")
- Hover tooltip shows quote preview (first 80 chars)
- Click fires `onCitationClick` callback

### CitationPanel (components/chat/CitationPanel.tsx)

Right sidebar showing full citation details:

**Sections:**
1. Header: File path, line range, close button
2. Code block: Syntax-highlighted code with line numbers
   - Highlighted lines scrolled into view
   - Language auto-detected from file extension
   - Prism.js with custom dark theme
3. Footer: "View in Graph" button

**Syntax Theme:**
```
Background: #1a1a1a (near-black)
Text: #e0e0e0
Keywords: #7c3aed (purple)
Strings: #06b6d4 (cyan)
Numbers: #a3e635 (lime)
Comments: #6b7280 (gray)
```

### AgentThoughts (components/chat/AgentThoughts.tsx)

Collapsible section showing AI agent execution:

**Features:**
- Expandable/collapsible header
- Lists each agent step with icon and status
- Updates as events stream in

**Agent Emojis:**
```
🔍 Planner       - Decomposing user question
📚 Retriever     - Searching code chunks
🔗 CodeWalker    - Following symbol references
✍️  Synthesizer   - Writing final answer
```

## SSE Event Protocol

Backend sends JSON-serialized events with type field:

### token
```json
{
  "type": "token",
  "data": " streaming"
}
```
Appends string to current response content.

### agent_step
```json
{
  "type": "agent_step",
  "data": {
    "agent": "retriever",
    "status": "started"
  }
}
```
Updates agent execution state. `status` is `"started"` or `"completed"`.

### done
```json
{
  "type": "done",
  "data": {
    "citations": [
      {
        "chunk_id": "src/utils:1:20",
        "file_path": "src/utils/helpers.ts",
        "start_line": 1,
        "end_line": 20,
        "quote": "export function..."
      }
    ],
    "confidence": 0.92,
    "langfuse_trace_url": "https://langfuse.com/trace/abc123"
  }
}
```
Finalizes response. Creates Message object and closes EventSource.

### error
```json
{
  "type": "error",
  "data": {
    "message": "Failed to retrieve code context"
  }
}
```
Sets error state and closes connection.

## API Integration

### Streaming Endpoint
```
GET /api/repos/{repoId}/conversations/{conversationId}/messages/stream?message={text}
```

**Returns:** Server-Sent Events stream

**Protocol:**
1. Client sends message in query param
2. Server returns `Content-Type: text/event-stream`
3. Server sends events as JSON objects (newline-delimited)
4. Client parses each event and updates state
5. Stream ends with `done` event

### Implementation Notes
- EventSource handles reconnection automatically
- All updates are reactive via Zustand
- UI re-renders as content arrives
- State persists across navigation (until cleared)

## Styling

### Colors
- Background: `#0a0a0a` (near-black)
- Surface: `#111` (dark gray)
- Borders: `#222` (lighter gray)
- Primary: `#7c3aed` (purple)
- Accent: `#06b6d4` (cyan)

### Transitions
- All interactive elements: 150ms smooth transition
- Font: Inter (from Google Fonts)

## Accessibility

- Semantic HTML5 elements
- ARIA labels where needed
- Keyboard navigation (Tab, Enter, Shift+Enter)
- Focus styles on all interactive elements
- Color contrast >= 4.5:1 for text

## Performance

- **Lazy Loading:** ChatPage is lazy-loaded in App.tsx
- **Code Splitting:** Components imported separately
- **Re-renders:** Zustand store minimizes re-renders with selective subscriptions
- **Streaming:** Incremental updates prevent blocking
- **Syntax Highlighting:** Prism.js cached by language

## Browser Support

- Chrome/Edge: Latest 2 versions
- Firefox: Latest 2 versions
- Safari: Latest 2 versions
- Mobile: iOS Safari 15+, Chrome Mobile
- Note: Web Speech API requires modern browsers (Edge, Chrome, Safari)

## Development

### Adding a New Agent Icon
Edit `agentIcons` object in AgentThoughts.tsx:
```typescript
const agentIcons: Record<string, string> = {
  my_agent: '🚀',
};
```

### Adding a New Chat Mode
1. Add to `ChatMode` type in types/chat.ts
2. Add entry to `modes` array in ChatPage.tsx
3. Update backend to handle new mode

### Testing SSE Locally
Create a test endpoint that sends events:
```javascript
app.get('/api/test-sse', (req, res) => {
  res.setHeader('Content-Type', 'text/event-stream');
  res.write('data: {"type":"token","data":" hello"}\n\n');
  res.write('data: {"type":"agent_step","data":{"agent":"planner","status":"completed"}}\n\n');
  res.write('data: {"type":"done","data":{"citations":[],"confidence":0.95}}\n\n');
  res.end();
});
```

## Known Limitations

1. **No Mermaid Support:** Mentioned in spec but requires additional lib
2. **Limited Voice:** Web Speech API not supported in all browsers
3. **No File Tree:** Left sidebar placeholder (future feature)
4. **Citation Limit:** Parsing limited to 80 char preview
5. **No Conversation List:** Each chat is independent (future feature)

## Future Enhancements

- [ ] Mermaid diagram rendering for code architecture
- [ ] Copy message/code buttons
- [ ] Share conversation links
- [ ] Conversation history sidebar
- [ ] Advanced search in citations
- [ ] Symbol graph visualization
- [ ] Ability to edit and re-send messages
- [ ] Export conversation as markdown/PDF
