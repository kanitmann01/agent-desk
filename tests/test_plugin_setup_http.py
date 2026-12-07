"""The tracker setup over the real HTTP server: open, suggest, confirm."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import pytest

from nexuusbot.excel.core import row_hash
from nexuusbot.excel.store import save_snapshot
from nexuusbot.excel.watcher import Adapters, ExcelWatch
from nexuusbot.excel.xlsx import parse_workbook_bytes
from server_harness import Booted
from tests import excel_fixtures

_PICKER_UNAVAILABLE = (
    "The file dialog could not open on this computer. "
    "Upload the file instead."
)


@contextmanager
def _booted_excel_report(tmp_path, pick=None, extra_plugins=(), llm=None, excel=None):
    """The excel-report desk on a real port, with a picker injected.

    pick is the picker's body: it receives the fixture workbook and
    answers what the dialog would answer - a path, None, or a ConfigError.
    The default opens the fixture workbook. llm is the endpoint's body: it
    answers with two or three readings in the proposals shape. excel, when
    given, is the desk's own workbook watch; without it the harness's inert
    watch stands in. Yields (server, book).
    """
    from nexuusbot.plugins.runtime import PluginRuntime

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    book = workspace / "q4.xlsx"
    book.write_bytes(excel_fixtures.make_xlsx([
        ["Region", "Booked"],
        ["East", 10],
        ["West", 5],
    ]))
    root = Path(__file__).resolve().parents[1]
    runtime = PluginRuntime(
        plugins_dir=tmp_path / "plugins",
        data_dir=tmp_path / "data",
        workspace_dir=workspace,
    )
    runtime.install(root / "registry" / "plugins" / "excel-report", source="dir")
    for name in extra_plugins:
        runtime.install(root / "tests" / "fixtures" / "plugins" / name, source="dir")
    if llm is None:
        llm = lambda _prompt: json.dumps({"proposals": [
            {"labelColumn": "Region", "valueColumn": "Booked", "aggregate": "sum",
             "chart": "column", "reason": "Booked looks like the amount; Region groups rows."},
            {"labelColumn": "Region", "valueColumn": "Booked", "aggregate": "max",
             "chart": "column", "reason": "The largest single booking."},
            {"labelColumn": "Region", "valueColumn": "Booked", "aggregate": "count",
             "chart": "column", "reason": "How many rows carry a booking."},
        ]})
    server = Booted(
        plugins=runtime,
        pick_workbook=(lambda: str(book)) if pick is None else (lambda: pick(book)),
        llm=llm,
        llm_endpoint="http://llm.test/v1",
        **({} if excel is None else {"excel": excel}),
    )
    try:
        yield server, book
    finally:
        if server.server.excel is not None:
            server.server.excel.stop_polling()
        server.close()


@pytest.fixture
def booted(tmp_path):
    with _booted_excel_report(tmp_path) as pair:
        yield pair


def _refuse_to_open(_book):
    from nexuusbot.plugins.config import ConfigError

    raise ConfigError("config:picker-unavailable", _PICKER_UNAVAILABLE)


@pytest.fixture
def booted_unavailable(tmp_path):
    with _booted_excel_report(tmp_path, pick=_refuse_to_open) as pair:
        yield pair


@pytest.fixture
def booted_cancelled(tmp_path):
    with _booted_excel_report(tmp_path, pick=lambda _book: None) as pair:
        yield pair


def test_open_suggest_and_confirm_lands_on_the_tracker(booted):
    server, _book = booted
    auth = server.exchange()
    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/pick",
        {"name": "Workbook tracker"}, auth)
    assert status == 200, body
    opened = json.loads(body)
    assert opened["preview"]["headers"] == ["Region", "Booked"]

    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/suggest", {}, auth)
    assert status == 200, body
    suggested = json.loads(body)
    assert "up to 5 rows" in suggested["disclosure"]
    # Two or three readings, each checked against the file's headers, and
    # the legacy single-proposal key carried beside the list.
    readings = suggested["proposals"]
    assert 2 <= len(readings) <= 3, readings
    for reading in readings:
        assert reading["labelColumn"] in opened["preview"]["headers"]
        assert reading["valueColumn"] in opened["preview"]["headers"]
    assert suggested["proposal"] == readings[0]
    assert readings[0]["valueColumn"] == "Booked"
    assert "q4.xlsx" not in json.dumps(suggested)

    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/confirm",
        {"tracking": suggested["proposal"], "suggested": True}, auth)
    assert status == 200, body

    status, _headers, body = server.request("GET", "/api/dashboard", auth)
    assert status == 200
    cards = json.loads(body)["plugins"]["cards"]
    card = next(item for item in cards if item["title"] == "Workbook tracker" or item["id"].startswith("excel-report"))
    assert card["freshness"] == "fresh"
    metrics = {element["label"]: element["value"] for element in card["payload"]["elements"] if element["kind"] == "metric"}
    assert metrics["Value"] == "15"


def _confirm_tracker(server, auth):
    """Open the fixture workbook and confirm the tracker's columns."""
    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/pick",
        {"name": "Workbook tracker"}, auth)
    assert status == 200, body
    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/confirm",
        {"tracking": {"labelColumn": "Region", "valueColumn": "Booked",
                      "aggregate": "sum"}}, auth)
    assert status == 200, body


