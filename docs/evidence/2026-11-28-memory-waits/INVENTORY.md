# Every wait in the two Memory islands, 2026-11-28

Ticket: #333 (030-5, "Memory page waits light the face").

The two React islands are `frontend/src/memory/loop/MemoryLoop.tsx` (the Memory
page between the server-rendered header and the Maintenance disclosure) and
`frontend/src/memory/MemoryGraph.tsx` (the graph on `/memory/graph`, and in the
Memory page's Maintenance disclosure). Every face claim below goes through the
island's own `WaitLine`, `WaitButton`, `useBusy` gate or `useFaceWait`, never a
hand-written `setActivity` for a wait.

Timeline vocabulary (unchanged from before this ticket):

- **column 0.1 s**: a `WaitButton` or a quiet `useBusy` gate claims the face at
  100 ms with its own words.
- **line 1 s**: a `WaitLine` claims at one second with the sentence it shows.
- `quiet` means the wait's end is not news: no done pulse.
- `failed` is the component's own failure state: while it is on screen the face
  holds `blocked` with the failure sentence until it clears.

`claimWait` merges claims that carry the same sentence, so one control that
shows a button and a line still produces one face label per sentence.

## Memory page island (`MemoryLoop.tsx`)

| # | Wait | What starts it | Face label and timeline | Mood | Failed | Quiet | Ends as | Test |
|---|------|----------------|-------------------------|------|--------|-------|---------|------|
| 1 | First read of the page | mount, `GET /api/memory/loop` | "Reading your memory…" at 1 s (`useFaceWait('memory-first-read')`, `delayMs: 1000`) | `reading` | first-read message (blocked) | yes | idle when the read lands; the page's own skeleton line also appears at 1 s | `face-memory-waits.test.tsx` "holds the Memory first read…" |
| 2 | Quiet refresh | the 8 s poll, or the re-read after any write | "Refreshing memory…" at 0.1 s (`RefreshLine` -> `useBusy`, `quiet: true`) | `reading` | refresh message (blocked) | yes | idle; a refusal stays blocked until "Try again" lands | "holds a quiet Memory refresh…" |
| 3 | Approve one candidate | "Approve" on a review card, `POST /inbox/cards/<id>/accept` | "Saving..." at 0.1 s (button), "Saving this fact…" at 1 s (line) | `working` | the card's error message | no | done, then idle | "holds an approval…" |
| 4 | Save an edited candidate | "Save edited" on a review card, `POST /inbox/cards/<id>/edit` then accept | "Saving..." at 0.1 s, "Saving this fact…" at 1 s | `working` | the card's error message | no | done, then idle (same code path as 3, the idle label is "Save edited") | covered by 3's path; the existing island test `memory-loop.test.tsx` drives the edit route |
| 5 | Reject one candidate | "Reject" on a review card, `POST /inbox/cards/<id>/dismiss` | "Rejecting..." at 0.1 s, "Rejecting this candidate…" at 1 s | `working` | the card's error message | no | done, then idle | "holds a rejection…" |
| 6 | Approve all | "Approve all" with two or more candidates, one accept per card in order | "Approving D of N..." at 0.1 s, "Approving D of N candidates…" at 1 s | `working` | "<k> could not be saved." | no | done, then idle; a partial failure shows the count in the review tile | "holds approve-all…" |
| 7 | Capture master switch | the "Learn facts as you work" switch, `POST /settings/toggle` | quiet gate at 0.1 s (working, no label), "Saving Learn facts as you work…" at 1 s | `working` | the setting's error message (gate and line) | yes on the gate, no on the line | done, then idle | "holds a capture setting…" and "keeps a refused capture setting blocked…" |
| 8 | Read-from channel switch | each row under "Read from" (Assistant, Research, and any channel the server returns), `POST /settings/toggle` | quiet gate at 0.1 s, "Saving <channel>…" at 1 s | `working` | that setting's error message | yes on the gate, no on the line | done, then idle | "holds a channel switch…" (Assistant) |
| 9 | Automatic capture on | "Save automatically" segment, `POST /settings/toggle` | quiet gate at 0.1 s, "Saving facts as they are found…" at 1 s | `working` | the setting's error message | yes on the gate, no on the line | done, then idle | "holds the automatic-capture choice…" |
| 10 | Automatic capture off | "Ask me first" segment, `POST /settings/toggle` | quiet gate at 0.1 s, "Saving when facts are reviewed…" at 1 s | `working` | the setting's error message | yes on the gate, no on the line | done, then idle (same setting and path as 9, different idle state) | covered by 9's path; `memory-loop.test.tsx` drives both segment directions |
| 11 | Add a typed fact | "Save fact" in "Add a fact", `POST /memory/add` | "Saving..." at 0.1 s, "Saving your fact…" at 1 s | `working` | the save error | no | done, then idle | "holds a typed fact…" |
| 12 | Reflect observations | "Ask your AI for observations", `POST /memory/reflect` | "Asking your AI..." at 0.1 s, "Asking your AI for observations…" at 1 s (`WaitButton` plus a line-shaped `useFaceWait('memory-reflect-line')`) | `thinking` | the reflect error | no | done, then idle | "holds a model-backed reflection…" |
| 13 | Removal check | "Forget…" or "Remove…" on a fact, entity, excerpt or observation, `POST /api/memory/remove/preview` | "Checking..." at 0.1 s (button, reading), "Checking what else changes…" from the preview's own second second | `reading` | the check's message on the row button | no | done, then idle, with the plan dialog open | "holds a removal check…" |
| 14 | Confirmed removal | the plan dialog's "Remove N ..." button, `POST /api/memory/remove` | "Removing..." at 0.1 s, "Removing fact…" (or excerpt, entity, observation) at 1 s | `working` | the dialog's error message | no | the dialog closes with the success and the undo bar appears; no done pulse because the button unmounts with the dialog | "holds a confirmed removal and its undo…" |
| 15 | Undo a removal | "Undo" in the undo bar, `POST /api/memory/undo` | "Undoing..." at 0.1 s, "Undoing the removal…" at 1 s | `working` | the undo error | no | the bar closes with the success and the notice appears; no done pulse because the bar unmounts | same test as 14 |
| 16 | Keep both | "Keep both" on a replaced fact, `POST /api/memory/facts/<id>/keep` | "Keeping both..." at 0.1 s (button only, no line) | `working` | the keep error | no | done, then idle | "holds Keep both…" |
| 17 | Save a fact edit | "Save" in a fact row's editor, `POST /memory/<id>/edit` | "Saving..." at 0.1 s, "Saving your edit…" at 1 s | `working` | the edit error | no | the editor closes with the success and the saved line appears; no done pulse because the editor unmounts | "holds a saved edit…" |

Rows 4 and 10 are the other end of the same setting or route as rows 3 and 9;
they are listed so no control is unnamed, and their existing island tests cover
the request they send.

## Graph island (`MemoryGraph.tsx`)

| # | Wait | What starts it | Face label and timeline | Mood | Failed | Quiet | Ends as | Test |
|---|------|----------------|-------------------------|------|--------|-------|---------|------|
| 18 | Graph first read | mount, `GET /api/memory/graph` | "Reading the graph…" at 1 s (`useFaceWait('graph-first-read')`, `delayMs: 1000`) | `reading` | first-read message (blocked) | yes | idle when the read lands | "holds the graph first read…" |
| 19 | Graph quiet refresh | a `reloadKey` bump after a write, or "Try again" | "Refreshing the graph…" at 0.1 s (`GraphRefreshLine` -> `useBusy`, `quiet: true`) | `reading` | refresh message (blocked) | yes | idle; a refusal stays blocked until "Try again" lands | "holds a quiet graph refresh…" |

## Contract test

`frontend/src/test/primitive-outcomes.test.ts` reads the source of every busy
call site in `src` and fails one that names neither `failed` nor `quiet`. This
ticket extends its scan to `useFaceWait(`, `WaitLine` and `WaitButton`, so the
two islands' own copies are held to the same rule as the shared primitives. It
also asserts that both island files contain more than one scanned site, so the
scan cannot silently miss an island.

## Waits on the same server-rendered page, outside the islands

The Memory page also renders no-JS forms around the island. They are not island
waits, so they are not in the tables above and are not claimed through the
island's feedback primitives. Ticket 030-4 (#444, merged before this branch's
merge commit) turns a **declared** wait (`data-wait`, `data-wait-shape`,
`data-wait-label`, `data-busy`) into a face activity on the server shell. Which
forms declare one:

