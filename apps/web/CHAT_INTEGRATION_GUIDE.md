# Chat System Integration Guide

## Quick Start

### 1. Basic Usage

The chat system is integrated into the main routing. Navigate to:
```
/repos/:repoId/chat/:conversationId
```

Example:
```
/repos/my-repo/chat/conv_abc123
```

### 2. Components Overview

#### ChatPage (Main)
```tsx
import { ChatPage } from '@/pages/ChatPage';

// Auto-loaded as a lazy route in App.tsx
```

#### Message List
Renders all messages with real-time streaming:
- User messages: right-aligned, purple gradient
- Assistant messages: left-aligned with syntax highlighting
- Agent thinking: collapsible steps during streaming

#### Chat Input
Features:
- Auto-expanding textarea
- Voice input (Web Speech API)
- Character counter
- Mode selector (Chat/Onboarding/PR Review)
- Keyboard shortcuts (Enter to send, Shift+Enter for newline)

#### Citation Components
- **CitationChip**: Inline clickable reference pill
- **CitationPanel**: Right sidebar showing full code context

### 3. State Management

#### Accessing Chat State

```tsx
import { useChatStore } from '@/store/chat';

function MyComponent() {
  const { messages, isStreaming, error } = useChatStore();
  
  return (
    <div>
      {messages.length} messages
      {isStreaming && <p>Streaming...</p>}
      {error && <p>Error: {error}</p>}
    </div>
  );
}
```

#### Sending Messages

```tsx
import { useChatStore } from '@/store/chat';

function MyComponent() {
  const { sendMessage } = useChatStore();
  
  const handleSend = async () => {
    await sendMessage(conversationId, repoId, 'What does this do?');
  };
  
  return <button onClick={handleSend}>Send</button>;
}
```

### 4. SSE Backend Integration

Your backend should expose:

```
GET /api/repos/{repoId}/conversations/{conversationId}/messages/stream?message={text}
```

Returns Server-Sent Events:

```javascript
app.get('/api/repos/:repoId/conversations/:conversationId/messages/stream', (req, res) => {
  const { message } = req.query;
  
  res.setHeader('Content-Type', 'text/event-stream');
  res.setHeader('Cache-Control', 'no-cache');
  res.setHeader('Connection', 'keep-alive');
  
  // Stream tokens
  res.write('data: ' + JSON.stringify({
    type: 'token',
    data: ' Hello'
  }) + '\n\n');
  
  // Agent steps
  res.write('data: ' + JSON.stringify({
    type: 'agent_step',
    data: { agent: 'planner', status: 'started' }
  }) + '\n\n');
  
  res.write('data: ' + JSON.stringify({
    type: 'agent_step',
    data: { agent: 'planner', status: 'completed' }
  }) + '\n\n');
  
  // Final response
  res.write('data: ' + JSON.stringify({
    type: 'done',
    data: {
      citations: [{
        chunk_id: 'src/utils:1:20',
        file_path: 'src/utils/helpers.ts',
        start_line: 1,
        end_line: 20,
        quote: 'export function...'
      }],
      confidence: 0.92,
      langfuse_trace_url: 'https://langfuse.com/trace/abc123'
    }
  }) + '\n\n');
  
  res.end();
});
```

### 5. Citation Format

In assistant messages, reference code like this:

```markdown
The [utils.ts:42-58] function handles validation.

Here's the implementation [helpers.py:10]:
```

The system automatically:
1. Detects `[file.ext:line]` and `[file.ext:start-end]` patterns
2. Converts them to clickable CitationChip components
3. Allows users to view full code in citation panel

Supported file extensions:
- Python: `.py`
- TypeScript: `.ts`, `.tsx`
- JavaScript: `.js`, `.jsx`
- Java: `.java`
- Go: `.go`
- Ruby: `.rb`
- Rust: `.rs`

### 6. Markdown Features

Assistant messages support full markdown:

```markdown
# Heading

**Bold** and *italic* text

- List item 1
- List item 2

1. Numbered
2. Items

> Blockquote

[Link](https://example.com)

\`\`\`python
def hello():
    print("world")
\`\`\`

\`inline code\`
```

### 7. Voice Input

Requires modern browser with Web Speech API:

1. Click microphone button in chat input
2. Speak your question
3. Recognized text appends to input
4. Send normally

Supported browsers:
- Chrome/Edge: Full support
- Firefox: Requires extension
- Safari: Supported
- Mobile: iOS Safari 15+, Chrome Mobile

### 8. Types Reference

