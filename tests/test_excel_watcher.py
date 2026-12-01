"""Watcher tests: poll, delta, amber states, staleness, against fakes.

The watcher never touches a real file here: the copier and parser are
fakes, the clock is frozen and advanced by hand, and the snapshot store
is a real in-memory SQLite database, because the store is the delta clock
and faking it would fake the thing under test.
"""

import sqlite3
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.excel import store
from nexuusbot.excel.core import WorkbookLocked, WorkbookUnreadable
from nexuusbot.excel.watcher import Adapters, ExcelWatch

BASE = [["Product", "Units"], ["Atlas", 41.0], ["Field", 12.0]]
CHANGED = [["Product", "Units"], ["Atlas", 44.0], ["Field", 12.0], ["Care", 7.0]]


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def make_watch(tmp_path, rows_by_poll: list, clock: FakeClock | None = None) -> ExcelWatch:
    """A watch whose file content changes per poll (as edits would)."""
    clock = clock or FakeClock()
    polls = iter(rows_by_poll)

    def copy_shadow(path):
        return Path(path)

    def parse(path):
        rows = next(polls)
        if isinstance(rows, Exception):
            raise rows
        return rows

    adapters = Adapters(copy_shadow=copy_shadow, parse_workbook=parse, clock=clock)
    conn = sqlite3.connect(":memory:")
    return ExcelWatch(conn, adapters), clock


def test_register_takes_the_first_snapshot_with_data_rows_as_added(tmp_path):
    watch, _clock = make_watch(tmp_path, [BASE])
    result = watch.register("Q4-sales.xlsx")
    assert result.state == "first"
    assert result.delta.added == BASE[1:]
    assert result.delta.removed == []
    assert result.rows_seen == 2
    assert store.snapshot_count(watch.conn, "excel-watch") == 1


def test_poll_after_24h_diffs_against_the_t24h_snapshot(tmp_path):
    watch, clock = make_watch(tmp_path, [BASE, CHANGED])
    watch.register("Q4-sales.xlsx")
    clock.advance(24 * 3600)
    result = watch.poll()
    assert result.state == "healthy"
    # The Atlas edit is one removed row plus one added row; Care is new.
    assert result.delta.added == [["Atlas", 44.0], ["Care", 7.0]]
    assert result.delta.removed == [["Atlas", 41.0]]
    assert result.delta.unchanged == 1


def test_a_refresh_reports_what_moved_since_the_previous_read(tmp_path):
    # The desk's Refresh reads the workbook again. That read must show the
    # change from the read before it: a baseline of one poll ago, not one
    # from 24 hours ago, so the card never sits at zero waiting for history.
    watch, clock = make_watch(tmp_path, [BASE, CHANGED])
    watch.register("Q4-sales.xlsx")
    clock.advance(60)  # a minute later, far inside the old window
    result = watch.poll()
    assert result.state == "healthy"
    delta = result.delta
    assert delta is not None
    assert delta.added == [["Atlas", 44.0], ["Care", 7.0]]
    assert delta.removed == [["Atlas", 41.0]]
    assert delta.unchanged == 1


def test_an_unchanged_refresh_is_an_empty_delta_not_a_first_view(tmp_path):
    watch, clock = make_watch(tmp_path, [BASE, BASE])
    watch.register("Q4-sales.xlsx")
    clock.advance(60)
    result = watch.poll()
    assert result.state == "healthy"
    assert result.delta is not None
    assert result.delta.is_empty
    # The header is consumed before the diff; two data rows are unchanged.
    assert result.delta.unchanged == len(BASE) - 1


def test_poll_before_24h_diffs_against_the_previous_read(tmp_path):
    watch, clock = make_watch(tmp_path, [BASE, CHANGED])
    watch.register("Q4-sales.xlsx")
    clock.advance(3600)
    result = watch.poll()
    # The baseline is the read before this one, not a 24-hour-old snapshot.
    # Every poll reports the change since the last poll, so a Refresh from
    # the workbook always shows what moved since the previous read.
    assert result.state == "healthy"
    assert result.delta is not None
    assert result.delta.added or result.delta.removed
    assert store.snapshot_count(watch.conn, "excel-watch") == 2


