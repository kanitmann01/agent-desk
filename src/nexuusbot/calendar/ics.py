"""The in-house iCalendar reader: VEVENTs from an .ics export.

A manager on macOS or Linux exports .ics from their calendar app. This
module reads the few properties the desk needs (DTSTART, DTEND, SUMMARY,
LOCATION, UID, ATTENDEE, DTSTAMP) and produces the same CalendarEvent
shape the OneDrive flow writes, so today, the week, Prep and the conflict
flags work without a new store or a new dependency.

The parser is deliberately forgiving: a real export carries VTIMEZONE,
VALARM, RRULE and vendor properties the desk does not use, and a single
event without a start time is skipped rather than failing the file. A
file with no readable events is a CalendarUnreadable, the same honest
state a broken JSON file gets.
"""

import json
from datetime import datetime, timedelta, timezone

from nexuusbot.calendar.core import (
    CalendarDocument,
    CalendarEvent,
    CalendarUnreadable,
    parse_calendar_document,
)

ICS_HEAD = b"BEGIN:VCALENDAR"


def looks_like_ics(data: bytes) -> bool:
    """True when the bytes start an iCalendar document, BOM aside."""
    head = data.lstrip(b"\xef\xbb\xbf \t\r\n")
    return head[:len(ICS_HEAD)].upper() == ICS_HEAD


def load_calendar_document(data: bytes) -> CalendarDocument:
    """Parse either shape the bridge accepts: an .ics or the flow's JSON.

    One dispatch point, so the upload validation, the path choice and
    every poll agree on what a calendar file is. Non-JSON bytes raise
    ValueError, which the server turns into one plain sentence.
    """
    if looks_like_ics(data):
        return parse_ics_document(data)
    return parse_calendar_document(json.loads(data))


def parse_ics_document(data: bytes | str) -> CalendarDocument:
    """Read one .ics document into the bridge's own document shape."""
    lines = _unfold(_decode(data))
    events: list[CalendarEvent] = []
    stamps: list[datetime] = []
    block: dict[str, list[tuple[dict[str, str], str]]] | None = None
    for line in lines:
        if not line.strip():
            continue
        name, params, value = _split_property(line)
        if name == "BEGIN" and value.strip().upper() == "VEVENT":
            block = {}
            continue
        if name == "END" and value.strip().upper() == "VEVENT":
            if block is not None:
                event = _event_from(block, len(events))
                if event is not None:
                    events.append(event)
            block = None
            continue
        if name == "DTSTAMP":
            try:
                stamp, _all_day = _parse_stamp(value, params)
            except ValueError:
                continue
            stamps.append(stamp)
            continue
        if block is None:
            continue
        block.setdefault(name, []).append((params, value))
    if not events:
        raise CalendarUnreadable("the file has no calendar events")
    generated = max(stamps) if stamps else datetime.now().astimezone()
    return CalendarDocument(generated_at=generated, events=events)


def _decode(data: bytes | str) -> str:
    """Text from bytes, trying UTF-8 first and Latin-1 as the fallback."""
    if isinstance(data, str):
        return data
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _unfold(text: str) -> list[str]:
    """Logical content lines: a leading space or tab continues the last."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines: list[str] = []
    for raw in text.split("\n"):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return lines


def _split_property(line: str) -> tuple[str, dict[str, str], str]:
    """NAME, parameters and value from one content line.

    The colon split ignores quoted parameter values, and the name drops a
    group prefix (Apple writes item1.SUMMARY), so the same reader takes
    every common export shape.
    """
    in_quote = False
    separator = -1
    for index, char in enumerate(line):
        if char == '"':
            in_quote = not in_quote
        elif char == ":" and not in_quote:
            separator = index
            break
    if separator < 0:
        return "", {}, line
    left, value = line[:separator], line[separator + 1:]
    parts = _split_parameters(left)
    name = parts[0].rsplit(".", 1)[-1].upper()
    params: dict[str, str] = {}
    for part in parts[1:]:
        key, _sep, param_value = part.partition("=")
        params[key.upper()] = param_value.strip().strip('"')
    return name, params, value


def _split_parameters(text: str) -> list[str]:
    """Semicolon split that keeps quoted parameter values whole."""
    parts: list[str] = []
    current: list[str] = []
    in_quote = False
    for char in text:
        if char == '"':
            in_quote = not in_quote
            current.append(char)
        elif char == ";" and not in_quote:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return parts


def _event_from(block: dict[str, list[tuple[dict[str, str], str]]],
                index: int) -> CalendarEvent | None:
    """One VEVENT as the bridge's event, or None when it has no start."""
    starts = block.get("DTSTART")
    if not starts:
        return None
    params, value = starts[0]
    try:
        start, all_day = _parse_stamp(value, params)
    except ValueError:
        return None
    ends = block.get("DTEND")
    if ends:
        try:
            end, _end_all_day = _parse_stamp(ends[0][1], ends[0][0])
        except ValueError:
            end = start + (timedelta(days=1) if all_day else timedelta(minutes=30))
    else:
        end = start + (timedelta(days=1) if all_day else timedelta(minutes=30))
    attendees = block.get("ATTENDEE", [])
    names = tuple(
        params.get("CN", "").strip()
        for params, _value in attendees
        if params.get("CN", "").strip()
    )
    uid = block.get("UID")
    return CalendarEvent(
        id=_unescape(uid[0][1]).strip() if uid else f"ics-{index}",
        subject=_text(block, "SUMMARY") or "Busy",
        start=start,
        end=end,
        location=_text(block, "LOCATION"),
        attendees=len(attendees),
        attendee_names=names,
        all_day=all_day,
    )


def _text(block: dict[str, list[tuple[dict[str, str], str]]], name: str) -> str:
    """One text property, unescaped, or "" when absent."""
    found = block.get(name)
    return _unescape(found[0][1]).strip() if found else ""


def _parse_stamp(value: str, params: dict[str, str]) -> tuple[datetime, bool]:
    """A DTSTART/DTEND/DTSTAMP value as a local aware datetime.

    A date-only value is an all-day event at local midnight. A trailing
    Z is UTC; a numeric offset is honoured; a bare local time is taken as
    the manager's local zone. TZID is treated as local time because the
    stdlib has no tz database on a stock Linux box, and the local clock
    is what the manager sees anyway.
    """
    text = value.strip()
    if params.get("VALUE", "").upper() == "DATE" or (
            len(text) == 8 and text.isdigit()):
        return datetime.strptime(text[:8], "%Y%m%d").astimezone(), True
    if text.endswith("Z"):
        text = text[:-1] + "+0000"
    for pattern in ("%Y%m%dT%H%M%S%z", "%Y%m%dT%H%M%S", "%Y%m%dT%H%M%z", "%Y%m%dT%H%M"):
        try:
            return datetime.strptime(text, pattern).astimezone(), False
        except ValueError:
            continue
    raise ValueError(f"unreadable date: {value}")


def _unescape(text: str) -> str:
    """RFC 5545 text escapes: \\\\, \\, \\; and a line break as \\n."""
    out: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            nxt = text[index + 1]
            out.append("\n" if nxt in ("n", "N") else nxt)
            index += 2
        else:
            out.append(char)
            index += 1
    return "".join(out)
