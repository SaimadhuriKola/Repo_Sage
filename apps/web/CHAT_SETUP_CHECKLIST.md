# Chat System Setup Checklist

## Pre-Flight Checks ✅

### Dependencies
- [ ] Run `pnpm install` from workspace root
- [ ] Verify react-markdown installed
- [ ] Verify react-syntax-highlighter installed
- [ ] TypeScript types resolve without errors

### Files Created
- [ ] `src/types/chat.ts` - Type definitions
- [ ] `src/store/chat.ts` - State management
- [ ] `src/pages/ChatPage.tsx` - Main layout
- [ ] `src/components/chat/MessageList.tsx` - Message rendering
- [ ] `src/components/chat/ChatInput.tsx` - Input component
- [ ] `src/components/chat/CitationChip.tsx` - Citation UI
- [ ] `src/components/chat/CitationPanel.tsx` - Citation details
- [ ] `src/components/chat/AgentThoughts.tsx` - Agent tracking
- [ ] `src/components/chat/index.ts` - Exports
- [ ] `CHAT_ARCHITECTURE.md` - System design
- [ ] `CHAT_INTEGRATION_GUIDE.md` - Integration guide

### Backend Requirements
- [ ] Implement `/api/repos/{repoId}/conversations/{conversationId}/messages/stream` endpoint
- [ ] Endpoint accepts `message` query parameter
- [ ] Returns Server-Sent Events (text/event-stream)
- [ ] Sends events in format: `data: {type, data}\n\n`

### TypeScript Compilation
```bash
cd apps/web
pnpm typecheck
```
Should pass with no errors.

### Development Server
```bash
pnpm dev
```
Should start on http://localhost:5173

## Feature Validation

### Real-Time Streaming
- [ ] Chat input sends message
- [ ] SSE connection opens in Network tab
- [ ] Tokens stream and append to message
- [ ] Agent steps appear in "Agent Thoughts"
- [ ] Message finalizes when "done" event received

### Citation System
- [ ] Citations in format `[file.py:42]` are detected
- [ ] CitationChip components render inline
- [ ] Clicking citation opens right panel
- [ ] Code shown with syntax highlighting
- [ ] Line numbers and hover tooltips work

### Voice Input
- [ ] Microphone button visible in input
- [ ] Click starts recording (in supported browser)
- [ ] Recognized text appends to textarea
- [ ] Send works with voice input

### Mode Selector
- [ ] Three mode buttons visible (Chat, Onboarding, PR Review)
- [ ] Active mode highlighted in purple
- [ ] Mode selection works

### UI/UX
- [ ] Messages auto-scroll to bottom
- [ ] User messages right-aligned, purple
- [ ] Assistant messages left-aligned, dark
- [ ] Text wraps properly on mobile
- [ ] Responsive sidebar (hidden on mobile)
- [ ] Citation panel only shown when selected

## Optional: Testing Backend Compatibility

Create test endpoint in your backend:

```python
# Python Flask example
@app.route('/api/repos/<repo_id>/conversations/<conv_id>/messages/stream')
def stream_messages(repo_id, conv_id):
    message = request.args.get('message')
    
    def generate():
        yield f'data: {{"type": "token", "data": " Hello"}}\n\n'
        yield f'data: {{"type": "agent_step", "data": {{"agent": "planner", "status": "started"}}}}\n\n'
        yield f'data: {{"type": "agent_step", "data": {{"agent": "planner", "status": "completed"}}}}\n\n'
        yield f'data: {{"type": "done", "data": {{"citations": [], "confidence": 0.9}}}}\n\n'
    
    return Response(generate(), mimetype='text/event-stream')
```

Test with curl:
```bash
curl -N http://localhost:8000/api/repos/test/conversations/test/messages/stream?message=hello
```

## Debugging Tips

### Check Network Events
1. Open DevTools → Network tab
2. Send a chat message
3. Look for EventSource connection
4. Click to see individual events
5. Verify event format is correct

### Inspect React State
1. Install React DevTools extension
2. Go to Components tab
3. Find ChatPage component
4. Click on `useChatStore` in the hooks
5. Observe messages, isStreaming, error state

### Enable Console Logging
Add to `store/chat.ts` in the message handler:
```typescript
console.log('SSE Event:', parsed);
```

### Check TypeScript
```bash
pnpm typecheck
# Should show any type errors
```

## Performance Monitoring

### Lighthouse
```bash
pnpm build
# Test with Lighthouse CI
```

### Bundle Size
```bash
# Check bundle includes react-markdown and syntax-highlighter
npm install -g npm-bundle-size
npm-bundle-size apps/web/dist
```

### Runtime Performance
1. DevTools → Performance tab
2. Record user interaction
3. Check for jank or long tasks
4. Verify React re-renders are minimal

## Common Issues & Fixes

### Issue: "Module not found: react-markdown"
**Fix:** Run `pnpm install` and ensure package.json has the dependency

### Issue: Citations not parsing
**Fix:** Check citation format `[file.ext:line]` or `[file.ext:start-end]`
Check supported extensions in MessageList.tsx regex

### Issue: SSE connection fails
**Fix:** 
- Backend must return `Content-Type: text/event-stream`
- Events must be newline-delimited JSON: `data: {...}\n\n`
- Check CORS headers if cross-origin

### Issue: Voice input doesn't work
**Fix:**
- Requires HTTPS in production
- Not supported in Firefox (needs extension)
- Try in Chrome or Safari
- Check microphone permissions

### Issue: Syntax highlighting not working
**Fix:**
- Verify language name is Prism.js compatible
- Check Prism styles are imported
- Inspect HTML to see actual code content

## Production Deployment

Before deploying:

1. [ ] Run full test suite
2. [ ] Check TypeScript compilation
3. [ ] Test with production backend
4. [ ] Verify all SSE events format
5. [ ] Test on production browsers
6. [ ] Check Web Speech API fallback
7. [ ] Verify error handling
8. [ ] Test on mobile devices
9. [ ] Check accessibility with screen reader
10. [ ] Monitor real-time performance

## Monitoring & Logging

### Recommended Setup
- Sentry for error tracking
- LogRocket for session replay
- Amplitude for usage analytics
- Langfuse for LLM tracing (already integrated via langfuse_trace_url)

### Key Metrics to Track
- Average message response time
- Citation accuracy rate
- Voice input success rate
- Error frequency by type
- User mode preferences
- Mobile vs desktop usage

## Support & Documentation

### For Users
- Send a message to get started
- Click citations to see code context
- Use voice for hands-free input
- Select mode for different behaviors

### For Developers
- See CHAT_ARCHITECTURE.md for system design
- See CHAT_INTEGRATION_GUIDE.md for implementation details
- Check types in src/types/chat.ts
- Review store in src/store/chat.ts

## Success Criteria ✅

The chat system is working correctly when:

1. ✅ User can type and send messages
2. ✅ Response streams in real-time via SSE
3. ✅ Agent steps show as they happen
4. ✅ Citations appear as inline chips
5. ✅ Clicking citations shows code panel
6. ✅ Code is properly syntax highlighted
7. ✅ Voice input appends recognized text
8. ✅ Mode selector changes active mode
9. ✅ Trace button links to Langfuse
10. ✅ No console errors or warnings

## Next Steps

Once chat is working:

1. Implement file tree sidebar (left panel)
2. Add conversation history browser
3. Implement symbol graph visualization
4. Add code execution/playground
5. Support Mermaid diagram rendering
6. Add conversation sharing
7. Implement message editing

---

**Build Date:** May 31, 2026  
**System:** RepoSage Chat with Real-Time SSE Streaming  
**Status:** Ready for Integration ✅
