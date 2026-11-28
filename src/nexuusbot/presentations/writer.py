"""Fill a shell from an outline. Standard library only.

Sample slides are removed with their notes, thumbnail, and any media
nothing else uses. New slides reference the layout placeholders by
index and type, and do not set their own colour, typeface, or
background, so a dark layout stays dark and its art and footer stay
put. A title-only layout gets a text box in the recipe's region.
"""

from __future__ import annotations

import io
import re
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from nexuusbot.presentations.ooxml import (
    CLOSING_TEXT,
    SAMPLE_TEXT,
    _THEME_TYPE,
    _fill_shape,
    _paragraph,
    _rels,
    _shape,
    _xml,
    emu,
    pack_zip,
    read_parts,
)

_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_SLIDE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"
_LAYOUT_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout"
_NOTES_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide"
_NOTES_MASTER_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster"
_THEME_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme"
_SLIDE_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
_NOTES_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"
_NOTES_MASTER_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.notesMaster+xml"

# The roles a list body fills: the starter's content role, and the two
# shared list roles the newer templates name. All other exhibit roles
# draw from shapes in their own drawer.
_LIST_ROLES = ("content", "bullets", "agenda")
# The exhibit region a recipe names nothing about: the working area
# between the header band and the footer, inside the half-inch margin.
_EXHIBIT_REGION = [0.7, 2.15, 11.93, 4.3]

_LEFTOVER = (SAMPLE_TEXT, "Divider Slide Option")
# XML 1.0 forbids these. A model or a brief can still emit them.
_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def outline_for(brief: str, recipe: dict) -> dict:
    """A fixed deck for one brief and recipe, with no model call.

    Two content slides per section, which sits in the recipe's 2-4 range.
    Notes name that no source was supplied, so a later fill can replace them.
    """
    title = " ".join(brief.split())[:60] or "Untitled"
    slides = [{"role": "title", "title": title}]
    for section in recipe.get("sections") or []:
        heading = str(section.get("title") or "Section")
        slides.append({"role": "section", "title": heading[:40]})
        for bullet in (
            [title[:110] or heading, "Prepared from the desk."],
            ["What this section covers.", "One idea on the slide."],
        ):
            slides.append({
                "role": "content",
                "title": heading[:60],
                "bullets": bullet,
                "notes": "Sources: none supplied for this preview.",
            })
    slides.append({"role": "closing"})
    return {"title": title, "slides": slides}


def write_deck(shell: bytes, recipe: dict, outline: dict) -> bytes:
    """A new package: the shell's layouts, plus one slide per outline row."""
    parts = read_parts(shell)
    _drop_sample_slides(parts)
    spec = {row["role"]: row for row in recipe.get("slides") or [] if isinstance(row, dict)}
    slide_ids = []
    for index, row in enumerate(outline.get("slides") or [], start=1):
        role = str(row.get("role") or "content")
        rule = spec.get(role, {})
        layout_name = str(rule.get("layout") or "Content")
        layout_part = _find_layout(parts, layout_name)
        if layout_part is None:
            raise ValueError("this template has no layout for that slide")
        title = _title_for(row, rule, layout_part)
        bullets = [str(item) for item in (row.get("bullets") or []) if str(item).strip()]
        shapes = _title_shape_for(title, role, layout_part, parts)
        if role == "title":
            shapes += _subtitle_for(row, layout_part, parts)
        ids = _shape_ids()
        if role in _LIST_ROLES:
            if _layout_has_body(layout_part, parts):
                shapes += _body_from_layout(bullets, layout_part, parts)
            else:
                shapes += _body_box(bullets, _region(rule) or [0.9, 1.7, 11.5, 4.6])
        elif role == "table":
            shapes += _table_frame(row.get("table"),
                                   (rule.get("slots") or {}).get("table") or {},
                                   noun="table")
        elif role == "comparison":
            shapes += _table_frame(row.get("comparison"),
                                   (rule.get("slots") or {}).get("comparison") or {},
                                   noun="comparison")
        elif role in _EXHIBITS:
            shapes += _EXHIBITS[role](row, rule, ids)
        notes = str(row.get("notes") or "")
        slide_name = f"ppt/slides/slide{index}.xml"
        parts[slide_name] = _slide_plain(shapes)
        rels = [("rId1", _LAYOUT_REL, "../" + layout_part.split("ppt/", 1)[1])]
        if notes:
            _ensure_notes_master(parts)
            notes_name = f"ppt/notesSlides/notesSlide{index}.xml"
            parts[notes_name] = _notes_slide(notes)
            parts[f"ppt/notesSlides/_rels/notesSlide{index}.xml.rels"] = _rels([
                ("rId1", _NOTES_MASTER_REL, "../notesMasters/notesMaster1.xml"),
                ("rId2", _SLIDE_REL, f"../slides/slide{index}.xml"),
            ])
            rels.append(("rId2", _NOTES_REL, f"../notesSlides/notesSlide{index}.xml"))
            _override(parts, f"/{notes_name}", _NOTES_TYPE)
        parts[f"ppt/slides/_rels/slide{index}.xml.rels"] = _rels(rels)
        _override(parts, f"/{slide_name}", _SLIDE_TYPE)
        slide_ids.append(256 + index)
    _point_presentation_at(parts, slide_ids)
    _set_title(parts, str(outline.get("title") or "Deck"))
    return pack_zip(parts)


