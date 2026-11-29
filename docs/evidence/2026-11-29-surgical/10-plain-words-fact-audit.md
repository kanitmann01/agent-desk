# 035-10 fact audit: the field guide speaks in plain words

Date: 2026-11-29. Targets edited in place (outside this repo):
`D:\20-projects\Personal Agents\nexuus-guide\index.html`, `architecture.html`,
`plugins.html`, `setup.html`. CSS, JS, mermaid blocks, `<pre><code>` blocks, nav
labels, page titles, and the built SPA were not touched. `tools/ci_local.py` was not run.

## 1. Linter totals (asd-ste100 ste-lint.py, baseline 0, all four files)

| Run | Findings | Hard | Words | Evidence file |
|---|---|---|---|---|
| Before | 122 | 103 | 4624 | `10-plain-words-linter-before.txt` |
| After | 27 | 16 | 4822 | `10-plain-words-linter.txt` |

Every hard violation in the prose is fixed. All 16 remaining hard findings and all 11
advisory findings sit inside ticket-protected content and are named in section 4.
The linter is Markdown-oriented and has no HTML, mermaid, or inline-style awareness,
so it reads protected code and markup as if it were prose; that is exactly the residue
the ticket's "named deliberate departures" clause covers. Exit code is 1 at baseline 0
because of that protected residue; no finding is in guide prose.

Word growth (+198, +4.3 percent) comes from STE's no-ellipsis rule: subjects, articles,
and separated sentences are explicit where the original compressed them.

## 2. Quoted product sentences: byte-identical

Grep fixed-string counts across the four after files:

- `Company endpoint calls are turned off in settings, so this surface is paused.` : 2
  matches (architecture.html caption, setup.html troubleshooting). Same bytes as before.
- `Your AI is not answering right now, so this is running at reduced capacity.` : 1 match
  (setup.html troubleshooting). Same bytes as before.

In architecture.html the intro sentence around the first quote was split
("The desk pins one sentence everywhere it matters:") so the line passes the length cap;
the quoted sentence itself is an untouched byte substring.

## 3. Fact preservation checklist (grep fixed-string proofs, all PASS)

Numbers: `7/7 gates passed` (2), `currently 28 checks`, `168 layouts`,
`14 roles x 3 templates x 2 variants`, `2 renderers`, `six contact sheets`, `44 pt`,
`96 pt`, `fourteen slide roles` (2), `8 seconds` + `2 seconds` (was "8s normally, 2s"),
`0.1 s`, `1 s`, `127.0.0.1` (4), `3.10`, `3.12`, `20.19`, `22.12`, `2026-11-29` (4),
`eight rail entries`, `four shipped packs`, `2x2`.

Paths and commands: `python -m nexuusbot.server` (3), `tools/agent-desk.cmd` (2),
`tools/agent-desk.command`, `chmod +x tools/*.command`, `--no-browser`,
`git clone https://github.com/kanitmann01/agent-desk.git`, `python -m pip install -e`,
`python tools/ci_local.py` (4), `tests/browser/demo_readiness.py` (2), `layout_audit.py` (3),
`feedback_walkthrough.py`, `tests/browser/mock_endpoint.py`, `scripts/sync_registry.py`,
`scripts/build_catalog.py`, `docs/evidence/` (2), `%USERPROFILE%\.agent-desk` (2),
`~/.agent-desk` (2), `config.env` (2), `delete-data:<id>` as `&lt;id&gt;` (2),
`GET /api/agent-loop` (3), `POST /api/connections`, `register_step`, `currentStep` (2),
`lastOk` (2), `nexuusbot:wait-start`, `data-wait`, `face-missing`,
`src/nexuusbot/server/` (2), `frontend/src/face/`, `registry/` (2), `.pptx`, `.eml` (2),
`manifest.json`, `schemaVersion`, `Full Disk Access`, `macOS reader needs Full Disk Access`,
`ExcelWatch` (mermaid, untouched), gate list `py-grammar, pytest, frontend typecheck,
frontend tests, licenses, registry-ci, brand-leak`.

Hedges and modality (strength preserved, none promoted to fact): `may touch` (3),
`can quote`, `can use different connections`, `may do without asking`,
`cannot run in the production plugin runner`, `cannot execute its fetch`,
`cannot run yet`, `not discover ... yet`, `no HTTP transport yet` (2) /
`has no HTTP transport yet` (2), `never echoed back`, `There is no undo`,
`must come from a source the desk read` (architecture number guard, "must" kept).

