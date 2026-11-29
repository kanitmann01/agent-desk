"""The Windows reminder collector: Outlook calendar reminders from the WPN store.

The same per-user notification database the alert collector reads also
keeps Outlook's calendar reminder toasts. Their shape is pinned by the
alert fixture: the first text node reads "Reminder: <subject>" and the
second reads "<start time>, <date>" ("10:00 AM, 11/25/2026"). This
collector maps such toasts to the calendar bridge's own event record:
subject from the first node minus its prefix, start parsed strictly from
the second, the end left equal to the start, and the notification id
carried through so a rerun lands on the same event. The preview node is
never read, and a reminder whose time cannot be parsed is skipped and
counted, never invented.

Coverage is reminders only, not a calendar: an event exists here only
when Outlook raised a reminder for it, within the store's own short
retention (about 20 toasts per app). The cloud flow file, when the user
sets one up, stays the full-fidelity source.
"""

from datetime import datetime
from pathlib import Path

from nexuusbot.calendar.core import CalendarEvent
from nexuusbot.feeder.calendar_contract import ReminderBatch
from nexuusbot.feeder.collectors.wpn_store import (
    MISSING_STORE_CAUSE,
    available_on_windows,
    default_store_path,
    snapshot_rows,
    to_filetime,
    toast_texts,
)

REMINDER_PREFIX = "reminder:"

# The one time shape Outlook writes; anything else is skipped. The
# parsed value carries no zone, so it is read as the machine's local
# time, exactly like the bridge reads a naive flow timestamp.
TIME_FORMAT = "%I:%M %p, %m/%d/%Y"


def event_from_texts(handler: object, notification_id: int,
                     texts: list[str]) -> CalendarEvent | None:
    """One toast's first two text nodes as a calendar event, or None.

    None means this toast is not a reminder (a plain mail alert, say) or
    its start time could not be read; the caller tells the two apart by
    the prefix, so an unparsable reminder can be counted rather than
    quietly dropped.
    """
    first = texts[0] if texts else ""
    if not first.lower().startswith(REMINDER_PREFIX):
        return None
    subject = first[len("Reminder:"):].strip()
    if not subject or len(texts) < 2:
        return None
    try:
        start = datetime.strptime(texts[1].strip(), TIME_FORMAT)
    except ValueError:
        return None
    return CalendarEvent(
        id=f"wpn-reminder-{handler}-{int(notification_id)}",
        subject=subject,
        start=start.astimezone(),
        end=start.astimezone(),
    )


class WpnReminderCollector:
    """Outlook calendar reminders from the Windows notification store.

    The store path is injectable so tests and a non-default profile
    never touch the live file; the live store is only ever read through
    a snapshot, with the helpers the alert collector shares.
    """

    name = "wpn-reminders"

    def __init__(self, store_path=None) -> None:
        """Hold the store path; None means this user's standard store."""
        self._store_path = Path(store_path) if store_path is not None else None

    def _store(self) -> Path | None:
        """The store this collector reads, or None when it cannot be named."""
        if self._store_path is not None:
            return self._store_path
        return default_store_path()

    def available(self) -> tuple[bool, str]:
        """Windows only, when the store exists and registers an Outlook handler."""
        return available_on_windows(self._store())

    def collect(self, since: datetime, limit: int) -> ReminderBatch:
        """Reminder events since the moment, soonest first, newest toast wins.

        A store with no Outlook handler raises with that plain cause;
        the runner records it instead of showing an invented zero. Rows
        that are not reminders yield nothing; reminders whose time
        cannot be read are skipped and counted in the batch.
        """
        store = self._store()
        if store is None or not store.is_file():
            raise RuntimeError(MISSING_STORE_CAUSE)
        if limit <= 0:
            return ReminderBatch([], 0)
        rows = snapshot_rows(store, to_filetime(since), int(limit))
        events: list[CalendarEvent] = []
        skipped = 0
        seen: set[tuple[str, str]] = set()
        for notification_id, _arrival, handler, payload in rows:
            texts = toast_texts(payload)
            if texts is None:
                continue
            if not texts[0].lower().startswith(REMINDER_PREFIX):
                continue
            event = event_from_texts(handler, int(notification_id), texts)
            if event is None:
                skipped += 1
                continue
            # A banner and its condensed twin describe one reminder: the
            # newest row is already first, so only the first copy is kept.
            key = (event.subject, event.start.isoformat())
            if key in seen:
                continue
            seen.add(key)
            events.append(event)
        events.sort(key=lambda event: (event.start, event.id))
        return ReminderBatch(events=events, skipped=skipped)
