"""Agent-callable presentation tools.

A plugin declares which of these host-implemented operations it offers
under ``contributes.tools``; the host owns the schema, the validation,
and the files. Plugin code is never executed: the manifest only says
"this pack exposes presentation_create", and this module does the work
with the same writer and packages the rest of the desk uses.

The operations are deliberately small and deterministic:

``presentation_outline``  turn a one-line brief into a deck outline
``presentation_create``   write a valid .pptx from that outline
``presentation_inspect``  read a .pptx back as slide text and problems
``presentation_render``   make a PDF and slide images when a renderer exists

Tools are also reachable from the CLI (``python -m
nexuusbot.presentations.cli``) and from the session-gated server routes.
"""

from __future__ import annotations

import json
import re
import secrets
from pathlib import Path

from nexuusbot.presentations.fit import fit_outline
from nexuusbot.presentations.packs import TemplatePack, load_packs
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.writer import (
    outline_for,
    package_problems,
    slide_texts,
    write_deck,
)

MAX_SLIDES = 80
MAX_TITLE = 120
MAX_BULLETS = 8
MAX_BULLET = 300
MAX_NOTES = 4000
# The one role schema: every role and the body field(s) it carries. ROLES
# is its key set, the body dispatcher reads its non-empty values, and the
# fill prompt's catalogue and examples are checked against it, so the four
# statements of the role contract cannot drift apart.
ROLE_BODY_FIELDS = {
    "title": ("subtitle",),
    "agenda": ("bullets",),
    "section": (),
    "bullets": ("bullets",),
    "content": ("bullets",),
    "columns": ("columns",),
    "comparison": ("comparison", "takeaway"),
    "table": ("table", "takeaway"),
    "metrics": ("metrics",),
    "bignum": ("bignum",),
    "bars": ("bars",),
    "timeline": ("timeline",),
    "matrix": ("matrix",),
    "pillars": ("pillars",),
    "steps": ("steps",),
    "quote": ("quote",),
    "closing": ("asks",),
}
ROLES = set(ROLE_BODY_FIELDS)
# Every body field any role may carry, in schema order.
BODY_FIELDS = tuple(dict.fromkeys(
    field for fields in ROLE_BODY_FIELDS.values() for field in fields))
# The roles whose body is not optional: every role with a body except the
# two whose body is furniture (a title's subtitle, a closing's asks). The
# first schema field is the one the validator holds the role to.
ROLE_REQUIRED_BODY = {
    role: fields[0]
    for role, fields in ROLE_BODY_FIELDS.items()
    if fields and role not in ("title", "closing")
}
# A table slide carries three to six data rows of two to five cells; the
# header row obeys the same cell cap (spec 031's caps for the role).
TABLE_MIN_ROWS = 3
TABLE_MAX_ROWS = 6
TABLE_MIN_CELLS = 2
TABLE_MAX_CELLS = 5

_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 8: "eight"}


class ToolError(Exception):
    """A refusal a tool caller can act on."""

    def __init__(self, status: int, message: str):
        """Carry the HTTP status a caller should show with the message."""
        super().__init__(message)
        self.status = status
        self.message = message


_TOOLS = {
    "presentation_outline": {
        "operation": "outline",
        "description": "Turn a one-line brief into a deck outline using a template recipe.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "brief": {"type": "string", "minLength": 1, "maxLength": 500},
                "template": {"type": "string", "description": "Template pack id; defaults to starter."},
                "recipe": {"type": "string", "description": "Recipe id; defaults to briefing."},
            },
            "required": ["brief"],
            "additionalProperties": False,
        },
    },
    "presentation_create": {
        "operation": "create",
        "description": "Write a .pptx from an outline, or from a brief when no outline is given.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "brief": {"type": "string", "maxLength": 500},
                "outline": {"type": "object"},
                "template": {"type": "string"},
                "recipe": {"type": "string"},
                "variant": {"type": "string", "enum": ["dark", "light"]},
                "render": {"type": "boolean", "default": False},
            },
            "additionalProperties": False,
        },
    },
    "presentation_inspect": {
        "operation": "inspect",
        "description": "Read a deck back: every slide's text, its notes, and package problems.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string", "minLength": 1, "description": "Deck path under the presentation folder."},
            },
            "required": ["file"],
            "additionalProperties": False,
        },
    },
    "presentation_render": {
        "operation": "render",
        "description": "Make a PDF and slide images for a deck, when PowerPoint or LibreOffice is installed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string", "minLength": 1},
            },
            "required": ["file"],
            "additionalProperties": False,
        },
    },
}


