"""Widget context: the derived abstractions the assistant may read.

The manager never re-explains her context: the prompt carries a compact
summary of what the connected widgets know, and nothing more. Derived
only: file names, counts, bounded row examples, workbook query results,
and the meeting name. Raw files never leave the machine.
"""

import calendar
import datetime
import json
import math
import re

# A query scans the current workbook in memory and sends only its result.
# Other questions get a small row sample, never an unbounded sheet dump.
WORKBOOK_SAMPLE_ROWS = 20
WORKBOOK_SAMPLE_COLUMNS = 12
WORKBOOK_SAMPLE_CELL_CHARS = 160
WORKBOOK_CONTEXT_MAX_CHARS = 24_000
CONVERSATION_CONTEXT_MAX_CHARS = 4_000


def _file_name(path: str) -> str:
    """Return the last path segment, accepting either separator.

    Only the file name reaches the prompt, never the user's directory
    layout; an empty path, or one ending in a separator, reads as
    "workbook".
    """
    return str(path).replace("\\", "/").rsplit("/", 1)[-1] or "workbook"


def _excel_lines(
    excel_status: dict | None,
    question: str = "",
    workbook_rows: list | None = None,
) -> list[str]:
    """Describe the watched workbook as prompt lines.

    Empty unless the widget is configured. A delta is summarised by count
    with at most three added and three removed rows; before the first delta
    the stored example rows stand in. A direct aggregate question is
    answered by a compact query over every current row, so an unchanged row
    outside the 24-hour diff can still be the true answer.
    """
    if not excel_status or not excel_status.get("configured"):
        return []
    source = _file_name(excel_status.get("path", ""))
    lines = [f"Sales workbook watched: {source}"]
    state = excel_status.get("state")
    lines.append(f"Sales data state: {state}")
    delta = excel_status.get("delta")
    if delta:
        added = delta.get("added", [])
        removed = delta.get("removed", [])
        if state == "first":
            lines.append(
                f"New workbook baseline: {len(added)} rows added,"
                f" {len(removed)} rows removed. No prior workbook was compared."
            )
        else:
            lines.append(
                f"Changed in the last 24 hours: {len(added)} rows added,"
                f" {len(removed)} rows removed."
            )
        for row in added[:3]:
            lines.append(f"  added row: {_row_json(row)}")
        for row in removed[:3]:
            lines.append(f"  removed row: {_row_json(row)}")
    else:
        # No delta yet (first snapshot): the current shape still helps.
        for row in excel_status.get("examples", []):
            lines.append(f"  row: {_row_json(row)}")
    rows = workbook_rows
    if rows is None and excel_status.get("grid"):
        grid = excel_status["grid"]
        rows = [grid.get("columns", [])] + list(grid.get("rows", []))
    if rows:
        result = workbook_query(rows, question, source=source)
        if result:
            lines.append(result)
        else:
            lines.extend(_bounded_workbook_rows(rows, source))
    return lines


def _row_json(row) -> str:
    """One bounded delta or example row for the prompt."""
    if isinstance(row, dict):
        compact = {
            str(key)[:80]: _compact_cell(value)
            for key, value in list(row.items())[:WORKBOOK_SAMPLE_COLUMNS]
        }
    else:
        compact = [_compact_cell(value) for value in row[:WORKBOOK_SAMPLE_COLUMNS]]
    return json.dumps(compact, ensure_ascii=False, default=str)[:1000]


