# Orchestrator brief: Nexuus Bot MVP audit fixes

You are the **orchestrator** for a batch of fixes to Nexuus Bot (repo `github.com/kanitmann01/agent-desk`, base `main`, local checkout `/Users/Kanit.Mann/fde-dev/agent-desk`). You don't write product code yourself. You turn the audit into a spec and tickets, run implementer subagents in parallel git worktrees, merge their work into one integration branch, review it, and report. Kanit has approved starting implementation with this brief.

## Process: follow these skills exactly
1. **implement-spec** (Matt Pocock): https://github.com/mattpocock/skills/blob/main/skills/engineering/implement-spec/SKILL.md. It isn't vendored in this repo, so read it from GitHub. It defines the loop you run: integration branch, tickets as a task graph with a ready frontier, a fresh implementer subagent per ticket in its own worktree, `tdd` inside each, a merger subagent per finished ticket, then `code-review` on the integration branch and one fix-up implementer.
2. **to-spec** and **to-tickets** (vendored at `.agents/skills/to-spec`, `.agents/skills/to-tickets`): use them first to produce the spec and tickets that implement-spec consumes.
3. **ponytail** (vendored at `.agents/skills/ponytail/SKILL.md`, upstream https://github.com/DietrichGebert/ponytail): every implementer follows it. That means the smallest complete change, reusing house components and patterns, no new dependencies for a few lines, no "for later" code, and grepping every caller before touching shared code. Every report ends with a `Skipped:` line and a `Risk:` line.
4. Also read and obey the repo's own `AGENTS.md`, `DESIGN.md`, `GLOSSARY.md` and `MVP.md` before writing the spec. Frontend work also uses `.agents/skills/design-taste-frontend` and `.agents/skills/web-design-guidelines`. The design bar is the Unkey-style bento with no AI slop.

## Source of truth
- The audit Page is "Nexuus Bot MVP audit": https://cursor.com/canvas/store-a0c04c1f-d837-4847-b28a-72741fb7b042/d66f8711-337a-481e-9e4b-d2992d75198c. It has the scorecard, evidence, roadmap and the "learns you / Hermes" section. If you can't open it, use the roadmap below.
- The audit was run on main @ `97d148cc`, version 0.1.1, from a fresh install on Linux. First re-verify each finding on current main (a quick repro or a test). Drop any finding that's already fixed, and say so in the spec.
- Open PRs already in flight: #478 (Excel picker), #479 (presentation picker and deck colours) and #481 (Settings activity clicks and tooltip). Don't duplicate them. If one is still unmerged, base the related ticket on it or mark it as blocked by it.

## Setup
- Integration branch: `fix/mvp-audit-wave-1` off the latest `origin/main`.
- Worktrees: one per ticket, named after the ticket. For example, `git worktree add ../agent-desk-wt/<ticket-slug> -b fix/<ticket-slug> fix/mvp-audit-wave-1`. Each implementer confirms its worktree is based on the integration branch before starting. It merges the integration branch tip into its own branch before reporting done.
- Notes directory, outside the repo and shared by all subagents: `~/.nexuus-orchestrator/mvp-audit/`. Put exploration notes, the ticket graph and the run log there. Pass context pointers to subagents (paths, ticket ids, commit SHAs), not pasted content. Start every subagent with a fresh context.
- The spec goes in `docs/specs/037-mvp-audit-fixes.md`, or wherever the repo currently keeps specs (check `docs/` and `specs/`). Tickets go in GitHub Issues on the repo, labelled `mvp-audit`, with blocking relations stated in each body.

## Scope: wave 1 tickets (rank order; split further if a ticket is larger than one reviewable PR)
0. **Remove client themes from the public repo.** The theme switcher ships Coforge and Momentuum themes. Remove them and any brand assets from the public tree, keep the default theme, and leave a documented hook for a private overlay. No Momentuum Blue or Coforge names, colours or assets may remain anywhere in the repo, including tests, fixtures and docs. Do this first. It blocks nothing else.
1. **Workbook open never dead-ends.** When the native file dialog can't open, every Open control falls back to a styled upload (and a path entry) using the existing picker component. Then add a sheet picker, so the Moves sheet is reachable, and column mapping that says what's missing instead of silently disabling Continue. Pipeline, Moves and Tracker share one connected workbook.
2. **The Ask bar shows its answer.** Today the call succeeds, but the answer never appears on screen. Fix the root cause and add a test asserting that the answer text is visible.
3. **Errors stay inside the app.** There should be no raw JSON pages: Inbox "Ask for more info" with an empty field currently returns a bare 400, so validate it inline. The 404 page needs app navigation. Raw parser messages like "Expecting value: line 1 column 1" must go. Silent card failures must stop. Every error says what failed, why, and what to do next, with Retry and Copy details. Reuse one error component.
4. **Decks never ship placeholders.** 10 of 17 slides came back as "The model returned the wrong shape for this slide." Constrain slide output to a schema, validate each slide, retry or repair failures, and if a slide still fails, mark it for regeneration in the UI instead of writing placeholder text. Fix title fitting so titles never overlap the body. Test with a recorded bad model response.
5. **An honest first run and key setup.**
   - Add a live key check, and show when an environment key is in use. Settings currently says NONE SAVED while an env key works.
   - Use one consistent sentence about the keychain.
   - The Get started card ticks off on real events.
   - Add a way to recover from the 401 page and lost auth link.
   - The README uses `python3` and gives a single install recipe that matches `docs/agent-setup.md`, including `AGENTDESK_DATA`.
   - The HTTP Server header says Nexuus Bot.
6. **Sample data tells the truth.**
   - Show a sample banner and badges.
   - Use one clock: no 13:53 next to 01:06, and no meeting at 04:06 in one tile and 03:06 in another.
   - Remove the fake desk-health, page-watch and marketplace meters.
   - The Memory empty state must not appear under an existing fact.
7. **Inbox actions behave.**
   - Accept, Dismiss and Snooze give visible confirmation.
   - "Ask for more info" shows what came back.
   - Without a key, show a visible "add your AI key" prompt.
8. **No-key Assistant and Agents.**
   - Suggestion chips don't fill a disabled input.
   - "New chat" doesn't create unlimited empty chats.
   - Disabled cards look disabled.
   - Replace the word "degraded" with plain words.
   - No feedback form appears under a failed run.
9. **A calendar Mac and Linux users can connect.** Add `.ics` upload, add Calendar to the left nav, and give visible feedback on every button. Power Automate becomes a Windows note.
10. **Marketplace honesty.**
    - Hide Roll back when there's no prior version.
    - Re-test updates the validator.
    - Don't show "Verified" next to "unsigned / Unknown builder".
    - Add a Configure action when a plugin has settings.
    - Remove placeholder art and empty categories.
11. **The Activity log as a product.**
    - Use the Settings chrome.
    - By default, collapse or hide the `registry.read` flood and the old "no AI connection" rows.
    - Add filters and search.
    - For each outbound call, show what was sent.
    - Fix the tiny inner scrollbars.

## Wave 2 (spec it now, implement only after wave 1 merges): make it feel like a personal agent that learns you
The audit's verdict is that it doesn't feel like Hermes yet. See the Page's Hermes section for the researched pointers. Write these as a separate spec, `038-learning-loop`, with tickets, but don't start implementation until wave 1 is merged and Kanit confirms:
- **Memory write gate.** Classify candidate facts. Store preferences in first person with a confidence level. Never store requests or generic definitions. Ask before saving anything low-confidence.
- **Preferences actually apply.** For example, "short bullet answers" must change answers, with a test. Answers show which memories they used, with one-click correct or forget.
- **An episodic log feeds a daily "what I noticed" card.** It's grounded in what the user actually did, with a reason, a source, and Accept or Dismiss. Each decision tunes future suggestions.
- **Learn from repeated actions.** After 2 or 3 repeats, offer to save the workflow as a skill, Hermes-style.
- **Self-heal and self-update are visible** in Activity, with a diff and rollback.
- **The day-2 return references day 1.**

## Rules for every implementer
- Use `tdd` (`.agents/skills` or https://github.com/mattpocock/skills/blob/main/skills/engineering/tdd/SKILL.md). Start with a failing test that shows the user-visible behaviour, then make it pass. Test behaviour, not implementation.
- Keep the change to the smallest complete diff, with no drive-by refactors. Fix the root cause once, in shared code.
- Before reporting done, run the repo's full test suite and the frontend build. Rebuild the committed SPA bundle if the repo commits it, following the repo's documented command.
- UI tickets attach before and after screenshots taken against a freshly started server with a fresh `AGENTDESK_DATA` folder, because a stale server keeps old Python modules loaded.
- Never commit secrets, `/auth/` links or keys. Never add client or customer assets.
- The report says what changed, the files touched, the test names, then the `Skipped:` and `Risk:` lines.

## Merging, review and stop points
- The merger subagent merges each finished ticket branch into `fix/mvp-audit-wave-1`, reruns the tests, and resolves conflicts in the integration branch, never on main.
- After the first merge, open a **draft PR** from `fix/mvp-audit-wave-1` to `main` that closes the wave-1 issues. Write its body with the `pr` skill.
- When all tickets are merged, run `code-review` (Standards axis and Spec axis) and `ponytail-review` on the integration branch. Fix the findings in one fresh implementer.
- Then mark the PR ready for review and **stop**. Don't merge to main, force-push, or delete branches: Kanit merges. Remove the worktrees once their branches are merged into the integration branch.
- If any ticket is blocked, or a finding can't be reproduced, record it in the run log and the PR body and keep going with the rest of the frontier. Don't stall the whole wave.

## Final report back
Include the PR link, a table of tickets (status, branch, tests added, screenshots), the findings dropped as already fixed, the wave-2 spec path, and the aggregate `Skipped:` and `Risk:` lines.
