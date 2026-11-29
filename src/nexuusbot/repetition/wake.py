"""The debounced local learner wake.

One interaction asks the desk to learn soon; a burst of them asks once.
The wake owns one daemon thread and a deadline: notify() moves the
deadline, the thread waits for it to pass and then runs its injected
pass once. No pass runs on a request thread and no thread is spawned per
write. The pass itself is injected, so the store stays free of the
server's stores and its model client: the caller decides what "local"
means.

The hourly agent loop remains the floor: this is promptness beside it,
never a second schedule, a run claim or an interval latch.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

LOG = logging.getLogger(__name__)

# The spec's open decision (#438): a two-second debounce groups a burst
# of writes into one pass. Tests shorten it or call notify() directly.
DEFAULT_DELAY_SECONDS = 2.0


class LearnerWake:
    """One debounced local learner pass per burst of activity writes.

    delay is the quiet window: a write within it moves the deadline
    instead of scheduling another pass, so a burst runs once. The thread
    opens on the first notify() and is joined by stop(), so a quiet desk
    owns no thread.
    """

    def __init__(self, run: Callable[[], object], *,
                 delay: float = DEFAULT_DELAY_SECONDS,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """Bind the pass and the window; nothing runs and no thread opens yet.

        delay and clock are injectable so a test can shorten the window
        or drive time without sleeping; run receives no arguments and
        may return anything (a count is discarded here).
        """
        self._run = run
        self.delay = max(0.0, float(delay))
        self._clock = clock
        self._condition = threading.Condition()
        self._thread: threading.Thread | None = None
        self._pending = False
        self._due = 0.0
        self._stopped = False

    def notify(self) -> None:
        """Ask for one pass after the quiet window; a newer write moves it.

        Called on the writing thread, so it only stamps the deadline,
        wakes the one waiting thread and returns: it never runs the pass
        and never blocks on it. After stop() a write is a no-op, so a
        late request cannot reopen the thread.
        """
        with self._condition:
            if self._stopped:
                return
            self._due = self._clock() + self.delay
            self._pending = True
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._wait_loop, name="learner-wake", daemon=True)
                self._thread.start()
            self._condition.notify_all()

    def _wait_loop(self) -> None:
        """Wait for the deadline, then run one pass; repeat for later writes.

        A notify arriving during a wait moves the deadline and the loop
        waits the new remainder, which is the coalescing. A notify
        arriving during a pass leaves pending work for the next round, so
        no write is ever lost. A pass that raises is logged and the
        thread keeps waiting: the wake outlives a failed learner.
        """
        while True:
            with self._condition:
                while not self._stopped and not self._pending:
                    self._condition.wait()
                if self._stopped:
                    return
                remaining = self._due - self._clock()
                if remaining > 0:
                    self._condition.wait(remaining)
                    continue
                self._pending = False
            try:
                self._run()
            except Exception:  # noqa: BLE001 - the wake outlives a failed pass
                LOG.exception("the local learner wake's pass failed")

    def stop(self, timeout: float = 2.0) -> None:
        """Drop any pending pass, close the thread and join it, bounded.

        Pending work is discarded on purpose: stop means the stores are
        about to close, so running a pass now could write a closed
        connection. The join is bounded so shutdown never hangs on a
        learner that is already running.
        """
        with self._condition:
            self._stopped = True
            self._pending = False
            thread = self._thread
            self._thread = None
            self._condition.notify_all()
        if thread is not None and thread is not threading.current_thread():
            thread.join(max(0.0, timeout))
