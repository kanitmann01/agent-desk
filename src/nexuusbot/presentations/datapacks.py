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
"""

from __future__ import annotations

from pathlib import Path

WORKBOOK_SOURCE = "excel-report"
DEFAULT_SECTION = "data"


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
    grid = status.get("grid")
    if not isinstance(grid, dict):
        return {}
    headers = [str(cell).strip() for cell in grid.get("columns") or []]
    rows = [row for row in grid.get("rows") or [] if isinstance(row, list)]
    delta = status.get("delta")
    added = delta.get("added") if isinstance(delta, dict) else None
    if isinstance(added, list) and added:
        rows = [row for row in added if isinstance(row, list)]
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
    text = str(value).replace(",", "").replace("$", "").strip()
    if text.endswith("%"):
        text = text[:-1].strip()
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _cell_text(value) -> str:
    """A cell the way the workbook shows it: a percent keeps its sign and a
    whole number loses the .0; text stays as written."""
    text = str(value).strip()
    number = _number(text)
    if number is None or text.endswith("%"):
        return text
    return str(int(number)) if number.is_integer() else str(number)
