Nexuus Bot MVP audit
A harsh manager's grade for Nexuus Bot 0.1.1 (main @ 97d148cc). It's measured against a set of expectations Researchy wrote without seeing the code, on a fresh install, in two passes: one without AI and one with OpenCode Go gpt-6-luna. Mon Nov 30, 2026 (ET).
On this page
Verdict
Scorecard
Where we meet expectations
Where we fail to deliver
Where the UX is off
Not tested
Improvement roadmap
Verdict: D
Not shippable as an MVP. The scaffolding is real: the install takes seconds, the plugin lifecycle works, the no-key banners are honest, and the AI calls are logged. But all three core jobs break the first time you try them. You can't open a workbook because there's no fallback when the dialog fails. The Ask bar throws away answers the AI did return. The deck agent ships 10 of 17 slides as error placeholders. Calendar only works through Power Automate, so there's never a real proactive loop, only sample cards, and those contradict themselves. Add raw-JSON error pages, memory that saves junk without asking, and client themes in a public repo, and this is a demo that falls apart in the first ten minutes.
D
Overall grade
3
Blockers
Workbook, Ask bar, deck
1 of 14
Surfaces at B- or better
Only Plugins
10 of 17
Deck slides broken
Acme Q4 QBR
Fix before any demo.
The theme switcher ships the Coforge and Momentuum themes in the public repo. That breaks your no-client-assets rule.
Scorecard

| Surface                | Grade | Expected (Researchy)                                                                                                                             | Delivered                                                                                                                                                                                                                                                                                                                                                        |
| ---------------------- | ----- | ------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Install                | C-    | Clone to running dashboard in 5 min or less, from one clear recipe.                                                                              | The install itself takes seconds and the server is up in about 2 s. But the README tells you to run python, which doesn't exist on a plain Linux box. The README and agent-setup give two different recipes. There's no Linux launcher. If you lose the one-time link, the 401 page sends you to a shortcut that doesn't exist.                                  |
| First run / onboarding | D     | 6 screens or fewer: pick a provider and check the key live, connect a workbook and calendar (skippable), set permissions, resume after quitting. | There's no wizard, just a "Get started 0 of 3" card that never ticks, even with sample data on. No live key check. The keychain copy contradicts itself. A working env key still shows "NONE SAVED".                                                                                                                                                             |
| Dashboard              | D     | Bento of real data. Asking "what should I do next" gets an answer. Workbook opens in one click.                                                  | Workbook Open is a dead end with no fallback. The Ask bar sends the question, the AI answers (POST 200, logged ok), and nothing is shown. Sample data disagrees with itself on times, source counts and page watch.                                                                                                                                              |
| Inbox                  | C-    | Each card has a reason, a source, and Accept / Dismiss / Snooze with visible feedback.                                                           | Accept, Dismiss and Snooze remove the card, and Draft a reply works with a key. Submitting "Ask for more info" empty sends you to a raw JSON 400 page with no nav. Submitting it with text gives no visible reply. Snooze and Dismiss don't confirm.                                                                                                             |
| Assistant              | C-    | First token in 2 s or less, streaming, Stop, inline tool steps, approval before writes, cited sources, history saved.                            | Answers are honest and history persists. The reply arrives in one block, with no streaming, no Stop, no tool steps and no citations. No approval flow fired even on a send request. Empty "New chat" threads pile up.                                                                                                                                            |
| Agents / Presentation  | F     | Uses the template. 10 slides or fewer in 90 s or less, with progress. 2+ variants. Editable text. Regenerate one slide.                          | It does build a .pptx and PDF that download fine. But 10 of the 17 slides say "The model returned the wrong shape for this slide." and slide 3's title overlaps its first bullet. It took about 100 s behind a spinner, with one variant and no way to regenerate a single slide. The deck can't go to a customer.                                               |
| Memory                 | C     | You can see and edit facts. They get used, and nothing is saved without you knowing.                                                             | Add and Forget work, and Forget has an impact preview and Undo. It also saves junk facts on its own, like a refused email request and a dictionary definition, and those leak into Agents runs as sources. A saved preference for bullets wasn't followed. "Memory is empty" still shows under a saved fact.                                                     |
| Mail                   | D     | Off by default, one click to turn on, clear about what it reads.                                                                                 | The page just says to turn it on in Settings, with no link or button. You can't enable it without a folder. I couldn't test past the empty state.                                                                                                                                                                                                                |
| Plugins / Marketplace  | B-    | Shows purpose, permissions, version and author. One-click install with consent. Configure, Disable, Uninstall, Update.                           | The lifecycle is real: a permission review, install in about 2 s, Disable/Enable, Uninstall that keeps data, and a Purge you have to type to confirm. Describe-a-plugin works with a key. There's no Configure. Roll back errors when there's no earlier version. A "Verified" badge sits next to "unsigned". Placeholder art and empty filters are still there. |
| Calendar               | F     | Read access first, today and this week, Prep per meeting, conflict flags, writes only as proposals.                                              | It's not in the nav. The only path is Power Automate and OneDrive, and on Linux it defaults to a OneDrive path. The buttons give no feedback. Uploading the wrong file shows a raw parser error. I never connected a calendar.                                                                                                                                   |
| Settings               | D+    | Model and provider, permissions, data folder, export and delete-all, update channel with rollback, memory viewer.                                | The tabs exist and Preferences and Memory are fine. The keychain copy contradicts itself. An env key shows as "NONE SAVED". The More options fields overlap. The Edit controls aren't real buttons. Advanced shows developer side-car text.                                                                                                                      |
| Activity               | C     | A searchable, filterable log with timestamp, trigger, result, undo and what was sent.                                                            | It logs outbound AI calls with the endpoint and the result, which is the start of the local-first proof. It doesn't show what was sent. registry.read and 143 old error rows flood it. It opens as a separate page with different chrome. The undo column has tiny inner scrollbars.                                                                             |
| Design / no slop       | C     | Bento, real data, one accent, 1px borders. No fake metrics, no filler.                                                                           | The dark Unkey look is mostly right and Momentuum light is clean. But the marketplace has fake meters and time bars, a menu popup overlaps its button, headings show stray focus rings, and the collapsed nav has no labels. The theme switcher also ships client themes in a public repo.                                                                       |
| Errors & empty states  | D     | No raw traces. Each error says what, why and what next, with Retry and Copy details. Empty states have one CTA.                                  | The no-key banners are good. But there's raw JSON on one Inbox path, a raw parser error on Calendar, a 404 with no nav, and silent buttons on Calendar. Mail's empty state has no CTA.                                                                                                                                                                           |

