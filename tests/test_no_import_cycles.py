"""Ticket 01: the Excel watch imports its concrete collaborators, not its package.

The package initializer re-exports the watch, so a module-level
``from nexuusbot.excel import ...`` in watcher.py is a cycle back into the
partially initialised package. This reads watcher.py's AST and refuses that
import; concrete submodule imports (``nexuusbot.excel.store``) stay allowed.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WATCHER = ROOT / "src" / "nexuusbot" / "excel" / "watcher.py"


def package_initializer_imports(source: str) -> list[str]:
    """The names watcher.py imports straight from the nexuusbot.excel package."""
    tree = ast.parse(source)
    names: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level == 0 and node.module == "nexuusbot.excel":
            names.extend(alias.name for alias in node.names)
    return names


def test_watcher_does_not_import_the_package_initializer():
    """No import in watcher.py may reach the package that re-exports it."""
    assert package_initializer_imports(WATCHER.read_text(encoding="utf-8")) == []