def package_problems(blob: bytes) -> list[str]:
    """What a person would notice is wrong with the package.

    The zip opens, every part name is unique, every XML part parses,
    every part has a content type, every internal relationship target
    exists, and leftover placeholder text is gone. An external target
    is a link, not a missing part.
    """
    problems = []
    try:
        archive = zipfile.ZipFile(io.BytesIO(blob))
        names = archive.namelist()
        parts = {name: archive.read(name) for name in names}
    except Exception as exc:  # noqa: BLE001 - a bad zip is the problem
        return [f"package does not open: {exc}"]
    if len(names) != len(set(names)):
        problems.append("duplicate part names")
    for name, data in parts.items():
        if name.endswith(".xml") or name.endswith(".rels"):
            try:
                ET.fromstring(data)
            except ET.ParseError:
                problems.append(f"xml does not parse: {name}")
    types = parts.get("[Content_Types].xml", b"").decode("utf-8", "replace")
    defaults = {ext.lower() for ext in re.findall(r'Extension="([^"]+)"', types)}
    overrides = {part.lstrip("/") for part in re.findall(r'PartName="([^"]+)"', types)}
    for name in parts:
        if name == "[Content_Types].xml":
            continue
        leaf = name.rsplit("/", 1)[-1]
        ext = leaf.rsplit(".", 1)[-1].lower() if "." in leaf else ""
        if name not in overrides and ext not in defaults:
            problems.append(f"part has no content type: {name}")
    for part_name in overrides:
        if part_name not in parts:
            problems.append(f"content type names a missing part: /{part_name}")
    for name, blob_part in parts.items():
        if not name.endswith(".rels"):
            continue
        folder = _rels_folder(name)
        text = blob_part.decode("utf-8", "replace")
        for attrs in re.findall(r"<Relationship\b([^>]*)/?>", text):
            if 'TargetMode="External"' in attrs:
                continue
            found = re.search(r'Target="([^"]+)"', attrs)
            if not found:
                continue
            target = found.group(1)
            resolved = target.lstrip("/") if target.startswith("/") else _join(folder, target)
            if resolved not in parts:
                problems.append(f"{name} target missing: {target}")
    slide_text = "\n".join(
        data.decode("utf-8", "replace")
        for name, data in parts.items()
        if name.endswith(".xml") and "/slides/" in name
    )
    for leftover in _LEFTOVER:
        if leftover in slide_text:
            problems.append(f"leftover template text: {leftover}")
    return problems


def slide_texts(blob: bytes) -> list[dict]:
    """Each slide's visible text and its notes, in slide order."""
    parts = read_parts(blob)
    order = _slide_order(parts)
    rows = []
    for name in order:
        xml = parts[name].decode("utf-8", "replace")
        texts = re.findall(r"<a:t[^>]*>([^<]*)</a:t>", xml)
        notes = ""
        rels_name = name.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
        rels = parts.get(rels_name, b"").decode("utf-8", "replace")
        match = re.search(r'Target="\.\./notesSlides/([^"]+)"', rels)
        if match:
            notes_xml = parts.get(f"ppt/notesSlides/{match.group(1)}", b"").decode("utf-8", "replace")
            notes = " ".join(re.findall(r"<a:t[^>]*>([^<]*)</a:t>", notes_xml))
        rows.append({"texts": texts, "notes": notes})
    return rows


def _drop_sample_slides(parts: dict) -> None:
    """Remove the shell's slides, their notes, its thumbnail, and unused media.

    Notes and media that belong to a layout or master stay. A sample
    notes part must not survive under the name the first new slide
    would reuse, or the sample's speaker notes show up on slide 1.
    """
    for name in list(parts):
        if (name.startswith("ppt/slides/") or name.startswith("ppt/notesSlides/")
                or name == "docProps/thumbnail.jpeg"):
            parts.pop(name, None)
            _drop_override(parts, "/" + name)
    rels_name = "ppt/_rels/presentation.xml.rels"
    rels = parts.get(rels_name, b"").decode("utf-8")
    if rels:
        cleaned = re.sub(r'<Relationship[^>]*Type="[^"]*/slide"[^>]*/>', "", rels)
        parts[rels_name] = cleaned.encode("utf-8")
    presentation = parts.get("ppt/presentation.xml", b"").decode("utf-8")
    if presentation:
        presentation = re.sub(
            r"<p:sldIdLst>.*?</p:sldIdLst>", "<p:sldIdLst></p:sldIdLst>",
            presentation, flags=re.DOTALL,
        )
        parts["ppt/presentation.xml"] = presentation.encode("utf-8")
    referenced = _referenced_parts(parts)
    for name in list(parts):
        if name.startswith("ppt/media/") and name not in referenced:
            parts.pop(name, None)
            _drop_override(parts, "/" + name)


def _point_presentation_at(parts: dict, slide_ids: list[int]) -> None:
    """Point the presentation at the new slides, in order."""
    rels_name = "ppt/_rels/presentation.xml.rels"
    rels = parts[rels_name].decode("utf-8")
    used = [int(n) for n in re.findall(r'Id="rId(\d+)"', rels)]
    next_id = max(used or [0]) + 1
    additions = []
    sld_ids = []
    for offset, slide_id in enumerate(slide_ids):
        rid = f"rId{next_id + offset}"
        additions.append(
            f'<Relationship Id="{rid}" Type="{_SLIDE_REL}" Target="slides/slide{offset + 1}.xml"/>'
        )
        sld_ids.append(f'<p:sldId id="{slide_id}" r:id="{rid}"/>')
    rels = rels.replace("</Relationships>", "".join(additions) + "</Relationships>")
    parts[rels_name] = rels.encode("utf-8")
    presentation = parts["ppt/presentation.xml"].decode("utf-8")
    presentation = presentation.replace(
        "<p:sldIdLst></p:sldIdLst>",
        "<p:sldIdLst>" + "".join(sld_ids) + "</p:sldIdLst>",
    )
    if "<p:notesMasterIdLst>" not in presentation and "ppt/notesMasters/notesMaster1.xml" in parts:
        presentation = presentation.replace(
            "</p:sldMasterIdLst>",
            '</p:sldMasterIdLst><p:notesMasterIdLst>'
            # ST_SlideMasterId's floor is 2147483648; an id under it makes
            # PowerPoint reject the package as corrupt.
            '<p:notesMasterId id="2147483648" r:id="rIdNotes"/></p:notesMasterIdLst>',
        )
        # The notes master relationship is added with the master.
    parts["ppt/presentation.xml"] = presentation.encode("utf-8")


