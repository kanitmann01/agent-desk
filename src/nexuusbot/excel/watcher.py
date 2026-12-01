"""The excel-watch poll loop: register once, delta forever after.

Adapters carry every side effect (shadow copy, parse, clock) so the poll
logic, state transitions and stale marking run in tests against fakes and
a frozen clock, exactly like the probe's gates. Polling is a daemon timer
loop; tests drive poll() directly and never sleep.
"""

import json
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from nexuusbot.excel.shadow import copy_to_shadow, remove_shadow
from nexuusbot.excel.store import (
    SALES_MAPPING_KEY,
    WORKBOOK_PATH_KEY,
    clear_meta,
    clear_source,
    ensure_schema,
    get_meta,
    load_reference,
    save_snapshot,
    set_meta,
)
from nexuusbot.excel.xlsx import parse_workbook_file, sheet_names_file
from nexuusbot.excel.core import (
    STATE_FIRST_SNAPSHOT,
    STATE_HEALTHY,
    STATE_LOCKED,
    STATE_NEEDS_CONFIRMING,
    STATE_UNREADABLE,
    Delta,
    PollResult,
    WorkbookLocked,
    WorkbookUnreadable,
    compute_delta,
    row_hash,
)

LOG = logging.getLogger("nexuusbot.excel")

DEFAULT_INTERVAL_S = 3600.0  # hourly, matching the widget's own footnote

# The status payload carries a bounded preview of the sheet so cards can
# map columns by header name without shipping the whole workbook to the
# browser. 50 rows x 12 columns is enough for a header row plus a month of
# rows, and small enough to cross a status endpoint on every view.
GRID_MAX_ROWS = 50
GRID_MAX_COLUMNS = 12

# The five roles a saved mapping names (035-6): the fixed positional
# contract, written down so the mapping UI, the validation and the
# projection all spell it once.
ROLE_COLUMNS = ("deal", "region", "stage", "amount", "close")

# A saved mapping is checked against the workbook it will read (ticket 02):
# needs-validating right after a load or a workbook change, needs-confirming
# when the check failed. None means the saved mapping already passed.
MAPPING_NEEDS_VALIDATING = "needs-validating"
MAPPING_NEEDS_CONFIRMING = "needs-confirming"


