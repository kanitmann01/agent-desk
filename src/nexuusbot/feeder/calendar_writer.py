"""The one calendar serializer: the document the bridge already reads.

The calendar bridge parses calendar_sync.json, the shape the cloud flow
writes, and nothing else. The connected-account and reminder feeders
therefore write exactly that shape: a generatedAt and an events list, each event carrying id,
subject, start, end, location and attendees. Reminders carry none of
the fields the flow has and they do not get here, so location stays
empty, attendees stays zero and end equals start rather than being
invented.

A write is atomic (temp file plus os.replace, so the bridge reads the
old document or the new one, never a half-written one) and
deterministic (same events and same generatedAt produce the same
bytes), so a rerun overwrites instead of duplicating. The file lives in
the desk's own data folder; the OneDrive file the flow writes is never
touched.
"""

import json
import os
import secrets
from datetime import datetime
from pathlib import Path


def render_calendar_document(events, generated_at: datetime) -> dict:
    """The calendar_sync.json-shaped body for one pass, events soonest first."""
    ordered = sorted(events, key=lambda event: (event.start, event.id))
    return {
        "generatedAt": generated_at.isoformat(),
        "events": [
            {
                "id": event.id,
                "subject": event.subject,
                "start": event.start.isoformat(),
                "end": event.end.isoformat(),
                "location": event.location,
                # Names when the source has them (the parser counts a list).
                "attendees": list(event.attendee_names) or event.attendees,
            }
            for event in ordered
        ],
    }


def write_calendar(events, path, *, generated_at: datetime) -> int:
    """Write one calendar document atomically; return the event count.

    The same determinism rule as the mail writer: a rerun with the same
    events lands the same bytes, so repeated passes never grow the
    folder or confuse the bridge with a changed file name.
    """
    document = render_calendar_document(events, generated_at)
    data = (json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False)
            + "\n").encode("utf-8")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(path, data)
    return len(document["events"])


def _atomic_write(path: Path, data: bytes) -> None:
    """Write bytes to path so a reader sees the old file or the new one.

    The temp file lives in the same folder (so os.replace is a rename,
    not a copy across volumes) and ends in .tmp; a failed write or
    replace removes the temp and leaves the previous file untouched.
    """
    temp = path.with_name(f".{path.name}.{secrets.token_hex(6)}.tmp")
    try:
        temp.write_bytes(data)
        os.replace(temp, path)
    finally:
        try:
            temp.unlink()
        except OSError:
            pass