Must-haves (ship-blockers)

| Must-have                                                                 | Status   | Evidence                                                                                                |
| ------------------------------------------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------- |
| Dashboard in 5 min or less, first useful recommendation in 10 min or less | Fail     | Dashboard in about 1 min on a warm box. No real recommendation ever: no real source could be connected. |
| One proactive loop end to end                                             | Fail     | Only sample cards. A tracked workbook or calendar never produced a card.                                |
| 3+ plugins installed, configured, disabled, uninstalled in the UI         | Partial  | Install, disable and uninstall work. There's no Configure anywhere.                                     |
| Local-first, every outbound call in Activity                              | Partial  | Endpoint and result are logged. The payload isn't.                                                      |
| Permission gates, default Ask                                             | Unproven | Install consent works. No approval was ever triggered for a write or send.                              |
| Self-heal and update visible, with rollback                               | Fail     | Roll back is offered, then errors. No diff or changelog seen.                                           |
| No AI slop                                                                | Partial  | Placeholder meters and fake time bars in the marketplace.                                               |

Where we meet expectations
The mechanical install is fast and safe: two dependencies, no Node needed, loopback bind only, server ready in about 2 s, and a session guard on every page.
The plugin lifecycle is real: a permission review, install in about 2 s, Disable/Enable, Uninstall that keeps data, and a Purge you have to type to confirm. No JSON editing.
The no-key state is honest: a clear Assistant banner, Describe-a-plugin refuses cleanly, and Worksheet brief explains its local fallback.
With a key, Inbox Draft a reply works in about 5 s, and Accept removes the card with a confirmation.
The Assistant gives honest answers, including saying it can't see a workbook. It refused to email or post to Slack, and chat history survives a reload.
Describe-a-plugin turned "track renewals due in 30 days" into a sensible four-step proposal with reasons, no code and no network access.
The tracker's Upload-a-file path read a real workbook value (1,050,000). This is the fallback pattern the main workbook picker needs.
Memory Forget shows an impact preview and offers Undo.
Activity logs every AI call with the endpoint (opencode.ai/zen/go/v1) and the result.
Presentation template cards show light and dark thumbnails, and the .pptx and PDF downloads work.
"Not now" on Get started leaves a small "Finish setup" link, which is the right way to dismiss a checklist.
Where we fail to deliver

