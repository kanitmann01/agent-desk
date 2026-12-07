"""Data pack adapters: the desk's own reads, shaped for the story planner.

A data pack is a small plain mapping the planner already understands:

    {"title": "Q3 review",
     "claims": {"snapshot": [{"claim": "North Q3 2026: Revenue 1234.5",
                              "receipts": [{"source": "excel-report", ...}]}]}}

Each adapter reads one existing source and nothing else. It opens no store,
starts no watcher and writes no file: the caller hands it the payload the
source already returned, and the pack is a pure function of that payload.

The workbook adapter reads the excel-watch payload (`gather` reads the same
one for its facts). When the watch has a row delta, the pack follows the
delta, so a Monday pipeline deck is about what changed. Otherwise it follows
the grid, so a first read still has something true to say.

The calendar and inbox adapters read the desk's existing read-only views:
`CalendarBridge.day_view()` and `MailWatch.view()`. They also accept the
smaller watcher status payloads, because a caller that already has one
should not have to read the source again to make a pack.
"""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path

from nexuusbot.excel.watcher import ROLE_COLUMNS

WORKBOOK_SOURCE = "excel-report"
CALENDAR_SOURCE = "calendar"
INBOX_SOURCE = "mail"
DEFAULT_SECTION = "data"
# A reading the pack may speak for: the workbook as it is now.
LIVE_STATES = ("healthy", "first_snapshot")
# Every other state the watch reports means the grid on hand is the last good
# one, not the current sheet, so the pack says nothing rather than presenting
# yesterday's rows as today's.
DEAD_STATES = ("stale", "locked", "unreadable", "not_configured")
# The calendar and mail states that do not describe what is on hand now. A
# stale calendar is the last good document, and an unreadable one is not a
# document at all; neither may become a slide.
CALENDAR_DEAD_STATES = ("empty", "unreadable", "stale")
INBOX_DEAD_STATES = ("unconfigured", "error")


def workbook_pack(excel: dict | None, sections: list[dict] | None = None) -> dict:
    """Adapt one excel-watch payload into a story-planner data pack.

    Each workbook row becomes one claim, dealt to the recipe's sections in
    order, and each claim carries one receipt per non-empty field: the
    source kind, the workbook's file name, the field's header, the value as
    the workbook shows it, and the row's label. The rows are the watch's
    delta when it has added rows (what changed since the last read), else
    its bounded grid. No workbook, no headers or no rows is an empty pack,
    never an invented one.
    """
    status = excel if isinstance(excel, dict) else {}
    state = str(status.get("state") or "").strip().lower()
    if state in DEAD_STATES:
        return {}
    grid = status.get("grid")
    if not isinstance(grid, dict):
        return {}
    headers = [str(cell).strip() for cell in grid.get("columns") or []]
    rows = [row for row in grid.get("rows") or [] if isinstance(row, list)]
    delta = status.get("delta")
    added = delta.get("added") if isinstance(delta, dict) else None
    if isinstance(added, list) and added:
        rows = [row for row in added if isinstance(row, list)]
        # The watch reads its delta over the projected layout (ROLE_COLUMNS)
        # but keeps the grid's raw sheet header, so under a saved mapping the
        # delta's columns are the roles, not the sheet's names. Naming the
        # roles is what keeps a value under the field it was read from.
        if isinstance(status.get("mapping"), dict):
            headers = list(ROLE_COLUMNS)
    if not headers or not rows:
        return {}
    workbook = Path(str(status.get("path") or "")).name or "workbook"
    section_ids = [
        str(section.get("id")) for section in sections or []
        if isinstance(section, dict) and section.get("id")
    ] or [DEFAULT_SECTION]
    claims: dict[str, list] = {section_id: [] for section_id in section_ids}
    for position, row in enumerate(rows):
        label = _row_label(row)
        receipts = []
        parts = []
        for index, header in enumerate(headers):
            if index >= len(row):
                break
            # A blank header names no field, so a receipt for it would cite
            # a column the workbook does not label.
            if not header:
                continue
            value = _cell_text(row[index])
            if not value:
                continue
            receipts.append({
                "source": WORKBOOK_SOURCE,
                "workbook": workbook,
                "field": header,
                "value": value,
                "row": label,
            })
            parts.append(f"{header} {value}")
        if not parts:
            continue
        head = f"{label}: " if label else ""
        claims[section_ids[position % len(section_ids)]].append({
            "claim": head + ", ".join(parts),
            "receipts": receipts,
        })
    if not any(claims.values()):
        return {}
    return {"title": Path(workbook).stem or "Workbook", "claims": claims}


