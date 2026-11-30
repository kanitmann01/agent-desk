"""The setup preview reads the sheet the manager chose, not the first tab."""

import io
import zipfile

from nexuusbot.plugins.preview import preview_table
from tests import excel_fixtures

_SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def _second_sheet_xml(rows):
    """A worksheet part with inline strings, so no shared-string table is needed."""
    body = []
    for r, row in enumerate(rows, start=1):
        cells = []
        for c, value in enumerate(row):
            ref = f"{'AB'[c]}{r}"
            if isinstance(value, str):
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
        body.append(f'<row r="{r}">{"".join(cells)}</row>')
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<worksheet xmlns="{_SHEET_NS}"><sheetData>{"".join(body)}</sheetData></worksheet>'
    ).encode()


def _two_sheet_xlsx(tmp_path):
    """The one-sheet fixture plus a second tab named "Second"."""
    single = excel_fixtures.make_xlsx([["Region", "Booked"], ["East", 10]])
    second = _second_sheet_xml([["Team", "Hours"], ["Ops", 7], ["Dev", 3]])
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(single)) as src, zipfile.ZipFile(out, "w") as dst:
        for name in src.namelist():
            data = src.read(name)
            if name == "xl/workbook.xml":
                data = data.replace(
                    b"</sheets>",
                    b'<sheet name="Second" sheetId="2" r:id="rId3" '
                    b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/></sheets>',
                )
            elif name == "xl/_rels/workbook.xml.rels":
                data = data.replace(
                    b"</Relationships>",
                    b'<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/></Relationships>',
                )
            elif name == "[Content_Types].xml":
                data = data.replace(
                    b"</Types>",
                    b'<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
                )
            dst.writestr(name, data)
        dst.writestr("xl/worksheets/sheet2.xml", second)
    path = tmp_path / "two.xlsx"
    path.write_bytes(out.getvalue())
    return path


def test_preview_reads_the_chosen_sheet_not_the_first(tmp_path):
    book = _two_sheet_xlsx(tmp_path)
    preview = preview_table(book, sheet="Second", header_row=1, range_text=None, limit=20)
    assert preview["sheets"] == ["Data", "Second"]
    assert preview["sheet"] == "Second"
    assert preview["headers"] == ["Team", "Hours"]
    assert preview["rows"] == [["Ops", "7"], ["Dev", "3"]]


def test_preview_without_a_choice_still_reads_the_first_sheet(tmp_path):
    book = _two_sheet_xlsx(tmp_path)
    preview = preview_table(book, sheet=None, header_row=1, range_text=None, limit=20)
    assert preview["sheet"] == "Data"
    assert preview["headers"] == ["Region", "Booked"]