Other reworded facts confirmed present: `routes each job by kind (insights, agents,
presentations, memory semantics)`, `same-brief before-and-after`,
`cataloged, cannot run yet` (pill, semicolon replaced by comma),
`settles to done`, `readings feed the deck builder can cite`,
`Geist for words, Geist Mono`, `naming guard pins the product's name contract on every
live surface`. Product nouns kept: `one-time start link`, `display face`,
`Fetch Outlook alerts` (toggle's literal name), `desk check` (loop step),
`ready checklist`/`readiness walk` vocabulary.

## 4. Named deliberate departures (every remaining linter finding)

Hard findings (16), all inside protected content:

| Finding | Why it stays |
|---|---|
| index.html:111/112/113 semicolon x3 | CSS `;` separators inside the guide-card inline `style="color:var(--muted);margin:8px 0 0"` attributes. Ticket excludes CSS/JS. shared.css has no `.card p` rule, so removing the style would change rendering. |
| architecture.html:114 semicolon x2 | Semicolons of the HTML entities `&lt;` / `&gt;` that encode the `delete-data:<id>` code literal. Every HTML encoding of `<` or `>` ends in `;`; the literal itself is untouchable. |
| architecture.html:131 semicolon | Mermaid label "shorten once, then continue; caps". Mermaid blocks are not prose; ticket forbids touching them. |
| plugins.html:100 semicolon | Mermaid label "then continue; exhibits drop over-cap items". Same reason. |
| plugins.html:116 semicolon x2 | Same `&lt;id&gt;` entity encoding of `delete-data:<id>`. |
| setup.html:31 synonym launch/start | Mermaid step S2 is labeled "Launch" (protected). Site-wide launch verb is "start" per note (d), and the product noun "one-time start link" appears in prose and in mermaid S3. One of the two words is unavoidable. |
| setup.html:69 synonym confirm/verify | Mermaid step S7 is labeled "Verify" (protected) and is the file's first check-group member. "Confirm the columns" is the ticket-mandated consent verb. |
| setup.html:83 synonym get/fetch | `GET /api/agent-loop` is the literal HTTP method; "Fetch Outlook alerts" is the product toggle's literal name. Both are protected literals in one file. |
| setup.html:112 semicolon x2 | Semicolons of the `&amp;` entities encoding `&&` inside the `<pre><code>` shell block. Code blocks are not touched. |
| setup.html:113 synonym check/verify | "checks" occurs inside the protected `<pre><code>` comment "readiness walk (28 checks)". |

Advisory findings (11, never fail the run):

| Finding | Why it stays |
|---|---|
| "is wired" x6 (architecture title, nav link on all four pages, index guide-card heading) | The site's navigation label and page identity for the architecture page. Renaming would change the site IA the ticket requires to keep working. |
| index.html:117 "is degraded" | Adjectival state ("Wherever the desk is degraded or stale"), kept per investigation note 6. |
| architecture.html:95 "are turned off" / "is paused" | Inside the pinned product quote, which must stay byte-identical. |
| setup.html:101 "are turned off" / "is paused" | Same pinned product quote. |

## 5. Documented deviations from the investigation notes

1. Note 1 proposed "You launch it with `python -m nexuusbot.server`". Used "You start it
   with" because the notes' own rotation plan (section d) names "start" as the site-wide
   launch verb, and the linter forbids launch/start mixing within a file.
2. Note 5's setup-card rewrite kept "first launch" and "verification". Used "the first
   run" and "the final checks" for the same rotation reason.
3. Note 9's proposed text contains a 29-word sentence ("It draws the brand row ... phone
   bar."). Split it ("It draws the brand row with the agent's face. It also draws ...")
   to satisfy the 25-word cap. All listed rail parts preserved.
4. Note 14: source says "five stages" but lists six clauses. Followed the note's warning:
   wrote "A one-line brief becomes a deck in stages." with a six-step numbered list and
   invented no count.
5. Note 17 kept "one readiness check builds a deck". Used "One readiness walk builds a
   deck" because plugins.html holds "confirm" as its only check-group member, and
   "readiness walk" is the product's own term (the gate listing says "readiness walk
   (28 checks)").
6. Note 25's Calendar-bridge cell kept "Settings:" as a lead. Used "In Settings, ..." so
   the instruction is imperative and single-idea. Mail digest and Outlook rows got the
   same shape. Uninstall's "Re-install picks the data back up" became "A re-install
   reuses the kept data" (phrasal verb removal).
7. Prose heading renames for rotation/active voice: "How everything is connected" to
   "How everything connects", "Where to verify everything" to "Where to check
   everything", "2. Launch" to "2. Start", source-table header "What you get" to
   "What it gives you". Nav labels, both page titles, the architecture h1, and the
   "How it is wired" card heading are unchanged.

## 6. Synonym rotation, resolved site-wide

- Launch verb: `start` everywhere in prose ("You start it with", section "2. Start").
  Only residue: the protected mermaid label "Launch" (setup.html:31 finding).
- Check verb: `check` for gates and verification (index "Where to check everything",
  "to check the gates"; architecture "Install checks the catalog pins", "28 checks").
  `verify` survives only as the protected mermaid "Verify" label and the setup h2 that
  mirrors it. `validate` appears only as the validator component noun
  (validator, validation); never as a competing action verb.
- Confirm verb: `confirm` for user consent (plugins "asks and confirms", "before you
  confirm"; setup "Confirm the columns", "Confirm the connection's base URL and key").
- Show verb: `show`; `display` survives only as the "display face" product typography
  noun (plugins.html:85 finding).
- Delete verb: `delete` (uninstall/purge rows, `delete-data` literal); `remove` is gone.
- Fetch verb: `fetch` only for competitor-watch's behavior and the toggle's literal name.

## 7. Browser verification (Playwright over a local http.server on 127.0.0.1:8617)

All four pages loaded fresh (cache-busting query, distinctive new string confirmed in
DOM): nav marker `.active` on the correct rail link per page; mermaid SVGs render with
no syntax errors (index 1, architecture 5, plugins 2, setup 1 diagrams); dark unkey
theme intact (body background rgb(6,6,9)). Before/after screenshots of each page's
densest section: `10-plain-words-{before,after}-{index,architecture,plugins,setup}.png`.
A stale-cache first pass on setup.html was detected ("2. Launch" still shown) and
redone after a hard reload; the saved after-screenshots all come from verified fresh
loads.