def calendar_pack(calendar: dict | list | None, sections: list[dict] | None = None) -> dict:
    """Adapt one calendar read into a story-planner data pack.

    The read may be `CalendarBridge.day_view()` (today's rows, the next
    fortnight and the key event), its `status()` (the key event alone) or a
    raw calendar document (its events). One event becomes one claim, dealt
    to the recipe's sections in order, and each claim carries one receipt per
    field the event really has: the source kind, the calendar file name, the
    field, its value and the event it belongs to. No event is an empty pack.
    """
    payload = calendar if isinstance(calendar, dict) else {}
    if isinstance(calendar, list):
        payload = {"events": calendar}
    state = str(payload.get("state") or "").strip().lower()
    if state in CALENDAR_DEAD_STATES:
        return {}
    events = _calendar_records(payload)
    if not events:
        return {}
    file_name = Path(str(payload.get("path") or "")).name or "calendar"
    title = Path(file_name).stem or "Calendar"
    section_ids = _section_ids(sections)
    claims: dict[str, list] = {section_id: [] for section_id in section_ids}
    for position, event in enumerate(events):
        entry = _calendar_claim(event, file_name)
        if entry is not None:
            claims[section_ids[position % len(section_ids)]].append(entry)
    return _finished(title, claims)


def inbox_pack(mail: dict | list | None, sections: list[dict] | None = None) -> dict:
    """Adapt one mail read into a story-planner data pack.

    The read may be `MailWatch.view()` (header-only messages, the digest and
    the follow-ups), its `status()` (thread names) or a list of message
    records. One thread becomes one claim with a receipt per field the read
    carries: the source kind, the mailbox, the field, its value and the
    thread. Only threads the read reports are claimed; old mail is not an
    inbox thread and never becomes a slide. No thread is an empty pack.
    """
    payload = mail if isinstance(mail, dict) else {}
    if isinstance(mail, list):
        payload = {"messages": mail}
    state = str(payload.get("state") or "").strip().lower()
    if state in INBOX_DEAD_STATES:
        return {}
    threads = _inbox_threads(payload)
    if not threads:
        return {}
    folder = Path(str(payload.get("folder") or "")).name or "inbox"
    title = Path(folder).stem or "Inbox"
    section_ids = _section_ids(sections)
    claims: dict[str, list] = {section_id: [] for section_id in section_ids}
    for position, thread in enumerate(threads):
        entry = _inbox_claim(thread, folder)
        if entry is not None:
            claims[section_ids[position % len(section_ids)]].append(entry)
    return _finished(title, claims)


# The mail module's own name for the same adapter: a caller holding a
# `MailWatch` should not have to guess which word this module chose.
mail_pack = inbox_pack


def _section_ids(sections: list[dict] | None) -> list[str]:
    """The recipe's section ids in order, or one default section."""
    return [
        str(section.get("id")) for section in sections or []
        if isinstance(section, dict) and section.get("id")
    ] or [DEFAULT_SECTION]


def _finished(title: str, claims: dict[str, list]) -> dict:
    """The pack, or an empty one when no section got a claim."""
    if not any(claims.values()):
        return {}
    return {"title": title, "claims": claims}


def _calendar_records(payload: dict) -> list[dict]:
    """Every event in a calendar read, normalized and deduplicated.

    The rich document's events come first; the day view's key event, next
    fortnight and today rows fill in only what those did not already name,
    so one meeting is one claim whichever list it arrived in.
    """
    rows: list = []
    raw = payload.get("events")
    if isinstance(raw, list):
        rows.extend(raw)
    key = payload.get("keyEvent")
    if isinstance(key, dict):
        rows.append(key)
    for name in ("upcoming", "todayRows"):
        value = payload.get(name)
        if isinstance(value, list):
            rows.extend(value)
    records = []
    for row in rows:
        record = _calendar_record(row)
        if not record:
            continue
        if any(_same_calendar_event(record, other) for other in records):
            continue
        records.append(record)
    return records