def _grid_cell(value):
    """One grid cell: a plain string or number, never a Python object."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value
    return str(value).strip()


def _cell_number(value):
    """One projected cell as a number, or None when it holds nothing numeric."""
    if isinstance(value, bool) or value is None or str(value).strip() == "":
        return None
    text = str(value).replace(",", "").replace("$", "").strip()
    try:
        return float(text)
    except ValueError:
        return None


def _project_rows(rows: list, mapping: dict) -> list:
    """Read parsed rows through a saved mapping.

    The sheet's first row is its header; every data row is rebuilt in the
    fixed positional order (deal, region, stage, amount, close) from the
    columns the mapping names. A mapped name the header row does not
    carry is the unreadable cause: the watch says so instead of reading
    the wrong column as pipeline data.
    """
    columns = mapping.get("columns") if isinstance(mapping, dict) else None
    if not isinstance(columns, dict):
        raise WorkbookUnreadable("the saved column mapping is not usable")
    header = [_grid_cell(cell) for cell in rows[0]] if rows else []
    indexes = []
    for role in ROLE_COLUMNS:
        name = _grid_cell(columns.get(role))
        if not name or name not in header:
            raise WorkbookUnreadable(
                f'the mapped {role} column ("{name or "unnamed"}") is not on the sheet')
        indexes.append(header.index(name))
    return [
        [row[i] if i < len(row) else "" for i in indexes]
        for row in rows[1:]
    ]


def _stage_counts(rows: list) -> list:
    """Current deal count per real stage, in workbook order, skipping blanks."""
    counts: dict[str, int] = {}
    for row in rows:
        stage = _grid_cell(row[2]) if len(row) > 2 else ""
        if stage:
            counts[stage] = counts.get(stage, 0) + 1
    return [{"stage": stage, "deals": count} for stage, count in counts.items()]


@dataclass
class Adapters:
    """The side effects a poll needs; swap for fakes in tests.

    sheet_names stays optional: a watch wired without it simply reports
    no sheet list, and only the real bundle reads the workbook's tabs.
    """

    copy_shadow: Callable[[str], Path]
    parse_workbook: Callable[..., list]
    clock: Callable[[], float]
    sheet_names: Callable[[Path], list] | None = None


def default_adapters() -> Adapters:
    """The adapter bundle a real watch uses: shadow copy, parser, clock, tabs."""
    return Adapters(
        copy_shadow=copy_to_shadow,
        parse_workbook=parse_workbook_file,
        clock=time.time,
        sheet_names=sheet_names_file,
    )


class ExcelWatch:
    """One watched workbook: register, poll, retest, report status."""

    def __init__(
        self,
        conn,
        adapters: Adapters | None = None,
        interval_s: float = DEFAULT_INTERVAL_S,
        source: str = "excel-watch",
        audit_hook: Callable[[str, str, str], None] | None = None,
    ) -> None:
        """Wire the store, the side effects and the timer state for one workbook.

        stale_after_s is derived from the interval, twice it but never under 2.5
        hours, so a status read can call a watch stale without a second setting.
        Nothing polls until register or resume.
        """
        self.conn = conn
        self.adapters = adapters if adapters is not None else default_adapters()
        self.interval_s = interval_s
        self.stale_after_s = max(2.0 * interval_s, 2.5 * 60.0 * 60.0)
        self._source = source
        self._path: str | None = None
        self._last_result: PollResult | None = None
        self._last_ok_ts: float | None = None
        self._last_reference_ts: float | None = None
        self._last_rows: list = []
        self._last_data_rows: list = []
        # The saved sheet/column mapping (035-6): which sheet to parse and
        # which named columns feed the five positional roles. None reads
        # the first sheet positionally, byte-identical to before mappings
        # existed. Loaded from the store meta below (after the schema
        # exists), so a restart keeps its mapping.
        self._mapping: dict | None = None
        # Whether that mapping has been checked against the current workbook
        # (see MAPPING_NEEDS_VALIDATING) and the plain cause when it has not
        # passed (ticket 02). Nothing is read through a mapping that failed.
        self._mapping_state: str | None = None
        self._mapping_cause: str = ""
        # The workbook's declared sheet names, from the last good poll.
        self._last_sheets: list = []
        self.audit_hook = audit_hook
        # Called with (workbook file name, header row, delta) after a poll
        # that found changed rows, outside the lock (the memory loop's
        # workbook channel). A failing hook never breaks the watch.
        self.change_hook: Callable[[str, list, object], None] | None = None
        self._stop = threading.Event()
        self._timer: threading.Timer | None = None
        # One sqlite connection shared by the poll thread and the request
        # threads: every use is serialized. An RLock because register,
        # retest and resume end up inside poll while holding it.
        self._lock = threading.RLock()
        ensure_schema(conn)
        self._mapping = self._load_mapping()
        # A mapping loaded from the store is re-checked against the workbook
        # before its first read (ticket 02): a save before the workbook
        # changed must not be applied blind.
        if self._mapping is not None:
            self._mapping_state = MAPPING_NEEDS_VALIDATING

    @property
    def registered_path(self) -> str | None:
        """The workbook path this watch points at, or None before a register."""
        return self._path

    @property
    def mapping(self) -> dict | None:
        """The saved sheet/column mapping, or None for the positional default."""
        return self._mapping

    @property
    def sheets(self) -> list:
        """The workbook's declared sheet names, from the last good poll."""
        return list(self._last_sheets)

    def _load_mapping(self) -> dict | None:
        """The mapping the store kept for a restart, or None."""
        raw = get_meta(self.conn, SALES_MAPPING_KEY)
        if not raw:
            return None
        try:
            mapping = json.loads(raw)
        except ValueError:
            return None
        return mapping if isinstance(mapping, dict) else None

    def set_mapping(self, mapping: dict | None) -> None:
        """Persist the mapping (None clears it) and invalidate the old baseline.

        The projected columns are the delta's identity. Comparing rows read
        through a new mapping with rows read through the old one would invent
        moves, so the next poll starts a fresh baseline for this workbook.
        The caller has validated the mapping (the save route does); a mapping
        set here is therefore already confirmed, not one awaiting a check.
        """
        if mapping == self._mapping:
            self._mapping_state = None
            self._mapping_cause = ""
            return
        if mapping is None:
            clear_meta(self.conn, SALES_MAPPING_KEY)
        else:
            set_meta(
                self.conn, SALES_MAPPING_KEY,
                json.dumps(mapping, ensure_ascii=False))
        self._mapping = mapping
        self._mapping_state = None
        self._mapping_cause = ""
        clear_source(self.conn, self._source)
        self._last_result = None
        self._last_reference_ts = None
        self._last_data_rows = []

    def validate_mapping(self, mapping) -> str | None:
        """A mapping's own shape, then its names against the live workbook.

        The sheet must be one the workbook declares, every column name must
        sit on that sheet's header row, and the amount role must hold at
        least one number in the bounded preview. None when the mapping would
        read; otherwise the plain-language reason the save is refused.
        """
        if not isinstance(mapping, dict):
            return "expected a mapping with a sheet and the five columns"
        sheet = mapping.get("sheet")
        columns = mapping.get("columns")
        if not isinstance(sheet, str) or not sheet.strip():
            return "the mapping needs a sheet name"
        if not isinstance(columns, dict):
            return "the mapping needs the five columns"
        for role in ROLE_COLUMNS:
            name = columns.get(role)
            if not isinstance(name, str) or not name.strip():
                return f"the {role} column is not chosen"
        if self._path is None:
            return "connect a workbook before saving a mapping"
        try:
            shadow_path = self.adapters.copy_shadow(self._path)
        except (WorkbookLocked, WorkbookUnreadable) as exc:
            return f"could not read the workbook: {exc}"
        try:
            if self.adapters.sheet_names is not None:
                names = self.adapters.sheet_names(shadow_path)
                if sheet not in names:
                    return f'no sheet named "{sheet}" in the workbook'
            rows = (
                self.adapters.parse_workbook(shadow_path, sheet)
                if sheet else self.adapters.parse_workbook(shadow_path)
            )
        except WorkbookUnreadable as exc:
            # A named sheet the workbook does not carry is the mapping's
            # problem, not a broken file: it must ask for confirmation.
            if str(exc).startswith("no sheet named"):
                return str(exc)
            return f"could not read the workbook: {exc}"
        except WorkbookLocked as exc:
            return f"could not read the workbook: {exc}"
        finally:
            remove_shadow(shadow_path)
        return self._mapping_problem(mapping, rows)

    def _mapping_problem(self, mapping: dict, rows: list) -> str | None:
        """The mapping's refusal against one sheet's parsed rows, or None.

        Every role must name a header on the first row, and the amount role
        must hold at least one number inside the bounded preview. Without
        that number a text or wrong column would later read as a plausible
        zero, which is the silent wrong figure ticket 02 exists to stop.
        """
        sheet = mapping["sheet"]
        columns = mapping["columns"]
        header = [_grid_cell(cell) for cell in rows[0]] if rows else []
        for role in ROLE_COLUMNS:
            name = columns[role]
            if _grid_cell(name) not in header:
                return f'no column named "{name}" on sheet "{sheet}"'
        amount = _grid_cell(columns["amount"])
        index = header.index(amount)
        for row in rows[1:GRID_MAX_ROWS + 1]:
            if index >= len(row):
                continue
            value = row[index]
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return None
        return (f'no numeric value in the amount column "{amount}" on sheet '
                f'"{sheet}"; choose the column that holds deal amounts')

    def probe_sheet(self, sheet: str | None) -> dict:
        """A bounded grid read from the workbook right now, for one sheet.

        The mapping sheet shows the chosen sheet's own headers before
        anything is saved. No workbook connected, a locked one or an
        unknown sheet name raises, so the route answers with the cause
        instead of a stale or invented grid.
        """
        if self._path is None:
            raise WorkbookUnreadable("no workbook is connected")
        shadow_path = self.adapters.copy_shadow(self._path)
        try:
            rows = (
                self.adapters.parse_workbook(shadow_path, sheet)
                if sheet else self.adapters.parse_workbook(shadow_path)
            )
        finally:
            remove_shadow(shadow_path)
        columns = [_grid_cell(cell) for cell in (rows[0] if rows else [])[:GRID_MAX_COLUMNS]]
        body = [
            [_grid_cell(cell) for cell in row[:GRID_MAX_COLUMNS]]
            for row in rows[1:GRID_MAX_ROWS + 1]
        ]
        return {"columns": columns, "rows": body, "sheet": sheet or ""}

    def mapping_status(self) -> dict:
        """The mapping sheet's payload: the saved mapping, sheets, the grid.

        mapping_state and mapping_cause carry the load re-check (ticket 02):
        a saved mapping the workbook no longer honours reports needs-confirming
        with its plain cause, so the sheet can show why it is not in force.
        """
        with self._lock:
            return {
                "configured": self._path is not None,
                "path": self._path,
                "mapping": self._mapping,
                "mapping_state": self._mapping_state,
                "mapping_cause": self._mapping_cause,
                "sheets": list(self._last_sheets),
                "grid": self._grid_locked(),
            }

    def context_rows(self) -> list:
        """The full current snapshot for local assistant queries.

        The rows stay on this machine. A saved mapping projects them into
        the five named sales roles so a query reads the same deal, stage,
        amount and close date as the dashboard. The prompt builder bounds
        what leaves this method; the browser status payload does not carry
        this full snapshot.
        """
        with self._lock:
            if not self._last_rows:
                return []
            if isinstance(self._mapping, dict):
                return [list(ROLE_COLUMNS)] + _project_rows(self._last_rows, self._mapping)
            return [list(row) for row in self._last_rows]

    def clear_registered_path(self) -> None:
        """Forget the registered workbook and go back to not configured.

        Undo of a source wiring uses this: the stored path, mapping and
        snapshots are removed, the poll timer stops, and the last result is
        reset. A later workbook can never inherit this workbook's baseline.
        """
        with self._lock:
            self._path = None
            self.stop_polling()
            self._last_result = None
            self._last_rows = []
            self._last_data_rows = []
            self._last_ok_ts = None
            self._last_reference_ts = None
            self._last_sheets = []
            self.set_mapping(None)
            clear_source(self.conn, self._source)
            clear_meta(self.conn, WORKBOOK_PATH_KEY)

    def register(self, path: str) -> PollResult:
        """Point the watch at a workbook (the file picker's outcome)."""
        with self._lock:
            return self._register_locked(path)

    def _register_locked(self, path: str) -> PollResult:
        """Point the watch at a path, persist it, and poll once.

        Registering is an explicit source change. Its baseline starts empty.
        A different workbook keeps the saved mapping instead of dropping it
        silently: the mapping is marked needs-validating and the poll below
        checks it against the new file, reporting a mismatch as
        needs-confirming with the reason (ticket 02). The path is stored
        before the first poll so a restart resumes a workbook whose first
        read fails; the caller already holds the lock.
        """
        previous = self._path
        if previous is not None and previous != path and self._mapping is not None:
            self._mapping_state = MAPPING_NEEDS_VALIDATING
            self._mapping_cause = ""
        self._path = path
        self._last_result = None
        self._last_rows = []
        self._last_data_rows = []
        self._last_ok_ts = None
        self._last_reference_ts = None
        self._last_sheets = []
        clear_source(self.conn, self._source)
        # Persisted before the poll so a restart resumes this workbook
        # even when the first poll finds the file locked or unreadable.
        set_meta(self.conn, WORKBOOK_PATH_KEY, path)
        self._audit("excel.register", "ok")
        return self.poll()

    def poll(self) -> PollResult:
        """One poll: shadow copy, parse, diff against T-24h, snapshot."""
        with self._lock:
            result = self._poll_locked()
            header = list(self._last_rows[0]) if self._last_rows else []
            path = self._path
        self._notify_change(result, header, path)
        return result

    def _notify_change(self, result: PollResult, header: list, path: str | None) -> None:
        """Hand a non-empty delta to the change hook, when one is wired.

        The hook receives the workbook's file name, not its path. A hook that
        raises is logged and swallowed: the watch outlives whatever listens to it.
        """
        if (self.change_hook is None or result.state != STATE_HEALTHY
                or result.delta is None or result.delta.is_empty):
            return
        name = str(path or "").replace("\\", "/").rsplit("/", 1)[-1]
        try:
            self.change_hook(name, header, result.delta)
        except Exception:  # noqa: BLE001 - the hook must never break the watch
            LOG.exception("change hook failed")

    def _poll_locked(self) -> PollResult:
        """One poll with the lock held: shadow copy, parse, diff, snapshot.

        A saved mapping names the sheet to parse and the columns to read;
        without one the first sheet is parsed and read positionally, exactly
        as before mappings existed. A locked or unreadable workbook (a
        mapping whose column left the sheet included) becomes a state and a
        plain-language cause instead of an exception, and the stored
        snapshot is left untouched. A healthy poll always overwrites it, so
        the next diff is against this read. The shadow copy lives exactly as
        long as the poll: it is removed after the parse, inside the poll, so
        copies never accumulate.
        """
        if self._path is None:
            raise RuntimeError("no workbook registered")
        ts = self.adapters.clock()
        mapping = self._mapping
        # A mapping loaded from the store, or kept across a workbook change,
        # is checked before it is used (ticket 02). A mismatch is not applied
        # and does not fall back to a positional read: the state names the
        # cause. A transient read failure leaves the check pending and lets
        # the poll's own copy report locked or unreadable.
        if (isinstance(mapping, dict)
                and self._mapping_state in (MAPPING_NEEDS_VALIDATING, MAPPING_NEEDS_CONFIRMING)):
            problem = self.validate_mapping(mapping)
            if problem is not None and not problem.startswith("could not read the workbook"):
                self._mapping_state = MAPPING_NEEDS_CONFIRMING
                self._mapping_cause = problem
                # The sheet picker still needs the new workbook's tabs, or
                # the owner has no way to choose a sheet and confirm.
                if self.adapters.sheet_names is not None:
                    try:
                        self._last_sheets = list(self.adapters.sheet_names(self._path))
                    except Exception:  # noqa: BLE001 - the cause matters more than the tabs
                        LOG.exception("sheet name read failed")
                result = PollResult(STATE_NEEDS_CONFIRMING, cause=problem)
                self._audit("excel.poll", "blocked")
                self._last_result = result
                return result
            if problem is None:
                self._mapping_state = None
                self._mapping_cause = ""
        shadow_path = None
        try:
            shadow_path = self.adapters.copy_shadow(self._path)
            sheet = mapping.get("sheet") if isinstance(mapping, dict) else None
            rows_raw = (
                self.adapters.parse_workbook(shadow_path, sheet)
                if sheet else self.adapters.parse_workbook(shadow_path)
            )
            # The delta and the snapshot read the projected layout; the grid
            # and the examples keep the sheet's own rows, so header clicks
            # map by the workbook's names. The header is never a deal.
            rows = (_project_rows(rows_raw, mapping) if isinstance(mapping, dict)
                    else rows_raw[1:])
        except WorkbookLocked:
            self._last_reference_ts = None
            result = PollResult(
                STATE_LOCKED,
                cause=(
                    "Can't refresh: the workbook is open in Excel right now. "
                    "Changes will appear once the file is free."
                ),
            )
            self._audit("excel.poll", "blocked")
        except WorkbookUnreadable as exc:
            self._last_reference_ts = None
            result = PollResult(
                STATE_UNREADABLE,
                cause=f"Can't read the workbook: {exc}. Check it is a valid .xlsx.",
            )
            self._audit("excel.poll", "error")
        else:
            if self.adapters.sheet_names is not None:
                try:
                    self._last_sheets = list(self.adapters.sheet_names(shadow_path))
                except Exception:  # noqa: BLE001 - a tab-list read must never break a poll
                    LOG.exception("sheet name read failed")
                    self._last_sheets = []
            # Every poll's baseline is the read before it, not a snapshot
            # from 24 hours ago. A Refresh from the workbook therefore
            # always reports what moved since the previous read, instead of
            # showing zero until a day of history exists.
            reference = load_reference(
                self.conn, self._source, ts, window_s=0.0)
            if reference is None:
                self._last_reference_ts = None
                result = PollResult(
                    STATE_FIRST_SNAPSHOT,
                    delta=Delta(added=list(rows)),
                    rows_seen=len(rows),
                )
            else:
                self._last_reference_ts, reference_rows = reference
                result = PollResult(
                    STATE_HEALTHY,
                    delta=compute_delta(reference_rows, rows),
                    rows_seen=len(rows),
                )
            save_snapshot(self.conn, self._source, ts, rows, row_hash)
            self._last_ok_ts = ts
            self._last_rows = rows_raw
            self._last_data_rows = rows
            self._audit("excel.poll", "ok")
        finally:
            if shadow_path is not None:
                remove_shadow(shadow_path)
        self._last_result = result
        return result

    def _audit(self, action: str, status: str) -> None:
        """Record a brokered touch when the audit hook is wired."""
        if self.audit_hook is None or self._path is None:
            return
        name = str(self._path).replace("\\", "/").rsplit("/", 1)[-1]
        try:
            self.audit_hook(action, name, status)
        except Exception:  # noqa: BLE001 - auditing must never break the watch
            LOG.exception("audit hook failed")

    def retest(self) -> PollResult:
        """The amber widget's button: one poll, right now."""
        return self.poll()

    def status(self) -> dict:
        """The widget payload: state, cause, delta, and the poll clock.

        Freshness presentation (status dot, stamp text) is the server's
        job; this reports the raw state and when the last good poll ran.
        """
        with self._lock:
            return self._status_locked()

    def _grid_locked(self) -> dict:
        """A bounded header + rows preview of the sheet a mapping names.

        The columns are the sheet's own header cells, so the mapping sheet
        assigns roles by header click; `sheet` names the sheet the rows
        came from ("" while the first-sheet default is in force).
        """
        if not self._last_rows:
            return {
                "columns": [], "rows": [],
                "sheet": (self._mapping or {}).get("sheet", "") if isinstance(self._mapping, dict) else "",
            }
        columns = [_grid_cell(cell) for cell in self._last_rows[0][:GRID_MAX_COLUMNS]]
        rows = [
            [_grid_cell(cell) for cell in row[:GRID_MAX_COLUMNS]]
            for row in self._last_rows[1:GRID_MAX_ROWS + 1]
        ]
        return {
            "columns": columns,
            "rows": rows,
            "sheet": (self._mapping or {}).get("sheet", "") if isinstance(self._mapping, dict) else "",
        }

    def _amount_total(self) -> float | None:
        """The mapped amount column's sum over every data row, or None.

        Only a validated, applied mapping gives this number: without one the
        watch reads positionally and the third column has no promised meaning,
        so there is no total to quote. The status grid is capped at 50 rows;
        this sums the whole sheet, which is what a tracker and a deck need.
        """
        if not isinstance(self._mapping, dict) or self._mapping_state:
            return None
        total = 0.0
        seen = False
        for row in self._last_data_rows:
            if len(row) <= 3:
                continue
            number = _cell_number(row[3])
            if number is not None:
                total += number
                seen = True
        return total if seen else None

    def _status_locked(self) -> dict:
        """The status payload with the lock held, staleness included.

        A healthy last poll older than stale_after_s reports stale rather than
        healthy. Every state carries a plain cause (a stale read says no newer
        reading arrived; an unconfigured one that no workbook is connected)
        and the clock of the last good read, so a tile never has to guess why
        its figure is not live (ticket 03).
        """
        now = self.adapters.clock()
        result = self._last_result
        if result is None:
            return {
                "configured": False,
                "state": "not_configured",
                "cause": "No sales workbook is connected yet.",
                "delta": None,
                "rowsSeen": 0,
                "stages": [],
                "mapping": self._mapping,
                "mapping_state": self._mapping_state,
                "mapping_cause": self._mapping_cause,
                "total": None,
                "total_column": "",
                "last_ok_ts": None,
                "reference_ts": None,
            }
        state = result.state
        cause = result.cause
        if state in (STATE_HEALTHY, STATE_FIRST_SNAPSHOT) and self._last_ok_ts is not None:
            if now - self._last_ok_ts > self.stale_after_s:
                state = "stale"
                cause = (
                    "No newer reading has arrived, so this is the last good one. "
                    "Use Refresh from workbook to read it again."
                )
        total = self._amount_total()
        columns = (self._mapping or {}).get("columns") if isinstance(self._mapping, dict) else None
        return {
            "configured": True,
            "path": self._path,
            "state": state,
            "cause": cause,
            "delta": result.delta.to_json() if result.delta is not None else None,
            "rowsSeen": result.rows_seen,
            "stages": _stage_counts(self._last_data_rows),
            "examples": [list(r[:4]) for r in self._last_rows[:3]],
            "grid": self._grid_locked(),
            "mapping": self._mapping,
            "mapping_state": self._mapping_state,
            "mapping_cause": self._mapping_cause,
            "total": total,
            "total_column": (str((columns or {}).get("amount") or "")
                             if isinstance(columns, dict) and total is not None else ""),
            "sheets": list(self._last_sheets),
            "last_ok_ts": self._last_ok_ts,
            "reference_ts": self._last_reference_ts,
        }

    def resume(self) -> bool:
        """Watch the registered workbook again after a process restart.

        The path comes back from the store, one poll runs on a daemon
        thread so the first dashboard load shows the real state (startup
        itself never blocks on the read), and the interval loop continues
        as after a normal registration. False when nothing is registered.
        """
        with self._lock:
            if self._path is None:
                self._path = get_meta(self.conn, WORKBOOK_PATH_KEY)
            if self._path is None:
                return False
        # The threads start outside the lock: a poll must never wait for
        # it indirectly while the resumer still holds it.
        self.start_polling()
        threading.Thread(target=self._poll_quietly, daemon=True).start()
        return True

    def start_polling(self) -> None:
        """Poll every interval on a daemon timer until stop_polling()."""
        self.stop_polling()
        self._stop.clear()
        self._timer = threading.Timer(self.interval_s, self._poll_loop)
        self._timer.daemon = True
        self._timer.start()

    def _poll_quietly(self) -> None:
        """One poll that swallows failures: background threads must not crash.

        The failure is still recorded: the next status read names it instead of
        repeating the previous answer as if nothing happened (ticket 03). The
        last good reading and its clock stay on the wire, so the figure is
        honest about being the last one that worked.
        """
        try:
            self.poll()
        except Exception:  # noqa: BLE001 - the loop must survive any poll
            LOG.exception("excel poll failed")
            with self._lock:
                self._last_reference_ts = None
                self._last_result = PollResult(
                    STATE_UNREADABLE,
                    cause=(
                        "The last background refresh failed, so this is the last "
                        "good reading. Use Refresh from workbook to try again."
                    ),
                )

    def _poll_loop(self) -> None:
        """Poll once, then rearm the timer unless stop_polling() has been called.

        The loop is a daemon timer chain rather than a sleeping thread, so a stopped
        watch holds no thread.
        """
        if self._stop.is_set():
            return
        self._poll_quietly()
        if not self._stop.is_set():
            self._timer = threading.Timer(self.interval_s, self._poll_loop)
            self._timer.daemon = True
            self._timer.start()

    def stop_polling(self) -> None:
        """Stop the timer chain; a poll already running finishes."""
        self._stop.set()
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