| #   | Severity            | Failure                                                                                                                                                                                                                                                                                                       | Evidence                         |
| --- | ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------- |
| 1   | Blocker             | You can't open a workbook from Dashboard or Settings. The native dialog failed on the Linux test box, and there's no upload or path fallback, which was the known risk of PR #478. It may open on your Mac. The missing fallback is the real defect. Pipeline and Moves could never be tested with real data. | Pass 1 #1, shots 15–16           |
| 2   | Blocker             | Deck output isn't usable: 10 of 17 slides are the placeholder "The model returned the wrong shape for this slide.", and slide 3's title overlaps its first bullet. The app ships the failure instead of retrying.                                                                                             | Pass 2 #6, decks/pg-03           |
| 3   | Blocker             | The Dashboard Ask bar loses the answer. The AI responds (POST /research 200, Activity shows llm.research ok), the button goes back to idle, and nothing is shown. This is job #1, "tell me what to do next", and it fails silently.                                                                           | Pass 2 #1, 3 tries               |
| 4   | Fix before any demo | The theme switcher ships Coforge and Momentuum themes in the public repo. That breaks the rule of no client assets in the public repo.                                                                                                                                                                        | Pass 1 nav map, shot 50          |
| 5   | Critical            | There's no proactive loop. With the workbook blocked and calendar unusable, nothing real ever feeds the Inbox, so the product's main differentiator is only shown with sample cards.                                                                                                                          | Pass 1 #1, #14; pass 2           |
| 6   | Critical            | Calendar is unusable on a Mac or Linux. It's not in the nav, it depends on Power Automate and OneDrive, its buttons are silent, and a bad file shows a raw parser error.                                                                                                                                      | Pass 1 #14, shots 17–18          |
| 7   | High                | Errors escape the app. An empty "Ask for more info" shows a raw JSON 400 page with no nav (with text, it works). The 404 page has no nav and no way home. Calendar shows "Expecting value: line 1 column 1".                                                                                                  | Shots 46, 41, 18                 |
| 8   | High                | Sample data contradicts itself. One tile says 13:53 while the clock says 01:06. The same meeting shows as 04:06 in one tile and 03:06 in another. One tile says "0 of 3 sources live" next to sample rows. Page watch shows a diff while saying it can't read web pages. Pipeline's headline is "101 Rows".   | Pass 1 #8, shot 44               |
| 9   | High                | Memory saves without you knowing. Junk facts get saved automatically and are then cited as sources in Agents runs. A saved preference was ignored.                                                                                                                                                            | Pass 2 #5–7                      |
| 10  | High                | The AI key state is muddled. Settings says both "no keychain" and "kept in the keychain". A working env key shows "NONE SAVED". The More options form overlaps.                                                                                                                                               | Pass 1 #4–5, pass 2 #13, shot 40 |
| 11  | Medium              | The Assistant is below the chat bar: no streaming, no Stop, no tool steps, no citations, and no approval flow.                                                                                                                                                                                                | Pass 2 #2–3                      |
| 12  | Medium              | Install docs: python doesn't exist on a stock Linux box, two recipes disagree, AGENTDESK_DATA isn't documented, and the 401 page is a dead end.                                                                                                                                                               | Install notes 1–14               |
| 13  | Medium              | The Activity log reads like a debug tail. It's flooded with reads, doesn't show payloads, and uses separate chrome.                                                                                                                                                                                           | Pass 1 #15, pass 2 #12           |

