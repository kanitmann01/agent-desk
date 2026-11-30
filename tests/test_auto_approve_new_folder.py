"""A new data folder starts with "learn automatically" off (learns-you, 3a).

A folder that already stores a value keeps it: the boot helper only ever
fills a missing row.
"""

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.server.app import _store_memory_auto_approve_default
from nexuusbot.settings import TOGGLES, SettingsStore


def test_a_settings_default_is_off_for_auto_approve():
    assert TOGGLES["memory_auto_approve"] is False


def test_a_new_folder_stores_auto_approve_off():
    store = SettingsStore(sqlite3.connect(":memory:", check_same_thread=False))
    _store_memory_auto_approve_default(store, folder_was_used=False)
    assert store.get("memory_auto_approve") is False


def test_a_stored_value_is_kept():
    store = SettingsStore(sqlite3.connect(":memory:", check_same_thread=False))
    store.set("memory_auto_approve", True)
    _store_memory_auto_approve_default(store, folder_was_used=False)
    assert store.get("memory_auto_approve") is True
