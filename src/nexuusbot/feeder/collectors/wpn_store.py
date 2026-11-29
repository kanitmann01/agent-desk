"""The Windows notification store: the access both Outlook readers share.

Windows keeps each displayed toast in a per-user SQLite database,
%LOCALAPPDATA%\\Microsoft\\Windows\\Notifications\\wpndatabase.db, in WAL
mode, and both Outlook clients raise new-mail and calendar-reminder
alerts through it. This module owns everything about that store that is
not a specific collector: naming it, snapshotting it (never opening the
live file for writing), selecting Outlook toast rows, and parsing the
first two text nodes of one toast payload. The alert collector maps
those nodes to mail headers; the reminder collector maps them to
calendar events. The third text node, where Outlook puts the message
preview, is never returned by parse, so no collector can leak it.
"""

import os
import shutil
import sqlite3
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

STORE_RELATIVE = Path("Microsoft") / "Windows" / "Notifications" / "wpndatabase.db"
OUTLOOK_HANDLER_PREFIXES = (
    "microsoft.outlookforwindows",
    "microsoft.office.outlook.exe",
)
NOT_WINDOWS_CAUSE = "The Windows notification store is only available on Windows."
MISSING_STORE_CAUSE = "No Windows notification store was found on this machine."
NO_HANDLER_CAUSE = (
    "No Outlook notification handler is registered in the Windows notification"
    " store."
)
UNREADABLE_STORE_CAUSE = "The Windows notification store could not be read."

FILETIME_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
FILETIME_UNIX_OFFSET_S = 11_644_473_600
TICKS_PER_SECOND = 10_000_000
STORE_SUFFIXES = ("", "-wal", "-shm")


def flat_text(value) -> str:
    """One flattened XML text value: CR/LF and repeated space collapsed."""
    return " ".join(str(value or "").split())


def filetime_ts(value) -> float:
    """A FILETIME as epoch seconds; 0.0 when absent or unreadable."""
    try:
        ticks = int(value)
    except (TypeError, ValueError):
        return 0.0
    if ticks <= 0:
        return 0.0
    return (ticks - FILETIME_UNIX_OFFSET_S * TICKS_PER_SECOND) / TICKS_PER_SECOND


def to_filetime(moment: datetime) -> int:
    """An aware (or UTC-assumed) datetime as FILETIME ticks."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int((moment - FILETIME_EPOCH).total_seconds() * TICKS_PER_SECOND)


def toast_texts(payload) -> list[str] | None:
    """The first two text nodes of one toast payload, and nothing after.

    Only a parsed toast with at least one non-empty text node yields a
    result. The sender is index 0 and the subject index 1; index 2 and
    later, which is where Outlook puts the preview, are never returned.
    """
    if payload is None:
        return None
    if isinstance(payload, (bytes, bytearray)):
        raw = bytes(payload)
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            text = raw.decode("utf-16", errors="replace")
        else:
            text = raw.decode("utf-8-sig", errors="replace")
    else:
        text = str(payload)
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    if root.tag.rsplit("}", 1)[-1].lower() != "toast":
        return None
    kept = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1].lower() != "text":
            continue
        kept.append(flat_text(element.text))
        if len(kept) == 2:
            break
    return kept if any(kept) else None


def snapshot_store(store: Path, folder: Path) -> Path:
    """A readable copy of the store, never the live one.

    The backup API is the normal path: it takes a consistent copy
    including committed WAL pages. If it fails, the three live files are
    copied together and the copy is opened, which lets SQLite recover
    the copied WAL.
    """
    target = folder / "wpndatabase.db"
    try:
        source = sqlite3.connect(
            f"file:{store.as_posix()}?mode=ro", uri=True, timeout=5,
        )
        try:
            copy = sqlite3.connect(target)
            try:
                source.backup(copy)
            finally:
                copy.close()
        finally:
            source.close()
        return target
    except (sqlite3.Error, OSError):
        for suffix in STORE_SUFFIXES:
            Path(str(target) + suffix).unlink(missing_ok=True)
        for suffix in STORE_SUFFIXES:
            source = Path(str(store) + suffix)
            if source.exists():
                try:
                    shutil.copy2(source, Path(str(target) + suffix))
                except OSError:
                    pass
        if not target.is_file():
            raise RuntimeError(UNREADABLE_STORE_CAUSE)
        return target


def outlook_handler_ids(con: sqlite3.Connection) -> list[int]:
    """Handler rows whose PrimaryId names an Outlook client."""
    where = " OR ".join("lower(PrimaryId) LIKE ?" for _ in OUTLOOK_HANDLER_PREFIXES)
    rows = con.execute(
        f"SELECT RecordId FROM NotificationHandler WHERE {where}",
        tuple(prefix + "%" for prefix in OUTLOOK_HANDLER_PREFIXES),
    ).fetchall()
    return [int(row[0]) for row in rows]


def default_store_path() -> Path | None:
    """This user's standard notification store, or None when it cannot be named."""
    local = os.environ.get("LOCALAPPDATA")
    return Path(local) / STORE_RELATIVE if local else None


def outlook_toast_rows(con: sqlite3.Connection, since_ticks: int,
                       limit: int) -> list[tuple]:
    """Outlook toast rows since the moment, newest first.

    The row shape is (Id, ArrivalTime, PrimaryId, Payload): everything
    both readers map, and nothing else.
    """
    handler_ids = outlook_handler_ids(con)
    if not handler_ids:
        raise RuntimeError(NO_HANDLER_CAUSE)
    marks = ",".join("?" for _ in handler_ids)
    return con.execute(
        f"SELECT n.Id, n.ArrivalTime, h.PrimaryId, n.Payload"
        f" FROM Notification n"
        f" JOIN NotificationHandler h ON h.RecordId = n.HandlerId"
        f" WHERE n.HandlerId IN ({marks})"
        f' AND n.Type = "toast" AND n.PayloadType = "Xml"'
        f" AND n.ArrivalTime >= ?"
        f' ORDER BY n.ArrivalTime DESC, n.Id DESC LIMIT ?',
        (*handler_ids, since_ticks, int(limit)),
    ).fetchall()


def snapshot_rows(store: Path, since_ticks: int, limit: int) -> list[tuple]:
    """One snapshot read: the Outlook toast rows, through a copy only."""
    with tempfile.TemporaryDirectory(prefix="nexuusbot-wpn-") as temp:
        snapshot = snapshot_store(store, Path(temp))
        con = sqlite3.connect(snapshot, timeout=5)
        try:
            return outlook_toast_rows(con, since_ticks, limit)
        finally:
            con.close()


def available_on_windows(store: Path | None) -> tuple[bool, str]:
    """The availability answer both readers share: Windows, a store, a handler."""
    if sys.platform != "win32":
        return False, NOT_WINDOWS_CAUSE
    if store is None or not store.is_file():
        return False, MISSING_STORE_CAUSE
    try:
        with tempfile.TemporaryDirectory(prefix="nexuusbot-wpn-") as temp:
            snapshot = snapshot_store(store, Path(temp))
            con = sqlite3.connect(snapshot, timeout=5)
            try:
                handlers = outlook_handler_ids(con)
            finally:
                con.close()
    except (sqlite3.Error, OSError, RuntimeError):
        return False, UNREADABLE_STORE_CAUSE
    if not handlers:
        return False, NO_HANDLER_CAUSE
    return True, ""
