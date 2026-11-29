"""The one platform branch: which collectors this host should try.

The core never asks what platform it is on; it asks each collector
whether it is available. This module is where that list is built, so a
platform import stays out of the contract, the writer and the runner.
The Windows WPN reader and the macOS Notification Center reader are
chosen here, each alone so its own unavailable cause (no Outlook
handler, Full Disk Access) reaches the status. Only a platform with no
reader gets the manual fallback.
"""

import sys

from nexuusbot.feeder.calendar_contract import ReminderCollector
from nexuusbot.feeder.collectors.mac_notifications import MacNotificationCollector
from nexuusbot.feeder.collectors.wpn import WpnCollector
from nexuusbot.feeder.collectors.wpn_reminders import WpnReminderCollector
from nexuusbot.feeder.contract import MailCollector, UnavailableCollector


def current_platform() -> str:
    """The host platform label recorded in the feeder status."""
    return sys.platform


def default_collectors(platform: str | None = None) -> tuple[MailCollector, ...]:
    """The collectors to try, in trust order, on this host.

    win32 tries the Windows toast reader, darwin tries the macOS
    Notification Center reader, and every other label gets the manual
    fallback alone. The reader stands alone so its own unavailable cause
    (no Outlook handler, a missing store, Full Disk Access) is what the
    status records instead of a generic manual sentence. The platform
    parameter is the seam tests use; None means this host.
    """
    label = current_platform() if platform is None else platform
    if label == "win32":
        return (WpnCollector(),)
    if label == "darwin":
        return (MacNotificationCollector(),)
    return (UnavailableCollector(),)


def default_reminder_collectors(platform: str | None = None) -> tuple[ReminderCollector, ...]:
    """The reminder collectors to try, in trust order, on this host.

    The reminder feed ships Windows only for now: the macOS reader maps
    title and subtitle for alerts, and no macOS reminder shape has been
    proven on a real Mac, so an empty list is the honest answer there
    and the runner names the cloud flow as the remaining source. The
    platform parameter is the seam tests use; None means this host.
    """
    label = current_platform() if platform is None else platform
    if label == "win32":
        return (WpnReminderCollector(),)
    return ()
