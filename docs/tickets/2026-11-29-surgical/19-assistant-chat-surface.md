# 035-19: The Assistant is a chat surface, not a page with a list

**What to build:** `/assistant` becomes the chat experience the owner asked for. A left
chat sidebar inside the surface: a prominent New chat control, the chat list ordered by
recency, the active chat marked, rename and delete from the row, and a mobile drawer
below the rail breakpoint. The main pane is the conversation: user and assistant messages
as distinct bubbles in the product's own tokens, the chat title in the header, auto-scroll
on new turns, a message copy control, and an empty-chat state with two or three starter
prompts. A pinned composer at the bottom: auto-growing textarea, Send button, Enter sends
and Shift+Enter makes a new line, the composer disabled and a visible working indicator
while the answer is pending, and the typed message appended immediately (optimistic) then
reconciled with the real answer. Switching chats is instant, client-side, without a page
load. History, memory capture, audit rows and degraded handling keep their current
semantics per chat. Everything still works with the script off through the existing
server-rendered page (served inside the SPA shell's noscript block, and served directly
when the committed bundle is absent). Streaming (token-by-token) is in scope only if the
existing provider client supports it without a new dependency; otherwise the working
indicator plus full-answer replacement is the contract.

**Build in:** the SPA shell routing (a third surface beside the dashboard and the
marketplace), a new assistant surface component family (chat sidebar, conversation,
composer), the assistant JSON read path (one document: chats, active chat, turns; the
existing mutation and ask endpoints reused), the server shell's noscript composition and
bundle-absent fallback, the styles appended to the one stylesheet, and the tests (vitest
surface suites; pytest for the JSON document and the noscript/fallback rendering). No new
dependencies; tokens only; no page reload for any chat action.

**Blocked by:** none.

- [ ] A failing pytest first: a JSON read of the assistant answers chats, the active chat,
      and its turns; the no-JS page still renders and posts exactly as today.
- [ ] A failing surface test first: the sidebar lists chats, marks the active one, New
      chat switches to an empty chat, rename and delete work, and no navigation reloads
      the document.
- [ ] A failing surface test first: the composer sends on Enter, honors Shift+Enter,
      appends the user bubble immediately, disables while waiting, shows the working
      indicator, and renders the answer on arrival; auto-scroll reaches the newest turn.
- [ ] The empty chat shows starter prompts that fill the composer; the mobile width opens
      the chat list as a drawer; dark and light are both complete.
- [ ] The full local gate passes; the committed bundle is rebuilt once from these sources.
- [ ] Evidence: screenshots of desktop dark and light (populated chat, empty chat, busy
      state), the mobile drawer, and the no-JS fallback, under
      `docs/evidence/2026-11-29-surgical/`.