def test_locked_workbook_enters_the_amber_state_with_a_cause(tmp_path):
    watch, _clock = make_watch(tmp_path, [BASE, WorkbookLocked("open in Excel")])
    watch.register("Q4-sales.xlsx")
    result = watch.poll()
    assert result.state == "locked"
    assert "open in Excel" in result.cause or "Excel" in result.cause
    status = watch.status()
    assert status["state"] == "locked"
    assert status["cause"]


def test_unlocked_file_recovers_on_retest(tmp_path):
    watch, _clock = make_watch(tmp_path, [BASE, WorkbookLocked("locked"), CHANGED])
    watch.register("Q4-sales.xlsx")
    assert watch.poll().state == "locked"
    recovered = watch.retest()
    # The recovered read diffs against the previous read, not a 24h baseline.
    assert recovered.state == "healthy"
    assert watch.status()["state"] == "healthy"


def test_unreadable_file_is_an_amber_cause_not_a_crash(tmp_path):
    watch, _clock = make_watch(tmp_path, [WorkbookUnreadable("not a workbook")])
    result = watch.register("broken.xlsx")
    assert result.state == "unreadable"
    assert "not a workbook" in result.cause


def test_a_corrupt_workbook_is_unreadable_not_a_mapping_mismatch(tmp_path):
    """A broken file with a saved mapping says it cannot be read.

    The walk found the hero telling the owner to remap a workbook that
    never parsed; only a valid workbook with a genuinely missing sheet is
    a mapping mismatch.
    """
    from excel_fixtures import make_xlsx, make_xlsx_reversed_tabs
    from nexuusbot.excel.xlsx import parse_workbook_file, sheet_names_file

    mapping = {
        "sheet": "Archive first",
        "columns": {"deal": "Deal", "region": "Region", "stage": "Stage",
                    "amount": "Amount", "close": "Close date"},
    }
    rows = [
        ["Stage", "Deal", "Amount", "Region", "Close date"],
        ["Negotiate", "Acme", 41000.0, "West", "2027-01-15"],
    ]
    book = tmp_path / "sales.xlsx"
    book.write_bytes(make_xlsx_reversed_tabs(rows, [["Notes"], ["kept"]]))
    watch = ExcelWatch(
        sqlite3.connect(":memory:"),
        Adapters(
            copy_shadow=lambda p: Path(p),
            parse_workbook=parse_workbook_file,
            clock=FakeClock(),
            sheet_names=sheet_names_file,
        ),
    )
    watch.set_mapping(mapping)
    assert watch.register(str(book)).state == "first"
    last_ok = watch.status()["last_ok_ts"]

    book.write_bytes(b"this is not an xlsx archive")
    result = watch.poll()
    assert result.state == "unreadable"
    assert "Can't read the workbook" in result.cause
    assert "saved sales mapping" not in result.cause
    assert "valid .xlsx" in result.cause
    assert watch.status()["last_ok_ts"] == last_ok

    # A valid workbook whose declared sheets miss the mapped one is still
    # the mapping mismatch, never the read failure.
    book.write_bytes(make_xlsx(rows))
    result = watch.poll()
    assert result.state == "unreadable"
    assert "saved sales mapping" in result.cause
    assert 'no sheet named "Archive first"' in result.cause


def test_stale_data_is_marked_stale_not_current(tmp_path):
    watch, clock = make_watch(tmp_path, [BASE])
    watch.register("Q4-sales.xlsx")
    assert watch.status()["state"] == "first"
    clock.advance(watch.stale_after_s + 1)
    status = watch.status()
    assert status["state"] == "stale"
    # Stale is a state the card explains: an empty cause would leave the
    # tile saying "stale" with no reason.
    assert "out of date" in status["cause"]


def test_a_swallowed_poll_failure_leaves_its_cause_for_the_status(tmp_path):
    watch, _clock = make_watch(tmp_path, [BASE, RuntimeError("the disk went away")])
    watch.register("Q4-sales.xlsx")
    # The background loop calls exactly this; an unexpected failure must
    # reach the next status read instead of vanishing into the log.
    watch._poll_quietly()
    status = watch.status()
    assert status["state"] == "unreadable"
    assert "the disk went away" in status["cause"]


