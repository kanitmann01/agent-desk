# Spec 038: beyond the floor

Status: ready for agents. Base: `main` at `dcb595a1` (wave 1 shipped as PR #512). Counter: `docs/evidence/mvp-audit-2026-11-30/coverage.md`.

Owner decisions: the client themes are the owner's company themes and stay (row 79 dropped by owner decision, commit `57766815`). No ticket removes them, and the private overlay hook stays.

## Problem Statement

The floor works: the workbook opens, the Ask bar answers, a real workbook change lands a card, every action ends with a sentence, the deck ships no placeholders, memory refuses junk. The audit's remaining 30 pointers are why it still does not feel like a personal agent: the Assistant returns in one block with no Stop, no visible steps and no sources; a send is refused instead of proposed; a deck has one look and no progress; preferences are stored but not applied; nothing refers to yesterday; calendar, mail, Activity and marketplace remain weak.

## Solution

Three waves. Wave 2 makes the agent feel alive. Wave 3 makes it learn you. Wave 4 connects the world and proves it. Each wave closes its counter rows with targeted tests and one fresh-eyes pass.

## User Stories

1. As a manager, I want the answer to start in about two seconds, so that I am not staring at a dead button.
2. As a manager, I want to stop an answer mid-flight, so that I can correct a wrong question.
3. As a manager, I want to see each step the agent takes, so that I can tell what it read.
4. As a manager, I want sources under the answer, so that I can check the claim.
5. As a manager, I want a send to arrive as a card I accept, so that nothing leaves without me.
6. As a manager, I want the deck build to show its phase, so that a long run is not a blank spinner.
7. As a manager, I want two looks from one fill, so that I can pick without paying twice.
8. As a manager, I want a failed slide redone in place, so that one bad slide does not rebuild the deck.
9. As a manager, I want my typed topic and recipe kept, so that I do not retype them.
10. As a manager, I want what I accept and dismiss to change what comes next, so that the desk stops repeating itself.
11. As a manager, I want my stated preferences applied and named under the reply, with Correct and Forget, so that I can see and fix them.
12. As a manager, I want a short daily "what I noticed", grounded in what I did, so that the desk feels aware.
13. As a manager, I want the second day to refer to the first, so that the desk remembers our work.
14. As a manager, I want the same workflow offered as one click after three repeats, so that the desk gets faster at my job.
15. As a manager, I want a fix or an update shown with its diff and a Roll back, so that the desk's self-healing is visible.
16. As a manager on a Mac or Linux, I want to connect my calendar by .ics, so that the third first-run step works.
17. As a manager, I want mail tryable in one click with sample mail, so that I can see what it reads.
18. As a manager, I want the Activity log searchable, filterable and to show exactly what was sent, so that the local-first promise is checkable.
19. As a manager, I want honest marketplace badges and a Configure action, so that I can trust and tune what I install.
20. As a Linux manager, I want a launcher, so that I do not have to remember a module command.

## Implementation Decisions

- Streaming uses one `chat_stream` over the existing HTTP client, one chunked response on the existing server, and Stop closes the request. No new dependency, router or background service.
- The agent gets three read-only tools (the connected workbook, today's calendar, remembered facts) and one that files a card. Each renders as a phase line. A reply that used rows, events or facts shows Sources. A send files a card; nothing leaves before Accept.
- The deck's phase line follows the run record; both looks render from one fill; a redo re-asks only the failed planned slides and rewrites in place; the typed topic and recipe survive the run.
- Outcomes are recorded per reason and read by the existing ranker. A preference is injected into the Assistant prompt and named under the reply with Correct and Forget. A daily card comes from the activity log, and day 2 names day 1. After three repeats the desk offers the workflow as one click (threshold 3, word decided at the ticket). A fix or update shows its diff and Roll back in Activity.
- Calendar: .ics upload with one plain sentence for a bad file, OneDrive offered only on Windows, and a rail entry. Mail: a sample mail folder so it can be tried in one click. Activity: the read flood hidden by default with a count, search, and the sent text per call. Marketplace: honest badges, Configure where a plugin has settings, Roll back only with a prior version. A Linux launcher script.
- The owner's themes stay. The Settings Appearance card is not restored.

## Testing Decisions

- Each ticket tests the behaviour at its highest seam and runs only the affected tests plus `tsc`, per the owner's instruction. No full-suite requirement per implementer.
- The browser walk runs at the end of wave 2 and wave 4, not per ticket.
- One fresh-eyes pass per wave: a fresh data folder, a machine that is not the builder's, a read-only reader that names what is untrue.

## Out of Scope

OAuth calendars, signed third-party plugins, a local model. Nothing else from the audit's 30 rows.

## Further Notes

- Tickets: 038-1 stream/Stop/steps/sources (31, 32, 33); 038-2 approval card (34, after 038-1); 038-3 deck progress/looks/redo/form (40, 41, 42, 43); 038-4 outcomes tune (30); 038-5 preferences applied (48); 038-6 noticed card and day 2 (50, 52, 55, after 038-4); 038-7 skill at three (54); 038-8 self-heal visible (53); 038-9 calendar (58, 59, 62); 038-10 mail (57); 038-11 Activity (75, 76, 77, 78); 038-12 marketplace (63 to 69); 038-13 Linux launcher (3).
- Wave 2 starts with 038-1 and 038-3, which touch different surfaces. 038-2 follows 038-1 because both change the assistant loop.
