"""A minimal .xlsx reader on the standard library alone.

Scope, on purpose: one worksheet (the first by declared tab order, or
whichever sheet a caller names), cell values only (numbers and text,
including formula cached values), no merged-cell semantics. Percent and
date number formats are the one style read: a percent cell surfaces as
"45%" and a date serial as its ISO date, so the deck shows what the
spreadsheet shows. Rows still go in and out as values for the delta
contract to hash. A workbook we cannot open raises WorkbookUnreadable so
the widget can say why in plain language.
"""

import io
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, timedelta

from nexuusbot.excel.core import WorkbookUnreadable

_COLUMN = re.compile(r"([A-Z]+)")
_DATE_EPOCH = date(1899, 12, 30)
_DATE_FORMATS = frozenset(range(14, 23)) | {45, 46, 47}
_DATE_TOKENS = re.compile(r"[ymdhs]", re.IGNORECASE)
_PERCENT_DECIMALS = re.compile(r"0(?:\.(0+))?%")
_QUOTED = re.compile(r'"[^"]*"|\[[^\]]*\]|\\.')


def _local(tag: str) -> str:
    """Element local name: the spreadsheet namespaces are irrelevant here."""
    return tag.rsplit("}", 1)[-1]


def _column_index(cell_ref: str) -> int:
    """'A' -> 0, 'B' -> 1, 'AA' -> 26; 0 when the ref has no letters."""
    match = _COLUMN.match(cell_ref or "")
    if not match:
        return 0
    index = 0
    for ch in match.group(1):
        index = index * 26 + (ord(ch) - 64)
    return index - 1


def _read_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    """The shared string table, in cell-index order.

    An absent part is an empty list: a workbook that keeps every string inline is
    valid and has no table.
    """
    try:
        raw = zf.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    strings: list[str] = []
    for _event, elem in ET.iterparse(io.BytesIO(raw), events=("end",)):
        if _local(elem.tag) == "si":
            strings.append("".join(t.text or "" for t in elem.iter() if _local(t.tag) == "t"))
            elem.clear()
    return strings


def _read_cell_formats(zf: zipfile.ZipFile) -> tuple[list[int], dict[int, str]]:
    """Each cellXfs entry's numFmtId, plus the custom format codes.

    A workbook with no styles part, or one this parser cannot read, keeps
    the values-only read: formats are an optional extra, never a reason to
    refuse a file.
    """
    try:
        root = ET.fromstring(zf.read("xl/styles.xml"))
    except (KeyError, ET.ParseError):
        return [], {}
    codes: dict[int, str] = {}
    formats: list[int] = []
    for child in root:
        name = _local(child.tag)
        if name == "numFmts":
            for fmt in child:
                try:
                    codes[int(fmt.get("numFmtId") or "0")] = fmt.get("formatCode") or ""
                except ValueError:
                    continue
        elif name == "cellXfs":
            for xf in child:
                try:
                    formats.append(int(xf.get("numFmtId") or "0"))
                except ValueError:
                    formats.append(0)
    return formats, codes


def _percent_digits(code: str, fmt_id: int) -> int:
    """How many decimals a percent format shows: 0% none, 0.00% two."""
    if fmt_id == 9:
        return 0
    if fmt_id == 10:
        return 2
    match = _PERCENT_DECIMALS.search(_QUOTED.sub("", code))
    return len(match.group(1) or "") if match else 0


def _formatted_number(value: float, formats: list[int], codes: dict[int, str],
                      style: str | None) -> float | str:
    """A styled number the way its format shows it.

    Percent and date formats are the two the reader keeps: 0.45 with a
    percent format is "45%", and a date serial is its calendar date.
    Every other cell keeps the plain number the delta hashes.
    """
    try:
        index = int(style or "0")
    except ValueError:
        return value
    fmt_id = formats[index] if 0 <= index < len(formats) else 0
    code = codes.get(fmt_id, "")
    if fmt_id in (9, 10) or "%" in code:
        return f"{value * 100:.{_percent_digits(code, fmt_id)}f}%"
    if fmt_id in _DATE_FORMATS or _DATE_TOKENS.search(_QUOTED.sub("", code)):
        if value >= 0:
            return (_DATE_EPOCH + timedelta(days=int(value))).isoformat()
    return value


_R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _workbook_and_targets(zf: zipfile.ZipFile):
    """workbook.xml and its rels' id -> part-target map, or None.

    None when either part cannot be read: every caller has a fallback
    (the sorted archive-name order), so an unreadable declaration is
    never a crash on its own.
    """
    try:
        workbook = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    except (KeyError, ET.ParseError):
        return None
    targets = {
        rel.get("Id"): rel.get("Target") or ""
        for rel in rels
        if _local(rel.tag) == "Relationship"
    }
    return workbook, targets


def _sheet_part(sheet, targets: dict, carried: set) -> str | None:
    """One declared sheet's archive part, or None when it is not carried."""
    target = targets.get(sheet.get(_R_NS + "id") or "")
    if not target:
        return None
    part = target[1:] if target.startswith("/") else f"xl/{target}"
    return part if part in carried else None


def _declared_first_sheet(zf: zipfile.ZipFile, names: list[str]) -> str | None:
    """The first worksheet by the workbook's declared tab order.

    workbook.xml lists the tabs in display order; its rels map each
    sheet's r:id to the worksheet part. None when the declaration or the
    rels cannot be read, or when no declared sheet resolves to a part we
    carry: the caller falls back to the archive-name order.
    """
    declared = _workbook_and_targets(zf)
    if declared is None:
        return None
    workbook, targets = declared
    carried = set(names)
    for sheet in workbook.iter():
        if _local(sheet.tag) != "sheet":
            continue
        part = _sheet_part(sheet, targets, carried)
        if part:
            return part
    return None


