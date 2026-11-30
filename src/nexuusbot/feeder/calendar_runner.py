"""One calendar reminder pass: pick a collector, write the document, record the truth.

The mirror of nexuusbot.feeder.runner for the reminder feed: the runner
is the only place a pass happens, every side effect is injected
(collectors, document path, clock, status path), and the cross-process
claim from nexuusbot.agentloop.schedule holds the run slot so two desks
on one data folder cannot collect and write at the same time. The
status shape is the same honest vocabulary the Settings card renders
for the alert feed, with one added number: how many reminders were
skipped because their time could not be read.

No module here imports a platform, a subprocess, an HTTP client or the
model client; the platform branch is nexuusbot.feeder.platform.
"""

import logging
import time
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path

from nexuusbot.agentloop.schedule import claim_run, release_run
from nexuusbot.feeder.calendar_contract import ReminderCollector
from nexuusbot.feeder.calendar_writer import write_calendar
from nexuusbot.feeder.writer import write_status
from nexuusbot.feeder.runner import (
    DAY_S,
    DEFAULT_LIMIT,
    DEFAULT_WINDOW_DAYS,
    RESULT_BUSY,
    RESULT_ERROR,
    RESULT_OK,
    RESULT_UNAVAILABLE,
)

LOG = logging.getLogger("nexuusbot.feeder.calendar")

# The fallback sentence when the host offers no reminder collector at
# all (any platform but Windows today): the feed's honest answer, not a
# generic error. The cloud flow stays the calendar source there.
CALENDAR_NO_COLLECTOR_CAUSE = (
    "No reminder collector is available on this machine. Calendar"
    " reminders arrive automatically on Windows only; the cloud flow"
    " file remains the calendar source."
)

CLAIM_BUSY = "A reminder pass is already in progress."


def now_dt(now: float) -> datetime:
    """The pass clock as an aware local datetime, the document's generatedAt."""
    return datetime.fromtimestamp(now).astimezone()


class CalendarFeeder:
    """One host-side reminder feeder over a single calendar document."""

    def __init__(
        self,
        collectors: Sequence[ReminderCollector],
        path,
        clock: Callable[[], float] = time.time,
        *,
        platform: str = "",
        status_path=None,
        lock_path=None,
        window_days: int = DEFAULT_WINDOW_DAYS,
        limit: int = DEFAULT_LIMIT,
    ) -> None:
        """Wire the collectors and the paths for one feeder.

        collectors arrive in trust order; path is the document the pass
        writes (the file the bridge reads as its last candidate). The
        status and lock files live beside the other data unless named;
        the lock keeps overlapping passes out.
        """
        self.collectors = list(collectors)
        self.path = Path(path)
        self.clock = clock
        self.platform = platform
        self.status_path = Path(status_path) if status_path is not None else None
        self.window_days = window_days
        self.limit = limit
        self.lock_path = (
            Path(lock_path) if lock_path is not None
            else (self.status_path or self.path).with_suffix(".lock")
        )

    def run_once(self) -> dict:
        """Run one pass and return the status dict, never raising.

        The claim is taken before any collection, so an overlapping call
        returns "busy" without touching the document. A pass with no
        reminders writes no empty document: an absent file leaves the
        bridge's walkthrough state honest, where a fresh empty file
        would claim the whole day is free.
        """
        now = self.clock()
        try:
            claimed = claim_run(self.lock_path, now=now)
        except OSError as exc:
            return self._record(
                RESULT_ERROR, "", now, 0, 0,
                f"The reminder feeder could not claim its run lock: {exc}.",
            )
        if not claimed:
            return self._status(RESULT_BUSY, "", now, 0, 0, CLAIM_BUSY)
        try:
            return self._run_claimed(now)
        except Exception:  # noqa: BLE001 - a feeder pass must never reach the caller
            LOG.exception("reminder pass failed unexpectedly")
            return self._record(
                RESULT_ERROR, "", now, 0, 0, "The reminder pass failed unexpectedly.",
            )
        finally:
            release_run(self.lock_path, start_ts=now)

    def _run_claimed(self, now: float) -> dict:
        """The pass itself; the caller already holds the run claim."""
        collector, cause = self._first_available()
        if collector is None:
            return self._record(
                RESULT_UNAVAILABLE, self._unavailable_name(), now, 0, 0, cause,
            )
        since = datetime.fromtimestamp(now - self.window_days * DAY_S, tz=timezone.utc)
        try:
            batch = collector.collect(since, self.limit)
            if batch.events or batch.complete:
                write_calendar(batch.events, self.path, generated_at=now_dt(now))
        except Exception as exc:  # noqa: BLE001 - reported, never raised
            detail = str(exc).strip() or exc.__class__.__name__
            LOG.warning("reminder collector %s failed", collector.name, exc_info=True)
            return self._record(
                RESULT_ERROR, collector.name, now, 0, 0,
                f"The {collector.name} collector could not finish: {detail}.",
            )
        return self._record(
            RESULT_OK, collector.name, now, len(batch.events), batch.skipped, "", batch.events,
        )

    def _first_available(self) -> tuple[ReminderCollector | None, str]:
        """The first collector that says it can run, or None and its cause.

        A collector whose availability check itself raises is treated as
        unavailable: the next one is asked, so one broken probe cannot
        stop the whole feeder.
        """
        cause = ""
        for collector in self.collectors:
            try:
                available, reported = collector.available()
            except Exception:  # noqa: BLE001 - one broken probe, not a failed pass
                LOG.warning(
                    "reminder collector %s could not report availability",
                    getattr(collector, "name", "?"), exc_info=True,
                )
                continue
            if available:
                return collector, ""
            if reported:
                cause = reported
        return None, cause or CALENDAR_NO_COLLECTOR_CAUSE

    def _unavailable_name(self) -> str:
        """The collector the unavailable status should name, when there is one."""
        return self.collectors[-1].name if self.collectors else ""

    def _record(self, result: str, collector: str, last_run_ts: float | None,
                written: int, skipped: int, error: str, events=()) -> dict:
        """Build the status, persist it atomically, and return it.

        A status write that fails is logged, not raised: the pass's own
        outcome is still the honest answer for this call.
        """
        status = self._status(result, collector, last_run_ts, written, skipped,
                              error, events)
        if self.status_path is not None:
            try:
                write_status(status, self.status_path)
            except OSError as exc:
                LOG.warning("reminder status could not be written: %s", exc)
        return status

    def _status(self, result: str, collector: str, last_run_ts: float | None,
                written: int, skipped: int, error: str, events=()) -> dict:
        """The one status shape: what ran, when, how it ended, how much landed.

        The coverage window is the dated first and last reminder the pass
        collected; an empty pass leaves both ends None rather than
        claiming a window it never saw.
        """
        dated = [event.start.timestamp() for event in events]
        return {
            "collector": collector,
            "platform": self.platform,
            "lastRunTs": last_run_ts,
            "lastResult": result,
            "lastError": error,
            "written": written,
            "skipped": skipped,
            "coverageFromTs": min(dated) if dated else None,
            "coverageToTs": max(dated) if dated else None,
        }