def _ensure_notes_master(parts: dict) -> None:
    """A notes master with a theme of its own, without replacing one that exists.

    Office requires the theme relationship, and PowerPoint keys theme parts
    to masters one to one: a notes master pointing at the slide master's
    theme makes it reject the package as corrupt. So the notes master always
    gets a theme part no other master uses. A shell that already has a notes
    master keeps that part; only a missing theme link is added.
    """
    master = "ppt/notesMasters/notesMaster1.xml"
    rels_name = "ppt/notesMasters/_rels/notesMaster1.xml.rels"
    if master not in parts:
        parts[master] = _xml(
        '<p:notesMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld name="Notes"><p:spTree>'
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        "</p:spTree></p:cSld>"
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" '
        'accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" '
        'accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        "</p:notesMaster>"
        )
        theme = _free_theme(parts)
        parts[theme] = parts.get("ppt/theme/theme1.xml", b"")
        parts[rels_name] = _rels([
            ("rId1", _THEME_REL, "../" + theme.split("ppt/", 1)[1]),
        ])
        _override(parts, "/ppt/notesMasters/notesMaster1.xml", _NOTES_MASTER_TYPE)
        _override(parts, "/" + theme, _THEME_TYPE)
    else:
        rels = parts.get(rels_name, b"").decode("utf-8")
        if "relationships/theme" not in rels:
            theme = _free_theme(parts)
            parts[theme] = parts.get("ppt/theme/theme1.xml", b"")
            _override(parts, "/" + theme, _THEME_TYPE)
            link = (
                f'<Relationship Id="rIdTheme" Type="{_THEME_REL}" '
                f'Target="../{theme.split("ppt/", 1)[1]}"/>'
            )
            if "</Relationships>" in rels:
                rels = rels.replace("</Relationships>", link + "</Relationships>")
            else:
                rels = _rels([
                    ("rIdTheme", _THEME_REL, "../" + theme.split("ppt/", 1)[1]),
                ]).decode("utf-8")
            parts[rels_name] = rels.encode("utf-8")
    pres_rels_name = "ppt/_rels/presentation.xml.rels"
    pres_rels = parts[pres_rels_name].decode("utf-8")
    if "notesMaster" not in pres_rels:
        pres_rels = pres_rels.replace(
            "</Relationships>",
            f'<Relationship Id="rIdNotes" Type="{_NOTES_MASTER_REL}" '
            'Target="notesMasters/notesMaster1.xml"/></Relationships>',
        )
        parts[pres_rels_name] = pres_rels.encode("utf-8")


def _free_theme(parts: dict) -> str:
    """The theme part name no master in the package uses yet."""
    used = {name for name in parts if re.fullmatch(r"ppt/theme/theme\d+\.xml", name)}
    number = 1
    while f"ppt/theme/theme{number + 1}.xml" in used:
        number += 1
    return f"ppt/theme/theme{number + 1}.xml"


def _notes_slide(text: str) -> bytes:
    """A notes slide whose body is the speaker-note text, one paragraph per line."""
    lines = str(text).splitlines() or [""]
    paragraphs = "".join(_paragraph(_plain_run(line)) for line in lines)
    body = _shape(
        2, "Notes", emu(0.5), emu(1.2), emu(6), emu(5),
        paragraphs,
        placeholder='<p:ph type="body" idx="1"/>',
    )
    return _xml(
        '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        f"<p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f"{body}</p:spTree></p:cSld></p:notes>"
    )


def _title_for(row: dict, rule: dict, layout_part: str) -> str:
    """The title to write. A fixed closing slide keeps the shell's words."""
    if rule.get("fixed"):
        return CLOSING_TEXT
    return str(row.get("title") or "").strip()


def _title_shape_for(title: str, role: str, layout_part: str, parts: dict) -> str:
    """The title placeholder, matching the layout's own placeholder."""
    wanted = "ctrTitle" if role in ("title", "closing") else "title"
    found = _placeholder(parts[layout_part], wanted) or _placeholder(parts[layout_part], "title")
    ph = found["ph"] if found else f'<p:ph type="{wanted}"/>'
    xfrm = found["xfrm"] if found else ""
    pt = _resolved_pt(parts, layout_part, ph) if found else None
    return _ph_shape(2, "Title", xfrm, _paragraph(_plain_run(title, pt)), ph)


def _subtitle_for(row: dict, layout_part: str, parts: dict) -> str:
    """The cover's subtitle, when the layout offers a placeholder for it.

    A shell with no subtitle placeholder (the starter's cover) draws none,
    so the starter's decks are untouched by an outline that carries one.
    """
    text = str(row.get("subtitle") or "").strip()
    if not text:
        return ""
    # subTitle: the schema's spelling, as the layout's placeholder writes it
    found = _placeholder(parts[layout_part], "subTitle")
    if found is None:
        return ""
    ph = found["ph"]
    pt = _resolved_pt(parts, layout_part, ph) or 18
    # The size is written explicitly: PowerPoint does not carry a
    # layout's run size into a subTitle placeholder the way it does for
    # titles, and an inherited default drew the cover's subtitle at
    # display size, wrapped, and pushed it under its own box.
    return _ph_shape(4, "Subtitle", found["xfrm"],
                     _paragraph(_cell_run(text, pt, None, bold=False)), ph)


def _body_from_layout(bullets: list[str], layout_part: str, parts: dict) -> str:
    """The body placeholder the layout already defines, filled and not restyled.

    A body is type body, type obj, or an untyped placeholder at idx 1.
    Those are the shapes a Title and Content layout uses.
    """
    found = _body_placeholder(parts[layout_part])
    ph = found["ph"] if found else '<p:ph type="body" idx="1"/>'
    xfrm = found["xfrm"] if found else ""
    pt = _resolved_pt(parts, layout_part, ph) if found else None
    return _ph_shape(3, "Body", xfrm, _bullet_paragraphs(bullets, pt), ph)