def _declared_sheet_names(zf: zipfile.ZipFile) -> list[str]:
    """The declared tab names in display order; [] when unreadable."""
    declared = _workbook_and_targets(zf)
    if declared is None:
        return []
    workbook, _targets = declared
    return [
        sheet.get("name") or ""
        for sheet in workbook.iter()
        if _local(sheet.tag) == "sheet"
    ]


def sheet_names(data: bytes) -> list[str]:
    """The workbook's sheet names, in declared tab order.

    A workbook whose declaration cannot be read answers []: the caller
    says so instead of inventing tabs.
    """
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return []
    with zf:
        return _declared_sheet_names(zf)


def sheet_names_file(path) -> list[str]:
    """The sheet names of a workbook file; [] when it cannot be read."""
    from pathlib import Path

    try:
        data = Path(path).read_bytes()
    except OSError:
        return []
    return sheet_names(data)


def _named_sheet_part(zf: zipfile.ZipFile, names: list[str], wanted: str) -> str:
    """The archive part of the sheet whose declared name is `wanted`.

    A name the workbook does not declare, or declares for a part we do
    not carry, is the unreadable cause: the mapping sheet validates
    against this same rule before anything is saved.
    """
    declared = _workbook_and_targets(zf)
    if declared is not None:
        workbook, targets = declared
        carried = set(names)
        for sheet in workbook.iter():
            if _local(sheet.tag) != "sheet":
                continue
            if sheet.get("name") != wanted:
                continue
            part = _sheet_part(sheet, targets, carried)
            if part:
                return part
    raise WorkbookUnreadable(f'no sheet named "{wanted}" in the workbook')


def _first_sheet_name(zf: zipfile.ZipFile) -> str:
    """The archive path of the worksheet to read.

    The workbook's declared tab order decides (a tab reorder in Excel
    keeps part names but rewrites workbook.xml); only when the
    declaration cannot be resolved does the sorted archive name pick. A
    workbook with no worksheet raises WorkbookUnreadable.
    """
    names = sorted(n for n in zf.namelist() if n.startswith("xl/worksheets/") and n.endswith(".xml"))
    if not names:
        raise WorkbookUnreadable("no worksheet inside the workbook")
    return _declared_first_sheet(zf, names) or names[0]


def parse_workbook_bytes(data: bytes, sheet: str | None = None) -> list[list]:
    """Parse one worksheet into rows of float/str values.

    With no sheet name (the default) the first declared tab is read,
    exactly as before a sheet argument existed. A named sheet resolves
    through the same declaration; an unknown name raises
    WorkbookUnreadable. File input is a trust boundary: anything
    malformed in the parts a real workbook needs (torn XML, a
    shared-string index pointing past the table) becomes
    WorkbookUnreadable, the amber cause, never an exception escaping to
    the page.
    """
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise WorkbookUnreadable("that file is not a .xlsx workbook") from exc
    try:
        with zf:
            shared = _read_shared_strings(zf)
            formats, codes = _read_cell_formats(zf)
            names = sorted(
                n for n in zf.namelist() if n.startswith("xl/worksheets/") and n.endswith(".xml")
            )
            if not names:
                raise WorkbookUnreadable("no worksheet inside the workbook")
            part = _named_sheet_part(zf, names, sheet) if sheet else _first_sheet_name(zf)
            sheet_raw = zf.read(part)
    except WorkbookUnreadable:
        raise
    except (KeyError, ET.ParseError, IndexError, ValueError) as exc:
        raise WorkbookUnreadable("the workbook's parts could not be read") from exc

    rows: list[list] = []
    row: list = []
    inline_text: list[str] = []
    cell_index = 0
    cell_inline = False
    try:
        for event, elem in ET.iterparse(io.BytesIO(sheet_raw), events=("start", "end")):
            tag = _local(elem.tag)
            if event == "start":
                if tag == "c":
                    cell_index = _column_index(elem.get("r", ""))
                    cell_inline = elem.get("t", "") == "inlineStr"
                continue
            if tag == "t" and cell_inline:
                inline_text.append(elem.text or "")
            elif tag == "c":
                value = ("".join(inline_text) if cell_inline
                         else _cell_value(elem, shared, formats, codes))
                if cell_index >= len(row):
                    row.extend([""] * (cell_index + 1 - len(row)))
                row[cell_index] = value
                inline_text = []
                cell_inline = False
                elem.clear()
            elif tag == "row":
                if row and any(v != "" for v in row):
                    rows.append(row)
                row = []
                elem.clear()
    except (ET.ParseError, IndexError, ValueError) as exc:
        raise WorkbookUnreadable(f"the worksheet could not be parsed: {exc}") from exc
    return rows


def _cell_value(elem, shared: list[str], formats: list[int], codes: dict[int, str]):
    """One cell's value: shared string, boolean, number, or raw text."""
    kind = elem.get("t", "n")
    if kind == "inlineStr":
        return ""  # already collected from the <is><t> children
    v = next((child for child in elem if _local(child.tag) == "v"), None)
    if v is None or v.text is None:
        return ""
    if kind == "s":
        return shared[int(v.text)]
    if kind == "b":
        return "TRUE" if v.text.strip() == "1" else "FALSE"
    try:
        return _formatted_number(float(v.text), formats, codes, elem.get("s"))
    except ValueError:
        return v.text  # cached formula text, error tokens


def parse_workbook_file(path, sheet: str | None = None) -> list[list]:
    """Read a (shadow) workbook file and parse it, one named sheet or the first."""
    from pathlib import Path

    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise WorkbookUnreadable(f"could not read {Path(path).name}") from exc
    return parse_workbook_bytes(data, sheet)