def test_poll_without_registration_is_a_programming_error(tmp_path):
    clock = FakeClock()
    watch = ExcelWatch(
        sqlite3.connect(":memory:"),
        Adapters(copy_shadow=lambda p: Path(p), parse_workbook=lambda p: [], clock=clock),
    )
    with pytest.raises(RuntimeError):
        watch.poll()


def test_polling_timer_can_start_and_stop(tmp_path):
    watch, _clock = make_watch(tmp_path, [])
    watch.start_polling()
    assert watch._timer is not None and watch._timer.is_alive()
    watch.stop_polling()
    watch.start_polling()  # restartable
    watch.stop_polling()
    assert watch._timer is None


def test_meta_roundtrips_in_the_store(tmp_path):
    watch, _clock = make_watch(tmp_path, [])
    assert store.get_meta(watch.conn, "nothing") is None
    store.set_meta(watch.conn, "key", "one")
    store.set_meta(watch.conn, "key", "two")  # overwrite, not duplicate
    assert store.get_meta(watch.conn, "key") == "two"


def test_registration_persists_the_path_in_the_store(tmp_path):
    watch, _clock = make_watch(tmp_path, [BASE])
    watch.register("Q4-sales.xlsx")
    assert store.get_meta(watch.conn, store.WORKBOOK_PATH_KEY) == "Q4-sales.xlsx"


def test_resume_after_restart_restores_the_registered_path(tmp_path):
    clock = FakeClock()
    db_path = tmp_path / "excel-watch.sqlite3"

    def adapters(polls):
        iterator = iter(polls)
        return Adapters(
            copy_shadow=lambda p: Path(p),
            parse_workbook=lambda p: next(iterator),
            clock=clock,
        )

    first = ExcelWatch(sqlite3.connect(db_path, check_same_thread=False), adapters([BASE]))
    first.register("Q4-sales.xlsx")
    first.stop_polling()

    # A restart: a brand new watch over the same store, nothing in memory.
    second = ExcelWatch(sqlite3.connect(db_path, check_same_thread=False), adapters([CHANGED]))
    assert second.registered_path is None
    assert second.resume() is True
    try:
        assert second.registered_path == "Q4-sales.xlsx"
        # The immediate poll runs on a daemon thread; wait for it to land.
        for _ in range(100):
            if second.status()["configured"]:
                break
            time.sleep(0.01)
        assert second.status()["configured"] is True
        # The restarted watch diffs against the stored previous read.
        assert second.status()["state"] == "healthy"
    finally:
        second.stop_polling()


def test_resume_without_a_registration_is_a_no_op(tmp_path):
    watch, _clock = make_watch(tmp_path, [])
    assert watch.resume() is False
    assert watch._timer is None  # nothing started, nothing to stop


def test_status_grid_is_bounded_to_50_rows_and_12_columns(tmp_path):
    """The status grid is the plugin card's read model: bounded, so a
    50,000-row workbook cannot bloat a payload."""
    header = [f"Column {i}" for i in range(20)]
    wide = [header] + [[f"r{row}-c{col}" for col in range(20)]
                       for row in range(60)]
    watch, _clock = make_watch(tmp_path, [wide])

    watch.register("wide.xlsx")

    status = watch.status()
    grid = status["grid"]
    assert len(grid["columns"]) == 12
    assert grid["columns"] == header[:12]
    assert len(grid["rows"]) == 50
    assert all(len(row) == 12 for row in grid["rows"])
    assert grid["rows"][0][0] == "r0-c0"
    assert "examples" in status  # the pre-existing key stays put


def test_status_grid_keeps_numbers_as_numbers_and_blanks_as_text(tmp_path):
    """The grid only ever carries strings and numbers: booleans and
    empty cells become text, so the renderer never sees a live object."""
    rows = [["Name", "Amount", "Due"], ["Acme", 12.0, None],
            ["Beta", 7, True]]
    watch, _clock = make_watch(tmp_path, [rows])

    watch.register("mixed.xlsx")

    grid = watch.status()["grid"]
    assert grid["columns"] == ["Name", "Amount", "Due"]
    assert grid["rows"] == [["Acme", 12, ""], ["Beta", 7, "true"]]


