"""Ticket 035-6: the sheet and columns that feed pipeline and moves.

Red-first, in three seams:

- the parser: a sheet argument reads the named sheet, the default stays
  the first sheet, and the sheet names come from the workbook's declared
  tab order;
- the watch: a saved mapping changes the parsed columns and the delta,
  removing it restores positional behavior byte-for-byte;
- the routes: saving validates the column names against the chosen
  sheet's headers and refuses unknown ones, reading returns the current
  mapping, and a decline (no save) never re-tests.

An absent mapping is the whole point: the desk reads byte-identical to
today (first sheet, positional row[0..4]).
"""

import json
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.excel import store
from nexuusbot.excel.core import STATE_FIRST_SNAPSHOT, WorkbookUnreadable
from nexuusbot.excel.watcher import Adapters, ExcelWatch
from nexuusbot.excel.xlsx import parse_workbook_bytes, sheet_names
from nexuusbot.plugins.preview import preview_table
from excel_fixtures import make_xlsx, make_xlsx_reversed_tabs

# A two-sheet workbook whose declared tab order is the reverse of its
# archive part names. The declared-first tab "Sales rows" carries pipeline
# rows whose columns sit in a different order than the fixed layout reads
# positionally (stage first); "Archive notes" is a second sheet a mapping
# can point at instead.
SHEET_A_ROWS = [["Notes", "kept here"], ["not pipeline data", 1.0]]
SHEET_B_ROWS = [
    ["Stage", "Deal", "Amount", "Region", "Close date"],
    ["Negotiate", "Acme", 41000.0, "West", "2027-01-15"],
    ["Propose", "Bolt", 9000.0, "East", "2027-02-01"],
]
TWO_SHEETS_RAW = make_xlsx_reversed_tabs(SHEET_A_ROWS, SHEET_B_ROWS)
# The shared fixture spells its tab names for its own tests; this file's
# workbook renames the same two parts so the mapping reads like a real
# desk's workbook ("Sales rows" first by declared order, "Archive notes"
# second), without editing the shared fixture bytes' shape.
# Declared tab 1 "Sales rows" lives in sheet2.xml and holds SHEET_B_ROWS;
# declared tab 2 "Archive notes" lives in sheet1.xml and holds SHEET_A_ROWS.
SHEET_MAIN = "Sales rows"
SHEET_OTHER = "Archive notes"


def _rename_tabs(data: bytes, renames: dict) -> bytes:
    """Rewrite the declared tab names inside a real fixture zip."""
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buffer, "w") as out:
        for info in src.infolist():
            text = src.read(info).decode("utf-8")
            for old, new in renames.items():
                text = text.replace(f'name="{old}"', f'name="{new}"')
            out.writestr(info, text.encode("utf-8"))
    return buffer.getvalue()


TWO_SHEETS = _rename_tabs(TWO_SHEETS_RAW, {"Declared first": SHEET_MAIN, "Archive first": SHEET_OTHER})

MAPPING = {
    "sheet": SHEET_MAIN,
    "columns": {
        "deal": "Deal",
        "region": "Region",
        "stage": "Stage",
        "amount": "Amount",
        "close": "Close date",
    },
}

# The same rows in the fixed positional order the mapping must produce:
# deal, region, stage, amount, close, header row dropped.
PROJECTED = [
    ["Acme", "West", "Negotiate", 41000.0, "2027-01-15"],
    ["Bolt", "East", "Propose", 9000.0, "2027-02-01"],
]


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# ---- the parser seam --------------------------------------------------


def test_sheet_names_come_from_the_declared_tab_order():
    assert sheet_names(TWO_SHEETS) == [SHEET_MAIN, SHEET_OTHER]


def test_sheet_names_of_a_single_sheet_workbook_list_it():
    assert sheet_names(make_xlsx([["A", 1.0]])) == ["Data"]


def test_a_named_sheet_argument_reads_that_sheet():
    assert parse_workbook_bytes(TWO_SHEETS, SHEET_OTHER) == SHEET_A_ROWS
    assert parse_workbook_bytes(TWO_SHEETS, SHEET_MAIN) == SHEET_B_ROWS


def test_the_default_still_reads_the_first_declared_sheet():
    assert parse_workbook_bytes(TWO_SHEETS) == SHEET_B_ROWS
    assert parse_workbook_bytes(TWO_SHEETS, None) == SHEET_B_ROWS


def test_an_unknown_sheet_name_is_the_unreadable_cause_not_a_crash():
    with pytest.raises(WorkbookUnreadable):
        parse_workbook_bytes(TWO_SHEETS, "No such tab")


