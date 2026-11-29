"""Platform readers for the feeder: the macOS Notification Center reader,
the Windows WPN alert reader and the Windows WPN reminder reader, one
module per local alert store."""

from nexuusbot.feeder.collectors.mac_notifications import MacNotificationCollector
from nexuusbot.feeder.collectors.wpn import WpnCollector
from nexuusbot.feeder.collectors.wpn_reminders import WpnReminderCollector

__all__ = ["MacNotificationCollector", "WpnCollector", "WpnReminderCollector"]
