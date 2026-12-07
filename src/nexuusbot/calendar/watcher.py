"""The calendar bridge watcher: read the synced file, show today's plan.

Adapters carry the side effects (file read, clock, model call) so the
state machine runs in tests against fixtures and a frozen clock. One
poll cycle: read the folder, parse, pick the key event, attach the
breakdown (cache first, model second, generic fallback last).
"""

import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from nexuusbot.calendar import store
from nexuusbot.calendar.breakdown import (
    FALLBACK_SUBTASKS,
    breakdown_prompt,
    env_llm_adapter,
    generic_breakdown,
    parse_breakdown,
)
from nexuusbot.calendar.core import (
    DEFAULT_STALE_S,
    CalendarUnreadable,
    pick_key_event,
)
from nexuusbot.calendar.ics import load_calendar_document

LOG = logging.getLogger("nexuusbot.calendar")

# Bridge states, one plain-language story each.
STATE_HEALTHY = "healthy"      # key commitment + breakdown on the card
STATE_CLEAR = "clear"          # file is fresh, nothing left today
STATE_EMPTY = "empty"          # no calendar file yet: the walkthrough state
STATE_STALE = "stale"          # file too old: stale + refresh path
STATE_UNREADABLE = "unreadable"  # file exists but is broken

FIRST_DETECTED_FLAG = "calendar_first_detected"

# The reminder feeder's document (ticket 035-7): the file the feeder
# writes into the desk's own data folder, and the bridge's last
# candidate, after every OneDrive shape. Same resolution rule as the
# app's default data dir (AGENTDESK_DATA, else ~/.agent-desk); a test
# pins the two together so they cannot drift.
FEEDER_DOCUMENT_NAME = "calendar-feeder.json"


def default_data_dir() -> Path:
    """Where the reminder feeder's document lives, as the app resolves it."""
    override = os.environ.get("AGENTDESK_DATA")
    if override:
        return Path(override)
    return Path(Path.home(), ".agent-desk")


def default_feeder_file() -> Path:
    """The document the reminder feeder writes, in the data folder only."""
    return default_data_dir() / FEEDER_DOCUMENT_NAME


# The day view is a render payload, so every list it carries is bounded:
# a card shows a day, a fortnight and a week of load, not the whole file.
MAX_TODAY_ROWS = 20
MAX_UPCOMING = 10
WEEK_DAYS = 14
WORK_WEEK_DAYS = 7
MAX_PREP_ITEMS = 6


def _event_title(event) -> str:
    """A real event with an empty subject is a busy slot."""
    return str(event.subject or "Busy")


def _event_meta(event) -> str:
    """Attendees when the file names a count, otherwise the location."""
    if event.attendees:
        plural = "s" if event.attendees != 1 else ""
        return f"{event.attendees} attendee{plural}"
    return str(event.location or "")


def _prep_for(event) -> list[str]:
    """Prep for one meeting: the people to confirm, then the generic steps."""
    items = [
        f"Confirm with {name}"
        for name in event.attendee_names
        if str(name).strip()
    ]
    items += list(FALLBACK_SUBTASKS)
    return items[:MAX_PREP_ITEMS]


def _conflict_ids(events: list) -> set[str]:
    """Ids of timed events that overlap another timed event, for the flag."""
    flagged: set[str] = set()
    timed = [event for event in events if not getattr(event, "all_day", False)]
    for index, first in enumerate(timed):
        for second in timed[index + 1:]:
            if first.start < second.end and second.start < first.end:
                flagged.add(first.id)
                flagged.add(second.id)
    return flagged


def _event_row(event, conflict: bool) -> dict:
    """One event as the Calendar page renders it."""
    if getattr(event, "all_day", False):
        when = "All day"
    else:
        when = f"{event.start:%H:%M} to {event.end:%H:%M}"
    return {
        "id": event.id,
        "subject": _event_title(event),
        "start": event.start.isoformat(),
        "end": event.end.isoformat(),
        "time": when,
        "location": str(event.location or ""),
        "attendees": event.attendees,
        "conflict": conflict,
        "prep": _prep_for(event),
    }