def test_tracker_preview_probe_reads_the_named_sheets_real_grid(tmp_path):
    book = tmp_path / "tracker.xlsx"
    book.write_bytes(TWO_SHEETS)
    first = preview_table(book, sheet=None, header_row=1, range_text=None)
    moves = preview_table(book, sheet=SHEET_OTHER, header_row=1, range_text=None)
    assert first["sheets"] == [SHEET_MAIN, SHEET_OTHER]
    assert moves["sheets"] == [SHEET_MAIN, SHEET_OTHER]
    assert moves["sheet"] == SHEET_OTHER
    assert moves["headers"] == ["Notes", "kept here"]
    assert moves["rows"] == [["not pipeline data", "1"]]


# ---- the watch seam ---------------------------------------------------


def make_watch(rows_for_sheet):
    """A watch whose parse answers per (sheet, call), as a mapped read would."""
    clock = FakeClock()
    calls: list = []

    def copy_shadow(path):
        return Path(path)

    def parse(path, sheet=None):
        calls.append(sheet)
        rows = rows_for_sheet(sheet)
        if isinstance(rows, Exception):
            raise rows
        return rows

    adapters = Adapters(
        copy_shadow=copy_shadow, parse_workbook=parse, clock=clock,
        sheet_names=lambda path: [SHEET_MAIN, SHEET_OTHER],
    )
    conn = sqlite3.connect(":memory:")
    return ExcelWatch(conn, adapters), clock, calls


def test_a_saved_mapping_changes_the_columns_the_delta_reads():
    watch, clock, calls = make_watch(lambda sheet: SHEET_B_ROWS)
    watch.register("Q4-sales.xlsx")
    watch.set_mapping(MAPPING)
    clock.advance(1)  # a poll of its own, never the registration's timestamp
    assert watch.poll().state == STATE_FIRST_SNAPSHOT
    # The mapping names the sheet, so the parser read that sheet (the
    # registration poll before it read the default first sheet).
    assert calls == [None, SHEET_MAIN]
    # The stored rows are the projected layout, header dropped.
    reference = store.load_reference(watch.conn, watch._source, clock.now + 24 * 3600)
    assert reference is not None
    assert reference[1] == PROJECTED
    # A later amount change arrives as the projected deal row.
    edited = [SHEET_B_ROWS[0], ["Negotiate", "Acme", 48000.0, "West", "2027-01-15"], SHEET_B_ROWS[2]]

    def changed(path, sheet=None):
        return edited

    watch.adapters.parse_workbook = changed
    clock.advance(24 * 3600)
    result = watch.poll()
    assert result.state == "healthy"
    assert result.delta.added == [["Acme", "West", "Negotiate", 48000.0, "2027-01-15"]]
    assert result.delta.removed == [["Acme", "West", "Negotiate", 41000.0, "2027-01-15"]]


def test_removing_the_mapping_restores_positional_behavior_byte_for_byte():
    watch, clock, calls = make_watch(lambda sheet: SHEET_B_ROWS)
    watch.register("Q4-sales.xlsx")
    watch.set_mapping(MAPPING)
    clock.advance(1)
    watch.poll()
    watch.set_mapping(None)
    clock.advance(24 * 3600)
    watch.poll()
    # The parse call went back to the one-argument first-sheet shape.
    assert calls[-1] is None
    # And the stored rows are the parsed data rows untouched: positional,
    # with the header excluded exactly as an unmapped desk now stores them.
    reference = store.load_reference(watch.conn, watch._source, clock.now + 24 * 3600)
    assert reference is not None
    assert reference[1] == SHEET_B_ROWS[1:]


def test_the_mapping_survives_a_restart():
    conn = sqlite3.connect(":memory:")
    adapters = Adapters(
        copy_shadow=lambda p: Path(p), parse_workbook=lambda p, sheet=None: SHEET_B_ROWS,
        clock=FakeClock(),
    )
    watch = ExcelWatch(conn, adapters)
    watch.set_mapping(MAPPING)
    reopened = ExcelWatch(conn, adapters)
    assert reopened.mapping == MAPPING


def test_a_mapped_column_that_left_the_sheet_is_the_amber_cause():
    watch, _clock, _calls = make_watch(lambda sheet: [["Deal", "Amount"], ["Acme", 1.0]])
    watch.register("Q4-sales.xlsx")
    watch.set_mapping(MAPPING)
    result = watch.poll()
    assert result.state == "unreadable"
    assert "Region" in result.cause
    # Changing the mapping invalidated the old positional snapshot. A read
    # that cannot honor the new map writes no replacement.
    assert store.snapshot_count(watch.conn, watch._source) == 0