def tool_catalog(packs: list[TemplatePack] | None = None) -> list[dict]:
    """The declared tools, keeping the starter as the shipped default.

    Installed packs keep their alphabetical precedence. Other shipped
    templates follow the starter, so adding one does not change who answers
    a default tool call.
    """
    rows = []
    seen: set[str] = set()
    available = packs if packs is not None else load_packs()
    ordered = sorted(
        available,
        key=lambda pack: (pack.source == "shipped" and pack.id != "starter", pack.id),
    )
    for pack in ordered:
        manifest = _manifest(pack)
        contributes = manifest.get("contributes")
        if not isinstance(contributes, dict):
            continue
        declared = contributes.get("tools")
        if not isinstance(declared, list):
            continue
        for item in declared:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            spec = _TOOLS.get(name) if isinstance(name, str) else None
            if spec is None or name in seen:
                continue
            seen.add(name)
            rows.append({
                "name": name,
                "description": str(item.get("description") or spec["description"]),
                "inputSchema": spec["inputSchema"],
                "plugin": str(manifest.get("id") or pack.id),
                "pluginVersion": str(manifest.get("version") or pack.version),
                "template": pack.id,
            })
    return rows


def run_tool(name: str, payload: dict, root: Path,
             packs: list[TemplatePack] | None = None, runner=None) -> dict:
    """Run one declared tool against a presentation root.

    ``root`` is the only folder a deck tool may read or write. Every
    returned path is relative to it, posix-style, so an HTTP caller can
    turn the path into a download URL without learning the filesystem.
    Every result also names the plugin whose catalog row answered: when
    two packs declare one name, the listing and the audit agree on who
    answers for the run (the catalog keeps the first declaring pack).
    """
    spec = _TOOLS.get(name)
    if spec is None:
        raise ToolError(404, f"No presentation tool is named {name}.")
    if not isinstance(payload, dict):
        raise ToolError(400, "The tool body must be a JSON object.")
    known = spec["inputSchema"]["properties"]
    unknown = sorted(set(payload) - set(known))
    if unknown:
        raise ToolError(400, f"Unknown field: {unknown[0]}.")
    packs = packs if packs is not None else load_packs()
    catalog = tool_catalog(packs)
    row = next((row for row in catalog if row["name"] == name), None)
    if row is None:
        raise ToolError(404, f"No installed template pack declares {name}.")
    plugin = row["plugin"]
    operation = spec["operation"]
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if operation == "outline":
        return {**_outline(payload, packs), "plugin": plugin}
    if operation == "create":
        result = _create(payload, packs, root, runner)
        return {
            "file": _relative(root, result["path"]),
            "slides": result["slides"],
            "bytes": result["bytes"],
            "renderer": result["renderer"],
            "pdf": _relative(root, result["pdf"]) if result["pdf"] else "",
            "images": [_relative(root, item) for item in result["images"]],
            "note": result["note"],
            "plugin": plugin,
        }
    if operation == "inspect":
        return {**_inspect(payload, root), "plugin": plugin}
    return {**_render(payload, root, runner), "plugin": plugin}


