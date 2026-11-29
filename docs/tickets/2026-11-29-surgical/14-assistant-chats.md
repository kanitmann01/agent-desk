# 035-14: The assistant has chats

**What to build:** The assistant page behaves like a chat platform: a list of chats with
a New chat control, switching between chats, renaming and deleting a chat, and per-chat
history that survives restarts. Existing conversations from before this ticket fold into
one "Previous conversation" chat so nothing is lost. Each chat keeps the assistant's
semantics unchanged: memory capture, audit rows, the degraded path, and the per-chat
turn cap. New chats auto-title from the first message and can be renamed. Everything
works without script (plain form posts), and the JSON path answers for script clients
following the existing form-or-JSON pattern.

**Build in:** the audit store (a chats table plus a chat column on the log, created with
the existing schema idiom; old rows fold into one chat), a small chats store beside the
thread log modeled on the existing run-store pattern (create, rename, delete, recent;
append and turns gain the chat argument with the cap per chat), the route rows (new,
rename, delete, select; the ask route carries the active chat), the page renderer (chat
list with the new-chat control above the thread, active chat marked, titles, rename and
delete forms), and the ask path reading the active chat from the request. No SPA change.

**Blocked by:** None. Can start immediately.

- [ ] A failing store test first: creating, listing, renaming and deleting chats; turns
      append to and read from the right chat; the per-chat cap trims only that chat; a
      store with pre-existing rows folds them into one chat.
- [ ] A failing server test first: new chat, select chat, rename, delete via form posts
      redirect back with the right chat active; delete removes its turns; the ask route
      appends to the active chat; JSON clients get documents.
- [ ] A failing view test first: the page renders the chat list, the new-chat control,
      the active chat's thread, and the honest empty state of a fresh chat.
- [ ] A conversation continued on chat A never appears in chat B's thread.
- [ ] The route-table, chat and activity test families pass.
- [ ] Evidence: screenshots of the assistant page with multiple chats, a new empty chat,
      and a renamed chat, under `docs/evidence/2026-11-29-surgical/`.