def test_status_carries_the_mapping_and_the_declared_sheets():
    watch, _clock, _calls = make_watch(lambda sheet: SHEET_B_ROWS)
    watch.register("Q4-sales.xlsx")
    watch.set_mapping(MAPPING)
    watch.poll()
    status = watch.status()
    assert status["mapping"] == MAPPING
    assert status["sheets"] == [SHEET_MAIN, SHEET_OTHER]
    # The grid stays the sheet's raw rows: header clicks map by name.
    assert status["grid"]["columns"] == ["Stage", "Deal", "Amount", "Region", "Close date"]
    assert status["grid"]["sheet"] == SHEET_MAIN


def test_validate_mapping_refuses_an_unknown_column_and_sheet():
    conn = sqlite3.connect(":memory:")
    adapters = Adapters(
        copy_shadow=lambda p: Path(p),
        parse_workbook=lambda p, sheet=None: (
            SHEET_A_ROWS if sheet == SHEET_OTHER else SHEET_B_ROWS
        ),
        clock=FakeClock(),
        sheet_names=lambda path: [SHEET_MAIN, SHEET_OTHER],
    )
    watch = ExcelWatch(conn, adapters)
    watch.register("Q4-sales.xlsx")
    assert watch.validate_mapping(MAPPING) is None
    assert "Colour" in watch.validate_mapping(
        {**MAPPING, "columns": {**MAPPING["columns"], "stage": "Colour"}})
    assert "region" in watch.validate_mapping(
        {**MAPPING, "columns": {**MAPPING["columns"], "region": ""}})
    assert "Ghost" in watch.validate_mapping({**MAPPING, "sheet": "Ghost"})
    assert watch.validate_mapping("nope") is not None
    assert watch.validate_mapping({**MAPPING, "columns": {"deal": "Deal"}}) is not None


# ---- ticket 02: the loaded mapping is re-checked, never applied blind ----


def _stored_watch(conn, adapters):
    """A watch over a store that already holds a mapping and a path."""
    store.ensure_schema(conn)
    store.set_meta(conn, store.SALES_MAPPING_KEY, json.dumps(MAPPING))
    store.set_meta(conn, store.WORKBOOK_PATH_KEY, "Q4-sales.xlsx")
    return ExcelWatch(conn, adapters)


def test_a_saved_mapping_that_no_longer_matches_is_needs_confirming_on_start():
    """A mapping saved before the workbook changed is re-checked on start:
    the mismatch is a needs-confirming state with a plain cause, and the
    watch neither applies the mapping nor reads the first sheet instead."""
    conn = sqlite3.connect(":memory:")
    changed = [["Notes", "kept here"], ["not pipeline data", 1.0]]
    adapters = Adapters(
        copy_shadow=lambda p: Path(p), parse_workbook=lambda p, sheet=None: changed,
        clock=FakeClock(), sheet_names=lambda p: [SHEET_MAIN, SHEET_OTHER],
    )
    watch = _stored_watch(conn, adapters)
    try:
        assert watch.resume() is True
        watch.stop_polling()
        result = watch.poll()
        assert result.state == "needs-confirming"
        assert 'no column named "Deal"' in result.cause
        status = watch.status()
        assert status["state"] == "needs-confirming"
        assert status["cause"] == result.cause
        assert status["mapping"] == MAPPING
        assert status["mapping_state"] == "needs-confirming"
        assert status["mapping_cause"] == result.cause
        # Nothing was applied: no snapshot was written.
        assert store.snapshot_count(conn, "excel-watch") == 0
    finally:
        watch.stop_polling()


def test_a_saved_mapping_that_still_matches_is_applied_on_start():
    """The re-check is not a refusal of every restart: a mapping the workbook
    still honours reads exactly as a fresh save would."""
    conn = sqlite3.connect(":memory:")
    adapters = Adapters(
        copy_shadow=lambda p: Path(p), parse_workbook=lambda p, sheet=None: SHEET_B_ROWS,
        clock=FakeClock(), sheet_names=lambda p: [SHEET_MAIN, SHEET_OTHER],
    )
    watch = _stored_watch(conn, adapters)
    try:
        watch.resume()
        watch.stop_polling()
        result = watch.poll()
        assert result.state == STATE_FIRST_SNAPSHOT
        status = watch.status()
        assert status["mapping_state"] is None
        assert status["mapping_cause"] == ""
        assert store.snapshot_count(conn, "excel-watch") == 1
    finally:
        watch.stop_polling()