def _body_box(bullets: list[str], region: list) -> str:
    """A text box in the recipe region, for a shell with no body placeholder."""
    x, y, w, h = region
    return _shape(
        3, "Body", emu(x), emu(y), emu(w), emu(h),
        _bullet_paragraphs(bullets, None),
    )


def _table_frame(body, slots: dict, *, noun: str = "table") -> str:
    """A real table: a graphicFrame whose table carries the header row first.

    The recipe's slots give the box (region, in inches) and the colours
    and sizes the template's palette and type scale call for: a header
    row filled with the accent, its text in the background colour, and
    cell text in the text colour, so the cells stay readable on a dark
    layout. Text inherits the theme's fonts; nothing else is restyled.
    The comparison role draws through the same frame: options as columns,
    criteria as rows.
    """
    if not isinstance(body, dict):
        raise ValueError(f"a {noun} slide must carry a {noun} body")
    header = [str(cell) for cell in body.get("header") or []]
    rows = [[str(cell) for cell in item] for item in body.get("rows") or []]
    if not header or not rows:
        raise ValueError(f"a {noun} slide must carry a header row and data rows")
    x, y, w, h = (slots.get("region") or [0.9, 1.7, 11.5, 4.6])
    header_pt = int(slots.get("headerPt") or 14)
    cell_pt = int(slots.get("cellPt") or 14)
    row_h = emu(h) // (len(rows) + 1)
    grid = "".join(f'<a:gridCol w="{emu(w) // len(header)}"/>' for _ in header)
    table_rows = [_table_row(header, row_h, header_pt, slots.get("headerInk"),
                             slots.get("headerFill"), bold=True)]
    table_rows += [_table_row(item, row_h, cell_pt, slots.get("cellInk"), None, bold=False)
                   for item in rows]
    return (
        '<p:graphicFrame><p:nvGraphicFramePr>'
        '<p:cNvPr id="3" name="Table"/>'
        '<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr>'
        "<p:nvPr/></p:nvGraphicFramePr>"
        f'<p:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/>'
        f'<a:ext cx="{emu(w)}" cy="{emu(h)}"/></p:xfrm>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
        # a:tblGrid is required between a:tblPr and the rows; PowerPoint
        # refuses a table without it even though the XML parses.
        f'<a:tbl><a:tblPr firstRow="1"/><a:tblGrid>{grid}</a:tblGrid>{"".join(table_rows)}</a:tbl>'
        "</a:graphicData></a:graphic></p:graphicFrame>"
    )


def _table_row(cells: list[str], height: int, pt: int, ink: str | None,
               fill: str | None, *, bold: bool) -> str:
    """One table row: the cells in order, each with its optional ink and fill."""
    written = "".join(
        "<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>"
        + _paragraph(_cell_run(cell, pt, ink, bold))
        + f"</a:txBody>{_tc_pr(fill)}</a:tc>"
        for cell in cells
    )
    return f'<a:tr h="{height}">{written}</a:tr>'


def _cell_run(text: str, pt: int, ink: str | None, bold: bool) -> str:
    """A run at an explicit size, since table text inherits no placeholder size."""
    size = f' sz="{max(pt, 12) * 100}"'
    weight = ' b="1"' if bold else ""
    colour = f'<a:solidFill><a:srgbClr val="{ink}"/></a:solidFill>' if ink else ""
    return (
        f'<a:r><a:rPr lang="en-US"{size}{weight} dirty="0">{colour}</a:rPr>'
        f"<a:t>{_xml_text(text)}</a:t></a:r>"
    )


def _tc_pr(fill: str | None) -> str:
    """A cell's fill, or an empty property element when the row carries none."""
    if not fill:
        return "<a:tcPr/>"
    return f'<a:tcPr><a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr>'


def _shape_ids():
    """Shape ids for one slide's exhibit shapes, unique and deterministic.

    The title takes id 2 and a body placeholder or table 3, so exhibits
    start at 10.
    """
    return iter(range(10, 210))


def _exhibit_slots(rule: dict, role: str) -> dict:
    """The recipe's slots for one exhibit role, colours required.

    A slide drawn with no explicit colour would inherit black and vanish
    on a dark layout, so the three colour roles must be named; the region
    falls back to the working area between header band and footer.
    """
    slots = (rule.get("slots") or {}).get(role) or {}
    missing = [key for key in ("ink", "muted", "accent") if not slots.get(key)]
    if missing:
        raise ValueError(
            f"a {role} slide needs slots.{role} with {', '.join(missing)} named")
    return slots


def _exhibit_region(slots: dict) -> list:
    """The exhibit's box in inches: the recipe's region, or the default."""
    region = slots.get("region")
    if isinstance(region, list) and len(region) == 4:
        return [float(value) for value in region]
    return list(_EXHIBIT_REGION)


def _exhibit_run(text: str, pt: int, ink: str, *, bold: bool = False) -> str:
    """A run at an explicit size and colour, since exhibits inherit nothing."""
    return _cell_run(text, pt, ink, bold)


def _exhibit_box(shape_id: int, name: str, box: tuple, paragraphs: str) -> str:
    """A plain text box on the slide, no fill, at the box the drawer chose."""
    x, y, w, h = box
    return _shape(shape_id, name, emu(x), emu(y), emu(w), emu(h), paragraphs)


def _exhibit_rule(shape_id: int, name: str, x: float, y: float, w: float,
                  h: float, colour: str) -> str:
    """A thin rule or marker on the slide: a filled rectangle, no text."""
    return _fill_shape(shape_id, name, emu(x), emu(y), emu(w), emu(h), colour)


def _exhibit_line(text: str, pt: int, ink: str, *, bold: bool = False) -> str:
    """One paragraph of exhibit prose."""
    return _paragraph(_exhibit_run(text, pt, ink, bold=bold))


def _centered(text: str, pt: int, ink: str) -> str:
    """One centred paragraph, for labels under or over an exhibit mark."""
    return f'<a:p><a:pPr algn="ctr"/>{_exhibit_run(text, pt, ink)}</a:p>'


