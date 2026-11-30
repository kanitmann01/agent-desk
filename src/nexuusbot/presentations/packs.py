"""Load presentation packs from the checkout and the user's machine.

A pack is a plugin directory whose manifest contributes
`presentationTemplates`. Three places are read, weakest first: the
checkout's registry (shipped), the marketplace install directory
(`<data dir>/plugins/<plugin>-<version>`, where the install lockfile
names the live version), and `~/.agent-desk/templates` (or
AGENTDESK_TEMPLATES), the person's own packs. The same template id
keeps the later source: an installed pack wins a shipped one, and a
pack under AGENTDESK_TEMPLATES wins both. A pack whose plugin the
plugin lockfile marks disabled loads nowhere: the picker, the run route,
the CLI and the deck tools all read through this one loader.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from nexuusbot.registry.install import LOCK_NAME, tree_digest
from nexuusbot.registry.source import discover_repo_registry

USER_ENV = "AGENTDESK_TEMPLATES"
DATA_ENV = "AGENTDESK_DATA"


@dataclass(frozen=True)
class TemplatePack:
    """One template the picker can offer."""

    id: str
    name: str
    version: str
    digest: str
    root: Path
    variants: dict
    recipes: list
    thumbs: dict
    source: str  # "shipped" or "installed"

    def recipe(self, recipe_id: str) -> dict | None:
        """The recipe document whose id matches, or None."""
        for rel in self.recipes:
            path = _inside(self.root, rel)
            if path is None:
                continue
            try:
                document = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if document.get("id") == recipe_id:
                return document
        return None

    def shell_path(self, variant: str) -> Path | None:
        """The shell file for one variant, or None when it escapes the pack."""
        return _inside(self.root, self.variants.get(variant))

    def thumb_path(self, variant: str) -> Path | None:
        """The preview image for one variant, or None when it escapes the pack."""
        return _inside(self.root, self.thumbs.get(variant))


def _inside(root: Path, rel) -> Path | None:
    """A file inside `root`, or None for absolute paths, `..`, or missing files.

    Joining an absolute path onto a root would otherwise discard the root
    and point at the absolute path.
    """
    if not isinstance(rel, str) or not rel.strip():
        return None
    relative = Path(rel)
    if relative.is_absolute() or ".." in relative.parts:
        return None
    base = root.resolve()
    path = (base / relative).resolve()
    if path != base and base not in path.parents:
        return None
    return path if path.is_file() else None


def user_templates_dir(environ: dict | None = None) -> Path:
    """Where a person installs their own packs. Never the git tree."""
    environ = os.environ if environ is None else environ
    override = str(environ.get(USER_ENV, "")).strip()
    if override:
        return Path(override)
    return Path.home() / ".agent-desk" / "templates"


def plugin_lockfile(environ: dict | None = None) -> Path:
    """The data folder's plugin lockfile (AGENTDESK_DATA or ~/.agent-desk).

    Derived from the data folder directly, not from
    `user_templates_dir().parent`, because AGENTDESK_TEMPLATES can point
    anywhere.
    """
    environ = os.environ if environ is None else environ
    override = str(environ.get(DATA_ENV, "")).strip()
    base = Path(override) if override else Path.home() / ".agent-desk"
    return base / "plugins" / "lockfile.json"


def default_plugins_dir(user_dir: Path, environ: dict | None = None) -> Path:
    """The marketplace install directory: the plugin runtime's own folder.

    The server builds its plugin runtime with `plugins_dir=data_dir /
    "plugins"`. The user templates folder is `<data dir>/templates`, or
    AGENTDESK_TEMPLATES elsewhere, so the install folder is its sibling;
    AGENTDESK_DATA names the data dir directly and wins when set.
    """
    environ = os.environ if environ is None else environ
    override = str(environ.get(DATA_ENV, "")).strip()
    data = Path(override) if override else Path(user_dir).parent
    return data / "plugins"


def _disabled_ids(lockfile) -> set[str]:
    """The plugin ids the lockfile marks disabled, read tolerantly.

    An absent file, a malformed one, or a junk entry disables nothing:
    a broken lockfile cannot blank the picker. (The plugin runtime's own
    reader raises on malformed by design; this is a display surface.)
    """
    if lockfile is None or not Path(lockfile).is_file():
        return set()
    try:
        document = json.loads(Path(lockfile).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    plugins = document.get("plugins") if isinstance(document, dict) else None
    if not isinstance(plugins, dict):
        return set()
    return {str(plugin_id) for plugin_id, entry in plugins.items()
            if isinstance(entry, dict) and entry.get("state") == "disabled"}


def load_packs(registry_root: Path | None = None,
               user_dir: Path | None = None,
               environ: dict | None = None,
               lockfile: Path | None = None,
               plugins_dir: Path | None = None) -> list[TemplatePack]:
    """Shipped packs, then marketplace installs, then the user's own.

    An id collision keeps the later source. `registry_root` defaults to
    this checkout's registry; `plugins_dir` defaults to the data dir's
    plugin folder. A missing directory contributes nothing, which is the
    honest empty. `lockfile` defaults to the data folder's plugin
    lockfile; a pack whose plugin it marks disabled loads nowhere. The
    lockfile is keyed by the plugin manifest id (`presentation-starter`),
    not the template id (`starter`).
    """
    if registry_root is None:
        discovered = discover_repo_registry()
        registry_root = discovered
    if user_dir is None:
        user_dir = user_templates_dir(environ)
    if lockfile is None:
        lockfile = plugin_lockfile(environ)
    disabled = _disabled_ids(lockfile)
    if plugins_dir is None:
        plugins_dir = default_plugins_dir(user_dir, environ)
    found: dict[str, TemplatePack] = {}
    if registry_root is not None:
        plugins = Path(registry_root) / "plugins"
        for pack in _packs_under(plugins, "shipped", disabled):
            found[pack.id] = pack
    for pack in _packs_under(plugins_dir, "installed", disabled=disabled,
                             live=_locked_versions(plugins_dir)):
        found[pack.id] = pack
    for pack in _packs_under(user_dir, "installed", disabled=disabled):
        found[pack.id] = pack
    return [found[key] for key in sorted(found)]


def _locked_versions(plugins_dir: Path | None) -> dict[str, str]:
    """The plugin version the install lockfile points at, per plugin id.

    An update leaves the older versioned directory on disk for rollback
    and repoints the lock; reading the pointer keeps the live version
    deterministic instead of guessing from directory names or mtimes.
    """
    if plugins_dir is None:
        return {}
    lock_path = Path(plugins_dir) / LOCK_NAME
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    plugins = lock.get("plugins") if isinstance(lock, dict) else None
    if not isinstance(plugins, dict):
        return {}
    picked: dict[str, str] = {}
    for plugin_id, entry in plugins.items():
        version = entry.get("version") if isinstance(entry, dict) else None
        if isinstance(version, str) and version.strip():
            picked[str(plugin_id)] = version.strip()
    return picked


def _packs_under(root: Path | None, source: str,
                 disabled: set[str] = frozenset(),
                 live: dict[str, str] | None = None) -> list[TemplatePack]:
    """Every presentation template in the child directories of `root`.

    A child whose manifest's plugin id is in `disabled` is skipped
    before any pack is built, so shipped and installed packs are
    filtered in this one place. `live` maps a plugin id to the one
    version the lockfile names; any other version of that plugin on
    disk is left out. A child directory the lock does not mention is
    still read, because a pack copied in by hand has no pointer to
    follow.
    """
    if root is None or not Path(root).is_dir():
        return []
    packs = []
    for child in sorted(Path(root).iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        manifest_path = child / "manifest.json"
        if not manifest_path.is_file():
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if str(manifest.get("id") or "").strip() in disabled:
            continue
        contributes = manifest.get("contributes")
        templates = contributes.get("presentationTemplates") if isinstance(contributes, dict) else None
        if not isinstance(templates, list):
            continue
        version = str(manifest.get("version") or "")
        wanted = (live or {}).get(str(manifest.get("id") or ""))
        if wanted is not None and wanted != version:
            continue
        try:
            digest = tree_digest(child)
        except OSError:
            digest = ""
        for item in templates:
            pack = _one(child, item, version, digest, source)
            if pack is not None:
                packs.append(pack)
    return packs


def _one(root: Path, item, version: str, digest: str, source: str) -> TemplatePack | None:
    """One template entry, or None when the entry has no id."""
    if not isinstance(item, dict):
        return None
    template_id = str(item.get("id") or "").strip()
    if not template_id:
        return None
    variants = item.get("variants") if isinstance(item.get("variants"), dict) else {}
    recipes = item.get("recipes") if isinstance(item.get("recipes"), list) else []
    thumbs = item.get("thumbs") if isinstance(item.get("thumbs"), dict) else {}
    return TemplatePack(
        id=template_id,
        name=str(item.get("name") or template_id),
        version=version,
        digest=digest,
        root=root,
        variants={str(k): str(v) for k, v in variants.items()},
        recipes=[str(path) for path in recipes],
        thumbs={str(k): str(v) for k, v in thumbs.items()},
        source=source,
    )


def file_digest(path: Path) -> str:
    """sha256 of one file. Used when a run records the shell it opened."""
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def recipe_ids(pack: TemplatePack) -> list[str]:
    """Recipe ids in pack order, from each recipe file's name."""
    ids: list[str] = []
    for rel in pack.recipes:
        recipe_id = str(rel).rsplit("/", 1)[-1].removesuffix(".json")
        if recipe_id and recipe_id not in ids:
            ids.append(recipe_id)
    return ids


def resolve_recipe(pack: TemplatePack, recipe: str, variant: str) -> tuple[str | None, str]:
    """The recipe to write for this variant, or (None, why not).

    A recipe named for the other variant is swapped for the same stem in
    this variant when that file is installed, so dark cannot keep the
    light ink. A recipe this pack does not list belongs to another template.
    """
    ids = recipe_ids(pack)
    if recipe not in ids:
        return None, f"The slide outline {recipe} belongs to a different template."
    other = "light" if variant == "dark" else "dark"
    suffix = f"-{other}"
    if recipe.endswith(suffix):
        swapped = recipe[: -len(suffix)] + f"-{variant}"
        if swapped in ids:
            return swapped, ""
        return None, f"The slide outline {recipe} does not match the {variant} variant."
    return recipe, ""