Evidence
Workbook Open: dead end, no fallback
Acme deck slide 3: placeholder body, title overlap
Empty 'Ask for more info': raw JSON 400
404: no nav, no way home
Settings More options: labels overlap fields
Sample dashboard: clocks and counts disagree
Where the UX is off
Building a deck is a blocking form POST. The button says "Building..." for about 100 s with no steps or percent, and the topic and recipe reset afterwards.
Two workbook concepts: the tracker reads a file while the Pipeline and Moves tiles still say "no workbook connected".
The tracker modal offers only the first sheet. Continue stays disabled with no hint why. A second click silently swaps the Value column and accepts a text column. The card is titled with the internal id "main". The file input is the unstyled native one.
Feedback is missing or weak: Snooze, Dismiss, Ask for more info with text, and the Calendar buttons give no confirmation.
Copy is inconsistent: "model on" vs "AI key", "degraded", a lowercase error with an unlinked URL, "She said the renewals...", "Contacts example.com", and a mix of desk / agent / Nexuus Bot / AgentDesk.
No-key controls that tease: suggestion chips fill a disabled input, and the greyed Presentation card shows a bright Run button.
Clicking "New chat" makes another empty thread each time. Rename and Delete are unlabelled icons.
A feedback form ("How did it land?") shows up under a failed or fallback run.
Marketplace statuses mislead: "Up to date" while disabled, "Verified" next to "unsigned", unexplained "Attention" and "Pilot: 5 of 5 views left", and Re-test says it refreshed while the validator still reads "Not checked".
Navigation is unsteady: Activity changes the page chrome, the Your tools tab stays highlighted, headings show focus rings on load, the collapsed nav has no labels, and the widget menu overlaps its button.
Settings walls of text: long Windows/macOS Outlook instructions, and side-car fallback developer text in Advanced.
Mail's empty state says "turn it on in settings" with no link.
Not tested and why

| Area                                                                                                                          | Why                                                                                           |
| ----------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Pipeline and Moves with a real workbook, Moves tracking, change detection within 60 s                                         | The workbook dialog failed with no fallback. The tracker upload only reaches the first sheet. |
| Workbook dialog on macOS                                                                                                      | Tested on a Linux box only. It may work on your Mac.                                          |
| Calendar with real data, Prep, conflict flags                                                                                 | Needs a Power Automate JSON export. There's no .ics path.                                     |
| Mail digest                                                                                                                   | Needs a mail folder. Left off.                                                                |
| Approval gates for writes, sends, deletes                                                                                     | No surface triggered one. The Assistant just refused.                                         |
| Self-update and self-heal                                                                                                     | No earlier version exists, and Roll back errors.                                              |
| Saving a key through Settings, live key check                                                                                 | Key supplied as an env var on purpose so it never showed on screen. Not typed into the UI.    |
| Inbox Allow update, Memory Forget everything, Share with peers, Competitor Watch install, Outlook Fetch now, Preferences save | Could send data or destroy state, or blocked by policy.                                       |
| Opening the deck in PowerPoint or Keynote                                                                                     | Checked from the rendered PDF and PNG only. No Office app on the test box.                    |
| Most pass-2 screenshots                                                                                                       | Saving screenshots to files was blocked mid-pass. Only 4 desktop captures were taken.         |

Improvement roadmap

