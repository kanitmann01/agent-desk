"""Per-user plugin configuration and the read grant that enforces it.

The signed manifest names the job. The path, the columns, and any goal
live here, under the plugin data directory, and only after the user
confirms them. A read of any other file is refused.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from nexuusbot.validator.grammar import SAFE_NAME as _SAFE

MAX_INSTANCE_CAP = 6
_SUFFIXES = {".xlsx", ".xlsm", ".csv", ".json"}
MAX_UPLOAD_BYTES = 4 * 1024 * 1024


class ConfigError(Exception):
    def __init__(self, code: str, message: str) -> None:
        """Keep the stable code beside the human-readable message.

        ``code`` is the token clients branch on; ``message`` is the sentence a person
        reads, and is also what ``str(exc)`` returns.
        """
        super().__init__(message)
        self.code = code
        self.message = message


def _safe(value: str, what: str) -> str:
    """Return ``value`` after proving it is a single safe path segment.

    Rejects anything that does not start with a letter or digit, carries a
    character outside ``[A-Za-z0-9._-]``, or contains ``..``, so the result cannot
    climb out of the directory it is joined to. ``what`` names the field in the
    ``config:unsafe-name`` error.
    """
    if not isinstance(value, str) or not _SAFE.match(value) or ".." in value:
        raise ConfigError("config:unsafe-name", f"{what} is not a safe name.")
    return value


def _now() -> str:
    """Return the current UTC time as an ISO 8601 string, truncated to whole seconds.

    This is the shape stored in ``confirmedAt``.
    """
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class InstanceStore:
    """One plugin's instances. ``root`` is that plugin's data directory."""

    def __init__(self, root: Path, workspace: Path, cap: int = MAX_INSTANCE_CAP) -> None:
        """Bind the store to one plugin's data root and to the workspace files may live in.

        ``cap`` is coerced to an integer and clamped into ``1..MAX_INSTANCE_CAP``, and
        an unusable value falls back to ``MAX_INSTANCE_CAP``: a malformed setting cannot
        raise the limit.
        """
        self.root = Path(root)
        self.workspace = Path(workspace).resolve()
        try:
            number = int(cap)
        except (TypeError, ValueError):
            number = MAX_INSTANCE_CAP
        self.cap = max(1, min(MAX_INSTANCE_CAP, number))

    def _instance_dir(self, plugin_id: str, instance_id: str) -> Path:
        """Return one instance's folder, with both ids validated as safe segments.

        Nothing is created; the path only becomes real when a document is written.
        """
        return self.root / _safe(plugin_id, "plugin id") / "instances" / _safe(instance_id, "instance id")

    def _config_path(self, plugin_id: str, instance_id: str) -> Path:
        """Locate the file holding one instance's confirmed settings.
        """
        return self._instance_dir(plugin_id, instance_id) / "config.json"

    def _grant_path(self, plugin_id: str, instance_id: str) -> Path:
        """Locate the grant file recording which file the user picked and whether its
        location outside the workspace was accepted.
        """
        return self._instance_dir(plugin_id, instance_id) / "grant.json"

    def list(self, plugin_id: str) -> list[dict]:
        """Return every stored instance config for one plugin, ordered by instance id.

        Folders without a ``config.json`` are skipped, and a plugin with no folder yet
        lists as empty rather than raising.
        """
        folder = self.root / _safe(plugin_id, "plugin id") / "instances"
        if not folder.is_dir():
            return []
        found = []
        for child in sorted(folder.iterdir()):
            document = child / "config.json"
            if document.is_file():
                found.append(json.loads(document.read_text(encoding="utf-8")))
        return found

    def read(self, plugin_id: str, instance_id: str) -> dict:
        """Return one instance's config document as stored on disk.

        Raises ``config:missing`` when the instance has not been created.
        """
        path = self._config_path(plugin_id, instance_id)
        if not path.is_file():
            raise ConfigError("config:missing", "That instance has no config yet.")
        return json.loads(path.read_text(encoding="utf-8"))

    def create(self, plugin_id: str, instance_id: str, name: str, *, good: str = "up") -> dict:
        """Create an instance config document and return it.

        Refuses with ``config:cap`` once the plugin already holds ``cap`` instances and
        with ``config:exists`` when the folder has a config. The new document has no
        source and no ``confirmedAt``, so it cannot be read from until a file is staged
        and confirmed; ``good`` picks which direction counts as good, defaulting to up.
        """
        if len(self.list(plugin_id)) >= self.cap:
            raise ConfigError(
                "config:cap",
                f"This plugin already has {self.cap} instances.",
            )
        folder = self._instance_dir(plugin_id, instance_id)
        if (folder / "config.json").exists():
            raise ConfigError("config:exists", "That instance already exists.")
        folder.mkdir(parents=True, exist_ok=True)
        document = {
            "schemaVersion": 1,
            "instanceId": instance_id,
            "name": str(name or instance_id),
            "source": None,
            "tracking": {"good": "down" if good == "down" else "up"},
            "confirmedAt": None,
            "suggested": False,
        }
        self._write(folder / "config.json", document)
        return document

    def stage_file(self, plugin_id: str, instance_id: str, path) -> dict:
        """Point an instance at a file and drop any previous confirmation.

        The path is expanded and resolved, must exist, and must end in .xlsx, .xlsm,
        .csv or .json; the sheet, header row and range restart at their defaults. The
        grant is rewritten too, so a file outside the workspace needs
        ``accept_outside`` again before it can be confirmed.
        """
        candidate = Path(path).expanduser().resolve()
        if not candidate.is_file():
            raise ConfigError("config:missing-file", f"That file does not exist: {candidate}")
        if candidate.suffix.lower() not in _SUFFIXES:
            raise ConfigError(
                "config:unsupported",
                "Open an .xlsx, .xlsm, .csv, or .json file.",
            )
        document = self.read(plugin_id, instance_id)
        document["source"] = {
            "kind": "workbook",
            "path": str(candidate),
            "sheet": None,
            "headerRow": 1,
            "range": None,
        }
        document["confirmedAt"] = None
        document["suggested"] = False
        self._write(self._config_path(plugin_id, instance_id), document)
        grant = {"path": str(candidate), "outsideAccepted": False}
        self._write(self._grant_path(plugin_id, instance_id), grant)
        return document

    def accept_outside(self, plugin_id: str, instance_id: str) -> dict:
        """Record that the user accepted the staged file living outside the workspace.

        This grant is what ``confirm`` and ``assert_can_read`` check, it is per
        instance, and the next ``stage_file`` clears it.
        """
        path = self._grant_path(plugin_id, instance_id)
        if not path.is_file():
            raise ConfigError("config:missing", "Stage a file before accepting a path.")
        grant = json.loads(path.read_text(encoding="utf-8"))
        grant["outsideAccepted"] = True
        self._write(path, grant)
        return grant

    def store_upload(self, plugin_id: str, instance_id: str, filename: str, raw: bytes) -> Path:
        """Write uploaded bytes under the instance's uploads folder and
        return where they landed.

        Only the file's name comes from the wire, so a name that could
        escape the folder is refused (``config:unsafe-name``), and the
        suffix, emptiness and size are checked here so the copy on disk is
        one the store would have staged.
        """
        if not filename or filename in {".", ".."} or "/" in filename or "\\" in filename:
            raise ConfigError(
                "config:unsafe-name",
                "That file name cannot be stored. Rename the file and try again.",
            )
        if Path(filename).suffix.lower() not in _SUFFIXES:
            raise ConfigError(
                "config:unsupported",
                "Open an .xlsx, .xlsm, .csv, or .json file.",
            )
        if not raw:
            raise ConfigError(
                "config:empty-upload",
                "The upload carried no bytes. Choose the file again.",
            )
        if len(raw) > MAX_UPLOAD_BYTES:
            raise ConfigError(
                "config:too-large",
                "The file is larger than 4 MB. Save a smaller copy and upload that.",
            )
        folder = self.root / _safe(plugin_id, "plugin id") / "uploads" / _safe(instance_id, "instance id")
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / filename
        target.write_bytes(raw)
        return target

    def confirm(self, plugin_id: str, instance_id: str, tracking: dict, *, suggested: bool = False) -> dict:
        """Validate the chosen columns against the staged file and mark the instance confirmed.

        Refuses when no file is staged (``config:missing-file``), when the file lies
        outside the workspace without an accepted grant (``config:outside-workspace``),
        when the columns are unusable or the value column is not on the chosen sheet
        (``config:bad-tracking``), and when the row selection names rows the file does
        not have (``config:not-granted``). Success writes ``confirmedAt`` plus the
        normalised tracking, which is what later reads are held to.
        """
        document = self.read(plugin_id, instance_id)
        source = document.get("source") or {}
        raw = source.get("path")
        if not raw:
            raise ConfigError("config:missing-file", "Open a file before confirming.")
        candidate = Path(raw).resolve()
        self._require_inside_or_accepted(plugin_id, instance_id, candidate)
        clean = _tracking(tracking, document.get("tracking") or {})
        _require_value_column_in_file(candidate, source, clean)
        _require_rows_in_file(candidate, source, clean)
        document["tracking"] = clean
        document["confirmedAt"] = _now()
        document["suggested"] = bool(suggested)
        self._write(self._config_path(plugin_id, instance_id), document)
        return document

    def assert_can_read(self, plugin_id: str, instance_id: str, path) -> Path:
        """Return the resolved path once it is proved to be the file the user confirmed.

        An unconfirmed instance raises ``config:not-confirmed``, any path other than the
        granted one raises ``config:not-granted``, and an unaccepted location outside the
        workspace raises ``config:outside-workspace``.
        """
        document = self.read(plugin_id, instance_id)
        if not document.get("confirmedAt"):
            raise ConfigError("config:not-confirmed", "Confirm the file before it is read.")
        granted = self._granted(plugin_id, instance_id)
        candidate = Path(path).expanduser().resolve()
        if candidate != granted:
            raise ConfigError("config:not-granted", "That file is not the one you confirmed.")
        self._require_inside_or_accepted(plugin_id, instance_id, candidate)
        return candidate

    def granted_file(self, plugin_id: str, instance_id: str) -> Path:
        """Return the confirmed file's path: the only file this instance may read.
        """
        document = self.read(plugin_id, instance_id)
        if not document.get("confirmedAt"):
            raise ConfigError("config:not-confirmed", "Confirm the file before it is read.")
        return self.assert_can_read(plugin_id, instance_id, document["source"]["path"])

    def _granted(self, plugin_id: str, instance_id: str) -> Path:
        """Return the resolved path recorded when a file was staged.

        Raises ``config:not-granted`` when no grant exists or it carries no path.
        """
        path = self._grant_path(plugin_id, instance_id)
        if not path.is_file():
            raise ConfigError("config:not-granted", "No file has been granted.")
        grant = json.loads(path.read_text(encoding="utf-8"))
        raw = grant.get("path")
        if not raw:
            raise ConfigError("config:not-granted", "No file has been granted.")
        return Path(raw).resolve()

    def _require_inside_or_accepted(self, plugin_id: str, instance_id: str, candidate: Path) -> None:
        """Refuse a path outside the workspace unless this instance's grant accepted it.

        A path under the workspace passes without consulting the grant.
        """
        try:
            candidate.resolve().relative_to(self.workspace)
            return
        except ValueError:
            pass
        grant_path = self._grant_path(plugin_id, instance_id)
        accepted = False
        if grant_path.is_file():
            accepted = bool(json.loads(grant_path.read_text(encoding="utf-8")).get("outsideAccepted"))
        if not accepted:
            raise ConfigError(
                "config:outside-workspace",
                "That file is outside the workspace. Accept it before confirming.",
            )

    def _write(self, path: Path, document: dict) -> None:
        """Write one JSON document, creating its folder first.

        The file is overwritten in place, not swapped atomically, and is pretty-printed
        with a two-space indent.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document, indent=2), encoding="utf-8")