@dataclass
class Adapters:
    """The side effects a poll needs; swap for fakes in tests."""

    read_calendar: Callable[[], "tuple[str, bytes] | None"]
    clock: Callable[[], float]


def default_calendar_candidates() -> "list[Path]":
    """Every place the synced calendar file is looked for, in order.

    AGENTDESK_CALENDAR_FILE overrides the whole list: a path names that one
    file, and an empty value means no calendar at all, which is how a demo
    or a test boots a desk that must see none even on a machine with OneDrive
    syncing. Otherwise the Windows shapes come first (the plain OneDrive
    folder, then any 'OneDrive - Company' folder at the home root), then the
    macOS sync roots, which mount as ~/Library/CloudStorage/OneDrive-<tenant>;
    the glob means the exact tenant suffix never matters. Last comes the
    reminder feeder's own document in the data folder (ticket 035-7), so an
    explicit user choice still wins and a flow-fed file still beats the
    reminder feed. The server's walkthrough hint reuses this list so what
    it shows is what it reads.
    """
    env_path = os.environ.get("AGENTDESK_CALENDAR_FILE")
    if env_path is not None:
        text = env_path.strip()
        return [Path(text)] if text else []
    home = Path.home()
    candidates = [home / "OneDrive" / "agent-desk" / "calendar_sync.json"]
    candidates += sorted(home.glob("OneDrive*/agent-desk/calendar_sync.json"))
    candidates += sorted(home.glob("Library/CloudStorage/OneDrive*/agent-desk/calendar_sync.json"))
    candidates.append(default_feeder_file())
    return candidates


def default_read_calendar():
    """Read the synced calendar file from the OneDrive folder.

    Tries every candidate from default_calendar_candidates in order and
    reads the first one that exists.
    """
    for candidate in default_calendar_candidates():
        try:
            if candidate.is_file():
                return str(candidate), candidate.read_bytes()
        except OSError:  # mid-sync read: try the next candidate
            continue
    return None


def read_explicit_calendar(path_text: str):
    """Read one named file, or None when it is absent or unreadable."""
    path = Path(path_text)
    try:
        if path.is_file():
            return str(path), path.read_bytes()
    except OSError:  # mid-sync read: treat as not found this poll
        return None
    return None


def default_adapters() -> Adapters:
    """Build the adapters used outside tests: the real calendar reader and the
    system clock.
    """
    return Adapters(read_calendar=default_read_calendar, clock=time.time)


def _now_from_clock(clock: Callable[[], float]) -> datetime:
    """Return the adapter clock's current time in the machine's local time zone."""
    return datetime.fromtimestamp(clock()).astimezone()


