"""The producer seam for the calendar reminder feeder.

The mail feeder's contract lives in nexuusbot.feeder.contract; this is
its calendar counterpart. A reminder collector hands back the calendar
bridge's own CalendarEvent records (so nothing new is invented between
the store and the reader) plus the count of reminders it had to skip.
Nothing in this module imports a platform, a subprocess or a network
client.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, runtime_checkable

from nexuusbot.calendar.core import CalendarEvent


@dataclass(frozen=True)
class ReminderBatch:
    """One collection pass: the events and how many reminders were skipped.

    skipped counts only toasts that were recognized as reminders but
    whose start time could not be read; a reminder dropped that way is
    never silently missing from the honest count.
    """

    events: list = field(default_factory=list)  # list[CalendarEvent]
    skipped: int = 0
    # True when the source saw the whole window (a connected calendar), so
    # an empty list is an honest free fortnight and is written; reminders
    # only ever see a slice, and their empty pass writes nothing.
    complete: bool = False


@runtime_checkable
class ReminderCollector(Protocol):
    """One local source of Outlook calendar reminder events.

    The runner asks every collector in trust order; the first one whose
    available() is true collects. A collector that cannot run says why
    in one plain sentence, and never raises into the runner for an
    ordinary unavailability.
    """

    name: str

    def available(self) -> tuple[bool, str]:
        """Whether this collector can run now, and its cause when it cannot."""
        ...

    def collect(self, since: datetime, limit: int) -> ReminderBatch:
        """Reminder events since the given moment, up to limit of them."""
        ...