| #   | Change                                                                                                                                                                                                                                                    | Size     | Why this rank                                                                                      |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | -------------------------------------------------------------------------------------------------- |
| Now | Remove the Coforge and Momentuum themes from the public repo. Keep client themes in a private overlay.                                                                                                                                                    | S        | Breaks your rule. Do it before any demo.                                                           |
| 1   | Unblock opening a workbook: a styled upload plus a path fallback on every Open control, then a sheet picker and column mapping that tells you what's missing, and one workbook shared by Pipeline, Moves and Tracker.                                     | S then M | Blocks job #1. Nothing in the core loop can be graded until this works.                            |
| 2   | Fix the Ask bar losing its answer. Show the response that comes back, or an in-place error. Add a test that asking produces visible text.                                                                                                                 | S        | The main question gets a successful call and a blank screen.                                       |
| 3   | Keep errors inside the app: no raw JSON pages, no 404 without nav, no silent card failures, no parser traces. Each error says what, why and what next, with Retry and Copy details.                                                                       | S        | Cheap, and right now these make the product look broken.                                           |
| 4   | Deck quality: ask for slide output against a JSON schema, validate each slide, retry the bad ones (and repair), and if one still fails, mark that slide for regeneration instead of shipping placeholder text. Fit titles so they never overlap the body. | M        | With a key, 59% of slides were placeholders. That's the one output a customer sees.                |
| 5   | An honest first run and key: a live key check, one keychain sentence, an env-key indicator, a Get started card that ticks on real events, a way to recover the auth link, one install recipe using python3, and a Linux launcher.                         | S then M | The 5- and 10-minute bars fail on docs and dead ends, not on boot time.                            |
| 6   | Sample data that tells the truth: a banner, badges, one clock, no fake health, page-watch or marketplace meters, and a fixed Memory empty state.                                                                                                          | S        | Sample data is how you demo without a key. Right now it teaches people not to trust the dashboard. |
| 7   | Inbox actions that behave: inline validation, a visible "add your AI key" prompt, and Accept, Dismiss and Snooze with confirmation on every card.                                                                                                         | S then M | The proactive loop is the differentiator.                                                          |
| 8   | No-key Assistant and Agents: chips don't fill a disabled box, no empty chats, a Presentation card that really looks disabled, and no "degraded".                                                                                                          | S        | Controls that can't run shouldn't pretend they can.                                                |
| 9   | A calendar a Mac or Linux user can connect: .ics upload and later an ICS URL, a nav item, and visible feedback. Power Automate becomes a Windows footnote.                                                                                                | S then M | The third Get started step is a dead end.                                                          |
| 10  | Marketplace honesty and Configure: hide Roll back when there's nothing to roll back to, honest badges, Re-test that updates the validator, Configure, and no placeholder art.                                                                             | S then M | The lifecycle is 80% there. Trust signals are what's missing.                                      |
| 11  | Make the Activity log a product: Settings chrome, a default view without the read flood, filters, search, export, and the payload of each outbound call.                                                                                                  | M        | This is the proof behind "local-first".                                                            |
| 12  | Presentation flow: step progress, side-by-side variants, regenerate one slide.                                                                                                                                                                            | M        | Gamma and Beautiful.ai treat this as the core loop. It comes after #4.                             |

S
A day or two, no new product surface
M
A short sprint, one clear flow
L, later
OAuth calendars, a trial or local model, signed third-party plugins, AI-suggested tracking rules
Build order
Ship Now, 1, 2 and 3 together. Then 4 to 8 in parallel. Then 9 and 10, then 11, then 12.
Sources
<input type=file>
MDN
Native dialogs fail in some embeddings (#42013)
Electron
Importing multi-sheet Excel files
CSVBox
Error-message guidelines
NN/g
Improving the dreaded 404
NN/g
404 page guidance
CMS Design System
Structured outputs (JSON schema)
OpenAI
Bring your own key: verify, then save
Raycast
The onboarding Linear built
Growthdives
Checklist best practices
Appcues
Desktop first-run onboarding
Hermes
Keyring backends
Python keyring
Sample data pattern
UI-Patterns
Empty state
Unkey design
Proactive suggestions
Lurno
Empty-state design
NN/g
ICS vs CalDAV vs Google vs Microsoft
Yotei
Import events into Google Calendar
Google
Signing in and connecting your calendar
Granola
Extension runtime security
VS Code
Community plugins
Obsidian
Audit log and activity history UX
Humbleteam
Reviewing the org audit log
GitHub
Create with Agent
Gamma
Slide AI
Beautiful.ai