def _require_value_column_in_file(candidate: Path, source: dict, clean: dict) -> None:
    """Refuse a value column the chosen sheet does not carry.

    The check reads the sheet the user chose, not the workbook's first tab, so
    a column that exists only on another tab cannot be saved. A file that
    cannot be previewed here is left to the read path to explain: a save never
    fails for a workbook this check merely cannot open.
    """
    from nexuusbot.excel.core import WorkbookUnreadable
    from nexuusbot.plugins.preview import preview_table
    try:
        table = preview_table(
            candidate,
            sheet=source.get("sheet"),
            header_row=int(source.get("headerRow") or 1),
            range_text=source.get("range"),
            limit=1,
        )
    except (ConfigError, WorkbookUnreadable):
        return
    headers = [cell.strip().lower() for cell in table["headers"]]
    name = str(clean["valueColumn"]).strip()
    if name.lower() not in headers:
        raise ConfigError(
            "config:bad-tracking",
            f'The value column "{name}" is not on the "{table["sheet"]}" sheet. '
            "Pick a column this sheet has.",
        )


def _require_rows_in_file(candidate: Path, source: dict, clean: dict) -> None:
    """A selection naming rows the staged file does not have means the
    preview went stale underneath the modal: the confirm is refused with
    the existing mismatched-file code, not a new failure shape. The lazy
    import keeps config free of file reading at module load (preview
    imports this module's errors)."""
    rows = clean.get("rows")
    if not isinstance(rows, list) or not rows:
        return
    from nexuusbot.plugins.preview import preview_table
    table = preview_table(
        candidate,
        sheet=source.get("sheet"),
        header_row=int(source.get("headerRow") or 1),
        range_text=source.get("range"),
        limit=1_000_000,
    )
    highest = max(row for row in rows if isinstance(row, int))
    if highest >= len(table["rows"]):
        raise ConfigError(
            "config:not-granted",
            "That selection names rows the file does not have. Open the file again.",
        )


