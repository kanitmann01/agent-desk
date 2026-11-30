"""Concurrent audit writes on one shared connection keep every row and raise nothing."""

import sqlite3
import threading

from nexuusbot.assistant import audit


def test_eight_threads_writing_one_shared_connection_store_every_row():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    audit.ensure_schema(conn)
    errors = []
    start = threading.Barrier(8)

    def writer(worker):
        start.wait()
        for n in range(50):
            try:
                audit.record(conn, "llm.assistant", target=f"{worker}-{n}")
            except Exception as exc:  # collected, asserted empty below
                errors.append(repr(exc))

    threads = [threading.Thread(target=writer, args=(w,)) for w in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert audit.count(conn) == 400
