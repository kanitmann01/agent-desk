"""Layout store tests: the dashboard arrangement in SQLite, resolved.

The store keeps one row per card key (the four builtins plus plugin ids):
position, hidden, an optional custom title. It follows the settings and
memory store patterns: ensure_schema on construct. Resolution is the one
place order is decided: stored rows first in their saved order, then any
card the store has never seen in canonical order (builtins, then the
caller's plugin order). Rows for plugins no longer installed are kept but
never listed, so an uninstall/reinstall cycle restores the arrangement.
"""

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.layout import BUILTIN_KEYS, LayoutStore


def _store(path: Path | None = None) -> LayoutStore:
    target = str(path) if path is not None else ":memory:"
    return LayoutStore(sqlite3.connect(target, check_same_thread=False))


def _seed(store: LayoutStore, rows: list[tuple]) -> None:
    """Write arrangement rows directly, the way an earlier save left them."""
    with store.conn:
        store.conn.executemany(
            "INSERT INTO layout (card_key, position, hidden, title)"
            " VALUES (?, ?, ?, ?)",
            rows,
        )


def test_a_fresh_store_resolves_the_canonical_default_layout():
    store = _store()
    cards = store.resolve(plugin_keys=[])
    assert [c["key"] for c in cards] == list(BUILTIN_KEYS)
    assert all(c["hidden"] is False for c in cards)
    assert all(c["title"] is None for c in cards)


def test_installed_plugins_append_after_the_builtins_in_caller_order():
    store = _store()
    cards = store.resolve(plugin_keys=["b-plugin", "a-plugin"])
    assert [c["key"] for c in cards] == [
        "sales", "commitments", "research", "skills", "b-plugin", "a-plugin",
    ]


def test_stored_rows_resolve_order_hidden_and_title():
    store = _store()
    _seed(store, [
        ("research", 0, 1, "Digging"),
        ("sales", 1, 0, None),
        ("commitments", 2, 0, "The one thing"),
    ])
    cards = store.resolve(plugin_keys=[])
    # Stored order first; the never-mentioned skills card keeps its
    # canonical place after everything arranged.
    assert [c["key"] for c in cards] == [
        "research", "sales", "commitments", "skills",
    ]
    by_key = {c["key"]: c for c in cards}
    assert by_key["research"]["hidden"] is True
    assert by_key["research"]["title"] == "Digging"
    assert by_key["sales"]["hidden"] is False
    assert by_key["sales"]["title"] is None
    assert by_key["commitments"]["title"] == "The one thing"


def test_the_layout_survives_a_close_and_reopen(tmp_path):
    path = tmp_path / "layout.sqlite3"
    first = _store(path)
    _seed(first, [("sales", 0, 1, "Revenue")])
    first.conn.close()
    second = _store(path)
    cards = second.resolve(plugin_keys=[])
    by_key = {c["key"]: c for c in cards}
    assert by_key["sales"]["hidden"] is True
    assert by_key["sales"]["title"] == "Revenue"


def test_rows_for_uninstalled_plugins_are_kept_but_never_listed():
    store = _store()
    _seed(store, [
        ("sales", 0, 0, None),
        ("sales-delta-widget", 1, 1, "Delta"),
        ("research", 2, 0, None),
    ])
    # Uninstalled: not listed...
    listed = [c["key"] for c in store.resolve(plugin_keys=[])]
    assert "sales-delta-widget" not in listed
    # ...but the row survives, so reinstalling restores the arrangement.
    assert "sales-delta-widget" in store.rows()
    back = store.resolve(plugin_keys=["sales-delta-widget"])
    by_key = {c["key"]: c for c in back}
    assert by_key["sales-delta-widget"]["hidden"] is True
    assert by_key["sales-delta-widget"]["title"] == "Delta"