def _tracking(incoming: dict, previous: dict) -> dict:
    """Validate a column choice and return it in the stored shape.

    ``labelColumn`` and ``valueColumn`` are required; ``aggregate`` defaults to sum
    and must be sum, count, latest, min or max; ``chart`` defaults to line and must
    be line, column, or area; a time column equal to the value column is refused;
    ``good`` is carried over from
    ``previous`` when the incoming choice omits it; ``unit`` falls back to the goal's
    unit; ``rows`` is a list of non-negative row numbers or None meaning every row.
    Anything else raises ``config:bad-tracking``.
    """
    if not isinstance(incoming, dict):
        raise ConfigError("config:bad-tracking", "The column choice is missing.")
    label = str(incoming.get("labelColumn") or "").strip()
    value = str(incoming.get("valueColumn") or "").strip()
    if not label or not value:
        raise ConfigError("config:bad-tracking", "Pick a label column and a value column.")
    aggregate = str(incoming.get("aggregate") or "sum").lower()
    if aggregate not in ("sum", "count", "latest", "min", "max"):
        raise ConfigError("config:bad-tracking", "Aggregate must be sum, count, latest, min, or max.")
    chart = str(incoming.get("chart") or "line").lower()
    if chart not in ("line", "column", "area"):
        raise ConfigError("config:bad-tracking", "Chart must be line, column, or area.")
    date_column = str(incoming.get("dateColumn") or "").strip() or None
    if date_column and date_column.lower() == value.lower():
        raise ConfigError("config:bad-tracking", "The time column and the value column must differ.")
    good = incoming.get("good") or previous.get("good") or "up"
    rows = incoming.get("rows")
    if rows is not None and not (
            isinstance(rows, list) and all(isinstance(item, int) and item >= 0 for item in rows)):
        raise ConfigError("config:bad-tracking", "Row selection must be a list of row numbers.")
    goal = _goal(incoming.get("goal"))
    unit = str(incoming.get("unit") or (goal or {}).get("unit") or "")
    result = {
        "labelColumn": label,
        "valueColumn": value,
        "dateColumn": date_column,
        "chart": chart,
        "aggregate": aggregate,
        "good": "down" if good == "down" else "up",
        "unit": unit,
        "rows": rows,
        "goal": goal,
        "pace": _pace(incoming.get("pace")),
    }
    return result