class _FixedClock:
    """The workbook watch's clock, frozen so the 24-hour reference is exact."""

    def __init__(self) -> None:
        """Hold one timestamp."""
        self.now = 1_000_000.0

    def __call__(self) -> float:
        """Return the frozen timestamp."""
        return self.now


def _parsing_watch(clock) -> ExcelWatch:
    """A watch with the real parser over the fixture file."""
    return ExcelWatch(
        sqlite3.connect(":memory:", check_same_thread=False),
        Adapters(
            copy_shadow=lambda path: Path(path),
            parse_workbook=lambda path: parse_workbook_bytes(Path(path).read_bytes()),
            clock=clock,
        ),
    )


def test_a_tracker_connect_ticks_the_workbook_step_and_names_one_path(booted):
    """The tracker's own workbook is the desk's workbook (finding 11): the
    strip counts it, and Pipeline, Moves and the tracker name one file."""
    server, book = booted
    auth = server.exchange()
    _confirm_tracker(server, auth)

    status, _headers, body = server.request("GET", "/api/dashboard", auth)
    assert status == 200
    payload = json.loads(body)
    steps = {step["id"]: step for step in payload["setup"]["steps"]}
    assert steps["workbook"]["done"] is True
    # Pipeline and Moves read this one status; the tracker card reads the
    # same confirmed file, so all three name the same path.
    assert payload["sales"]["status"]["path"] == str(book.resolve())
    card = next(item for item in payload["plugins"]["cards"]
                if item["id"].startswith("excel-report"))
    assert card["payload"]["tracker"]["file"] == book.name


def test_a_workbook_change_after_a_tracker_connect_lands_one_card(tmp_path):
    """A real change to the connected workbook arrives as one Inbox card
    that names the file it came from (finding 51, walk steps 5 and 8)."""
    clock = _FixedClock()
    watch = _parsing_watch(clock)
    with _booted_excel_report(tmp_path, excel=watch) as pair:
        server, book = pair
        # A fresh desk saves facts automatically, so the workbook card is
        # the one card the change produces.
        server.server.settings.set("memory_auto_approve", True)
        auth = server.exchange()
        _confirm_tracker(server, auth)
        assert watch.registered_path == str(book.resolve())

        reference = [list(row) for row in watch._last_data_rows]
        assert reference, "the tracker connect did not read the workbook"
        save_snapshot(watch.conn, "excel-watch",
                      clock() - 86400 - 60, reference, row_hash)
        book.write_bytes(excel_fixtures.make_xlsx([
            ["Region", "Booked"],
            ["East", 10],
            ["West", 5],
            ["Midwest", 7],
        ]))
        status, _headers, _body = server.post_json(
            "/sources/excel-watch/retest", {}, auth)
        assert status == 200

        waiting = server.server.inbox.waiting()
        assert len(waiting) == 1, [card.title for card in waiting]
        [card] = waiting
        assert book.name in card.title
        assert book.name in card.origin
        assert "1 row added" in card.body
        status, _h, body = server.request(
            "GET", "/inbox", {**auth, "Accept": "application/json"})
        assert status == 200
        rows = json.loads(body)["waiting"]
        assert [row["id"] for row in rows] == [card.id]
        assert rows[0]["title"] == card.title