def _same_calendar_event(record: dict, other: dict) -> bool:
    """Whether two calendar rows name the same event.

    The source's own id wins when both rows carry one. Otherwise a row is
    matched on its subject and start: the same subject at the same clock
    time is one event even when one list gives a full instant and another
    gives only an hour, and two stand-ups or two lunches at different
    hours stay two events. A row with no readable time falls back to its
    subject, so an untimed repeat still collapses.
    """
    record_id = record.get("id")
    other_id = other.get("id")
    if record_id and other_id:
        return record_id == other_id
    subject = record.get("subject", "").strip().casefold()
    if other.get("subject", "").strip().casefold() != subject:
        return False
    date, clock = _calendar_start(record.get("start", ""))
    other_date, other_clock = _calendar_start(other.get("start", ""))
    if date and other_date and date != other_date:
        return False
    if clock and other_clock:
        return clock == other_clock
    return True


def _calendar_start(start: str) -> tuple[str | None, str | None]:
    """A start string as (date, HH:MM), either part possibly absent.

    A full ISO instant carries both; the day view's today rows carry only
    a clock time; anything else is unreadable and carries neither.
    """
    text = " ".join(str(start).split())
    if not text:
        return (None, None)
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        moment = None
    if moment is not None:
        return (moment.date().isoformat(), moment.strftime("%H:%M"))
    for pattern in ("%H:%M", "%H:%M:%S"):
        try:
            clock = datetime.strptime(text, pattern)
        except ValueError:
            continue
        return (None, clock.strftime("%H:%M"))
    return (None, None)


def _calendar_record(item) -> dict:
    """One event's non-empty fields, under the names a receipt cites."""
    record = {}
    subject = _text(_get(item, "subject", "title", "primary"))
    if subject:
        record["subject"] = subject
    event_id = _text(_get(item, "id", "uid"))
    if event_id:
        record["id"] = event_id
    start = _text(_get(item, "start", "time", "secondary"))
    if start:
        record["start"] = start
    for field in ("end", "location"):
        value = _text(_get(item, field))
        if value:
            record[field] = value
    attendees = _get(item, "attendees")
    if attendees not in (None, "", 0, "0"):
        record["attendees"] = _text(attendees)
    names = _get(item, "attendee_names", "attendeeNames")
    if isinstance(names, (list, tuple)):
        joined = ", ".join(str(name) for name in names if str(name).strip())
        if joined:
            record["attendee_names"] = joined
    meta = _text(_get(item, "meta"))
    if meta:
        record["meta"] = meta
    return record


def _calendar_claim(event: dict, file_name: str) -> dict | None:
    """One event as a claim, with a receipt for every field it carries."""
    subject = event.get("subject", "")
    label = subject or event.get("start", "") or file_name
    receipts = []
    parts = []
    for field in ("subject", "start", "end", "location", "attendees",
                  "attendee_names", "meta"):
        value = event.get(field)
        if not value:
            continue
        receipts.append({
            "source": CALENDAR_SOURCE,
            "calendar": file_name,
            "field": field,
            "value": value,
            "event": label,
        })
        parts.append(f"{field} {value}")
    if not receipts:
        return None
    prefix = f"{subject}: " if subject else ""
    return {"claim": prefix + ", ".join(parts), "receipts": receipts}


def _inbox_threads(payload: dict) -> list[dict]:
    """Every inbox thread the read reports, digest first, merged by thread.

    A digest thread is the inbox's own list, so it decides which threads
    exist when the read has one; messages only fill in the fields the digest
    row omitted. Follow-ups add a thread the digest missed (an old thread
    with no answer) and never duplicate one it already named.
    """
    threads: dict[str, dict] = {}
    order: list[str] = []

    def ensure(name: str) -> dict | None:
        name = name.strip()
        if not name:
            return None
        if name not in threads:
            threads[name] = {"thread": name}
            order.append(name)
        return threads[name]

    digest = payload.get("digest")
    # An empty digest is no digest: it must not suppress the message
    # threads, which are then the only list of threads the read has.
    has_digest = isinstance(digest, list) and bool(digest)
    for row in digest or []:
        if not isinstance(row, dict):
            continue
        record = ensure(str(row.get("thread") or ""))
        if record is None:
            continue
        _fill_thread(record, row, {"count": ("count",),
                                   "lastFrom": ("lastFrom",),
                                   "lastTs": ("lastTs",)})

    messages = payload.get("messages")
    if isinstance(messages, list):
        grouped: dict[str, dict] = {}
        for message in messages:
            name = _text(_get(message, "thread")) or _text(_get(message, "subject"))
            if not name:
                continue
            row = grouped.setdefault(name, {"thread": name, "count": 0,
                                           "lastTs": 0.0})
            row["count"] += 1
            stamp = _timestamp(_get(message, "date_ts", "lastTs", "dateTs"))
            if stamp >= row["lastTs"]:
                row["lastTs"] = stamp
                row["lastFrom"] = _text(_get(message, "sender", "from"))
        for name, row in grouped.items():
            if has_digest and name not in threads:
                continue
            record = ensure(name)
            if record is not None:
                _fill_thread(record, row, {"count": ("count",),
                                           "lastFrom": ("lastFrom",),
                                           "lastTs": ("lastTs",)})

    for row in payload.get("followUps") or []:
        if isinstance(row, str):
            ensure(row)
            continue
        if not isinstance(row, dict):
            continue
        record = ensure(str(row.get("thread") or ""))
        if record is None:
            continue
        _fill_thread(record, row, {"lastFrom": ("from", "lastFrom"),
                                   "lastTs": ("dateTs", "lastTs"),
                                   "days": ("days",)})

    for name in payload.get("digestThreads") or []:
        ensure(str(name))
    for name in payload.get("followUps") or []:
        if isinstance(name, str):
            ensure(name)
    return [threads[name] for name in order]