```typescript
import type { 
  Message,
  Citation, 
  AgentStep,
  ChatMode 
} from '@/types/chat';

// Message example
const msg: Message = {
  id: 'msg_123',
  role: 'assistant',
  content: 'Here is the code [file.ts:1-10]',
  citations: [{
    chunk_id: 'file:1:10',
    file_path: 'file.ts',
    start_line: 1,
    end_line: 10,
    quote: 'export function...'
  }],
  confidence: 0.95,
  langfuse_trace_url: 'https://...',
  timestamp: new Date()
};
```

## Advanced Usage

### Custom Markdown Rendering

Modify MessageList.tsx `ReactMarkdown` components prop:

```tsx
<ReactMarkdown
  components={{
    code({ inline, className, children }) {
      // Custom code rendering
    },
    p({ children }) {
      // Custom paragraph
    }
  }}
>
  {content}
</ReactMarkdown>
```

### Agent Icons/Labels

Edit AgentThoughts.tsx to customize:

```tsx
const agentIcons: Record<string, string> = {
  custom_agent: '🎯',
};

const agentLabels: Record<string, string> = {
  custom_agent: 'My Custom Agent',
};
```

### Syntax Highlighting Theme

Modify the style object in MessageList.tsx:

```tsx
style={{
  'hljs': { background: '#1a1a1a', color: '#e0e0e0' },
  'hljs-attr': { color: '#7c3aed' },
  // ... more rules
}}
```

### Citation Regex

To support more file types, edit MessageList.tsx:

```tsx
const citationRegex = /\[([^\[\]]+\.(?:py|ts|tsx|js|jsx|java|go|rb|rs|cpp|c))[:\s]+(\d+)(?:-(\d+))?\]/g;
```

### Custom Chat Modes

1. Add to ChatMode type:
```typescript
type ChatMode = 'chat' | 'onboard' | 'pr_review' | 'custom';
```

2. Add button to ChatPage:
```tsx
const modes = [
  // ...
  { id: 'custom', label: 'Custom' }
];
```

3. Handle in backend based on mode query param

## Debugging

### Enable Event Logging

Add to chat.ts sendMessage:

```typescript
eventSource.addEventListener('message', (event) => {
  console.log('SSE Event:', event.data);
  // ... existing code
});
```

### Test SSE Locally

```bash
# Terminal 1: Start backend
python -m http.server --cgi 8000

# Terminal 2: Test with curl
curl -N http://localhost:8000/api/repos/test/conversations/test/messages/stream?message=hello
```

### Browser DevTools

1. Network tab: Look for EventSource connections
2. Console: Check for parsing errors
3. React DevTools: Inspect Zustand store state
4. Application: Check for stored citations

## Performance Tips

1. **Lazy Load**: ChatPage is lazy-loaded by default
2. **Memoize**: Wrap components in React.memo if needed
3. **Debounce**: Throttle rapid state updates
4. **Code Split**: Keep components separate for better treeshaking
5. **Stream Efficiently**: Backend should batch token events

## Common Issues

### Citations Not Clickable
- Check citation format: `[file.ext:line]` or `[file.ext:start-end]`
- Verify file extension in supported list
- Check regex in extractCitations function

### Voice Input Not Working
- Requires HTTPS in production
- Check browser support
- Verify `navigator.mediaDevices` is available
- Try in incognito mode

### SSE Connection Closes
- Check backend is sending proper event format
- Verify Content-Type header: `text/event-stream`
- Check for CORS issues
- Look for network timeouts

### Syntax Highlighting Not Working
- Verify language name matches Prism.js support
- Check Prism styles are imported
- Inspect element to see actual code content

## Troubleshooting Checklist

- [ ] Backend SSE endpoint exists and returns proper format
- [ ] Message format includes valid `[file:line]` citations
- [ ] File extensions are in supported list
- [ ] Prism.js language is valid
- [ ] EventSource connection opens in Network tab
- [ ] Zustand store updates in React DevTools
- [ ] Components render without TypeScript errors
- [ ] Styling applies correctly (colors, fonts, spacing)

## API Contract

### Request
```
GET /api/repos/{repoId}/conversations/{conversationId}/messages/stream?message=<text>
```

### Response (SSE)
Each event is a JSON object followed by `\n\n`:

```json
{
  "type": "token" | "agent_step" | "done" | "error",
  "data": string | object
}
```

### Event Types

| Type | Data | Purpose |
|------|------|---------|
| `token` | string | Append to response |
| `agent_step` | {agent, status} | Update thinking |
| `done` | {citations, confidence, langfuse_trace_url} | Finalize |
| `error` | {message} | Error occurred |

## Future Extensions

- [ ] Image support in messages
- [ ] File upload for context
- [ ] Multi-file diffs
- [ ] Graph visualization of code references
- [ ] Real-time collaboration
- [ ] Conversation threading
- [ ] Code execution in browser (playground)
- [ ] Message editing/regeneration
- [ ] Custom system prompts