def test_a_broken_endpoint_still_answers_with_offline_readings(tmp_path):
    """The endpoint raising leaves the suggest route at 200 with the
    offline heuristic's readings: a model-less desk still gets options."""
    def broken_endpoint(_prompt):
        raise RuntimeError("the endpoint is down")

    with _booted_excel_report(tmp_path, llm=broken_endpoint) as pair:
        server, _book = pair
        auth = server.exchange()
        status, _headers, body = server.post_json(
            "/api/plugins/excel-report/instances/main/pick",
            {"name": "Workbook tracker"}, auth)
        assert status == 200, body
        status, _headers, body = server.post_json(
            "/api/plugins/excel-report/instances/main/suggest", {}, auth)
        assert status == 200, body
        suggested = json.loads(body)
        readings = suggested["proposals"]
        assert 2 <= len(readings) <= 3, readings
        assert suggested["proposal"] == readings[0]
        for reading in readings:
            assert reading["labelColumn"] in ("Region", "Booked")
            assert reading["valueColumn"] in ("Region", "Booked")
            assert reading["source"] == "heuristic"


def test_a_picker_that_cannot_open_answers_503(booted_unavailable):
    server, _book = booted_unavailable
    auth = server.exchange()
    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/pick",
        {"name": "Workbook tracker"}, auth)
    assert status == 503, body
    assert json.loads(body) == {
        "error": "config:picker-unavailable",
        "message": _PICKER_UNAVAILABLE,
    }

    status, _headers, body = server.request(
        "GET", "/api/plugins/excel-report/instances", auth)
    assert status == 200
    listed = json.loads(body)["instances"]
    main = next(item for item in listed if item["instanceId"] == "main")
    assert main["source"] is None


def test_a_cancelled_dialog_still_answers_400_config_cancelled(booted_cancelled):
    server, _book = booted_cancelled
    auth = server.exchange()
    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/pick",
        {"name": "Workbook tracker"}, auth)
    assert status == 400, body
    assert json.loads(body) == {
        "error": "config:cancelled",
        "message": "No file was opened.",
    }


def test_a_typed_path_stages_and_previews(booted):
    server, book = booted
    auth = server.exchange()
    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/stage",
        {"path": str(book)}, auth)
    assert status == 200, body
    staged = json.loads(body)
    assert staged["step"] == "columns"
    assert staged["preview"]["headers"] == ["Region", "Booked"]
    assert staged["instance"]["source"]["path"] == str(book.resolve())


def test_an_uploaded_file_is_copied_accepted_and_previewed(booted, tmp_path):
    server, book = booted
    auth = server.exchange()
    raw = book.read_bytes()
    status, _headers, body = server.request(
        "POST",
        "/api/plugins/excel-report/instances/main/upload/q4.xlsx",
        {**auth, "Content-Type": "application/octet-stream",
         "Content-Length": str(len(raw))},
        raw)
    assert status == 200, body
    opened = json.loads(body)
    assert opened["step"] == "columns"
    assert opened["preview"]["headers"] == ["Region", "Booked"]
    stored = Path(opened["instance"]["source"]["path"]).resolve()
    assert stored.read_bytes() == raw
    assert stored.is_relative_to((tmp_path / "data").resolve())
    assert not stored.is_relative_to((tmp_path / "workspace").resolve())

    # Accepted on the user's behalf: confirm needs no /outside call.
    status, _headers, body = server.post_json(
        "/api/plugins/excel-report/instances/main/confirm",
        {"tracking": {"labelColumn": "Region", "valueColumn": "Booked",
                      "aggregate": "sum"}}, auth)
    assert status == 200, body