def _goal(value):
    """Normalise an optional ``{value, unit, good}`` goal, or None when there is none.

    The value is coerced to float so a stored goal always holds a number; a goal
    that is not a dict or has no numeric value raises ``config:bad-tracking``.
    """
    if not value:
        return None
    if not isinstance(value, dict):
        raise ConfigError("config:bad-tracking", "A goal needs a number.")
    try:
        number = float(value.get("value"))
    except (TypeError, ValueError):
        raise ConfigError("config:bad-tracking", "A goal needs a number.")
    return {
        "value": number,
        "unit": str(value.get("unit") or ""),
        "good": "down" if value.get("good") == "down" else "up",
    }


def _pace(value):
    """Normalise an optional ``{plan, periodDays, elapsedDays}`` pace entry, or None.

    All three become floats and must survive a per-day rate: plan may be zero, but
    period and elapsed must be strictly positive.
    """
    if not value:
        return None
    if not isinstance(value, dict):
        raise ConfigError("config:bad-tracking", "Pace needs a plan, a period, and the days elapsed.")
    try:
        plan = float(value.get("plan"))
        period = float(value.get("periodDays"))
        elapsed = float(value.get("elapsedDays"))
    except (TypeError, ValueError):
        raise ConfigError("config:bad-tracking", "Pace needs a plan, a period, and the days elapsed.")
    if plan < 0 or period <= 0 or elapsed <= 0:
        raise ConfigError("config:bad-tracking", "Pace needs a plan, a period, and the days elapsed.")
    return {"plan": plan, "periodDays": period, "elapsedDays": elapsed}