def build_deck(outline: dict, pack: TemplatePack, recipe_id: str, variant: str,
               folder: Path, name: str = "deck.pptx", runner=None,
               render: bool = False) -> dict:
    """Write one deck into ``folder`` and return its files.

    This is the shared path for the CLI and the server tool. The caller
    owns the folder; nothing is written outside it.
    """
    if not isinstance(outline, dict):
        raise ToolError(400, "outline must be an object.")
    recipe = pack.recipe(recipe_id)
    if recipe is None:
        raise ToolError(400, f"Recipe {recipe_id!r} is not in template {pack.id!r}.")
    shell = pack.shell_path(variant)
    if shell is None:
        raise ToolError(400, f"Variant {variant!r} is not in template {pack.id!r}.")
    cleaned = clean_outline(outline, outline.get("title") or "Untitled")
    _refuse_roles_without_rules(cleaned, pack, recipe_id, recipe)
    fitted, notes = fit_outline(cleaned, recipe, _shorten, 0, sources=[], min_pt=14)
    try:
        blob = write_deck(shell.read_bytes(), recipe, fitted)
    except ValueError as exc:
        # A role the recipe (so the template) does not carry: a named
        # refusal, never a silently re-layouted slide.
        raise ToolError(422, f"Template {pack.id!r} refused the outline: {exc}") from exc
    problems = package_problems(blob)
    if problems:
        raise ToolError(422, "The deck did not validate: " + "; ".join(problems[:4]))
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    target.write_bytes(blob)
    rendered = {"renderer": "none", "pdf": "", "images": [], "note": ""}
    if render:
        rendered = render_deck(target, folder / "preview", runner=runner)
    return {
        "path": target,
        "bytes": len(blob),
        "slides": len(fitted.get("slides") or []),
        "fit": notes,
        "renderer": rendered.get("renderer", "none"),
        "pdf": (folder / rendered["pdf"]).resolve() if rendered.get("pdf") else None,
        "images": [(folder / item).resolve() for item in rendered.get("images") or []],
        "note": rendered.get("note", ""),
    }


def inspect_file(path: Path) -> dict:
    """The visible text, notes, slide count and package problems of one deck."""
    path = Path(path)
    if not path.is_file():
        raise ToolError(404, "The deck was not found.")
    try:
        blob = path.read_bytes()
    except OSError as exc:
        raise ToolError(404, f"The deck at {path.name} could not be read: {exc}") from exc
    problems = package_problems(blob)
    try:
        slides = slide_texts(blob)
    except Exception as exc:  # noqa: BLE001 - a broken package is the answer
        raise ToolError(422, f"The deck could not be read: {exc}") from exc
    return {
        "path": path,
        "bytes": len(blob),
        "slides": slides,
        "problems": problems,
        "ok": not problems,
    }


def render_file(path: Path, out_dir: Path, runner=None) -> dict:
    """The render result for one deck, with absolute paths."""
    path = Path(path)
    if not path.is_file():
        raise ToolError(404, "The deck was not found.")
    result = render_deck(path, Path(out_dir), runner=runner)
    return {
        "path": path,
        "outDir": Path(out_dir),
        "renderer": result.get("renderer", "none"),
        "pdf": (Path(out_dir).parent / result["pdf"]).resolve() if result.get("pdf") else None,
        "images": [(Path(out_dir).parent / item).resolve() for item in result.get("images") or []],
        "note": result.get("note", ""),
    }


def resolve_in_root(root: Path, file: str,
                    suffixes: tuple[str, ...] = (".pptx",)) -> Path:
    """One deck path under ``root``, or a refusal.

    Absolute paths and any parent segment are refused rather than
    normalized, because a caller that sends one is confused about the
    contract, not probing for a nicer spelling.
    """
    if not isinstance(file, str) or not file.strip():
        raise ToolError(400, "Send the deck's path as file.")
    raw = file.strip().replace("\\", "/")
    if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
        raise ToolError(400, "file must be relative to the presentation folder.")
    parts = [part for part in raw.split("/") if part]
    if not parts or any(part == ".." for part in parts):
        raise ToolError(400, "file must stay inside the presentation folder.")
    path = (Path(root).resolve() / Path(*parts)).resolve()
    root = Path(root).resolve()
    if path != root and root not in path.parents:
        raise ToolError(400, "file must stay inside the presentation folder.")
    if not path.is_file():
        raise ToolError(404, "The deck was not found.")
    if path.suffix.lower() not in suffixes:
        wanted = ", ".join(suffixes)
        raise ToolError(400, f"This tool reads {wanted} files only.")
    return path