class CalendarBridge:
    """One watched calendar file; poll reads it, the widget shows today."""

    def __init__(
        self,
        conn,
        adapters: Adapters | None = None,
        llm: Callable[[str], str] | None = None,
        stale_s: float = DEFAULT_STALE_S,
        audit_hook: Callable[[str, str, str], None] | None = None,
        feeder: Callable[[], dict] | None = None,
        fetch_status: dict | None = None,
        connected: Callable[[], bool] | None = None,
    ) -> None:
        """Bind the bridge to a connection, its adapters and the LLM, and create the
        tables it needs.

        Whenever adapters or an LLM are omitted, the production ones are built: the
        SwiftBar folder reader, the system clock and the env-configured adapter. The
        lock is re-entrant on purpose, because poll, status and retest call each other
        while holding it. ``feeder`` is the reminder feeder's own pass (ticket
        035-7); when wired, every poll runs it ahead of the read, exactly the way
        the mail watcher runs its alert pass, and ``fetch_status`` seeds the last
        persisted pass so a restart does not read as Not run yet.
        ``connected`` says whether a Microsoft account feeds the feeder
        document; while it does, that document beats the OneDrive file.
        """
        self.conn = conn
        self.adapters = adapters if adapters is not None else default_adapters()
        self.llm = llm if llm is not None else env_llm_adapter()
        self.stale_s = stale_s
        self.audit_hook = audit_hook
        self.feeder = feeder
        self.connected = connected or (lambda: False)
        self._feeder_status = fetch_status if isinstance(fetch_status, dict) else None
        self._source_path: str | None = None
        self._last_read_ts: float | None = None
        self._state = STATE_EMPTY
        self._cause = ""
        self._document = None
        store.ensure_schema(conn)
        # One sqlite connection shared by the poll thread, the request
        # threads and the settings routes: every use is serialized. An
        # RLock because poll, status and retest call one another while
        # holding it.
        self._lock = threading.RLock()

    def poll(self, breakdown: bool = True, run_feeder: bool = True) -> dict:
        """One poll: run the reminder pass, read, parse, pick, attach.

        ``breakdown=False`` skips the breakdown entirely, so the poll
        makes no model call and reads no cache: surfaces that must never
        spend an endpoint request (a plugin card's re-test) poll this
        way. The built-in card keeps the default, breakdown cache first,
        model second. ``run_feeder=False`` skips the reminder pass, which
        fetch-now has already run once and must not run twice.
        """
        with self._lock:
            return self._poll_locked(breakdown=breakdown, run_feeder=run_feeder)

    def _poll_locked(self, breakdown: bool = True, run_feeder: bool = True) -> dict:
        """Re-read the calendar file and return the status that re-reading produced.

        Every read ends in exactly one of the empty, unreadable, stale, clear or
        healthy states and returns the payload describing it, so a caller never sees a
        half-updated bridge. Callers must hold the lock. Reading on the first healthy
        poll records when that happened, and each outcome is audited. The reminder
        pass runs first when it is wired, so the document it writes is what this
        poll reads; a failing pass never stops the read.
        """
        if run_feeder:
            self._run_feeder_locked()
        now_dt = _now_from_clock(self.adapters.clock)
        now = self.adapters.clock()
        found = None
        try:
            found = self._read_calendar()
        except OSError:
            found = None
        if found is None:
            self._state, self._cause = STATE_EMPTY, ""
            return self._status_locked(breakdown=breakdown)
        path, data = found
        self._source_path = path
        self._last_read_ts = now
        try:
            document = load_calendar_document(data)
        except (CalendarUnreadable, ValueError) as exc:
            self._state = STATE_UNREADABLE
            self._cause = f"Can't read the calendar file: {exc}"
            self._audit("calendar.poll", "error")
            return self._status_locked(breakdown=breakdown)
        self._document = document
        self._audit("calendar.ingest", "ok")
        if now - document.generated_at.timestamp() > self.stale_s:
            self._state = STATE_STALE
            self._cause = (
                "Calendar data is old, so it is shown as stale rather than "
                "current. Re-test after your flow has run, or walk through "
                "the setup again."
            )
            return self._status_locked(breakdown=breakdown)
        if store.get_flag(self.conn, FIRST_DETECTED_FLAG) is None:
            store.set_flag(self.conn, FIRST_DETECTED_FLAG, now_dt.isoformat())
        key = pick_key_event(document.events, now_dt)
        if key is None:
            self._state, self._cause = STATE_CLEAR, ""
            return self._status_locked(breakdown=breakdown)
        self._state, self._cause = STATE_HEALTHY, ""
        return self._status_locked(breakdown=breakdown)

    def explicit_path(self) -> str | None:
        """The file the user chose in the app, when one is stored."""
        with self._lock:
            return store.get_calendar_path(self.conn)

    def set_feeder(self, feeder: Callable[[], dict] | None) -> None:
        """Wire or unwire the reminder pass, under the bridge's own lock.

        The toggle flips this live, so a change in Settings applies
        without a restart; unwiring keeps the last recorded pass as the
        card's history, the way the mail card keeps its last fetch.
        """
        with self._lock:
            self.feeder = feeder

    def fetch_now(self) -> dict | None:
        """Run one reminder pass now, then re-read; None when not wired.

        The pass runs exactly once here (the re-read skips it), so the
        card the user just pressed shows the result of that one pass. A
        broken wiring or a broken pass is as harmless as a broken
        collector: every exception becomes an honest error status, never
        a failed request.
        """
        with self._lock:
            if self.feeder is None:
                return None
            self._run_feeder_locked()
            return self._poll_locked(run_feeder=False)

    def _run_feeder_locked(self) -> None:
        """One reminder pass, recorded; callers must hold the lock.

        The pass writes the feeder document the next read will pick up
        as its last candidate. Nothing it can raise reaches the poll:
        a failing pass becomes an error status, and the card shows that
        cause instead of an invented count.
        """
        if self.feeder is None:
            return
        try:
            result = self.feeder()
        except Exception as exc:  # noqa: BLE001 - a failed pass never stops the read
            LOG.warning("calendar reminder pass failed", exc_info=True)
            detail = str(exc).strip() or exc.__class__.__name__
            result = {
                "lastResult": "error",
                "lastError": f"The reminder pass failed: {detail}.",
            }
        if not isinstance(result, dict):
            result = {
                "lastResult": "error",
                "lastError": "The reminder pass returned no status.",
            }
        self._feeder_status = result

    def set_explicit_path(self, path: str) -> None:
        """Persist the user's file choice under the bridge's own lock."""
        with self._lock:
            store.set_calendar_path(self.conn, path)

    def clear_explicit_path(self) -> None:
        """Forget the user's file choice under the bridge's own lock."""
        with self._lock:
            store.clear_calendar_path(self.conn)

    def _read_calendar(self):
        """The read the poll uses, in precedence order: the explicitly
        chosen file first (exclusive while set, like the env override),
        then the connected account's feeder document, then the adapter's
        discovery (env override, then candidates). The env override still
        wins over the account, so a demo pinned to no calendar sees none."""
        explicit = self.explicit_path()
        if explicit:
            found = read_explicit_calendar(explicit)
            if found is not None:
                return found
        if os.environ.get("AGENTDESK_CALENDAR_FILE") is None and self.connected():
            found = read_explicit_calendar(str(default_feeder_file()))
            if found is not None:
                return found
        return self.adapters.read_calendar()

    def upcoming(self, now: datetime, within_hours: float = 1.0) -> list:
        """Events starting within the window, soonest first. None when no
        document has been read yet."""
        with self._lock:
            return self._upcoming_locked(now, within_hours)

    def has_document(self) -> bool:
        """Whether a calendar document has been read yet."""
        with self._lock:
            return self._document is not None

    def _upcoming_locked(self, now: datetime, within_hours: float = 1.0) -> list:
        """Return the events that start between now and within_hours from now, earliest
        first.
        """
        if self._document is None:
            return []
        horizon = now + timedelta(hours=within_hours)
        return sorted(
            (e for e in self._document.events if now <= e.start <= horizon),
            key=lambda e: e.start,
        )

    def status(self) -> dict:
        """The widget payload: state, key event, breakdown, freshness."""
        with self._lock:
            return self._status_locked()

    def _status_locked(self, breakdown: bool = True) -> dict:
        """Render the current state as the payload the settings screen reads.

        A bridge that is not healthy, or that has no document, answers with state,
        cause and path only; everything else stays absent rather than misleading. The
        breakdown and per-event checks are gathered only when asked for, because
        producing a breakdown can cost an LLM call.
        """
        now_dt = _now_from_clock(self.adapters.clock)
        payload = {
            "configured": True,
            "state": self._state,
            "cause": self._cause,
            "path": self._source_path,
            "keyEvent": None,
            "breakdown": None,
            "checks": {},
            "firstDetected": store.get_flag(self.conn, FIRST_DETECTED_FLAG),
        }
        # The reminder pass's own status rides along whenever there is
        # one to show (wired, or seeded from disk at construction), so
        # the Settings card renders it without a second read.
        if self.feeder is not None or self._feeder_status is not None:
            payload["fetch"] = self._feeder_status
        if self._state not in (STATE_HEALTHY,) or self._document is None:
            return payload
        payload["generatedAt"] = self._document.generated_at.isoformat()
        key = pick_key_event(self._document.events, now_dt)
        if key is None:
            payload["state"] = STATE_CLEAR
            return payload
        payload["keyEvent"] = {
            "id": key.id,
            "subject": key.subject,
            "start": key.start.isoformat(),
            "end": key.end.isoformat(),
            "location": key.location,
            "attendees": key.attendees,
        }
        if breakdown:
            payload["breakdown"] = self._breakdown_for(key)
            payload["checks"] = {str(k): v for k, v in store.get_checks(self.conn, key.id).items()}
        return payload

    def day_view(self) -> dict:
        """Today's calendar facts for surfaces that must not spend a
        model call: the same read as status() (state, cause, the key
        event, the file's own generatedAt) minus the breakdown, plus the
        day's rows, the next fortnight, the week's load and a prep
        checklist for the next event. Plugin bindings read this, so no
        plugin card can ever trigger a breakdown request; the
        commitments card keeps status(), breakdown and checkboxes
        included."""
        with self._lock:
            now_dt = _now_from_clock(self.adapters.clock)
            view = self._status_locked(breakdown=False)
            # `path` stays: a receipt that cites the calendar needs the
            # file's name, and a day view is read on its own, without
            # the status payload beside it.
            for key in ("configured", "firstDetected",
                        "breakdown", "checks", "fetch"):
                view.pop(key, None)
            events = (list(self._document.events)
                      if self._document is not None else [])
            today = sorted((event for event in events
                            if event.start.date() == now_dt.date()),
                           key=lambda event: event.start)
            view["eventsToday"] = len(today)
            view["todayRows"] = [
                {
                    "primary": _event_title(event),
                    "secondary": event.start.strftime("%H:%M"),
                    "meta": str(event.location or ""),
                }
                for event in today[:MAX_TODAY_ROWS]
            ]
            horizon = now_dt + timedelta(days=WEEK_DAYS)
            upcoming = sorted(
                (event for event in events
                 if event.end >= now_dt and event.start < horizon),
                key=lambda event: event.start,
            )[:MAX_UPCOMING]
            view["upcoming"] = [
                {
                    "time": event.start.isoformat(),
                    "title": _event_title(event),
                    "meta": _event_meta(event),
                }
                for event in upcoming
            ]
            week_points = []
            for offset in range(WEEK_DAYS):
                day = (now_dt + timedelta(days=offset)).date()
                week_points.append(sum(
                    1 for event in events if event.start.date() == day))
            view["weekPoints"] = week_points
            week_end = (now_dt + timedelta(days=WORK_WEEK_DAYS)).date()
            seconds = 0.0
            for event in events:
                if now_dt.date() <= event.start.date() < week_end:
                    seconds += max(
                        (event.end - event.start).total_seconds(), 0.0)
            view["weekHours"] = round(seconds / 3600.0, 1)
            nxt = next((event for event in sorted(events,
                                                  key=lambda event: event.start)
                        if event.start >= now_dt), None)
            names = ([str(name) for name in nxt.attendee_names
                      if str(name).strip()] if nxt is not None else [])
            view["items"] = [
                {
                    "text": f"Confirm with {name}",
                    "done": False,
                    "due": nxt.start.isoformat(),
                }
                for name in names[:MAX_PREP_ITEMS]
            ]
            return view

    def calendar_days(self) -> dict:
        """Today and the next seven days for the Calendar page.

        No model call: Prep is the generic checklist plus the names the
        file carries, and a timed meeting is flagged when another timed
        meeting overlaps it. Events are shown only in a state that still
        describes them, so a broken file never renders as current data.
        """
        with self._lock:
            now_dt = _now_from_clock(self.adapters.clock)
            showable = self._state in (STATE_HEALTHY, STATE_CLEAR, STATE_STALE)
            events = (list(self._document.events)
                      if self._document is not None and showable else [])
            flagged = _conflict_ids(events)
            today = sorted(
                (event for event in events if event.start.date() == now_dt.date()),
                key=lambda event: event.start,
            )
            week = []
            for offset in range(WORK_WEEK_DAYS):
                day = (now_dt + timedelta(days=offset)).date()
                rows = [
                    _event_row(event, event.id in flagged)
                    for event in sorted(
                        (event for event in events
                         if event.start.date() == day),
                        key=lambda event: event.start,
                    )
                ]
                if rows:
                    week.append({
                        "date": day.isoformat(),
                        "label": day.strftime("%A, %d %B"),
                        "events": rows,
                    })
            return {
                "configured": True,
                "state": self._state,
                "cause": self._cause,
                "path": self._source_path,
                "generatedAt": (self._document.generated_at.isoformat()
                                if self._document is not None else None),
                "today": [_event_row(event, event.id in flagged)
                          for event in today],
                "week": week,
            }

    def _todays_locked(self, now_dt: datetime) -> list:
        """Today's events, soonest first; empty before the first poll."""
        if self._document is None:
            return []
        return sorted(
            (e for e in self._document.events if e.start.date() == now_dt.date()),
            key=lambda e: e.start,
        )

    def _breakdown_for(self, key) -> dict:
        """Return the breakdown for one key event, generating it the first time.

        The cache key carries the event's start time and subject, so moving or
        renaming an event produces a fresh breakdown instead of the old one. A
        failing or unparsable LLM answer degrades to the generic breakdown
        rather than raising; a degraded answer is marked and never cached, so
        the next poll or retest asks again instead of freezing the fallback.
        """
        cache_key = f"{key.id}:{key.start.isoformat()}:{key.subject}"
        cached = store.cached_breakdown(self.conn, cache_key)
        if cached is not None:
            return cached
        try:
            breakdown = parse_breakdown(self.llm(breakdown_prompt(key)))
        except Exception:  # noqa: BLE001 - degrade, never break
            LOG.debug("breakdown fell back to generic", exc_info=True)
            breakdown = generic_breakdown()
        if not breakdown.get("fallback"):
            store.save_breakdown(self.conn, cache_key, breakdown)
        return breakdown

    def toggle_check(self, event_id: str, idx: int, checked: bool) -> None:
        """The checkbox API: persists across refreshes and restarts."""
        with self._lock:
            store.set_check(self.conn, event_id, idx, checked)

    def _audit(self, action: str, status: str) -> None:
        """Record a brokered touch when the audit hook is wired."""
        if self.audit_hook is None or self._source_path is None:
            return
        name = str(self._source_path).replace("\\", "/").rsplit("/", 1)[-1]
        try:
            self.audit_hook(action, name, status)
        except Exception:  # noqa: BLE001 - auditing must never break the bridge
            LOG.exception("audit hook failed")

    def retest(self) -> dict:
        """Re-read the calendar on demand and return the resulting status.

        With the reminder feeder wired, its pass runs first, so a
        re-test refreshes the feed as well as the read."""
        return self.poll()

    def start_polling(self, interval_s: float = 900.0) -> None:
        """Poll on a daemon timer every 15 minutes: the connected account's
        sync rides this poll, and a synced file is simply re-read."""
        self.stop_polling()
        self._stop = threading.Event()
        self._timer = threading.Timer(interval_s, self._loop, args=(interval_s,))
        self._timer.daemon = True
        self._timer.start()

    def _loop(self, interval_s: float) -> None:
        """Poll once, then schedule the next poll on a timer unless polling was stopped.

        A poll that raises is logged and swallowed: the loop is what keeps the bridge
        fresh, so nothing it does may end it.
        """
        if self._stop.is_set():
            return
        try:
            self.poll()
        except Exception:  # noqa: BLE001 - the loop survives anything
            LOG.exception("calendar poll failed")
        if not self._stop.is_set():
            self._timer = threading.Timer(interval_s, self._loop, args=(interval_s,))
            self._timer.daemon = True
            self._timer.start()

    def stop_polling(self) -> None:
        """Stop the background loop and cancel the timer it was waiting on."""
        stop = getattr(self, "_stop", None)
        if stop is not None:
            stop.set()
        timer = getattr(self, "_timer", None)
        if timer is not None:
            timer.cancel()
            self._timer = None