def _exhibit_bullets(items: list[str], pt: int, ink: str) -> str:
    """Bulleted paragraphs at an explicit size, for exhibit point lists."""
    return "".join(
        '<a:p><a:pPr marL="342900" indent="-285750"><a:buChar char="•"/></a:pPr>'
        + _exhibit_run(item, pt, ink) + "</a:p>"
        for item in items
    )


def _number_text(value) -> str:
    """A number a slide draws, without a trailing .0 on a whole value."""
    number = float(value)
    return str(int(number)) if number.is_integer() else str(number)


def _clamp01(value) -> float:
    """A matrix coordinate held inside the field."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.5
    return min(max(number, 0.0), 1.0)


def _columns_exhibit(row: dict, rule: dict, ids) -> str:
    """Two or three columns of points, thin rules between, no filled boxes."""
    columns = row.get("columns")
    if not isinstance(columns, list) or not columns:
        raise ValueError("a columns slide must carry a columns body")
    slots = _exhibit_slots(rule, "columns")
    x, y, w, h = _exhibit_region(slots)
    ink, muted = slots["ink"], slots["muted"]
    count = len(columns)
    gutter = 0.35
    width = (w - (count - 1) * gutter) / count
    out = []
    for index, column in enumerate(columns, start=1):
        if not isinstance(column, dict):
            raise ValueError("a columns slide must carry a columns body")
        cx = x + (index - 1) * (width + gutter)
        out.append(_exhibit_box(
            next(ids), f"Column {index} heading", (cx, y, width, 0.45),
            _exhibit_line(str(column.get("heading") or ""), 16, ink, bold=True)))
        points = [str(item) for item in (column.get("points") or [])]
        out.append(_exhibit_box(
            next(ids), f"Column {index} points", (cx, y + 0.55, width, h - 0.55),
            _exhibit_bullets(points, 16, ink)))
    for index in range(1, count):
        rx = x + index * (width + gutter) - gutter / 2 - 0.007
        out.append(_exhibit_rule(next(ids), f"Column rule {index}", rx, y, 0.014,
                                 min(h, 3.4), muted))
    return "".join(out)


def _metrics_exhibit(row: dict, rule: dict, ids) -> str:
    """Two to four figures side by side, the value the largest type drawn."""
    figures = row.get("metrics")
    if not isinstance(figures, list) or not figures:
        raise ValueError("a metrics slide must carry a metrics body")
    slots = _exhibit_slots(rule, "metrics")
    x, y, w, _h = _exhibit_region(slots)
    ink, muted = slots["ink"], slots["muted"]
    count = len(figures)
    width = w / count
    out = []
    for index, figure in enumerate(figures, start=1):
        if not isinstance(figure, dict):
            raise ValueError("a metrics slide must carry a metrics body")
        bx = x + (index - 1) * width
        runs = _exhibit_run(str(figure.get("value") or ""), 28, ink)
        unit = str(figure.get("unit") or "")
        if unit:
            runs += _exhibit_run(" " + unit, 14, muted)
        out.append(_exhibit_box(next(ids), f"Figure {index} value",
                                (bx, y, width - 0.25, 0.6), _paragraph(runs)))
        out.append(_exhibit_box(next(ids), f"Figure {index} label",
                                (bx, y + 0.7, width - 0.25, 0.4),
                                _exhibit_line(str(figure.get("label") or ""), 16, ink)))
        change = str(figure.get("change") or "")
        if change:
            out.append(_exhibit_box(next(ids), f"Figure {index} change",
                                    (bx, y + 1.15, width - 0.25, 0.3),
                                    _exhibit_line(change, 12, muted)))
    return "".join(out)


def _bars_exhibit(row: dict, rule: dict, ids) -> str:
    """One measure across labelled values: accent bars on a muted baseline.

    The slide's title carries the measure's name; the bars carry the
    values, the muted caption over each bar, and the category under it.
    """
    body = row.get("bars")
    values = body.get("values") if isinstance(body, dict) else None
    if not isinstance(values, list) or not values:
        raise ValueError("a bars slide must carry a bars body")
    slots = _exhibit_slots(rule, "bars")
    x, y, w, h = _exhibit_region(slots)
    ink, muted, accent = slots["ink"], slots["muted"], slots["accent"]
    count = len(values)
    slot = w / count
    label_h = 0.42
    caption_h = 0.36
    baseline = y + h - label_h
    area = baseline - y - caption_h
    numbers = [max(float(item.get("value") or 0.0), 0.0) for item in values]
    top = max(numbers) or 1.0
    out = [_exhibit_rule(next(ids), "Bars baseline", x, baseline, w, 0.014, muted)]
    for index, (item, number) in enumerate(zip(values, numbers), start=1):
        if not isinstance(item, dict):
            raise ValueError("a bars slide must carry a bars body")
        sx = x + (index - 1) * slot
        bar_w = slot * 0.5
        height = max(number / top * area, 0.05)
        out.append(_exhibit_rule(next(ids), f"Bar {index}",
                                 sx + (slot - bar_w) / 2, baseline - height,
                                 bar_w, height, accent))
        out.append(_exhibit_box(next(ids), f"Bar {index} value",
                                (sx, baseline - height - caption_h, slot, 0.3),
                                _centered(_number_text(item.get("value") or 0), 12, muted)))
        out.append(_exhibit_box(next(ids), f"Bar {index} label",
                                (sx, baseline + 0.08, slot, 0.36),
                                _centered(str(item.get("label") or ""), 12, ink)))
    return "".join(out)


def _timeline_exhibit(row: dict, rule: dict, ids) -> str:
    """Milestones on one line: the date above, the milestone below."""
    body = row.get("timeline")
    milestones = body.get("milestones") if isinstance(body, dict) else None
    if not isinstance(milestones, list) or not milestones:
        raise ValueError("a timeline slide must carry a milestones body")
    slots = _exhibit_slots(rule, "timeline")
    x, y, w, _h = _exhibit_region(slots)
    ink, muted, accent = slots["ink"], slots["muted"], slots["accent"]
    count = len(milestones)
    slot = w / count
    line_y = y + 1.35
    out = [_exhibit_rule(next(ids), "Timeline line", x, line_y, w, 0.014, muted)]
    for index, milestone in enumerate(milestones, start=1):
        if not isinstance(milestone, dict):
            raise ValueError("a timeline slide must carry a milestones body")
        mx = x + (index - 1) * slot
        centre = mx + slot / 2
        out.append(_exhibit_rule(next(ids), f"Milestone {index} marker",
                                 centre - 0.07, line_y - 0.063, 0.14, 0.14, accent))
        out.append(_exhibit_box(next(ids), f"Milestone {index} date",
                                (mx, line_y - 0.62, slot, 0.3),
                                _centered(str(milestone.get("date") or ""), 12, muted)))
        out.append(_exhibit_box(next(ids), f"Milestone {index} text",
                                (mx, line_y + 0.24, slot, 0.9),
                                _centered(str(milestone.get("text") or ""), 16, ink)))
    return "".join(out)


def _matrix_exhibit(row: dict, rule: dict, ids) -> str:
    """Items placed on the field the layout drew, axes already named there.

    The layout's cross and axis labels are the structure; the slide adds
    one accent dot per item with its label above it, clamped into the
    field so no label crosses the margin.
    """
    body = row.get("matrix")
    items = body.get("items") if isinstance(body, dict) else None
    if not isinstance(items, list) or not items:
        raise ValueError("a matrix slide must carry a matrix body")
    slots = _exhibit_slots(rule, "matrix")
    fx, fy, fw, fh = (float(value) for value in
                      (slots.get("field") or [1.35, 2.35, 9.9, 3.85]))
    ink, accent = slots["ink"], slots["accent"]
    label_w, label_h = 2.3, 0.34
    out = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise ValueError("a matrix slide must carry a matrix body")
        px = fx + _clamp01(item.get("x")) * fw
        py = fy + (1 - _clamp01(item.get("y"))) * fh
        dx = min(max(px - 0.05, fx), fx + fw - 0.1)
        dy = min(max(py - 0.05, fy), fy + fh - 0.1)
        out.append(_exhibit_rule(next(ids), f"Matrix item {index}",
                                 dx, dy, 0.1, 0.1, accent))
        lx = min(max(px - label_w / 2, 0.7), 12.63 - label_w)
        ly = min(max(py - label_h - 0.1, fy), fy + fh - label_h)
        out.append(_exhibit_box(next(ids), f"Matrix item {index} label",
                                (lx, ly, label_w, label_h),
                                _centered(str(item.get("label") or ""), 14, ink)))
    return "".join(out)


def _steps_exhibit(row: dict, rule: dict, ids) -> str:
    """A chain of steps that reads left to right: a marker per step on one
    line, its number above, its text below."""
    steps = row.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("a steps slide must carry a steps body")
    slots = _exhibit_slots(rule, "steps")
    x, y, w, _h = _exhibit_region(slots)
    ink, muted, accent = slots["ink"], slots["muted"], slots["accent"]
    count = len(steps)
    slot = w / count
    line_y = y + 1.0
    out = [_exhibit_rule(next(ids), "Steps line", x, line_y, w, 0.014, muted)]
    for index, step in enumerate(steps, start=1):
        cx = x + (index - 1) * slot + slot / 2
        out.append(_exhibit_rule(next(ids), f"Step {index} marker",
                                 cx - 0.1, line_y - 0.093, 0.2, 0.2, accent))
        out.append(_exhibit_box(next(ids), f"Step {index} number",
                                (x + (index - 1) * slot, line_y - 0.52, slot, 0.3),
                                _centered(str(index), 12, muted)))
        out.append(_exhibit_box(next(ids), f"Step {index} text",
                                (x + (index - 1) * slot, line_y + 0.28, slot, 1.1),
                                _centered(str(step), 16, ink)))
    return "".join(out)


def _pillars_exhibit(row: dict, rule: dict, ids) -> str:
    """Three or four pillars: heading and lines per column, thin rules
    between the columns, never filled boxes."""
    pillars = row.get("pillars")
    if not isinstance(pillars, list) or not pillars:
        raise ValueError("a pillars slide must carry a pillars body")
    slots = _exhibit_slots(rule, "pillars")
    x, y, w, h = _exhibit_region(slots)
    ink, muted = slots["ink"], slots["muted"]
    count = len(pillars)
    gutter = 0.4
    width = (w - (count - 1) * gutter) / count
    out = []
    for index, pillar in enumerate(pillars, start=1):
        if not isinstance(pillar, dict):
            raise ValueError("a pillars slide must carry a pillars body")
        cx = x + (index - 1) * (width + gutter)
        out.append(_exhibit_box(
            next(ids), f"Pillar {index} heading", (cx, y, width, 0.45),
            _exhibit_line(str(pillar.get("heading") or ""), 16, ink, bold=True)))
        lines = [str(line) for line in (pillar.get("lines") or [])]
        out.append(_exhibit_box(
            next(ids), f"Pillar {index} lines", (cx, y + 0.55, width, h - 0.55),
            "".join(_exhibit_line(line, 16, ink) for line in lines)))
    for index in range(1, count):
        rx = x + index * (width + gutter) - gutter / 2 - 0.007
        out.append(_exhibit_rule(next(ids), f"Pillar rule {index}", rx, y, 0.014,
                                 min(h, 3.4), muted))
    return "".join(out)


_EXHIBITS = {
    "columns": _columns_exhibit,
    "metrics": _metrics_exhibit,
    "bars": _bars_exhibit,
    "timeline": _timeline_exhibit,
    "matrix": _matrix_exhibit,
    "steps": _steps_exhibit,
    "pillars": _pillars_exhibit,
}


def _bullet_paragraphs(bullets: list[str], pt: int | None = None) -> str:
    """One bulleted paragraph per line, with no typeface of its own.

    `pt` is the inherited size. It is written only when that size is under 14.
    """
    if not bullets:
        return _paragraph(_plain_run("", pt))
    rows = []
    for bullet in bullets:
        rows.append(
            '<a:p><a:pPr marL="342900" indent="-285750"><a:buChar char="•"/></a:pPr>'
            + _plain_run(bullet, pt) + "</a:p>"
        )
    return "".join(rows)


def _plain_run(text: str, pt: int | None = None) -> str:
    """A run with no colour and no typeface.

    The size stays off when the inherited size is at least 14 pt, so a
    master that says 44 or 32 keeps that size. A smaller size, or no
    size at all, is raised to 14 pt.
    """
    size = ""
    if pt is None or int(pt) < 14:
        size = ' sz="1400"'
    return (
        f'<a:r><a:rPr lang="en-US"{size} dirty="0"/>'
        f"<a:t>{_xml_text(text)}</a:t></a:r>"
    )


def _xml_text(value: str) -> str:
    """Escape text for XML, dropping characters XML 1.0 forbids.

    A lone surrogate from a model reply cannot be encoded, so those
    code points are dropped before escaping.
    """
    kept = []
    for char in str(value):
        code = ord(char)
        if 0xD800 <= code <= 0xDFFF:
            continue
        kept.append(char)
    return escape(_ILLEGAL_XML.sub("", "".join(kept)))


def _ph_shape(shape_id: int, name: str, xfrm: str, paragraphs: str, placeholder: str) -> str:
    """A placeholder shape. No fill, so it cannot paint over the layout."""
    box = f"<p:spPr>{xfrm}</p:spPr>" if xfrm else "<p:spPr/>"
    return (
        "<p:sp><p:nvSpPr>"
        f'<p:cNvPr id="{shape_id}" name="{escape(name)}"/>'
        '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
        f"<p:nvPr>{placeholder}</p:nvPr></p:nvSpPr>{box}"
        f"<p:txBody><a:bodyPr/><a:lstStyle/>{paragraphs}</p:txBody></p:sp>"
    )


def _slide_plain(shapes: str) -> bytes:
    """A slide with no background of its own, so the layout's shows through."""
    return _xml(
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f"{shapes}</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>"
    )