def _outline(payload: dict, packs: list[TemplatePack]) -> dict:
    """Build an outline from a brief and the pack's recipe."""
    brief = _text(payload, "brief", required=True, limit=500)
    pack, recipe_id, recipe = _pack(payload, packs)
    outline = outline_for(brief, recipe)
    return {
        "outline": outline,
        "template": pack.id,
        "templateVersion": pack.version,
        "recipe": recipe_id,
    }


def _create(payload: dict, packs: list[TemplatePack], root: Path, runner) -> dict:
    """Write one deck into a fresh folder under the presentation root."""
    pack, recipe_id, _recipe = _pack(payload, packs)
    variant = _variant(payload, pack)
    raw_outline = payload.get("outline")
    if raw_outline is not None:
        if not isinstance(raw_outline, dict):
            raise ToolError(400, "outline must be an object.")
        title = _text(payload, "brief", limit=500) or str(raw_outline.get("title") or "Untitled")
        outline = clean_outline(raw_outline, title)
    else:
        brief = _text(payload, "brief", required=True, limit=500)
        outline = outline_for(brief, pack.recipe(recipe_id) or {})
    render = payload.get("render", False)
    if not isinstance(render, bool):
        raise ToolError(400, "render must be true or false.")
    folder = root / f"tool-{secrets.token_hex(8)}"
    return build_deck(outline, pack, recipe_id, variant, folder, runner=runner, render=render)


def _inspect(payload: dict, root: Path) -> dict:
    """Read one deck under the root and keep paths relative to it."""
    path = resolve_in_root(root, payload.get("file", ""))
    result = inspect_file(path)
    return {
        "file": _relative(root, result["path"]),
        "bytes": result["bytes"],
        "slides": result["slides"],
        "problems": result["problems"],
        "ok": result["ok"],
    }


def _render(payload: dict, root: Path, runner) -> dict:
    """Render one deck under the root and keep paths relative to it."""
    path = resolve_in_root(root, payload.get("file", ""))
    result = render_file(path, path.parent / "preview", runner=runner)
    return {
        "file": _relative(root, result["path"]),
        "renderer": result["renderer"],
        "pdf": _relative(root, result["pdf"]) if result["pdf"] else "",
        "images": [_relative(root, item) for item in result["images"]],
        "note": result["note"],
    }


def _pack(payload: dict, packs: list[TemplatePack]) -> tuple[TemplatePack, str, dict]:
    """Resolve the requested template and recipe, or refuse."""
    template = _text(payload, "template", limit=80) or "starter"
    pack = next((item for item in packs if item.id == template), None)
    if pack is None:
        raise ToolError(404, f"Template {template!r} is not installed.")
    recipe_id = _text(payload, "recipe", limit=80) or "briefing"
    recipe = pack.recipe(recipe_id)
    if recipe is None:
        raise ToolError(404, f"Recipe {recipe_id!r} is not in template {template!r}.")
    return pack, recipe_id, recipe


def _variant(payload: dict, pack: TemplatePack) -> str:
    """The requested shell variant, defaulting to dark, or a refusal."""
    variant = _text(payload, "variant", limit=20) or "dark"
    if variant not in pack.variants:
        raise ToolError(400, f"Variant {variant!r} is not in template {pack.id!r}.")
    return variant