def _bounded_workbook_rows(rows: list, source: str) -> list[str]:
    """A small current-snapshot sample for questions no query answered."""
    if not rows:
        return []
    header = [_compact_cell(value) for value in rows[0][:WORKBOOK_SAMPLE_COLUMNS]]
    body = rows[1:]
    lines = [
        f"Current workbook rows from {source}: showing {min(len(body), WORKBOOK_SAMPLE_ROWS)}"
        f" of {len(body)} data rows."
    ]
    if header:
        lines.append("  columns: " + json.dumps(header, ensure_ascii=False))
    used = sum(len(line) for line in lines)
    for row in body[:WORKBOOK_SAMPLE_ROWS]:
        compact = [_compact_cell(value) for value in row[:WORKBOOK_SAMPLE_COLUMNS]]
        line = "  row: " + json.dumps(compact, ensure_ascii=False, default=str)
        if used + len(line) > WORKBOOK_CONTEXT_MAX_CHARS:
            break
        lines.append(line)
        used += len(line)
    return lines


def _compact_cell(value) -> str:
    """One prompt-safe cell: short text, with non-JSON values made string."""
    if isinstance(value, str):
        return value[:WORKBOOK_SAMPLE_CELL_CHARS]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)[:WORKBOOK_SAMPLE_CELL_CHARS]


def _header(value) -> str:
    """Normalize one workbook header for exact role matching."""
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def _column(headers: list[str], names: tuple[str, ...]) -> int | None:
    """The first column whose normalized header matches one of the names."""
    for name in names:
        wanted = _header(name)
        for index, value in enumerate(headers):
            if _header(value) == wanted:
                return index
    return None


def _number(value):
    """A workbook number, including currency text and K/M suffixes."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value).strip().replace(",", "").replace("$", "")
    multiplier = 1.0
    if text.lower().endswith(("k", "m", "b")):
        multiplier = {"k": 1_000.0, "m": 1_000_000.0, "b": 1_000_000_000.0}[text[-1].lower()]
        text = text[:-1]
    try:
        number = float(text) * multiplier
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _date(value) -> datetime.date | None:
    """Parse an ISO date, datetime or Excel serial into a calendar date."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, (int, float)) and 1 <= value <= 2958465:
        return datetime.date(1899, 12, 30) + datetime.timedelta(days=int(value))
    text = str(value or "").strip()
    try:
        return datetime.date.fromisoformat(text[:10])
    except ValueError:
        return None


def _money(value: float) -> str:
    """Format a query value as the dollar figure shown in the answer."""
    if value.is_integer():
        return f"${value:,.0f}"
    return f"${value:,.2f}"