def _placeholder(layout_xml: bytes, ph_type: str) -> dict | None:
    """The layout shape of one placeholder type, with its transform and size."""
    for found in _shapes(layout_xml):
        if f'type="{ph_type}"' in found["ph"]:
            return found
    return None


def _body_placeholder(layout_xml: bytes) -> dict | None:
    """The layout's body shape.

    Title and Content layouts often omit the type and write only
    `<p:ph idx="1"/>`, or they use `type="obj"`. Both are the body.
    """
    for found in _shapes(layout_xml):
        if _is_body(found["ph"]):
            return found
    return None


def _shapes(layout_xml: bytes) -> list[dict]:
    """Each placeholder shape: its ph element, transform, and point size."""
    text = layout_xml.decode("utf-8", "replace")
    found = []
    for match in re.finditer(r"<p:sp>.*?</p:sp>", text):
        block = match.group(0)
        ph = re.search(r"<p:ph\b[^>]*/>", block)
        if not ph:
            continue
        xfrm = re.search(r"<a:xfrm>.*?</a:xfrm>", block)
        found.append({
            "ph": ph.group(0),
            "xfrm": xfrm.group(0) if xfrm else "",
            "pt": _declared_pt(block),
        })
    return found


def _is_body(tag: str) -> bool:
    """Whether this placeholder element is the body, including obj and untyped idx 1."""
    kind = _attr(tag, "type")
    idx = _attr(tag, "idx")
    if kind in ("title", "ctrtitle", "subtitle", "dt", "ftr", "sldnum"):
        return False
    if kind in ("body", "obj"):
        return True
    return idx == "1"