def _fill_thread(record: dict, row, fields: dict[str, tuple[str, ...]]) -> None:
    """Copy a row's first present field into the thread record."""
    for target, names in fields.items():
        if record.get(target) not in (None, ""):
            continue
        value = _get(row, *names)
        if target in ("lastTs", "dateTs"):
            value = _timestamp(value)
            if not value:
                continue
            value = _when(value)
        elif target == "count":
            if value in (None, ""):
                continue
        else:
            value = _text(value)
            if not value:
                continue
        record[target] = value


def _inbox_claim(thread: dict, folder: str) -> dict | None:
    """One thread as a claim, with a receipt for every field it carries."""
    name = thread["thread"]
    receipts = []
    parts = []
    for field in ("thread", "count", "lastFrom", "lastTs", "days"):
        value = thread.get(field)
        if value in (None, ""):
            continue
        receipts.append({
            "source": INBOX_SOURCE,
            "mailbox": folder,
            "field": field,
            "value": str(value),
            "thread": name,
        })
        parts.append(f"{field} {value}")
    if not receipts:
        return None
    return {"claim": f"{name}: " + ", ".join(parts), "receipts": receipts}


def _get(item, *names):
    """The first present value on a mapping or a record, else None."""
    for name in names:
        if isinstance(item, dict):
            value = item.get(name)
        else:
            value = getattr(item, name, None)
        if value not in (None, ""):
            return value
    return None


def _text(value) -> str:
    """A value as stripped text; None and containers are not text."""
    if value is None or isinstance(value, (dict, list, tuple)):
        return ""
    return str(value).strip()


def _timestamp(value) -> float:
    """An epoch-seconds value, or 0.0 when it is not one."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) and number > 0 else 0.0


def _when(stamp: float) -> str:
    """An epoch timestamp as the ISO instant a receipt can quote.

    A value the platform cannot turn into a date is kept as the number it
    was: a receipt may not invent a time.
    """
    try:
        return datetime.fromtimestamp(stamp).astimezone().isoformat(
            timespec="minutes")
    except (OSError, OverflowError, ValueError):
        return str(stamp)


def _row_label(row: list) -> str:
    """The row's first text cell, capped: the name a receipt cites it by."""
    for cell in row:
        text = str(cell).strip()
        if text and _number(text) is None:
            return text[:40]
    return ""


def _number(value) -> float | None:
    """A cell as a number, or None. Currency marks, commas and a trailing
    percent are the workbook's formatting, not a different value."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value).replace(",", "").replace("$", "").strip()
    if text.endswith("%"):
        text = text[:-1].strip()
    # "nan", "inf" and "1_000" all parse as floats; none is a figure a
    # workbook shows.
    if "_" in text:
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _cell_text(value) -> str:
    """A cell the way the workbook shows it: text is returned exactly as
    written (a leading zero and a currency mark are the workbook's, and a
    receipt must quote a value the sheet really holds), and a real number
    loses only its trailing .0."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        number = float(value)
        if not math.isfinite(number):
            return ""
        return str(int(number)) if number.is_integer() else str(number)
    return str(value).strip()
