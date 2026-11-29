"""The host-side Outlook metadata feeder.

A platform-agnostic core: collectors hand back the existing records the
desk already reads (nexuusbot.mail.core.Message for alerts, headers
only and no body field; nexuusbot.calendar.core.CalendarEvent for
reminders), one writer per contract turns them into the files the
watchers already parse, and the runners own the pass, the lock and the
honest status. The platform branch lives in one module; no HTTP client
and no model client exists anywhere in this package.
"""

from nexuusbot.feeder.calendar_contract import ReminderBatch, ReminderCollector
from nexuusbot.feeder.calendar_runner import CalendarFeeder
from nexuusbot.feeder.calendar_writer import render_calendar_document, write_calendar
from nexuusbot.feeder.contract import MailCollector, UnavailableCollector
from nexuusbot.feeder.platform import default_collectors, default_reminder_collectors
from nexuusbot.feeder.runner import OutlookFeeder
from nexuusbot.feeder.writer import render_eml, write_mail, write_status

__all__ = [
    "CalendarFeeder",
    "MailCollector",
    "OutlookFeeder",
    "ReminderBatch",
    "ReminderCollector",
    "UnavailableCollector",
    "default_collectors",
    "default_reminder_collectors",
    "render_calendar_document",
    "render_eml",
    "write_calendar",
    "write_mail",
    "write_status",
]
