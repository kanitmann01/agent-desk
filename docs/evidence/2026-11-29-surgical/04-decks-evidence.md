Ticket 035-4 evidence note, 2026-11-29.

Screenshots (dark theme, the desk's default Unkey theme, 1440px wide):

- 04-home-decks-dark.png: Home with the Decks cell carrying two written
  decks ("Meridian Competitor Brief", "The Q3 Review"), each row an open
  link through /agents/runs/<id>/download, stamped "2 recent".
- 04-home-decks-empty-dark.png: Home with no decks: the honest empty
  state ("No decks yet." with an Open Agents action and the "none yet"
  stamp), not a blank box.
- 04-plugins-decks-dark.png: the Plugins page (Installed) with the Decks
  section under the installed list. This desk has no installed plugins,
  so the page's own "Nothing is installed yet." state shows beside it;
  the decks section still lists the runs' decks, which is the point of
  the surface: artifacts live with their maker, not with install state.

How the decks were made (no AI endpoint was used):

1. A temp data dir held the desk: AGENTDESK_DATA=<temp>/agentdesk-035-04-evidence/data
   (created for this run and deleted afterwards; no real ~/.agent-desk was touched).
2. Two real .pptx decks were written by the presentations CLI, which
   plans deterministically without an endpoint:
     python -m nexuusbot.presentations.cli create --brief "the Q3 review" \
       --out <data>/presentation-runs/a1b2c3d4e5/deck.pptx
     python -m nexuusbot.presentations.cli create \
       --brief "the competitor brief for Meridian" --variant light \
       --recipe competitor-brief --out <data>/presentation-runs/b7c8d9e0f1/deck.pptx
3. Run rows were recorded into <data>/agents.sqlite3 through the real
   AgentRunStore: two presentation runs "ok" with the artifacts above
   (one carrying the model title, one carrying it too; the brief-fallback
   title path is covered by tests/test_dashboard_decks.py), one degraded
   presentation run with no artifact (correctly absent from every
   surface), and one worksheet-brief run (also absent: not a deck).
4. The desk was booted with `python -m nexuusbot.server --port 5757
   --no-browser` and the SPA dev server with a temporary vite config
   whose only difference is the port pair (frontend dev 5460, backend
   5757): the shared 8765/5199 pair was contended by other work running
   at the same time. The temp config was deleted before commit. The
   session came from the printed start link opened through the dev
   origin (localhost:5460/auth/<token>), then /static/spa/ for Home.
   The Plugins page was reached by the SPA's own client-side routing
   (pushState to /marketplace/installed plus the app's popstate
   handling), because vite's dev server 404s a full-page load of a
   /marketplace path (production serves those from the Python server;
   dev serves only under /static/spa/).
5. The download route was verified over HTTP: GET
   /agents/runs/2/download with a session cookie answered 200,
   content-type
   application/vnd.openxmlformats-officedocument.presentationml.presentation,
   26455 bytes.

Test output: 04-decks-tests.txt in this folder.