def test_a_poll_with_changed_rows_calls_the_change_hook_with_the_header(tmp_path):
    watch, clock = make_watch(tmp_path, [BASE, CHANGED, CHANGED])
    seen = []
    watch.change_hook = lambda name, header, delta: seen.append((name, header, delta))
    watch.register("C:\\Sales\\Q4-sales.xlsx")
    assert seen == [], "the first snapshot is not a change"
    clock.advance(24 * 3600)
    watch.poll()
    [(name, header, delta)] = seen
    assert name == "Q4-sales.xlsx" and header == ["Product", "Units"]
    assert delta.added == [["Atlas", 44.0], ["Care", 7.0]]


def test_a_failing_change_hook_never_breaks_the_watch(tmp_path):
    watch, clock = make_watch(tmp_path, [BASE, CHANGED])

    def boom(*_args):
        raise RuntimeError("hook failed")

    watch.change_hook = boom
    watch.register("Q4-sales.xlsx")
    clock.advance(24 * 3600)
    assert watch.poll().state == "healthy"


def test_a_read_only_workbook_polls_twice_without_locking(tmp_path):
    """The shadow copy drops the source's read-only attribute, so the
    second poll overwrites its copy instead of raising PermissionError
    forever with the false 'open in Excel' cause."""
    import os
    import stat

    from excel_fixtures import base_workbook
    from nexuusbot.excel.shadow import copy_to_shadow
    from nexuusbot.excel.xlsx import parse_workbook_file

    src = tmp_path / "Q4-sales.xlsx"
    src.write_bytes(base_workbook())
    os.chmod(src, stat.S_IREAD)
    adapters = Adapters(
        copy_shadow=lambda path: copy_to_shadow(path, workdir=tmp_path),
        parse_workbook=parse_workbook_file,
        clock=FakeClock(),
    )
    watch = ExcelWatch(sqlite3.connect(":memory:"), adapters)
    first = watch.register(str(src))
    second = watch.retest()
    assert first.state in ("first", "healthy")
    assert second.state in ("first", "healthy")


def test_snapshots_prune_after_seven_days():
    """Nothing reads a snapshot older than the 24-hour reference, so a
    poll keeps only seven days of its own history and the table stops
    growing forever."""
    from nexuusbot.excel.core import row_hash

    conn = sqlite3.connect(":memory:")
    store.ensure_schema(conn)
    old = 1_000_000.0
    store.save_snapshot(conn, "excel-watch", old, [["old"]], row_hash)
    recent = old + 8 * 24 * 3600.0
    store.save_snapshot(conn, "excel-watch", recent, [["recent"]], row_hash)
    poll_ts = [row[0] for row in conn.execute(
        "SELECT DISTINCT poll_ts FROM snapshots WHERE source = 'excel-watch'")]
    assert poll_ts == [recent]
    # Pruning is per source: another watch's history is not ours to drop.
    store.save_snapshot(conn, "other-watch", old, [["theirs"]], row_hash)
    theirs = [row[0] for row in conn.execute(
        "SELECT DISTINCT poll_ts FROM snapshots WHERE source = 'other-watch'")]
    assert theirs == [old]


def test_the_shadow_copy_exists_for_the_parse_and_is_removed_after_the_poll(tmp_path):
    """The copy lives exactly as long as the poll needs it: present for
    the parse, gone when the poll ends, so temp never accumulates."""
    from nexuusbot.excel.shadow import SHADOW_DIRNAME, copy_to_shadow
    from nexuusbot.excel.xlsx import parse_workbook_file
    from excel_fixtures import base_workbook

    src = tmp_path / "Q4-sales.xlsx"
    src.write_bytes(base_workbook())
    seen = {}

    def parse(path):
        seen["exists_during_parse"] = Path(path).is_file()
        seen["inside_shadow_dir"] = Path(path).parent.name == SHADOW_DIRNAME
        return parse_workbook_file(path)

    adapters = Adapters(
        copy_shadow=lambda path: copy_to_shadow(path, workdir=tmp_path),
        parse_workbook=parse,
        clock=FakeClock(),
    )
    watch = ExcelWatch(sqlite3.connect(":memory:"), adapters)
    result = watch.register(str(src))
    assert result.state == "first"
    assert seen["exists_during_parse"] and seen["inside_shadow_dir"]
    assert list((tmp_path / SHADOW_DIRNAME).iterdir()) == []