def test_an_upload_over_the_cap_is_413_and_the_server_survives(booted):
    server, _book = booted
    auth = server.exchange()
    raw = b"x" * (5 * 1024 * 1024)
    status, _headers, body = server.request(
        "POST",
        "/api/plugins/excel-report/instances/main/upload/q4.xlsx",
        {**auth, "Content-Type": "application/octet-stream",
         "Content-Length": str(len(raw))},
        raw)
    assert status == 413, body
    assert json.loads(body) == {
        "error": "config:too-large",
        "message": "The file is larger than 4 MB. Save a smaller copy "
                   "and upload that.",
    }

    status, _headers, _body = server.request("GET", "/api/dashboard", auth)
    assert status == 200


def test_an_upload_of_another_kind_is_refused(booted):
    server, _book = booted
    auth = server.exchange()
    raw = b"region,booked\nEast,10\n"
    status, _headers, body = server.request(
        "POST",
        "/api/plugins/excel-report/instances/main/upload/notes.txt",
        {**auth, "Content-Type": "application/octet-stream",
         "Content-Length": str(len(raw))},
        raw)
    assert status == 400, body
    assert json.loads(body) == {
        "error": "config:unsupported",
        "message": "Open an .xlsx, .xlsm, .csv, or .json file.",
    }


def test_an_upload_name_cannot_escape_the_instance_folder(booted, tmp_path):
    server, book = booted
    auth = server.exchange()
    raw = book.read_bytes()
    status, _headers, body = server.request(
        "POST",
        "/api/plugins/excel-report/instances/main/upload/..%2Fescape.xlsx",
        {**auth, "Content-Type": "application/octet-stream",
         "Content-Length": str(len(raw))},
        raw)
    assert status == 400, body
    assert json.loads(body) == {
        "error": "config:unsafe-name",
        "message": "That file name cannot be stored. Rename the file and try again.",
    }
    assert list(tmp_path.rglob("escape.xlsx")) == []


def test_an_empty_upload_is_refused(booted):
    server, _book = booted
    auth = server.exchange()
    status, _headers, body = server.request(
        "POST",
        "/api/plugins/excel-report/instances/main/upload/q4.xlsx",
        {**auth, "Content-Type": "application/octet-stream", "Content-Length": "0"},
        b"")
    assert status == 400, body
    assert json.loads(body) == {
        "error": "config:empty-upload",
        "message": "The upload carried no bytes. Choose the file again.",
    }


@pytest.fixture
def booted_pack(tmp_path):
    """The tracker desk with a second config-backed plugin that is not
    the historical tracker: the qbr-pack fixture under tests/fixtures."""
    with _booted_excel_report(tmp_path, extra_plugins=("qbr-pack",)) as pair:
        yield pair


def test_a_config_backed_plugin_that_is_not_the_tracker_shows_its_setup_card(booted_pack):
    """The dashboard expands the fixture plugin into its own wireframe
    card with a Set up entry, exactly like the tracker's."""
    server, _book = booted_pack
    auth = server.exchange()
    status, _headers, body = server.request("GET", "/api/dashboard", auth)
    assert status == 200
    cards = json.loads(body)["plugins"]["cards"]
    card = next(item for item in cards if item["id"] == "qbr-pack")
    assert card["freshness"] == "setup"
    assert card["payload"]["setup"]["pluginId"] == "qbr-pack"
    assert card["payload"]["setup"]["step"] == "source"
    assert card["payload"]["elements"] == []