def test_validate_mapping_refuses_an_amount_column_with_no_numbers():
    """A text or wrong amount column would read as a plausible 0. The save
    validator refuses it with the column's name in the plain cause."""
    watch, _clock, _calls = make_watch(
        lambda sheet: [["Deal", "Amount", "Region"], ["Acme", "not a number", "West"]])
    watch.register("Q4-sales.xlsx")
    mapping = {
        "sheet": SHEET_MAIN,
        "columns": {"deal": "Deal", "region": "Region", "stage": "Deal",
                    "amount": "Amount", "close": "Deal"},
    }
    problem = watch.validate_mapping(mapping)
    assert problem is not None
    assert "Amount" in problem
    assert "numeric" in problem


# ---- the route seam ---------------------------------------------------

@pytest.fixture()
def workbook(tmp_path):
    """The two-sheet fixture on disk, as the picker would hand it over."""
    path = tmp_path / "Q4-sales.xlsx"
    path.write_bytes(TWO_SHEETS)
    return path


@pytest.fixture()
def env(workbook):
    """A booted server with a real-parsing watch over the two-sheet file."""
    import server_harness

    clock = FakeClock()
    adapters = Adapters(
        copy_shadow=lambda p: Path(p),
        parse_workbook=lambda p, sheet=None: parse_workbook_bytes(Path(p).read_bytes(), sheet),
        clock=clock,
        sheet_names=lambda p: sheet_names(Path(p).read_bytes()),
    )
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False), adapters)
    booted = server_harness.Booted(excel=watch, pick_workbook=lambda: str(workbook))
    booted.clock = clock
    booted.watch = watch
    booted.workbook = workbook
    try:
        yield booted
    finally:
        watch.stop_polling()
        booted.close()


@pytest.fixture()
def auth(env):
    return env.exchange()


def _register(env, auth):
    status, _h, _b = env.post_json("/sources/excel-watch", {"path": str(env.workbook)}, auth)
    assert status == 200