def clean_outline(raw: dict, title: str) -> dict:
    """Validate and shorten a caller's outline before the fit step."""
    slides = raw.get("slides")
    if not isinstance(slides, list) or not slides:
        raise ToolError(400, "outline.slides must be a non-empty list.")
    if len(slides) > MAX_SLIDES:
        raise ToolError(400, f"An outline may hold at most {MAX_SLIDES} slides.")
    cleaned = []
    for index, row in enumerate(slides, start=1):
        if not isinstance(row, dict):
            raise ToolError(400, f"Slide {index} must be an object.")
        role = row.get("role")
        if role not in ROLES:
            raise ToolError(400, f"Slide {index} has an unknown role {role!r}.")
        slide = {"role": role}
        if row.get("title") is not None:
            slide["title"] = _short(str(row["title"]), 200)
        if role == "table":
            slide = _clean_table_body(index, row, slide)
        elif role in _BODY_ROLES:
            slide = _clean_role_body(index, row, slide)
        bullets = row.get("bullets")
        if bullets is not None:
            if isinstance(bullets, str):
                bullets = [bullets]
            if not isinstance(bullets, list):
                raise ToolError(400, f"Slide {index} bullets must be a list.")
            slide["bullets"] = [_short(str(item), MAX_BULLET) for item in bullets[:MAX_BULLETS]]
        if row.get("notes") is not None:
            slide["notes"] = _short(str(row["notes"]), MAX_NOTES)
        if row.get("citations") is not None:
            citations = row["citations"]
            if not isinstance(citations, list) or not all(isinstance(item, int) for item in citations):
                raise ToolError(400, f"Slide {index} citations must be whole numbers.")
            slide["citations"] = citations
        cleaned.append(slide)
    if cleaned[0].get("role") != "title":
        cleaned.insert(0, {"role": "title", "title": _short(title, MAX_TITLE)})
    return {"title": _short(title, MAX_TITLE), "slides": cleaned}


def _refuse_roles_without_rules(cleaned: dict, pack: TemplatePack, recipe_id: str,
                                recipe: dict) -> None:
    """A role the recipe does not carry is a named 422, not a guessed layout.

    A table slide written without its rule has no colours or box to draw
    with, so the cells would inherit whatever the layout's theme gives and
    can come out unreadable (a dark slide under dark text). Refusing is the
    smaller safe option over defaulting inks.
    """
    rules = {row["role"] for row in recipe.get("slides") or [] if isinstance(row, dict)}
    for index, slide in enumerate(cleaned.get("slides") or [], start=1):
        if slide.get("role") == "table" and "table" not in rules:
            raise ToolError(422, (
                f"Slide {index}: role table needs a table rule; recipe {recipe_id!r} "
                f"in template {pack.id!r} does not carry one."
            ))


def _clean_table_body(index: int, row: dict, slide: dict) -> dict:
    """A table slide's body, refused with a named reason when it does not fit the role.

    The shape is a header row and data rows, each a list of cells, every row
    as wide as the header (the columns the writer's tblGrid draws); the caps
    are the spec's (three to six rows, two to five cells per row). All are
    a 422: the caller can fix the outline and send it again.
    """
    body = row.get("table")
    if not isinstance(body, dict):
        raise ToolError(422, (
            f"Slide {index}: role table needs a table body, a header row and "
            f"three to six rows of two to five cells."
        ))
    header = body.get("header")
    rows = body.get("rows")
    if not isinstance(header, list):
        raise ToolError(422, f"Slide {index}: role table needs a header row (a list of cells).")
    if not isinstance(rows, list) or not all(isinstance(item, list) for item in rows):
        raise ToolError(422, f"Slide {index}: role table needs its data rows as a list of lists of cells.")
    if not TABLE_MIN_ROWS <= len(rows) <= TABLE_MAX_ROWS:
        raise ToolError(422, (
            f"Slide {index}: the table has {len(rows)} rows; a table carries three "
            f"to six rows, the cap is {TABLE_MAX_ROWS}."
        ))
    if not TABLE_MIN_CELLS <= len(header) <= TABLE_MAX_CELLS:
        raise ToolError(422, (
            f"Slide {index}: the header row has {len(header)} cells; the cap is "
            f"{TABLE_MAX_CELLS} cells per row."
        ))
    for position, item in enumerate(rows, start=1):
        if not TABLE_MIN_CELLS <= len(item) <= TABLE_MAX_CELLS:
            raise ToolError(422, (
                f"Slide {index}: table row {position} has {len(item)} cells; the cap "
                f"is {TABLE_MAX_CELLS} cells per row."
            ))
        if len(item) != len(header):
            raise ToolError(422, (
                f"Slide {index}: table row {position} has {len(item)} cells but the "
                f"header has {len(header)}; a table's rows are as wide as their header."
            ))
    slide["table"] = {
        "header": [_short(str(cell), MAX_BULLET) for cell in header],
        "rows": [[_short(str(cell), MAX_BULLET) for cell in item] for item in rows],
    }
    return slide