def _attr(tag: str, name: str) -> str:
    """One attribute of a placeholder tag, lower-cased, or empty."""
    match = re.search(rf'\b{name}="([^"]*)"', tag)
    return match.group(1).lower() if match else ""


def _find_layout(parts: dict, wanted: str) -> str | None:
    """The layout part whose name matches. A trailing star is a prefix."""
    prefix = wanted.endswith("*")
    stem = wanted[:-1] if prefix else wanted
    for name, blob in parts.items():
        if not name.startswith("ppt/slideLayouts/") or not name.endswith(".xml"):
            continue
        match = re.search(r'<p:cSld name="([^"]*)"', blob.decode("utf-8", "replace"))
        if not match:
            continue
        found = match.group(1)
        if prefix and found.startswith(stem):
            return name
        if found == stem:
            return name
    return None


def _layout_has_body(layout_part: str, parts: dict) -> bool:
    """Whether this layout already has a body placeholder."""
    return _body_placeholder(parts[layout_part]) is not None


def content_point_size(shell: bytes, recipe: dict) -> int:
    """The body size a filled slide will draw, never under 14 pt.

    The size is resolved from the layout placeholder, then the master
    placeholder, then the master's text styles. A size under 14 is raised.
    """
    parts = read_parts(shell)
    rule = next(
        (row for row in recipe.get("slides") or [] if isinstance(row, dict) and row.get("role") == "content"),
        {},
    )
    layout_name = str(rule.get("layout") or "Content")
    layout_part = _find_layout(parts, layout_name)
    if layout_part is None:
        return 14
    found = _body_placeholder(parts[layout_part])
    if found is None:
        return 14
    return _drawn_pt(_resolved_pt(parts, layout_part, found["ph"]))


def _declared_pt(block: str) -> int | None:
    """The point size written on this shape, or None when it inherits."""
    match = re.search(r'\bsz="(\d+)"', block)
    return int(match.group(1)) // 100 if match else None


def _drawn_pt(pt: int | None) -> int:
    """The size that will be drawn. Unknown or tiny sizes become 14."""
    if pt is None or pt < 14:
        return 14
    return pt