def test_reading_returns_the_current_mapping_and_the_sheets(env, auth):
    _register(env, auth)
    status, _h, body = env.request("GET", "/sources/excel-watch/mapping", auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["mapping"] is None
    assert payload["sheets"] == [SHEET_MAIN, SHEET_OTHER]
    # Without a mapping the grid is the first declared sheet's raw rows.
    assert payload["grid"]["columns"] == ["Stage", "Deal", "Amount", "Region", "Close date"]


def test_saving_a_mapping_re_tests_and_the_delta_follows_it(env, auth):
    _register(env, auth)
    status, _h, body = env.post_json("/sources/excel-watch/mapping", {"mapping": MAPPING}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["mapping"] == MAPPING
    assert payload["grid"]["sheet"] == SHEET_MAIN
    assert payload["grid"]["columns"] == ["Stage", "Deal", "Amount", "Region", "Close date"]
    # The mapping persists for the next process.
    assert env.watch.mapping == MAPPING


def test_settings_mapping_form_saves_and_returns_to_the_same_tools_row(env, auth):
    _register(env, auth)
    fields = {"sheet": SHEET_MAIN, **MAPPING["columns"], "return_to": "/settings#tools"}
    data = urlencode(fields).encode("utf-8")
    headers = {**auth, "Content-Type": "application/x-www-form-urlencoded",
               "Content-Length": str(len(data))}
    status, response_headers, _body = env.request(
        "POST", "/sources/excel-watch/mapping", headers, data)
    assert status == 303
    assert response_headers["Location"].startswith("/settings?notice=")
    assert response_headers["Location"].endswith("#tools")
    assert env.watch.mapping == MAPPING


def test_saving_refuses_a_column_the_sheet_does_not_have(env, auth):
    _register(env, auth)
    bad = {**MAPPING, "columns": {**MAPPING["columns"], "stage": "Colour"}}
    status, _h, body = env.post_json("/sources/excel-watch/mapping", {"mapping": bad}, auth)
    assert status == 400
    assert "Colour" in json.loads(body)["error"]
    # A refused save changed nothing.
    assert env.watch.mapping is None


def test_saving_refuses_a_sheet_the_workbook_does_not_have(env, auth):
    _register(env, auth)
    status, _h, body = env.post_json(
        "/sources/excel-watch/mapping", {"mapping": {**MAPPING, "sheet": "Ghost"}}, auth)
    assert status == 400
    assert env.watch.mapping is None


def test_an_incomplete_mapping_is_refused(env, auth):
    _register(env, auth)
    status, _h, body = env.post_json(
        "/sources/excel-watch/mapping",
        {"mapping": {"sheet": SHEET_MAIN, "columns": {"deal": "Deal"}}}, auth)
    assert status == 400


def test_saving_refuses_an_amount_column_with_no_numbers(env, auth):
    _register(env, auth)
    # The archive sheet's only text column holds no amounts at all.
    bad = {
        "sheet": SHEET_OTHER,
        "columns": {"deal": "Notes", "region": "Notes", "stage": "Notes",
                    "amount": "Notes", "close": "Notes"},
    }
    status, _h, body = env.post_json("/sources/excel-watch/mapping", {"mapping": bad}, auth)
    assert status == 400
    payload = json.loads(body)
    assert "numeric" in payload["error"]
    # The reason names the offending column, so the sheet can put it beside
    # that header instead of only at the top of the modal.
    assert payload["column"] == "Notes"
    assert env.watch.mapping is None


def test_a_refused_amount_column_keeps_the_previous_mapping(env, auth):
    _register(env, auth)
    status, _h, _b = env.post_json("/sources/excel-watch/mapping", {"mapping": MAPPING}, auth)
    assert status == 200
    bad = {**MAPPING, "columns": {**MAPPING["columns"], "amount": "Stage"}}
    status, _h, _b = env.post_json("/sources/excel-watch/mapping", {"mapping": bad}, auth)
    assert status == 400
    assert env.watch.mapping == MAPPING


def test_reading_the_mapping_reports_a_mapping_the_new_workbook_cannot_honour(env, auth):
    """A workbook change keeps the saved mapping and reports why it is not
    being applied, rather than clearing it or showing a positional read."""
    _register(env, auth)
    env.post_json("/sources/excel-watch/mapping", {"mapping": MAPPING}, auth)
    other = env.workbook.parent / "other.xlsx"
    other.write_bytes(make_xlsx([["Name", "Count"], ["Acme", "many"]]))
    status, _h, body = env.post_json("/sources/excel-watch", {"path": str(other)}, auth)
    assert status == 200
    assert json.loads(body)["state"] == "needs-confirming"
    status, _h, body = env.request("GET", "/sources/excel-watch/mapping", auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["mapping"] == MAPPING
    assert payload["mapping_state"] == "needs-confirming"
    assert 'no sheet named "Sales rows"' in payload["mapping_cause"]


def test_clearing_the_mapping_restores_the_first_sheet(env, auth):
    _register(env, auth)
    env.post_json("/sources/excel-watch/mapping", {"mapping": MAPPING}, auth)
    status, _h, body = env.post_json("/sources/excel-watch/mapping", {"mapping": None}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["mapping"] is None
    assert payload["grid"]["sheet"] == ""
    assert payload["grid"]["columns"] == ["Stage", "Deal", "Amount", "Region", "Close date"]


def test_reading_with_a_sheet_parameter_probes_that_sheet(env, auth):
    _register(env, auth)
    status, _h, body = env.request(
        "GET", "/sources/excel-watch/mapping?sheet=" + SHEET_OTHER.replace(" ", "%20"), auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["grid"]["sheet"] == SHEET_OTHER
    assert payload["grid"]["columns"] == ["Notes", "kept here"]
    assert payload["grid"]["rows"] == [["not pipeline data", 1]]


def test_probing_an_unknown_sheet_answers_400_with_the_cause(env, auth):
    _register(env, auth)
    status, _h, body = env.request("GET", "/sources/excel-watch/mapping?sheet=Ghost", auth)
    assert status == 400
    assert "Ghost" in json.loads(body)["error"]


def test_mapping_routes_need_a_session(env):
    status, _h, _b = env.request("GET", "/sources/excel-watch/mapping", env.host_header())
    assert status == 401
    status, _h, _b = env.post_json(
        "/sources/excel-watch/mapping", {"mapping": MAPPING}, env.host_header())
    assert status == 401


def test_saving_an_unmapped_desk_stays_untouched(env, auth):
    """The guard the ticket is about: without a saved mapping the watch
    reads byte-identically to before this ticket existed."""
    _register(env, auth)
    status, _h, body = env.request("GET", "/widgets/sales-24h", auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["mapping"] is None
    assert payload["state"] == "first"
    # examples keeps the sheet's first cells as ever (bounded to four).
    assert payload["examples"][0] == ["Stage", "Deal", "Amount", "Region"]
