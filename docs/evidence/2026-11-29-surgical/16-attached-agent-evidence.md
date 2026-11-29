Ticket 035-16 evidence note, 2026-11-29.

Screenshots (dark theme, the desk's default Unkey theme, 1440px wide):

- 16-attached-agent-what-changed-rows.png: the Home What changed card
  reading GET /api/ledger: five rows of time, action and why, an Undo
  button on exactly the changes that can still be reversed, the "5
  recent" stamp from the payload's ledger count, and the foot note that
  an undo is itself recorded.
- 16-attached-agent-what-changed-undo.png: the same card after one Undo
  click: the row shows "Undone" instead of a dead button, and the
  ledger (verified over the API in the same session) carries the
  ledger.undo entry pointing at the undone recommend.added row.
- 16-attached-agent-assistant.png: the assistant page with the desk's
  own activity above the thread: the waiting suggestions block (up to
  three cards, each a link into /inbox where accept and dismiss live),
  the latest digest line ("15:57 Desk digest for 2026-11-29. Pass:
  deskcheck ok, recommend ok, rank ok, learn-topics ok, profile-review
  ok, skills ok, curator ok, engine ok. Inbox: 3 waiting. Changes since
  the last digest: 2 (recommend.added, ledger.undo)."), and the one
  plain sentence "The desk runs its fixed checks; the learning engine
  is not installed."
- 16-attached-agent-face-pass.png / 16-attached-agent-face-pass-home.png:
  the face in its background-pass state (data-mood="working", tooltip
  "Desk check running"), captured live: real Run-now passes on a tight
  cadence, and the What changed card's own Undo refetch reading the
  payload mid-pass, so agentLoop.running was true when the payload
  landed. The DOM state was verified in the same capture (the attribute
  read is the capture condition, not a mock).
- 16-attached-agent-home-dark.png: Home in the default dark theme with
  the What changed card carrying fresh rows, beside the decks cell's
  mount point.

How the evidence desk was made (no AI endpoint was used):

1. A temp data dir held the desk: AGENTDESK_DATA=<temp>/agentdesk-035-16-evidence/data
   (created for this run and deleted afterwards; no real ~/.agent-desk was touched).
2. The inbox and ledger were seeded before boot through the real stores
   in the recommend step's own shapes: five waiting suggestion cards,
   each with its card-added ledger entry (undo_kind "card-added", the
   before capture carrying the card id), one memory.auto-saved shape and
   one plain excel.poll read.
3. The desk was booted with `python -m nexuusbot.server --port 5716
   --no-browser`; a Run-now pass (POST /api/agent-loop/run) wrote the
   daily digest row through the real digest step, and GET /api/dashboard
   then carried: digest {"ts": ..., "day": "2026-11-29"},
   ledger {"count": 7, "latestTs": ...}, and agentLoop with running.
4. The SPA dev server ran on a private pair (dev 5416, backend 5716) via
   a temporary vite config whose only difference is the port pair
   (frontend dev 5460/backend 5757 and the shared 8765/5199 pair were
   contended by parallel work). The session came from the printed start
   link opened through the dev origin. The temp config was deleted
   before commit; the evidence scripts live only in the temp dir.

Test counts: 243 pytest (loop 22, server agent-loop API 17, digest
store 5, assistant chats+page 26, chat family, ledger families, route
table, dashboard families 45, face walkthrough, inbox actions, settings
API) and 717 vitest (including what-changed 6, face-pass 2,
dashboard-poll 4); TypeScript check clean. Full outputs in
16-attached-agent-tests.txt.