| Form | Route | Declares a wait? | Label and busy word |
|------|-------|------------------|---------------------|
| Forget everything, first press | `/memory/forget-all` | yes | "Checking what would be forgotten..." / "Checking..." |
| Forget everything, confirming press | `/memory/forget-all` | yes | "Forgetting every fact. This cannot be undone." / "Forgetting..." |
| Recall preview | `/memory/recall` | yes | "Checking what the assistant would recall..." / "Checking..." |
| Embeddings backfill (when facts remain) | `/memory/embeddings/backfill` | yes | "Preparing the rest of your facts. This asks your AI for one vector per fact." / "Preparing..." |
| Encrypt memory (when counts are shown) | `/memory/encrypt` | yes | "Encrypting your memory. This rewrites every stored text." / "Encrypting..." |
| Junk sweep, checked facts | `/memory/sweep` | yes, added by the 030-5 review | "Deleting the checked facts..." / "Deleting..." |
| Reflect observations (no-script fallback only) | `/memory/reflect` | yes | "Asking your AI for observations from your saved facts..." / "Asking..." |
| Add a fact, entity merge | `/memory/add`, `/memory/entities/merge` | no | none; they post without the declared-wait attributes |

The sweep's declaration was the gap the independent review found: at review
time its form posted without them, so the page script never dispatched the face
event, and the earlier text in this file wrongly said it declared one. It now
declares the wait above, and
`tests/test_server_memory_api.py::test_memory_sweep_form_declares_its_wait`
holds the attributes. The browser proof also drives the sweep once and
photographs its face. The add and merge forms are outside this ticket's claims:
they are server forms with no declared wait, not island waits.

