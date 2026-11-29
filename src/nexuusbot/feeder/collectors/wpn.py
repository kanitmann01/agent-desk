"""The Windows toast collector: Outlook alerts from the WPN store.

Windows keeps each displayed toast in a per-user SQLite database,
%LOCALAPPDATA%\\Microsoft\\Windows\\Notifications\\wpndatabase.db, in WAL
mode. Outlook raises new-mail and reminder alerts as toasts whose XML
payload carries the sender as the first text node and the subject as the
second. The third node is the message preview and is never read into a
record: this collector stops after the second text node.

The live store is never opened for writing or even queried in place. A
consistent snapshot is taken with the sqlite3 backup API; if that fails,
the database, WAL and SHM files are copied together and the copy is
opened. Only toast rows with an Outlook handler are selected. The store
access itself lives in nexuusbot.feeder.collectors.wpn_store, which the
reminder collector shares.
"""

from datetime import datetime
from pathlib import Path

from nexuusbot.feeder.collectors.wpn_store import (
    MISSING_STORE_CAUSE,
    NO_HANDLER_CAUSE,
    NOT_WINDOWS_CAUSE,
    UNREADABLE_STORE_CAUSE,
    available_on_windows,
    default_store_path,
    filetime_ts,
    snapshot_rows,
    to_filetime,
    toast_texts,
)
from nexuusbot.mail.core import Message

# The cause sentences keep their historical names on this module: the
# mail card and the tests read them from here.
__all__ = [
    "MISSING_STORE_CAUSE",
    "NO_HANDLER_CAUSE",
    "NOT_WINDOWS_CAUSE",
    "UNREADABLE_STORE_CAUSE",
    "WpnCollector",
]


class WpnCollector:
    """Outlook toast alerts from the Windows notification store.

    The store path is injectable so tests and a non-default profile never
    touch the live file. The live store is only ever read through a
    snapshot.
    """

    name = "wpn"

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

    def collect(self, since: datetime, limit: int) -> list[Message]:
        """Outlook toast headers since the moment, newest first.

        A store with no Outlook handler raises with that plain cause;
        the runner records it instead of showing an invented zero. A row
        that is not toast XML, or has no usable text, is skipped.
        """
        store = self._store()
        if store is None or not store.is_file():
            raise RuntimeError(MISSING_STORE_CAUSE)
        if limit <= 0:
            return []
        rows = snapshot_rows(store, to_filetime(since), int(limit))
        messages = []
        for notification_id, arrival, handler, payload in rows:
            texts = toast_texts(payload)
            if texts is None:
                continue
            messages.append(Message(
                id=f"<wpn-{int(notification_id)}-{handler}@agent-desk.local>",
                in_reply_to="",
                sender=texts[0],
                to="",
                cc="",
                subject=texts[1] if len(texts) > 1 else "",
                date_ts=filetime_ts(arrival),
                thread="",
                importance="",
            ))
        return messages