def test_the_whole_chain_serves_the_fixture_plugin_over_http(booted_pack):
    """Create, pick, stage, preview, confirm over real HTTP for a plugin
    that is not the tracker, then the dashboard reads exactly the
    confirmed file, and the seventh instance hits the cap."""
    server, _book = booted_pack
    auth = server.exchange()

    status, _headers, body = server.post_json(
        "/api/plugins/qbr-pack/instances", {"name": "Pipeline"}, auth)
    assert status == 200, body
    status, _headers, body = server.request(
        "GET", "/api/dashboard", auth)
    assert status == 200
    cards = json.loads(body)["plugins"]["cards"]
    card = next(item for item in cards if item["id"] == "qbr-pack~pipeline")
    assert card["freshness"] == "setup"
    assert card["payload"]["setup"]["step"] == "source"

    status, _headers, body = server.post_json(
        "/api/plugins/qbr-pack/instances/pipeline/pick",
        {"name": "Pipeline"}, auth)
    assert status == 200, body
    opened = json.loads(body)
    assert opened["preview"]["headers"] == ["Region", "Booked"]

    status, _headers, body = server.request(
        "GET", "/api/dashboard", auth)
    assert status == 200
    cards = json.loads(body)["plugins"]["cards"]
    card = next(item for item in cards if item["id"] == "qbr-pack~pipeline")
    assert card["payload"]["setup"]["step"] == "columns"

    status, _headers, body = server.post_json(
        "/api/plugins/qbr-pack/instances/pipeline/confirm",
        {"tracking": {"labelColumn": "Region", "valueColumn": "Booked",
                      "aggregate": "sum"}}, auth)
    assert status == 200, body

    status, _headers, body = server.request("GET", "/api/dashboard", auth)
    assert status == 200
    cards = json.loads(body)["plugins"]["cards"]
    card = next(item for item in cards if item["id"] == "qbr-pack~pipeline")
    assert card["freshness"] == "fresh"
    metrics = {element["label"]: element["value"]
               for element in card["payload"]["elements"]
               if element["kind"] == "metric"}
    assert metrics["Value"] == "15"

    for index in range(1, 6):
        status, _headers, _body = server.post_json(
            "/api/plugins/qbr-pack/instances", {"name": f"Extra {index}"}, auth)
        assert status == 200, _body
    status, _headers, body = server.post_json(
        "/api/plugins/qbr-pack/instances", {"name": "One too many"}, auth)
    assert status == 400, body
    assert json.loads(body)["error"] == "config:cap"


def test_confirm_carries_the_selected_rows_and_the_card_reads_only_them(booted_pack):
    """T4: the confirm body's tracking.rows (ordered zero-based data rows)
    reach the stored config over the real endpoint, and the dashboard card
    then reads exactly the selected rows' values."""
    server, _book = booted_pack
    auth = server.exchange()
    status, _headers, body = server.post_json(
        "/api/plugins/qbr-pack/instances/pipeline/pick", {"name": "Pipeline"}, auth)
    assert status == 200, body

    status, _headers, body = server.post_json(
        "/api/plugins/qbr-pack/instances/pipeline/confirm",
        {"tracking": {"labelColumn": "Region", "valueColumn": "Booked",
                      "aggregate": "sum", "rows": [0]}}, auth)
    assert status == 200, body
    saved = json.loads(body)
    assert saved["instance"]["tracking"]["rows"] == [0]

    status, _headers, body = server.request("GET", "/api/dashboard", auth)
    assert status == 200
    cards = json.loads(body)["plugins"]["cards"]
    card = next(item for item in cards if item["id"] == "qbr-pack~pipeline")
    assert card["freshness"] == "fresh"
    metrics = {element["label"]: element["value"]
               for element in card["payload"]["elements"]
               if element["kind"] == "metric"}
    assert metrics["Value"] == "10"


def test_a_stale_row_selection_is_refused_over_http(booted_pack):
    """T4: rows past the staged file's data rows keep the existing
    stale-config refusal shape over HTTP: 400 with the mismatched-file
    code, and the instance stays unconfirmed."""
    server, _book = booted_pack
    auth = server.exchange()
    status, _headers, body = server.post_json(
        "/api/plugins/qbr-pack/instances/pipeline/pick", {"name": "Pipeline"}, auth)
    assert status == 200, body

    status, _headers, body = server.post_json(
        "/api/plugins/qbr-pack/instances/pipeline/confirm",
        {"tracking": {"labelColumn": "Region", "valueColumn": "Booked",
                      "aggregate": "sum", "rows": [9]}}, auth)
    assert status == 400, body
    assert json.loads(body)["error"] == "config:not-granted"

    status, _headers, body = server.request("GET", "/api/dashboard", auth)
    assert status == 200
    cards = json.loads(body)["plugins"]["cards"]
    card = next(item for item in cards if item["id"] == "qbr-pack~pipeline")
    assert card["freshness"] == "setup"