def _resolved_pt(parts: dict, layout_part: str, ph_tag: str) -> int | None:
    """The inherited size for one placeholder.

    Layout first, then the matching master placeholder, then the master's
    text style for that placeholder's level.
    """
    declared = _matching_pt(parts[layout_part], ph_tag)
    if declared is not None:
        return declared
    master = _master_xml(parts, layout_part)
    if master is None:
        return None
    declared = _matching_pt(master, ph_tag)
    if declared is not None:
        return declared
    return _style_pt(master, ph_tag)


def _matching_pt(xml: bytes, ph_tag: str) -> int | None:
    """The declared size of the placeholder that matches `ph_tag`."""
    for shape in _shapes(xml):
        if _same_ph(shape["ph"], ph_tag):
            return shape["pt"]
    return None


def _same_ph(left: str, right: str) -> bool:
    """Whether two placeholder tags name the same slot."""
    return _attr(left, "type") == _attr(right, "type") and _attr(left, "idx") == _attr(right, "idx")


def _master_xml(parts: dict, layout_part: str) -> bytes | None:
    """The slide master this layout points at."""
    rels_name = layout_part.replace("ppt/slideLayouts/", "ppt/slideLayouts/_rels/") + ".rels"
    rels = parts.get(rels_name, b"").decode("utf-8", "replace")
    match = re.search(r'Target="([^"]*slideMasters/[^"]+)"', rels)
    if not match:
        return parts.get("ppt/slideMasters/slideMaster1.xml")
    target = match.group(1)
    name = "ppt/" + target.removeprefix("../") if target.startswith("../") else target.lstrip("/")
    return parts.get(name)


def _style_pt(master: bytes, ph_tag: str) -> int | None:
    """The lvl1 size in the master's title, body, or other style."""
    kind = _attr(ph_tag, "type")
    if kind in ("title", "ctrtitle"):
        style = "titleStyle"
    elif kind in ("body", "obj", "subtitle") or _attr(ph_tag, "idx") == "1":
        style = "bodyStyle"
    else:
        style = "otherStyle"
    text = master.decode("utf-8", "replace")
    block = re.search(rf"<p:{style}\b[^>]*>(.*?)</p:{style}>", text, re.DOTALL)
    if not block:
        return None
    match = re.search(r'<a:lvl1pPr\b.*?<a:defRPr\b[^>]*\bsz="(\d+)"', block.group(1), re.DOTALL)
    return int(match.group(1)) // 100 if match else None


def _region(rule: dict) -> list | None:
    """The body region in inches, or None when the recipe names none."""
    slots = rule.get("slots") or {}
    body = slots.get("body") or {}
    region = body.get("region")
    if isinstance(region, list) and len(region) == 4:
        return region
    return None


def _override(parts: dict, part_name: str, content_type: str) -> None:
    """Declare the content type of a part this write added."""
    types = parts["[Content_Types].xml"].decode("utf-8")
    snippet = f'<Override PartName="{part_name}" ContentType="{content_type}"/>'
    if snippet not in types:
        types = types.replace("</Types>", snippet + "</Types>")
        parts["[Content_Types].xml"] = types.encode("utf-8")


def _drop_override(parts: dict, part_name: str) -> None:
    """Remove one content-type override so a dropped part is not declared."""
    types = parts.get("[Content_Types].xml", b"").decode("utf-8")
    types = re.sub(rf'<Override PartName="{re.escape(part_name)}"[^>]*/>', "", types)
    parts["[Content_Types].xml"] = types.encode("utf-8")


def _set_title(parts: dict, title: str) -> None:
    """Set the document title in the package properties."""
    core = parts.get("docProps/core.xml")
    if not core:
        return
    text = core.decode("utf-8")
    safe = _xml_text(title)
    if "<dc:title>" in text:
        text = re.sub(r"<dc:title>.*?</dc:title>", f"<dc:title>{safe}</dc:title>", text)
    else:
        text = text.replace("</cp:coreProperties>", f"<dc:title>{safe}</dc:title></cp:coreProperties>")
    parts["docProps/core.xml"] = text.encode("utf-8")


def _slide_order(parts: dict) -> list[str]:
    """Slide part names in the order the presentation lists them."""
    rels = parts.get("ppt/_rels/presentation.xml.rels", b"").decode("utf-8")
    presentation = parts.get("ppt/presentation.xml", b"").decode("utf-8")
    ids = re.findall(r'<p:sldId[^>]*r:id="([^"]+)"', presentation)
    targets = dict(re.findall(r'Id="([^"]+)"[^>]*Target="(slides/[^"]+)"', rels))
    names = []
    for rid in ids:
        target = targets.get(rid)
        if target:
            names.append("ppt/" + target)
    return names


def _rels_folder(name: str) -> str:
    """The folder a relationship target is resolved against."""
    if name == "_rels/.rels":
        return ""
    marker = "/_rels/"
    if marker in name:
        return name.rsplit(marker, 1)[0]
    return name.rsplit("/", 1)[0]


def _referenced_parts(parts: dict) -> set[str]:
    """Internal relationship targets that some remaining part still points at."""
    found = set()
    for name, blob in parts.items():
        if not name.endswith(".rels"):
            continue
        folder = _rels_folder(name)
        text = blob.decode("utf-8", "replace")
        for attrs in re.findall(r"<Relationship\b([^>]*)/?>", text):
            if 'TargetMode="External"' in attrs:
                continue
            target = re.search(r'Target="([^"]+)"', attrs)
            if not target:
                continue
            raw = target.group(1)
            found.add(raw.lstrip("/") if raw.startswith("/") else _join(folder, raw))
    return found


def _join(folder: str, target: str) -> str:
    """Resolve a relationship target against the folder of the rels part."""
    parts = [] if not folder else folder.split("/")
    for piece in target.split("/"):
        if piece == "..":
            if parts:
                parts.pop()
        elif piece and piece != ".":
            parts.append(piece)
    return "/".join(parts)