# The roles whose bodies the dispatcher below cleans, caps included.
_BODY_ROLES = tuple(role for role, fields in ROLE_BODY_FIELDS.items() if fields)


def _clean_role_body(index: int, row: dict, slide: dict) -> dict:
    """A role's body, refused with a named reason when it misses the role's shape.

    The caps are the spec's, as the table role's are: a body in the wrong
    shape or over a cap is a 422 the caller can fix and send again.
    """
    role = slide["role"]
    required = ROLE_REQUIRED_BODY.get(role)
    if required and _empty_body(row.get(required)):
        raise ToolError(422, (
            f"Slide {index}: role {role} needs at least one {required} entry."
        ))
    if role in ("agenda", "bullets", "content"):
        if role == "agenda":
            lo, hi, noun = 3, 8, "items"
        elif role == "content":
            lo, hi, noun = 1, 5, "points"
        else:
            lo, hi, noun = 2, 5, "points"
        count = len([item for item in row.get("bullets") or [] if str(item).strip()])
        _cap_error(index, role, count, lo, hi, noun)
        return slide
    if role == "title":
        if row.get("subtitle") is not None:
            slide["subtitle"] = _short(str(row["subtitle"]), MAX_BULLET)
        return slide
    if role == "closing":
        asks = row.get("asks")
        if asks is None:
            return slide
        if not isinstance(asks, list) or len(asks) > 3:
            raise ToolError(422, f"Slide {index}: the closing carries up to three asks.")
        slide["asks"] = [_short(str(item), MAX_BULLET) for item in asks]
        return slide
    if role == "columns":
        columns = row.get("columns")
        if not isinstance(columns, list) or not 2 <= len(columns) <= 3:
            raise ToolError(422, (
                f"Slide {index}: role columns needs two or three columns, each a "
                f"heading and two to four points."
            ))
        cleaned = []
        for position, column in enumerate(columns, start=1):
            if not isinstance(column, dict):
                raise ToolError(422, f"Slide {index}: column {position} must be an object.")
            points = column.get("bullets")
            if not isinstance(points, list) or not 2 <= len(points) <= 4:
                raise ToolError(422, (
                    f"Slide {index}: column {position} needs a heading and two to four points."
                ))
            cleaned.append({"heading": _short(str(column.get("heading") or ""), MAX_BULLET),
                            "bullets": [_short(str(item), MAX_BULLET) for item in points]})
        slide["columns"] = cleaned
        return slide
    if role == "comparison":
        body = row.get("comparison")
        if not isinstance(body, dict):
            raise ToolError(422, (
                f"Slide {index}: role comparison needs criteria and options."
            ))
        criteria = body.get("criteria")
        options = body.get("options")
        if not isinstance(criteria, list) or not 3 <= len(criteria) <= 5:
            raise ToolError(422, (
                f"Slide {index}: a comparison carries three to five criteria."
            ))
        if not isinstance(options, list) or not 2 <= len(options) <= 3:
            raise ToolError(422, (
                f"Slide {index}: a comparison carries two or three options."
            ))
        cleaned_options = []
        for position, option in enumerate(options, start=1):
            if not isinstance(option, dict):
                raise ToolError(422, f"Slide {index}: option {position} must be an object.")
            values = option.get("values")
            if not isinstance(values, list) or len(values) != len(criteria):
                raise ToolError(422, (
                    f"Slide {index}: option {position} needs one value per criterion "
                    f"({len(criteria)})."
                ))
            cleaned_options.append({
                "name": _short(str(option.get("name") or ""), MAX_BULLET),
                "values": [_short(str(item), MAX_BULLET) for item in values],
            })
        slide["comparison"] = {
            "criteria": [_short(str(item), MAX_BULLET) for item in criteria],
            "options": cleaned_options,
        }
        return slide
    if role == "metrics":
        figures = row.get("metrics")
        if not isinstance(figures, list) or not 2 <= len(figures) <= 4:
            raise ToolError(422, f"Slide {index}: role metrics needs two to four figures.")
        cleaned = []
        for position, figure in enumerate(figures, start=1):
            if not isinstance(figure, dict) or not str(figure.get("value") or "").strip():
                raise ToolError(422, (
                    f"Slide {index}: figure {position} needs a label and a value."
                ))
            entry = {"label": _short(str(figure.get("label") or ""), MAX_BULLET),
                     "value": _short(str(figure.get("value")), MAX_BULLET)}
            for field in ("unit", "change"):
                if str(figure.get(field) or "").strip():
                    entry[field] = _short(str(figure[field]), MAX_BULLET)
            cleaned.append(entry)
        slide["metrics"] = cleaned
        return slide
    if role == "bignum":
        body = row.get("bignum")
        if not isinstance(body, dict) or not str(body.get("value") or "").strip():
            raise ToolError(422, (
                f"Slide {index}: role bignum needs a figure, a label and a sentence."
            ))
        slide["bignum"] = {
            "value": _short(str(body.get("value")), MAX_BULLET),
            "label": _short(str(body.get("label") or ""), MAX_BULLET),
            "sentence": _short(str(body.get("sentence") or ""), MAX_BULLET),
        }
        return slide
    if role == "quote":
        body = row.get("quote")
        if not isinstance(body, dict) or not str(body.get("quote") or "").strip():
            raise ToolError(422, (
                f"Slide {index}: role quote needs a quote."
            ))
        slide["quote"] = {
            "quote": _short(str(body["quote"]), MAX_BULLET),
            "attribution": _short(str(body.get("attribution") or ""), MAX_BULLET),
        }
        return slide
    if role == "bars":
        body = row.get("bars")
        values = body.get("values") if isinstance(body, dict) else None
        if not isinstance(body, dict) or not str(body.get("label") or "").strip():
            raise ToolError(422, f"Slide {index}: role bars needs the measure's name.")
        if not isinstance(values, list) or not 3 <= len(values) <= 8:
            raise ToolError(422, (
                f"Slide {index}: role bars needs three to eight labelled values, "
                f"the cap is 8."
            ))
        cleaned = []
        for position, item in enumerate(values, start=1):
            number = _as_number(item.get("value") if isinstance(item, dict) else None)
            if number is None:
                raise ToolError(422, (
                    f"Slide {index}: bar {position} needs a label and a number."
                ))
            cleaned.append({"label": _short(str(item.get("label") or ""), MAX_BULLET),
                            "value": number})
        slide["bars"] = {"label": _short(str(body["label"]), MAX_BULLET), "values": cleaned}
        return slide
    if role == "timeline":
        milestones = row.get("timeline")
        if not isinstance(milestones, list) or not 3 <= len(milestones) <= 6:
            raise ToolError(422, f"Slide {index}: role timeline needs three to six milestones.")
        cleaned = []
        for position, milestone in enumerate(milestones, start=1):
            if not isinstance(milestone, dict):
                raise ToolError(422, f"Slide {index}: milestone {position} must be an object.")
            cleaned.append({"date": _short(str(milestone.get("date") or ""), MAX_BULLET),
                            "text": _short(str(milestone.get("text") or ""), MAX_BULLET)})
        slide["timeline"] = cleaned
        return slide
    if role == "matrix":
        body = row.get("matrix")
        if not isinstance(body, dict):
            raise ToolError(422, f"Slide {index}: role matrix needs two named axes and items.")
        axes = body.get("axes")
        items = body.get("items")
        if (not isinstance(axes, dict) or not str(axes.get("x") or "").strip()
                or not str(axes.get("y") or "").strip()):
            raise ToolError(422, f"Slide {index}: the matrix must name both axes.")
        if not isinstance(items, list) or not 3 <= len(items) <= 6:
            raise ToolError(422, (
                f"Slide {index}: the matrix carries three to six items, the cap is 6."
            ))
        cleaned = []
        for position, item in enumerate(items, start=1):
            if not isinstance(item, dict) or not str(item.get("label") or "").strip():
                raise ToolError(422, f"Slide {index}: matrix item {position} needs a label.")
            across = _as_number(item.get("x"))
            up = _as_number(item.get("y"))
            if (across is None or up is None
                    or not 0 <= across <= 1 or not 0 <= up <= 1):
                raise ToolError(422, (
                    f"Slide {index}: matrix item {position} needs a position of two "
                    f"numbers between 0 and 1."
                ))
            cleaned.append({"label": _short(str(item["label"]), MAX_BULLET),
                            "x": across, "y": up})
        slide["matrix"] = {
            "axes": {"x": _short(str(axes["x"]), MAX_BULLET),
                     "y": _short(str(axes["y"]), MAX_BULLET)},
            "items": cleaned,
        }
        return slide
    if role == "steps":
        steps = row.get("steps")
        if not isinstance(steps, list):
            raise ToolError(422, f"Slide {index}: role steps needs three to six steps.")
        _cap_error(index, role, len(steps), 3, 6, "steps")
        slide["steps"] = [_short(str(step), MAX_BULLET) for step in steps]
        return slide
    if role == "pillars":
        pillars = row.get("pillars")
        if not isinstance(pillars, list) or not 3 <= len(pillars) <= 4:
            raise ToolError(422, f"Slide {index}: role pillars needs three or four pillars.")
        cleaned = []
        for position, pillar in enumerate(pillars, start=1):
            if not isinstance(pillar, dict):
                raise ToolError(422, f"Slide {index}: pillar {position} must be an object.")
            lines = pillar.get("bullets")
            if not isinstance(lines, list) or not 2 <= len(lines) <= 3:
                raise ToolError(422, (
                    f"Slide {index}: pillar {position} needs a heading and two or three lines."
                ))
            cleaned.append({"heading": _short(str(pillar.get("heading") or ""), MAX_BULLET),
                            "bullets": [_short(str(item), MAX_BULLET) for item in lines]})
        slide["pillars"] = cleaned
        return slide
    return slide


