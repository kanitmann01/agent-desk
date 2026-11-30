# Spec 036: One surface, one kit

Status: ready-for-agent, 2026-11-29. Tickets: docs/tickets/2026-11-29-one-surface/.
Supersedes the no-script commitment in docs/design-language.md F7 (retired by owner
decision the same day).

## Problem Statement

The product ships two UI implementations: a React kit for the dashboard, marketplace and
assistant, and hand-built server-rendered markup with its own kit for Settings, Mail,
Inbox, Activity, Skills, Peers, Agents and Memory. The split forces every shared idea to
exist twice (row, card, toggle, table, notice, button, tooltip mark), duplicates the
stylesheet in two places kept equal by tests, and produces exactly the class of defect the
owner keeps finding: a tooltip typed as a selectable letter because the second kit lacked
an info-mark primitive. The no-script justification is retired: every target browser runs
script. The duplicate surface is pure cost.

## Solution

One kit, one renderer for product surfaces. Every product surface renders in the SPA shell
with the React kit. Python keeps the data, the model calls and the POST endpoints; it
serves the SPA shell for those URLs, and a plain fallback only when the committed bundle
is absent (no per-surface no-script markup to maintain). Surfaces migrate one at a time,
tracer bullet first (Settings), each keeping its current URLs, behavior and feedback
rules. After a surface migrates, its server view markup and the kit helpers that only
existed to mimic React components are deleted.

## User Stories

1. As an owner, I want Settings to render in the same kit as the dashboard, so every
   control looks and behaves the same across surfaces.
2. As an owner, I want toggles, choices and forms to react in place, with the F1–F7
   feedback rules, instead of full page reloads.
3. As an owner, I want the same URLs and deep links to keep working, so bookmarks and the
   rail do not change.
4. As an owner, I want one notice, card, row and button implementation, so a fix lands
   everywhere at once.
5. As a reviewer, I want the duplicate server styles for migrated surfaces deleted, so
   the two-kit drift cannot return.
6. As a reviewer, I want one shared component test suite per surface, so parity is
   enforced by components, not by string pins.
7. As an owner, I want the bundle-absent fallback to stay honest (a clear page, not a
   broken shell), without maintaining a second full UI.

## Implementation Decisions

- The SPA router grows from "dashboard plus marketplace" into a small route table for all
  product surfaces. Each migrated surface is one surface component composing existing kit
  components; no new dependencies.
- Each migrated surface gets JSON read data and keeps the existing POST endpoints. Where
  a POST today redirects for form clients, the JSON client is answered with the document
  the surface needs; redirects may remain temporarily for compatibility and are removed
  with the server view in the cleanup ticket.
- URLs do not change. Settings keeps `/settings` and its section anchors; the Activity
  sub-tab keeps `/settings/activity`; Mail keeps `/mail`; the rail links are untouched.
- Themes, tokens, motion and the text-fit contract come from the one stylesheet. Migrated
  server CSS blocks are removed in the cleanup ticket, not before (other surfaces still
  use some rules).
- The bundle is rebuilt once per ticket that changes SPA sources, as its own commit.
- The migration order is Settings first (most drift and the most second-kit primitives),
  then the list surfaces (Mail, Inbox, Activity, Skills, Peers), then the working
  surfaces (Agents, Memory).
- The assistant surface (035-19) establishes the pattern: SPA route, JSON document,
  fallback served only when the bundle is absent. Settings follows it.

## Testing Decisions

- Each migrated surface ships a component suite (vitest) that renders the real data shape
  and drives every action against mocked endpoints, plus pytest for the JSON document and
  the route serving the shell. Existing server-view tests are deleted with the view in the
  cleanup ticket, not weakened in place.
- External behavior only: URLs, actions, notices, keyboard and focus behavior, theme.
- The full local gate must pass per ticket; the bundle is committed.

## Out of Scope

- Changing the design tokens, layout language or copy beyond what a surface needs.
- Rewriting the marketplace or assistant (already React).
- Removing the Python POST endpoints; they stay as the data contract.
- A new router or state library.

## Further Notes

- The no-script commitment is retired in docs/design-language.md F7 in the same change
  that opens this spec.
- Until a surface migrates, its server-rendered page remains the product. Nothing is
  half-migrated inside one surface.