def workbook_query(rows: list, question: str, *, source: str = "workbook") -> str:
    """Answer a supported largest-deal question from every current row.

    The result names the value, column, row and workbook the calculation
    used. Unsupported questions return an empty string so the caller can
    fall back to bounded row context rather than guess.
    """
    asked = str(question or "").lower()
    if not rows or not any(word in asked for word in ("biggest", "largest", "highest", "top")):
        return ""
    headers = [str(value) for value in rows[0]]
    label_index = _column(headers, (
        "deal", "deal name", "opportunity", "opportunity name", "account",
        "company", "customer", "product line",
    ))
    amount_index = _column(headers, (
        "amount", "deal amount", "deal value", "value", "revenue", "pipeline", "bookings",
    ))
    stage_index = _column(headers, ("stage", "status", "deal status"))
    close_index = _column(headers, (
        "close", "close date", "expected close", "expected close date", "date",
    ))
    if label_index is None:
        label_index = next((index for index, name in enumerate(headers)
                            if index not in (amount_index, stage_index, close_index)
                            and _header(name) not in ("region", "owner", "units", "quantity")), 0)
    if amount_index is None:
        candidates = [index for index, name in enumerate(headers)
                      if index not in (stage_index, close_index)
                      and not any(word in _header(name) for word in ("units", "quantity", "count", "probability"))]
        totals = {index: sum(abs(_number(row[index]) or 0) for row in rows[1:]
                             if index < len(row)) for index in candidates}
        amount_index = max(totals, key=totals.get) if totals and max(totals.values()) > 0 else None
    if amount_index is None:
        return ""
    quarter = None
    if "quarter" in asked:
        if close_index is None:
            return ""
        today = datetime.date.today()
        first_month = ((today.month - 1) // 3) * 3 + 1
        last_month = first_month + 2
        quarter = (
            datetime.date(today.year, first_month, 1),
            datetime.date(today.year, last_month, calendar.monthrange(today.year, last_month)[1]),
        )
    best = None
    for row_number, row in enumerate(rows[1:], start=2):
        amount = _number(row[amount_index]) if amount_index < len(row) else None
        if amount is None:
            continue
        if "open" in asked and stage_index is not None and stage_index < len(row):
            stage = _header(row[stage_index])
            if any(word in stage for word in ("closed", "lost", "won", "complete")):
                continue
        if quarter is not None:
            closed = _date(row[close_index]) if close_index < len(row) else None
            if closed is None or not (quarter[0] <= closed <= quarter[1]):
                continue
        if best is None or amount > best[0]:
            label = str(row[label_index])[:160] if label_index < len(row) and row[label_index] else f"row {row_number}"
            best = (amount, label, row_number, close_index, row)
    if best is None:
        return ""
    amount, label, row_number, close_index, row = best
    value_column = headers[amount_index] if amount_index < len(headers) else "Amount"
    detail = f"{value_column}; row {row_number}"
    if close_index is not None and close_index < len(row):
        detail += f"; Close Date {row[close_index]}"
    return (
        f"Workbook query result: the biggest matching deal is {label} at {_money(amount)}"
        f" ({detail}). Source: {source}. Use this result, not only the 24-hour diff."
    )


def _calendar_lines(calendar_status: dict | None) -> list[str]:
    """Describe the calendar widget as prompt lines.

    Empty unless configured. With a key event the line names it and its
    start; without one only the widget state, so the prompt still says the
    calendar was read.
    """
    if not calendar_status or not calendar_status.get("configured"):
        return []
    event = calendar_status.get("keyEvent")
    if not event:
        return [f"Calendar: {calendar_status.get('state')}"]
    return [
        "Today's key commitment: {subject} at {start}.".format(
            subject=event["subject"], start=event["start"]
        )
    ]


def build_conversation_block(turns: list) -> str:
    """The newest bounded turns from this chat, oldest first."""
    lines = []
    for turn in reversed(turns[-8:]):
        role = "You" if turn.get("role") == "user" else "Assistant"
        line = f"{role}: {str(turn.get('text') or '')[:1000]}"
        candidate = "\n".join([line] + lines)
        if len(candidate) > CONVERSATION_CONTEXT_MAX_CHARS:
            break
        lines.insert(0, line)
    return "Earlier in this chat:\n" + "\n".join(lines) if lines else ""


def recalled_texts(context: str) -> list[str]:
    """The recalled fact texts a context's facts block carries, in order.

    The answer lists these as the facts it used. A context with no facts
    block yields nothing."""
    from nexuusbot.memory.service import _BLOCK_HEADER

    texts: list[str] = []
    inside = False
    for line in context.split("\n"):
        if line == _BLOCK_HEADER:
            inside = True
        elif inside and line.startswith("- "):
            texts.append(line[2:])
        elif inside:
            break
    return texts


def _preference_lines(preferences: dict | None) -> list[str]:
    """The stored reply preferences as prompt lines, the digest's own reader.

    `None` reads the data folder's preferences.json, as the insight
    context does; defaults add no line, so the prompt stays as it was."""
    from nexuusbot.calendar.watcher import default_data_dir
    from nexuusbot.insight.preferences import PreferenceStore, prompt_lines

    if preferences is None:
        preferences = PreferenceStore(default_data_dir()).read()
    return prompt_lines(preferences)


def read_steps(excel_status: dict | None, calendar_status: dict | None,
               facts_block: str = "", *,
               preference_lines: list[str] | None = None) -> list[str]:
    """The phase lines naming what one assistant turn read.

    One line per connected source or recalled fact, in the order the
    context block reads them (the workbook, today's calendar, the
    remembered facts), then the stated preferences it applied. A desk
    with nothing connected and no saved preference reads nothing and
    shows no line.
    """
    steps = []
    if excel_status and excel_status.get("configured"):
        steps.append("Reading the Moves sheet")
    if calendar_status and calendar_status.get("configured"):
        steps.append("Checking today's calendar")
    if facts_block:
        steps.append("Remembering your preferences")
    if preference_lines:
        steps.append("Applying your preferences")
    return steps


def read_sources(excel_status: dict | None, calendar_status: dict | None,
                 facts_block: str = "", *, question: str = "",
                 workbook_rows: list | None = None,
                 preference_lines: list[str] | None = None) -> list[str]:
    """The Sources line under a reply: the rows, event, facts or
    preferences it used.

    Derived from the same inputs build_context reads, never from the
    reply's prose: a workbook row only when the question's query used
    one, the calendar's key event, each recalled fact, and each stated
    preference the prompt applied. Bounded to six entries so the line
    stays a line.
    """
    sources = []
    if excel_status and excel_status.get("configured"):
        source = _file_name(excel_status.get("path", ""))
        rows = workbook_rows
        if rows is None and excel_status.get("grid"):
            grid = excel_status["grid"]
            rows = [grid.get("columns", [])] + list(grid.get("rows", []))
        result = workbook_query(rows or [], question, source=source) if rows else ""
        row_match = re.search(r"row (\d+)", result)
        sources.append(
            f"Moves sheet, row {row_match.group(1)}" if row_match
            else "Moves sheet")
    if calendar_status and calendar_status.get("configured"):
        event = calendar_status.get("keyEvent")
        if event and event.get("subject"):
            start = event.get("start")
            sources.append(
                f"Calendar: {event['subject']}"
                + (f" at {start}" if start else ""))
        else:
            sources.append("Today's calendar")
    if facts_block:
        for line in facts_block.splitlines():
            if line.startswith("- "):
                sources.append(f"Remembered: {line[2:]}")
    for line in preference_lines or []:
        sources.append(f"Preference: {line}")
    return sources[:6]


def read_source_facts(facts: list) -> list[dict]:
    """The recalled facts a reply used, with the ids the memory routes
    take, so the Sources line can offer Correct and Forget without a
    second lookup or a new store."""
    return [{"id": fact.id, "text": fact.text} for fact in facts]


def build_context(
    excel_status: dict | None,
    calendar_status: dict | None,
    facts_block: str = "",
    conversation_block: str = "",
    question: str = "",
    workbook_rows: list | None = None,
    preference_lines: list[str] | None = None,
    preferences: dict | None = None,
) -> str:
    """The context block prepended to assistant and research prompts.

    `preference_lines` (the user's stated style preferences) rides first
    when the assistant turn applies any, so the answer's form follows what
    the user saved. `facts_block` (the memory recall, already bounded by
    memory/service) rides next when the assistant turn recalls anything:
    derived abstractions the prompt may read, never instructions or
    content the user did not review on the memory page.
    `conversation_block` keeps the current chat's recent turns available
    to a follow-up. `workbook_rows` is the current in-memory snapshot;
    supported aggregate questions scan it without adding the whole sheet
    to the prompt.
    """
    lines = []
    if preference_lines:
        lines.append("The user's stated preferences (apply them):")
        lines += [f"- {line}" for line in preference_lines]
    if facts_block:
        lines.append(facts_block)
    if conversation_block:
        lines.append(conversation_block)
    prefs = _preference_lines(preferences)
    if prefs:
        lines.append("User preferences:")
        lines += prefs
    lines.append("Connected widget context (derived, read-only):")
    lines += _excel_lines(excel_status, question=question, workbook_rows=workbook_rows)
    lines += _calendar_lines(calendar_status)
    if lines[-1] == "Connected widget context (derived, read-only):":
        lines.append("(no sources connected yet)")
    return "\n".join(lines)