def _empty_body(value) -> bool:
    """A body that carries nothing: absent, a blank string, or an empty list."""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, dict)):
        return not value
    return False


def _cap_error(index: int, role: str, count: int, lo: int, hi: int, noun: str) -> None:
    """Refuse a count outside the role's shape, naming the cap."""
    if lo <= count <= hi:
        return
    raise ToolError(422, (
        f"Slide {index}: role {role} carries {count} {noun}; {role} carries "
        f"{_WORDS[lo]} to {_WORDS[hi]} {noun}, the cap is {hi}."
    ))


def _as_number(value) -> float | None:
    """One outline number, or None. A bool or a word is not a number."""
    if isinstance(value, bool) or value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def _text(payload: dict, key: str, required: bool = False, limit: int = 200) -> str:
    """One trimmed string field, with its required and length rules."""
    value = payload.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ToolError(400, f"Send {key}.")
        return ""
    if not isinstance(value, str):
        raise ToolError(400, f"{key} must be a string.")
    value = value.strip()
    if len(value) > limit:
        raise ToolError(400, f"{key} is longer than {limit} characters.")
    return value


def _short(value: str, limit: int) -> str:
    """Trim one label to its limit without leaving a dangling space."""
    value = value.strip()
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def _shorten(text: str, limit: int, timeout: float) -> str:
    """The fit step's shorten: never invent text, let continuations split."""
    return text


def _relative(root: Path, path: Path | None) -> str:
    """A posix path relative to the root, or the bare name as a fallback."""
    if path is None:
        return ""
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(path).name


def _manifest(pack: TemplatePack) -> dict:
    """The pack's manifest, or an empty object when it cannot be read."""
    try:
        raw = json.loads((Path(pack.root) / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}
