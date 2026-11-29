# 035-7: Calendar items arrive without the cloud flow

**What to build:** Turning on the calendar reminder feeder lets the desk read Outlook
calendar reminders from the local OS notification store, the mechanism spec 028 discovered
and deferred. A reminder collector recognizes reminder toasts (the "Reminder: <subject>"
first text node, the "<start time>, <date>" second node), maps each to a calendar event
with the notification id, and never reads the preview node. A writer produces a
calendar document in the bridge's own contract, written atomically into the data folder,
never into OneDrive. The feeder file joins the bridge's candidate paths after the OneDrive
paths, so an explicit user choice still wins and a flow-fed file still beats the reminder
feed. The feature is opt-in (toggle default off), gets a Settings status block beside the
Outlook alerts block with the same honest status words, a fetch-now action, and a touches
disclosure. The standing caveat reads "Reminders only, not a calendar". Unparsable
reminder times are skipped, never invented. The cloud flow path is unchanged.

**Build in:** the feeder package (a reminder collector sharing the existing Windows
notification-store reader's snapshot and parse helpers, plus a calendar-shaped atomic
writer beside the existing mail writer), the calendar bridge's candidate list, one toggle
in the settings registry, the server wiring (the feeder run beside the existing calendar
watch, the fetch route), the Settings block, the touches disclosure, and known-limitations.
No new thread, no network call, no model call.

**Blocked by:** None. Can start immediately.

- [ ] A failing collector test first, mirroring the existing Windows notification-store
      fixture technique: a synthetic store with reminder toasts yields events with
      subject, parsed start and the notification id; non-reminder and non-Outlook rows
      yield nothing; a leak sentinel in the preview node never appears in any output; a
      rerun is idempotent.
- [ ] A failing writer test first: the written document parses with the bridge's own
      parser; the write is atomic and deterministic.
- [ ] A failing bridge test first: with the toggle on and no OneDrive file, the bridge
      reads healthy from the feeder file; with both present, the OneDrive file wins; an
      unparsable reminder time is skipped with an honest count.
- [ ] A failing settings test first: the toggle exists in the registry whitelist and the
      Settings page renders the block with its status words and the caveat sentence.
- [ ] The feeder, calendar, settings and touches test families pass.
- [ ] Evidence: a screenshot of the Settings block (on, healthy, with the caveat) and the
      calendar tile showing reminder-fed events, under `docs/evidence/2026-11-29-surgical/`.
