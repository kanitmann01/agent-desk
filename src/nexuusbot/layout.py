"""The layout store: the dashboard's card arrangement in SQLite.

Every dashboard card has a stable key: the four builtins (``sales``,
``commitments``, ``research``, ``skills``) and, for plugin cards, the
plugin id. The store keeps one row per key: the saved position, a hidden
flag and an optional custom title, so the arrangement survives reloads
and browser changes. It follows the settings and memory store patterns:
``ensure_schema`` on construct. There is deliberately nothing else in a
row: order and visibility are the whole model.

The store is read-only at the dashboard seam: there is one composition,
so nothing on the client edits the arrangement. Rows written by earlier
versions keep resolving; a desk that never wrote one resolves the
canonical default. A row whose plugin is no longer installed is never
listed by :meth:`LayoutStore.resolve` (the row is kept silently, so an
uninstall/reinstall cycle restores the arrangement).
"""

import sqlite3

# The stable builtin card keys, in canonical order: the arrangement a
# fresh desk renders before any arrangement was ever saved.
BUILTIN_KEYS = ("sales", "commitments", "research", "skills")

SCHEMA = """
CREATE TABLE IF NOT EXISTS layout (
  card_key TEXT PRIMARY KEY,
  position INTEGER NOT NULL,
  hidden INTEGER NOT NULL DEFAULT 0,
  title TEXT
);
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the layout table and commit; safe to run on every open."""
    conn.executescript(SCHEMA)
    conn.commit()


class LayoutStore:
    """Order, visibility and titles per card key; resolution is a read."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        """Open the store on a connection, creating the table if it is absent."""
        self.conn = conn
        ensure_schema(conn)

    # -- reads ------------------------------------------------------------

    def rows(self) -> dict[str, dict]:
        """The raw stored rows keyed by card key (test and prune truth)."""
        result = self.conn.execute(
            "SELECT card_key, position, hidden, title FROM layout"
        ).fetchall()
        return {
            row[0]: {"position": row[1], "hidden": bool(row[2]), "title": row[3]}
            for row in result
        }

    def resolve(self, plugin_keys: list[str]) -> list[dict]:
        """Every card that exists right now, in render order.

        Stored rows come first in their saved order; cards the store has
        never seen follow in canonical order (builtins, then the caller's
        plugin order, which is the runtime's listing order). Rows whose
        key is neither a builtin nor a currently installed plugin are
        kept in the database but never listed: an uninstalled plugin is
        honestly absent until it is installed again.
        """
        known = list(BUILTIN_KEYS) + [k for k in plugin_keys if k not in BUILTIN_KEYS]
        known_set = set(known)
        stored = self.rows()
        ordered = sorted(
            (key for key in stored if key in known_set),
            key=lambda key: stored[key]["position"],
        )
        unseen = [key for key in known if key not in stored]
        return [
            {
                "key": key,
                "hidden": stored[key]["hidden"],
                "title": stored[key]["title"],
            }
            if key in stored
            else {"key": key, "hidden": False, "title": None}
            for key in ordered + unseen
        ]


def resolved_layout(store: LayoutStore | None, plugin_keys: list[str]) -> list[dict]:
    """The resolved layout whether or not a store opened.

    Without a store (its sqlite file could not open) the dashboard keeps
    the canonical default arrangement instead of failing: reads degrade
    honestly, saves refuse (the handler answers 503 for those).
    """
    if store is None:
        return [
            {"key": key, "hidden": False, "title": None}
            for key in list(BUILTIN_KEYS) + [
                k for k in plugin_keys if k not in BUILTIN_KEYS
            ]
        ]
    return store.resolve(plugin_keys)
