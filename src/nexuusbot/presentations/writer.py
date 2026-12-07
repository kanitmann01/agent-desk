"""Fill a shell from an outline. Standard library only.

Sample slides are removed with their notes, thumbnail, and any media
nothing else uses. New slides reference the layout placeholders by
index and type, and carry the layout's explicit text ink while leaving
typeface and background to the layout, so a dark layout stays dark and
its art and footer stay put. A title-only layout gets a text box in the
recipe's region.

A bars slide carries a native chart part whose caches hold the outline's
categories and numbers, so the slide is a chart a person can edit, not a
drawing of one. `write_deck(..., charts=False)` is the writer's fallback
for a package or renderer that cannot carry a chart: it draws the 031
rectangles instead, from the same outline values.
"""

from __future__ import annotations

import io
import re
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from nexuusbot.presentations.fit import fit_title
from nexuusbot.presentations.ooxml import (
    CLOSING_TEXT,
    SAMPLE_TEXT,
    _THEME_TYPE,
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
_CHART_TYPE = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
_CHART_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart"
_C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_C = {"c": _C_NS}
_A = {"a": _A_NS}

# The number guard's visible marker. A guarded point's category carries
# it in the chart's data exactly as a table cell or a shape run shows it.
_DATA_NEEDED = "[data needed]"

_LEFTOVER = (SAMPLE_TEXT, "Divider Slide Option")
# XML 1.0 forbids these. A model or a brief can still emit them.
_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def outline_for(brief: str, recipe: dict) -> dict:
    """A fixed deck for one brief and recipe, with no model call.

    The starter keeps its two prose slides per section. A role-rich recipe
    gets one neutral sample per role so every layout can be inspected before
    the caller writes content. Notes name that no source was supplied.
    """
    title = " ".join(brief.split())[:60] or "Untitled"
    rules = [row for row in recipe.get("slides") or [] if isinstance(row, dict)]
    roles = {row.get("role") for row in rules}
    if recipe.get("sections") and roles <= {"title", "section", "content", "closing"}:
        slides = [{"role": "title", "title": title}]
        for section in recipe.get("sections") or []:
            heading = str(section.get("title") or "Section")
            slides.append({"role": "section", "title": heading[:40]})
            for bullet in (
                [title[:110] or heading, "Prepared from the desk."],
                ["What this section covers.", "One idea on the slide."],
            ):
                slides.append({
                    "role": "content", "title": heading[:60], "bullets": bullet,
                    "notes": "Sources: none supplied for this preview.",
                })
        slides.append({"role": "closing"})
        return {"title": title, "slides": slides}
    slides = [_sample_slide(row.get("role"), title, index)
              for index, row in enumerate(rules, start=1)]
    return {"title": title, "slides": slides}


def _sample_slide(role: str, title: str, index: int) -> dict:
    """One neutral body in the role's accepted shape."""
    heading = f"Sample {index}: the point of this slide"
    slide = {"role": role, "title": heading[:60]}
    if role == "title":
        slide.update(title=title, subtitle="A neutral sample deck")
    elif role == "section":
        slide["title"] = f"Sample section {index}"
    elif role in ("content", "bullets"):
        slide["bullets"] = ["The sample states one point.", "The next step stays clear."]
    elif role == "agenda":
        slide["bullets"] = ["Context", "Evidence", "Decision"]
    elif role == "columns":
        slide["columns"] = [
            {"heading": "What works", "bullets": ["Keep the useful part", "Name the owner"]},
            {"heading": "What changes", "bullets": ["Make the trade-off clear", "Agree the next step"]},
        ]
    elif role == "comparison":
        slide["comparison"] = {
            "criteria": ["Cost", "Speed", "Risk"],
            "options": [{"name": "Option A", "values": ["Higher", "Slower", "Lower"]},
                        {"name": "Option B", "values": ["Lower", "Faster", "Higher"]}],
        }
        slide["takeaway"] = "The sample compares the trade-offs."
    elif role == "table":
        slide["table"] = {"header": ["Measure", "Reading"],
                          "rows": [["Context", "Clear"], ["Evidence", "Ready"], ["Decision", "Open"]]}
        slide["takeaway"] = "The sample keeps the detail together."
    elif role == "metrics":
        slide["metrics"] = [{"label": "Context", "value": "data needed"},
                            {"label": "Decision", "value": "data needed"}]
    elif role == "bignum":
        slide["bignum"] = {"value": "data needed", "label": "Sample measure",
                           "sentence": "The sample shows where one figure would sit."}
    elif role == "bars":
        slide["bars"] = {"label": "Sample measure",
                         "values": [{"label": "Earlier", "value": 1},
                                    {"label": "Current", "value": 1},
                                    {"label": "Next", "value": 1}]}
    elif role == "timeline":
        slide["timeline"] = [{"date": "Next", "text": "Agree the decision"},
                             {"date": "Then", "text": "Assign the owners"},
                             {"date": "Finally", "text": "Review the result"}]
    elif role == "matrix":
        slide["matrix"] = {"axes": {"x": "Effort", "y": "Reach"},
                           "items": [{"label": "Quick win", "x": 0.25, "y": 0.75},
                                     {"label": "Main bet", "x": 0.75, "y": 0.75},
                                     {"label": "Later", "x": 0.25, "y": 0.25}]}
    elif role == "pillars":
        slide["pillars"] = [{"heading": name, "bullets": ["Keep the promise", "Name the owner"]}
                            for name in ("Focus", "Evidence", "Follow-through")]
    elif role == "steps":
        slide["steps"] = ["Agree the decision", "Assign the owners", "Review the result"]
    elif role == "quote":
        slide["quote"] = {"quote": "A clear decision is easier to act on.",
                          "attribution": "Sample attribution"}
    elif role == "closing":
        slide["asks"] = ["Agree the decision", "Name the owners"]
    if role not in ("title", "section", "closing"):
        slide["notes"] = "Sources: none supplied for this preview."
    return slide


def write_deck(shell: bytes, recipe: dict, outline: dict, charts: bool = True) -> bytes:
    """A new package: the shell's layouts, plus one slide per outline row.

    `charts` is the writer's chart capability. When true (the default) a
    bars slide carries a native c:chart part whose cache holds the
    outline's categories and values; when false the bars role draws the
    shape exhibit spec 031 shipped. The two paths read back the same
    values, so a package or renderer that cannot carry a chart loses no
    content.
    """
    parts = read_parts(shell)
    _drop_sample_slides(parts)
    spec = {row["role"]: row for row in recipe.get("slides") or [] if isinstance(row, dict)}
    slide_ids = []
    section_number = 0
    chart_count = 0
    content_count = 0
    for index, row in enumerate(outline.get("slides") or [], start=1):
        role = str(row.get("role") or "content")
        if role not in spec:
            raise ValueError("this template has no layout for that slide")
        rule = spec[role]
        layout_name = str(rule.get("layout") or "Content")
        layout_part = _find_layout(parts, layout_name)
        if layout_part is None:
            raise ValueError("this template has no layout for that slide")
        title = _title_for(row, rule, layout_part)
        bullets = [str(item) for item in (row.get("bullets") or []) if str(item).strip()]
        if role not in ("title", "section", "closing"):
            if not title or (role in ("content", "agenda", "bullets") and not bullets):
                raise ValueError("a content slide must include a heading and body")
            content_count += 1
        shapes = _title_shape_for(title, role, layout_part, parts, rule)
        notes = str(row.get("notes") or "")
        chart_rid = ""
        if role in ("content", "agenda", "bullets"):
            if _layout_has_body(layout_part, parts):
                shapes += _body_from_layout(bullets, layout_part, parts)
            else:
                shapes += _body_box(bullets, _region(rule) or [0.9, 1.7, 11.5, 4.6])
        elif role == "table":
            shapes += _table_frame(row, rule) + _takeaway_box(row, rule, 4)
        elif role == "comparison":
            shapes += _comparison_frame(row, rule) + _takeaway_box(row, rule, 4)
        elif role == "columns":
            shapes += _columns_body(row, rule)
        elif role == "metrics":
            shapes += _metrics_body(row, rule)
        elif role == "bignum":
            shapes += _bignum_body(row, rule)
        elif role == "bars" and charts:
            chart_count += 1
            chart_name = f"ppt/charts/chart{chart_count}.xml"
            parts[chart_name] = _chart_part(row, rule)
            _override(parts, f"/{chart_name}", _CHART_TYPE)
            chart_rid = "rId2"  # rId1 is the layout, added first below.
            shapes += _chart_frame(
                3, _slots(rule, "bars").get("region") or [0.9, 1.8, 11.5, 4.5], chart_rid)
        elif role == "bars":
            shapes += _bars_body(row, rule)
        elif role == "timeline":
            shapes += _timeline_body(row, rule)
        elif role == "matrix":
            shapes += _matrix_body(row, rule)
        elif role == "pillars":
            shapes += _pillars_body(row, rule)
        elif role == "steps":
            shapes += _steps_body(row, rule)
        elif role == "quote":
            shapes += _quote_body(row, rule)
        elif role == "section":
            section_number += 1
            shapes += _section_numeral(section_number, rule)
        elif role == "title":
            shapes += _subtitle_box(row, rule)
        elif role == "closing":
            shapes += _asks_box(row, rule)
        slide_name = f"ppt/slides/slide{index}.xml"
        parts[slide_name] = _slide_plain(shapes)
        rels = [("rId1", _LAYOUT_REL, "../" + layout_part.split("ppt/", 1)[1])]
        if chart_rid:
            rels.append((chart_rid, _CHART_REL, f"../charts/chart{chart_count}.xml"))
        if notes:
            _ensure_notes_master(parts)
            notes_name = f"ppt/notesSlides/notesSlide{index}.xml"
            parts[notes_name] = _notes_slide(notes)
            parts[f"ppt/notesSlides/_rels/notesSlide{index}.xml.rels"] = _rels([
                ("rId1", _NOTES_MASTER_REL, "../notesMasters/notesMaster1.xml"),
                ("rId2", _SLIDE_REL, f"../slides/slide{index}.xml"),
            ])
            rels.append((f"rId{len(rels) + 1}", _NOTES_REL,
                         f"../notesSlides/notesSlide{index}.xml"))
            _override(parts, f"/{notes_name}", _NOTES_TYPE)
        parts[f"ppt/slides/_rels/slide{index}.xml.rels"] = _rels(rels)
        _override(parts, f"/{slide_name}", _SLIDE_TYPE)
        slide_ids.append(256 + index)
    if not content_count:
        raise ValueError("a presentation must include at least one content slide")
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
    """Each slide's visible text and its notes, in slide order.

    A native chart's categories and values are visible text too, so they
    follow the slide's own runs in the exhibit's reading order: each
    point's number (when it has one), then its label. A guarded point's
    label already carries "data needed", so the marker is not repeated.
    """
    parts = read_parts(blob)
    order = _slide_order(parts)
    rows = []
    for name in order:
        xml = parts[name].decode("utf-8", "replace")
        texts = re.findall(r"<a:t[^>]*>([^<]*)</a:t>", xml)
        for chart in _chart_rows(parts, name):
            for series in chart["series"]:
                for index, value in enumerate(series["values"]):
                    if isinstance(value, (int, float)):
                        texts.append(_number_text(value))
                    if index < len(chart["categories"]):
                        texts.append(chart["categories"][index])
        notes = ""
        rels_name = name.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
        rels = parts.get(rels_name, b"").decode("utf-8", "replace")
        match = re.search(r'Target="\.\./notesSlides/([^"]+)"', rels)
        if match:
            notes_xml = parts.get(f"ppt/notesSlides/{match.group(1)}", b"").decode("utf-8", "replace")
            notes = " ".join(re.findall(r"<a:t[^>]*>([^<]*)</a:t>", notes_xml))
        rows.append({"texts": texts, "notes": notes})
    return rows


def chart_data(blob: bytes) -> list[dict]:
    """Every native chart in the deck, read from its part's own cache.

    Each row names the slide (1-based), the chart part, its categories
    and one entry per series. The chart carries its numbers, so the
    read-back needs no embedded workbook. A point with no numeric value
    returns the writer's "data needed" marker, and its category carries
    the same marker: the numeric cache holds no false zero, and the gap
    still reads as missing under the axis.
    """
    parts = read_parts(blob)
    charts = []
    for number, slide_name in enumerate(_slide_order(parts), start=1):
        part = _chart_part_for(parts, slide_name)
        rows = _chart_rows(parts, slide_name)
        if part and rows:
            charts.append({"slide": number, "part": part, **rows[0]})
    return charts


def _chart_rows(parts: dict, slide_name: str) -> list[dict]:
    """The slide's chart as one row: its categories and one entry per series."""
    part = _chart_part_for(parts, slide_name)
    if not part:
        return []
    try:
        root = ET.fromstring(parts[part])
    except ET.ParseError:
        return []
    categories: list[str] = []
    series = []
    for node in root.iter(f"{{{_C_NS}}}ser"):
        item = _chart_series(node)
        if item is None:
            continue
        categories = categories or item["categories"]
        series.append({"name": item["name"], "values": item["values"]})
    return [{"categories": categories, "series": series}] if series else []


def _chart_series(node) -> dict | None:
    """A series' name, categories and values from its caches."""
    name = ""
    tx = node.find("c:tx", _C)
    if tx is not None:
        cache = tx.find("c:strRef/c:strCache", _C)
        points = _chart_points(cache) if cache is not None else []
        name = points[0][1] if points else tx.findtext("c:v", "", _C)
    cat_cache = node.find("c:cat/c:strRef/c:strCache", _C)
    if cat_cache is None:
        cat_cache = node.find("c:cat/c:strLit", _C)
    categories = [text for _index, text in sorted(_chart_points(cat_cache))]
    val_cache = node.find("c:val/c:numRef/c:numCache", _C)
    if val_cache is None:
        val_cache = node.find("c:val/c:numLit", _C)
    numbers: dict[int, float] = {}
    for index, text in _chart_points(val_cache):
        try:
            numbers[index] = float(text)
        except ValueError:
            continue
    labels = {}
    for label in node.findall("c:dLbls/c:dLbl", _C):
        index = label.find("c:idx", _C)
        if index is not None:
            labels[int(index.get("val"))] = "".join(
                text.text or "" for text in label.findall(".//a:t", _A))
    count = max([len(categories), max(numbers) + 1 if numbers else 0,
                 max(labels) + 1 if labels else 0])
    values = [numbers[index] if index in numbers
              else labels.get(index) or _DATA_NEEDED
              for index in range(count)]
    if not categories and not values:
        return None
    return {"name": name, "categories": categories, "values": values}


def _chart_points(container) -> list[tuple[int, str]]:
    """A cache's (index, text) points, in index order."""
    if container is None:
        return []
    points = []
    for point in container.findall("c:pt", _C):
        index = point.get("idx")
        if index is not None:
            points.append((int(index), point.findtext("c:v", "", _C)))
    return sorted(points)


def _chart_part_for(parts: dict, slide_name: str) -> str:
    """The chart part a slide's relationships point at, or an empty string."""
    rels_name = slide_name.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
    rels = parts.get(rels_name, b"").decode("utf-8", "replace")
    for attrs in re.findall(r"<Relationship\b([^>]*)/?>", rels):
        if _CHART_REL not in attrs:
            continue
        found = re.search(r'Target="([^"]+)"', attrs)
        if not found:
            continue
        target = found.group(1)
        part = target.lstrip("/") if target.startswith("/") else _join("ppt/slides", target)
        if part in parts:
            return part
    return ""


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


def _title_shape_for(title: str, role: str, layout_part: str, parts: dict, rule: dict) -> str:
    """The title placeholder, fitted to its box so it cannot reach the body."""
    wanted = "ctrTitle" if role in ("title", "closing") else "title"
    found = _placeholder(parts[layout_part], wanted) or _placeholder(parts[layout_part], "title")
    ph = found["ph"] if found else f'<p:ph type="{wanted}"/>'
    xfrm = found["xfrm"] if found else ""
    pt = _resolved_pt(parts, layout_part, ph) if found else None
    fill = found["fill"] if found else None
    inherited = _drawn_pt(pt) if pt is not None else None
    size, lines = _fitted_title(title, found, inherited, layout_part, parts, rule)
    paragraphs = "".join(
        _paragraph(_title_run(line, size, inherited, fill)) for line in (lines or ("",))
    )
    return _ph_shape(2, "Title", xfrm, paragraphs, ph)


def _fitted_title(title: str, found: dict | None, inherited: int | None,
                  layout_part: str, parts: dict, rule: dict) -> tuple[int, tuple[str, ...]]:
    """The title's size and lines, measured against the room it really has."""
    box = _box_from_xfrm(found["xfrm"]) if found and found.get("xfrm") else None
    if box is None:
        return fit_title(title, 11.5, 1.0, max_pt=inherited)
    width, height = _title_room(box, layout_part, parts, rule)
    return fit_title(title, width, height, max_pt=inherited)


def _title_room(box: tuple, layout_part: str, parts: dict, rule: dict) -> tuple[float, float]:
    """The title's width and the height before the body's top edge, in inches.

    The box's own bottom is the first limit; the body placeholder, or the
    recipe's body region, is the second. Whichever comes first wins.
    """
    _x, y, width, height = box
    bottom = y + height
    body = _body_placeholder(parts[layout_part])
    body_box = _box_from_xfrm(body["xfrm"]) if body and body["xfrm"] else None
    if body_box and body_box[1] > y:
        bottom = min(bottom, body_box[1])
    region = _region(rule)
    if region and region[1] > y:
        bottom = min(bottom, float(region[1]))
    return width, max(bottom - y, 0.0)


def _box_from_xfrm(xfrm: str) -> tuple[float, float, float, float] | None:
    """A shape's (x, y, width, height) in inches, or None without a transform."""
    off = re.search(r'<a:off x="(-?\d+)" y="(-?\d+)"', xfrm)
    ext = re.search(r'<a:ext cx="(\d+)" cy="(\d+)"', xfrm)
    if not off or not ext:
        return None
    return tuple(int(value) / 914400 for value in (*off.groups(), *ext.groups()))


def _title_run(text: str, size: int, inherited: int | None, fill: str | None) -> str:
    """A title line at the fitted size.

    When the fit kept the layout's own size the run inherits it, as every
    other run does. Only a shrunk title writes an explicit size.
    """
    if inherited is not None and size >= inherited:
        return _plain_run(text, inherited, fill)
    return _sized_run(text, size, fill)


def _sized_run(text: str, pt: int, fill: str | None) -> str:
    """A run at an explicit size, for text that had to shrink."""
    size = f' sz="{max(int(pt), 14) * 100}"'
    props = (f'<a:rPr lang="en-US"{size} dirty="0">{fill}</a:rPr>'
             if fill else f'<a:rPr lang="en-US"{size} dirty="0"/>')
    return f"<a:r>{props}<a:t>{_xml_text(text)}</a:t></a:r>"


def _body_from_layout(bullets: list[str], layout_part: str, parts: dict) -> str:
    """The body placeholder the layout already defines, filled and not restyled.

    A body is type body, type obj, or an untyped placeholder at idx 1.
    Those are the shapes a Title and Content layout uses.
    """
    found = _body_placeholder(parts[layout_part])
    ph = found["ph"] if found else '<p:ph type="body" idx="1"/>'
    xfrm = found["xfrm"] if found else ""
    pt = _resolved_pt(parts, layout_part, ph) if found else None
    fill = found["fill"] if found else None
    return _ph_shape(3, "Body", xfrm, _bullet_paragraphs(bullets, pt, fill), ph)


def _body_box(bullets: list[str], region: list) -> str:
    """A text box in the recipe region, for a shell with no body placeholder."""
    x, y, w, h = region
    return _shape(
        3, "Body", emu(x), emu(y), emu(w), emu(h),
        _bullet_paragraphs(bullets, None),
    )


def _table_frame(row: dict, rule: dict) -> str:
    """A real table: a graphicFrame whose table carries the header row first.

    The recipe's `slots.table` gives the box (region, in inches) and the
    colours and sizes the template's palette and type scale call for: a
    header row filled with the accent, its text in the background colour,
    and cell text in the text colour, so the cells stay readable on a dark
    layout. Text inherits the theme's fonts; nothing else is restyled.
    """
    body = row.get("table")
    if not isinstance(body, dict):
        raise ValueError("a table slide must carry a table body")
    header = [str(cell) for cell in body.get("header") or []]
    rows = [[str(cell) for cell in item] for item in body.get("rows") or []]
    if not header or not rows:
        raise ValueError("a table slide must carry a header row and data rows")
    slots = (rule.get("slots") or {}).get("table") or {}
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


def _cell_run(text: str, pt: int, ink: str | None, bold: bool,
              font: str | None = None) -> str:
    """A run at an explicit size, since table text inherits no placeholder size."""
    size = f' sz="{max(pt, 12) * 100}"'
    weight = ' b="1"' if bold else ""
    colour = f'<a:solidFill><a:srgbClr val="{ink}"/></a:solidFill>' if ink else ""
    face = f'<a:latin typeface="{escape(font)}"/>' if font else ""
    return (
        f'<a:r><a:rPr lang="en-US"{size}{weight} dirty="0">{colour}{face}</a:rPr>'
        f"<a:t>{_xml_text(text)}</a:t></a:r>"
    )


def _tc_pr(fill: str | None) -> str:
    """A cell's fill, or an empty property element when the row carries none."""
    if not fill:
        return "<a:tcPr/>"
    return f'<a:tcPr><a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr>'


# --- The Executive review's role bodies: text boxes and shape exhibits. ---
# Every box and rectangle sits inside the recipe's region, inside the
# half-inch margin; inks, fills and point sizes come from the rule's
# slots, which the template's palette and type scale fill in
# (see executive_recipe). Exhibits are rectangles, thin rectangles for
# lines, and text: no pictures, no chart objects.

def _line(text: str, pt: int, ink: str | None, font: str | None = None,
          bold: bool = False, align: str | None = None) -> str:
    """One paragraph with an explicit size and ink, optionally centred."""
    ppr = f'<a:pPr algn="{align}"/>' if align else ""
    return f"<a:p>{ppr}{_cell_run(text, pt, ink, bold, font)}</a:p>"


def _text_box(shape_id: int, name: str, box: tuple, paragraphs: str) -> str:
    """An unfilled text box at `box` (inches: x, y, w, h)."""
    x, y, w, h = box
    return _shape(shape_id, name, emu(x), emu(y), emu(w), emu(h), paragraphs)


def _rect(shape_id: int, name: str, box: tuple, fill: str | None) -> str:
    """A filled rectangle: a bar, a rule, a tick. A line is a thin rectangle."""
    x, y, w, h = box
    return (
        "<p:sp><p:nvSpPr>"
        f'<p:cNvPr id="{shape_id}" name="{escape(name)}"/>'
        "<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>"
        f'<a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'
        "</p:spPr></p:sp>"
    )


def _number_text(value) -> str:
    """A number the way the slide shows it: whole numbers lose the .0."""
    try:
        number = float(str(value))
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() else str(number)


def _slots(rule: dict, key: str) -> dict:
    """One role's slots from the recipe rule."""
    return (rule.get("slots") or {}).get(key) or {}


def _takeaway_box(row: dict, rule: dict, shape_id: int) -> str:
    """The line under a table that states what the table says."""
    text = str(row.get("takeaway") or "").strip()
    slots = _slots(rule, "takeaway")
    if not text or "ink" not in slots:
        return ""
    return _text_box(shape_id, "Takeaway",
                     slots.get("region") or [0.9, 6.45, 11.5, 0.45],
                     _line(text, int(slots.get("pt") or 16), slots.get("ink")))


def _subtitle_box(row: dict, rule: dict) -> str:
    """The title slide's subtitle, under the title, in the muted ink."""
    text = str(row.get("subtitle") or "").strip()
    slots = _slots(rule, "subtitle")
    if not text or "ink" not in slots:
        return ""
    return _text_box(3, "Subtitle", slots.get("region") or [0.7, 3.6, 11.9, 0.8],
                     _line(text, int(slots.get("pt") or 16), slots.get("ink")))


def _asks_box(row: dict, rule: dict) -> str:
    """The closing slide's asks, under the closing line."""
    asks = [str(item).strip() for item in (row.get("asks") or []) if str(item).strip()]
    slots = _slots(rule, "asks")
    if not asks or "ink" not in slots:
        return ""
    paragraphs = "".join(_line(ask, int(slots.get("pt") or 16), slots.get("ink"))
                         for ask in asks)
    return _text_box(3, "Asks", slots.get("region") or [2.9, 4.2, 7.5, 1.6], paragraphs)


def _columns_body(row: dict, rule: dict) -> str:
    """Two or three columns, each a heading over its bulleted points."""
    body = row.get("columns")
    if not isinstance(body, list) or not body:
        raise ValueError("a columns slide must carry a columns body")
    slots = _slots(rule, "columns")
    x, y, w, h = slots.get("region") or [0.9, 1.9, 11.5, 4.4]
    heading_pt = int(slots.get("headingPt") or 16)
    point_pt = int(slots.get("pointPt") or 16)
    count = len(body)
    gap = 0.4
    slot = (w - gap * (count - 1)) / count
    shapes = []
    for index, column in enumerate(body):
        x0 = x + (slot + gap) * index
        paragraphs = _line(str(column.get("heading") or ""), heading_pt,
                           slots.get("headingInk"), bold=True)
        for point in column.get("bullets") or []:
            paragraphs += ('<a:p><a:pPr marL="342900" indent="-285750">'
                           '<a:buChar char="•"/></a:pPr>'
                           + _cell_run(str(point), point_pt, slots.get("pointInk"), False)
                           + "</a:p>")
        shapes.append(_text_box(4 + index, f"Column {index + 1}", (x0, y, slot, h),
                                paragraphs))
    if slots.get("rules"):
        for index in range(1, count):
            rule_x = x + (slot + gap) * index - gap / 2 - 0.008
            shapes.append(_rect(20 + index, f"Column rule {index}",
                                (rule_x, y, 0.016, min(h, 3.4)), slots.get("ruleFill")))
    return "".join(shapes)


def _metrics_body(row: dict, rule: dict) -> str:
    """A strip of key figures: the value large in the figures face, over its label."""
    body = row.get("metrics")
    if not isinstance(body, list) or not body:
        raise ValueError("a metrics slide must carry a metrics body")
    slots = _slots(rule, "metrics")
    x, y, w, _h = slots.get("region") or [0.9, 2.3, 11.5, 3.2]
    value_pt = int(slots.get("valuePt") or 28)
    label_pt = int(slots.get("labelPt") or 16)
    change_pt = int(slots.get("changePt") or 14)
    font = slots.get("font")
    slot = w / len(body)
    shapes = []
    for index, figure in enumerate(body):
        x0 = x + slot * index + 0.15
        box_w = slot - 0.3
        value = " ".join(str(part).strip() for part in (figure.get("value"), figure.get("unit"))
                         if str(part or "").strip())
        shapes.append(_text_box(4 + index * 3, f"Value {index + 1}", (x0, y, box_w, 0.62),
                                _line(value, value_pt, slots.get("valueInk"), font=font)))
        shapes.append(_text_box(5 + index * 3, f"Label {index + 1}",
                                (x0, y + 0.7, box_w, 0.42),
                                _line(str(figure.get("label") or ""), label_pt,
                                      slots.get("labelInk"))))
        change = str(figure.get("change") or "").strip()
        if change:
            shapes.append(_text_box(6 + index * 3, f"Change {index + 1}",
                                    (x0, y + 1.18, box_w, 0.36),
                                    _line(change, change_pt, slots.get("changeInk"))))
    return "".join(shapes)


def _bignum_body(row: dict, rule: dict) -> str:
    """One figure, largest type on the slide, over its label and its sentence."""
    body = row.get("bignum")
    if not isinstance(body, dict):
        raise ValueError("a bignum slide must carry a bignum body")
    slots = _slots(rule, "bignum")
    x, y, w, _h = slots.get("region") or [0.9, 1.8, 11.5, 3.9]
    font = slots.get("font")
    value = " ".join(str(part).strip() for part in (body.get("value"), body.get("unit"))
                     if str(part or "").strip())
    sentence_w = 9.0
    return "".join([
        _text_box(4, "Value", (x, y, w, 1.3),
                  _line(value, int(slots.get("valuePt") or 72), slots.get("valueInk"),
                        font=font, align="ctr")),
        _text_box(5, "Label", (x, y + 1.4, w, 0.45),
                  _line(str(body.get("label") or ""), int(slots.get("labelPt") or 16),
                        slots.get("labelInk"), align="ctr")),
        _text_box(6, "Sentence", (x + (w - sentence_w) / 2, y + 2.35, sentence_w, 1.1),
                  _line(str(body.get("sentence") or ""), int(slots.get("sentencePt") or 16),
                        slots.get("sentenceInk"), align="ctr")),
    ])


def _bars_body(row: dict, rule: dict) -> str:
    """The 031 shape exhibit: one rectangle per value on a baseline.

    This is the chartless fallback `write_deck(..., charts=False)` draws.
    Numbers sit over the bars and labels under the baseline.
    """
    labels, numbers = _bar_points(row)
    slots = _slots(rule, "bars")
    x, y, w, h = slots.get("region") or [0.9, 1.8, 11.5, 4.5]
    value_pt = int(slots.get("valuePt") or 12)
    label_pt = int(slots.get("labelPt") or 12)
    font = slots.get("font")
    label_h = 0.34
    value_h = 0.28
    baseline = y + h - label_h - 0.08
    usable = (baseline - y) - value_h - 0.08
    biggest = max(number or 0.0 for number in numbers) or 1.0
    slot = w / len(labels)
    bar_w = min(1.1, slot * 0.55)
    shapes = [_rect(3, "Baseline", (x, baseline, w, 0.016), slots.get("axisFill"))]
    for index, label in enumerate(labels):
        number = numbers[index]
        height = max((number or 0.0) / biggest * usable, 0.05)
        bx = x + slot * index + (slot - bar_w) / 2
        shapes.append(_rect(4 + index, f"Bar {index + 1}",
                            (bx, baseline - height, bar_w, height), slots.get("barFill")))
        shapes.append(_text_box(40 + index, f"Bar value {index + 1}",
                                (x + slot * index, baseline - height - value_h - 0.04,
                                 slot, value_h),
                                _line(_DATA_NEEDED if number is None else _number_text(number),
                                      value_pt, slots.get("valueInk"), font=font, align="ctr")))
        shapes.append(_text_box(60 + index, f"Bar label {index + 1}",
                                (x + slot * index, baseline + 0.1, slot, label_h),
                                _line(label, label_pt, slots.get("labelInk"), align="ctr")))
    return "".join(shapes)


def _bar_points(row: dict) -> tuple[list[str], list[float | None]]:
    """The bars body as labels and numbers; a guarded value is None."""
    body = row.get("bars")
    if not isinstance(body, dict) or not body.get("values"):
        raise ValueError("a bars slide must carry a bars body")
    labels = []
    numbers: list[float | None] = []
    for item in body["values"]:
        labels.append(str(item.get("label") or ""))
        if str(item.get("value") or "").strip() == _DATA_NEEDED:
            numbers.append(None)
            continue
        try:
            numbers.append(float(item.get("value")))
        except (TypeError, ValueError):
            raise ValueError("a bar value must be a number")
    return labels, numbers


def _chart_part(row: dict, rule: dict) -> bytes:
    """One native bar chart: categories, one series, its cached numbers.

    The cache is the chart's data: no embedded workbook is written, so
    the part is small and every reader draws from the same numbers. A
    guarded value has no numeric point (the bar is a gap, never a false
    zero) and its category carries the "data needed" marker, which both
    PowerPoint and LibreOffice render under the axis; a custom data
    label on a blank point is ignored by both, so the category is where
    the marker stays visible and editable.
    """
    labels, numbers = _bar_points(row)
    body = row["bars"]
    slots = _slots(rule, "bars")
    bar = slots.get("barFill") or "5C6B73"
    axis = slots.get("axisFill") or "5C6B73"
    value_ink = slots.get("valueInk") or "1C1C1F"
    label_ink = slots.get("labelInk") or "1C1C1F"
    font = slots.get("font")
    value_pt = int(slots.get("valuePt") or 12)
    label_pt = int(slots.get("labelPt") or 12)
    categories = [label if number is not None else f"{label} {_DATA_NEEDED}".strip()
                  for label, number in zip(labels, numbers)]
    cat_points = "".join(
        f'<c:pt idx="{index}"><c:v>{_xml_text(label)}</c:v></c:pt>'
        for index, label in enumerate(categories))
    val_points = "".join(
        f'<c:pt idx="{index}"><c:v>{_number_text(number)}</c:v></c:pt>'
        for index, number in enumerate(numbers) if number is not None)
    return _xml(
        f'<c:chartSpace xmlns:c="{_C_NS}" xmlns:a="{_A_NS}">'
        '<c:date1904 val="0"/><c:lang val="en-US"/><c:roundedCorners val="0"/>'
        '<c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>'
        '<c:barChart><c:barDir val="col"/><c:grouping val="clustered"/>'
        '<c:varyColors val="0"/><c:ser><c:idx val="0"/><c:order val="0"/>'
        '<c:tx><c:strRef><c:f>Sheet1!$B$1</c:f><c:strCache>'
        f'<c:ptCount val="1"/><c:pt idx="0"><c:v>{_xml_text(str(body["label"]))}</c:v></c:pt>'
        "</c:strCache></c:strRef></c:tx>"
        f'<c:spPr><a:solidFill><a:srgbClr val="{bar}"/></a:solidFill>'
        "<a:ln><a:noFill/></a:ln></c:spPr>"
        '<c:invertIfNegative val="0"/><c:dLbls>'
        '<c:numFmt formatCode="General" sourceLinked="0"/>'
        + _chart_tx_pr(value_pt, value_ink, font)
        + '<c:dLblPos val="outEnd"/><c:showLegendKey val="0"/>'
        '<c:showVal val="1"/><c:showCatName val="0"/><c:showSerName val="0"/>'
        '<c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbls>'
        "<c:cat><c:strRef><c:f>Sheet1!$A$2:$A$" + str(len(labels) + 1) + "</c:f>"
        f'<c:strCache><c:ptCount val="{len(labels)}"/>{cat_points}</c:strCache>'
        "</c:strRef></c:cat>"
        "<c:val><c:numRef><c:f>Sheet1!$B$2:$B$" + str(len(labels) + 1) + "</c:f>"
        '<c:numCache><c:formatCode>General</c:formatCode>'
        f'<c:ptCount val="{len(labels)}"/>{val_points}</c:numCache>'
        "</c:numRef></c:val></c:ser>"
        '<c:gapWidth val="82"/>'
        '<c:axId val="111111111"/><c:axId val="222222222"/></c:barChart>'
        "<c:catAx><c:axId val=\"111111111\"/><c:scaling>"
        '<c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
        '<c:axPos val="b"/><c:numFmt formatCode="General" sourceLinked="1"/>'
        '<c:majorTickMark val="none"/><c:minorTickMark val="none"/>'
        '<c:tickLblPos val="nextTo"/>'
        f'<c:spPr><a:ln w="9525"><a:solidFill><a:srgbClr val="{axis}"/>'
        "</a:solidFill></a:ln></c:spPr>"
        + _chart_tx_pr(label_pt, label_ink, font)
        + '<c:crossAx val="222222222"/><c:crosses val="autoZero"/>'
        '<c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/>'
        '<c:noMultiLvlLbl val="0"/></c:catAx>'
        '<c:valAx><c:axId val="222222222"/><c:scaling>'
        '<c:orientation val="minMax"/></c:scaling><c:delete val="1"/>'
        '<c:axPos val="l"/><c:majorTickMark val="none"/>'
        '<c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>'
        '<c:crossAx val="111111111"/><c:crosses val="autoZero"/></c:valAx>'
        '</c:plotArea><c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/>'
        "</c:chart></c:chartSpace>"
    )


def _chart_tx_pr(pt: int, ink: str, font: str | None) -> str:
    """Chart text properties: the recipe's point size, ink and face."""
    face = f'<a:latin typeface="{escape(font)}"/>' if font else ""
    return (
        "<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr>"
        f'<a:defRPr sz="{pt * 100}"><a:solidFill><a:srgbClr val="{ink}"/></a:solidFill>'
        f'{face}</a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
    )


def _chart_frame(shape_id: int, box: tuple, rid: str) -> str:
    """The slide's graphicFrame: a native chart at the exhibit's region."""
    x, y, w, h = box
    return (
        "<p:graphicFrame><p:nvGraphicFramePr>"
        f'<p:cNvPr id="{shape_id}" name="Chart"/>'
        '<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr>'
        "<p:nvPr/></p:nvGraphicFramePr>"
        f'<p:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/>'
        f'<a:ext cx="{emu(w)}" cy="{emu(h)}"/></p:xfrm>'
        '<a:graphic><a:graphicData '
        'uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
        f'<c:chart xmlns:c="{_C_NS}" r:id="{rid}"/>'
        "</a:graphicData></a:graphic></p:graphicFrame>"
    )


def _timeline_body(row: dict, rule: dict) -> str:
    """A roadmap that reads left to right: one line, a tick, a date and a line per milestone."""
    body = row.get("timeline")
    if not isinstance(body, list) or not body:
        raise ValueError("a timeline slide must carry a timeline body")
    slots = _slots(rule, "timeline")
    x, y, w, h = slots.get("region") or [0.9, 2.4, 11.5, 3.2]
    date_pt = int(slots.get("datePt") or 14)
    text_pt = int(slots.get("textPt") or 14)
    font = slots.get("font")
    middle = y + h / 2
    slot = w / len(body)
    shapes = [_rect(3, "Timeline", (x, middle - 0.01, w, 0.02), slots.get("lineFill"))]
    for index, milestone in enumerate(body):
        centre = x + slot * (index + 0.5)
        shapes.append(_rect(4 + index, f"Tick {index + 1}",
                            (centre - 0.015, middle - 0.09, 0.03, 0.18),
                            slots.get("tickFill")))
        shapes.append(_text_box(40 + index, f"Date {index + 1}",
                                (x + slot * index, middle - 0.52, slot, 0.36),
                                _line(str(milestone.get("date") or ""), date_pt,
                                      slots.get("dateInk"), font=font, align="ctr")))
        shapes.append(_text_box(60 + index, f"Milestone {index + 1}",
                                (x + slot * index, middle + 0.16, slot, 1.3),
                                _line(str(milestone.get("text") or ""), text_pt,
                                      slots.get("textInk"), align="ctr")))
    return "".join(shapes)


def _matrix_body(row: dict, rule: dict) -> str:
    """A 2x2 matrix: two named axes, items placed as dots with their labels."""
    body = row.get("matrix")
    if not isinstance(body, dict) or not body.get("items"):
        raise ValueError("a matrix slide must carry a matrix body")
    items = body["items"]
    axes = body.get("axes") or {}
    slots = _slots(rule, "matrix")
    x, y, w, h = slots.get("region") or [1.6, 1.8, 10.2, 4.2]
    axis_pt = int(slots.get("axisPt") or 16)
    item_pt = int(slots.get("itemPt") or 14)
    middle_x = x + w / 2
    middle_y = y + h / 2
    shapes = [] if slots.get("axes_on_layout") else [
        _rect(3, "Axis y", (middle_x - 0.008, y, 0.016, h), slots.get("axisFill")),
        _rect(4, "Axis x", (x, middle_y - 0.008, w, 0.016), slots.get("axisFill")),
        _text_box(5, "Axis x name", (x + w - 2.4, middle_y + 0.14, 2.4, 0.36),
                  _line(str(axes.get("x") or ""), axis_pt, slots.get("axisInk"), align="r")),
        _text_box(6, "Axis y name", (x + 0.12, y + 0.08, 2.4, 0.36),
                  _line(str(axes.get("y") or ""), axis_pt, slots.get("axisInk"))),
    ]
    for index, item in enumerate(items):
        try:
            across = min(max(float(item.get("x")), 0.0), 1.0)
            up = min(max(float(item.get("y")), 0.0), 1.0)
        except (TypeError, ValueError):
            raise ValueError("a matrix position must be two numbers")
        px = x + across * w
        py = y + (1 - up) * h
        dx = min(max(px - 0.07, x), x + w - 0.14)
        dy = min(max(py - 0.07, y), y + h - 0.14)
        shapes.append(_rect(10 + index, f"Dot {index + 1}",
                            (dx, dy, 0.14, 0.14), slots.get("dotFill")))
        label_x = min(max(px - 1.0, 0.55), 10.8)
        shapes.append(_text_box(30 + index, f"Item {index + 1}",
                                (label_x, py + 0.12, 2.0, 0.34),
                                _line(str(item.get("label") or ""), item_pt,
                                      slots.get("itemInk"), align="ctr")))
    return "".join(shapes)


def _pillars_body(row: dict, rule: dict) -> str:
    """Three or four pillars: a band, a heading, and its lines under each."""
    body = row.get("pillars")
    if not isinstance(body, list) or not body:
        raise ValueError("a pillars slide must carry a pillars body")
    slots = _slots(rule, "pillars")
    x, y, w, h = slots.get("region") or [0.9, 1.9, 11.5, 4.4]
    heading_pt = int(slots.get("headingPt") or 16)
    line_pt = int(slots.get("linePt") or 16)
    count = len(body)
    gap = 0.4
    slot = (w - gap * (count - 1)) / count
    shapes = []
    for index, pillar in enumerate(body):
        x0 = x + (slot + gap) * index
        paragraphs = _line(str(pillar.get("heading") or ""), heading_pt,
                           slots.get("headingInk"), bold=True)
        for text in pillar.get("bullets") or []:
            paragraphs += _line(str(text), line_pt, slots.get("lineInk"))
        if slots.get("rules"):
            shapes.append(_text_box(4 + index * 2, f"Pillar {index + 1}",
                                    (x0, y, slot, h), paragraphs))
        else:
            shapes.append(_rect(4 + index * 2, f"Pillar band {index + 1}",
                                (x0, y, slot, 0.12), slots.get("bandFill")))
            shapes.append(_text_box(5 + index * 2, f"Pillar {index + 1}",
                                    (x0, y + 0.28, slot, h - 0.34), paragraphs))
    if slots.get("rules"):
        for index in range(1, count):
            rule_x = x + (slot + gap) * index - gap / 2 - 0.008
            shapes.append(_rect(20 + index, f"Pillar rule {index}",
                                (rule_x, y, 0.016, min(h, 3.4)), slots.get("ruleFill")))
    return "".join(shapes)


def _steps_body(row: dict, rule: dict) -> str:
    """A chain of steps that reads left to right, its order visible."""
    steps = row.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("a steps slide must carry a steps body")
    slots = _slots(rule, "steps")
    x, y, w, _h = slots.get("region") or [0.7, 2.15, 11.93, 4.3]
    number_pt = int(slots.get("numberPt") or 12)
    text_pt = int(slots.get("textPt") or 16)
    slot = w / len(steps)
    line_y = y + 1.0
    shapes = [_rect(3, "Steps line", (x, line_y, w, 0.016), slots.get("lineFill"))]
    for index, step in enumerate(steps):
        centre = x + slot * (index + 0.5)
        shapes.append(_rect(4 + index, f"Step {index + 1} marker",
                            (centre - 0.1, line_y - 0.093, 0.2, 0.2), slots.get("markerFill")))
        shapes.append(_text_box(40 + index, f"Step {index + 1} number",
                                (x + slot * index, line_y - 0.52, slot, 0.3),
                                _line(str(index + 1), number_pt, slots.get("numberInk"), align="ctr")))
        shapes.append(_text_box(60 + index, f"Step {index + 1} text",
                                (x + slot * index, line_y + 0.28, slot, 1.1),
                                _line(str(step), text_pt, slots.get("textInk"), align="ctr")))
    return "".join(shapes)


def _section_numeral(number: int, rule: dict) -> str:
    """The divider's oversized section number, when the rule names its box.

    The numeral is the section's order in the deck, zero padded, drawn
    where the template's `slots.num` puts it (the Minimal template's
    character: one oversized number on a divider). A template that
    carries no number box draws none.
    """
    slots = _slots(rule, "num")
    if "region" not in slots or "ink" not in slots:
        return ""
    x, y, w, h = slots["region"]
    return _text_box(4, "Section number", (x, y, w, h),
                     _line(f"{number:02d}", int(slots.get("pt") or 96),
                           slots["ink"], font=slots.get("font"), align="ctr"))


def _quote_body(row: dict, rule: dict) -> str:
    """A quote and its attribution.

    The quote stands large in the face the rule names (the Minimal
    template draws it in its display face); the attribution sits under
    it, in the accent ink, the slide's one accent element.
    """
    body = row.get("quote")
    if not isinstance(body, dict) or not str(body.get("quote") or "").strip():
        raise ValueError("a quote slide must carry a quote")
    slots = _slots(rule, "quote")
    x, y, w, h = slots.get("region") or [1.7, 2.0, 9.9, 2.9]
    ax, ay, aw, ah = slots.get("attrRegion") or [1.7, 5.2, 9.9, 0.5]
    return "".join([
        _text_box(4, "Quote text", (x, y, w, h),
                  _line(str(body.get("quote")), int(slots.get("pt") or 32),
                        slots.get("ink"), font=slots.get("font"))),
        _text_box(5, "Attribution", (ax, ay, aw, ah),
                  _line(str(body.get("attribution") or ""), int(slots.get("attrPt") or 16),
                        slots.get("attrInk"), align="r")),
    ])


def _comparison_frame(row: dict, rule: dict) -> str:
    """A comparison grid drawn as a table: options as columns, criteria as rows."""
    body = row.get("comparison")
    if not isinstance(body, dict):
        raise ValueError("a comparison slide must carry a comparison body")
    criteria = [str(item) for item in body.get("criteria") or []]
    options = body.get("options") or []
    if not criteria or not options:
        raise ValueError("a comparison slide must carry criteria and options")
    grid = {
        "header": ["Criterion", *[str(option.get("name") or "") for option in options]],
        "rows": [[criterion, *[str((option.get("values") or [])[position])
                              for option in options]]
                 for position, criterion in enumerate(criteria)],
    }
    return _table_frame({"table": grid}, rule)


def _bullet_paragraphs(bullets: list[str], pt: int | None = None,
                       fill: str | None = None) -> str:
    """One bulleted paragraph per line, using the layout's explicit ink.

    `pt` is the inherited size. It is written only when that size is under 14.
    """
    if not bullets:
        return _paragraph(_plain_run("", pt, fill))
    rows = []
    for bullet in bullets:
        rows.append(
            '<a:p><a:pPr marL="342900" indent="-285750"><a:buChar char="•"/></a:pPr>'
            + _plain_run(bullet, pt, fill) + "</a:p>"
        )
    return "".join(rows)


def _plain_run(text: str, pt: int | None = None, fill: str | None = None) -> str:
    """A run with the layout's explicit ink when it supplies one.

    The size stays off when the inherited size is at least 14 pt, so a
    master that says 44 or 32 keeps that size. A smaller size, or no
    size at all, is raised to 14 pt.
    """
    size = ""
    if pt is None or int(pt) < 14:
        size = ' sz="1400"'
    props = (f'<a:rPr lang="en-US"{size} dirty="0">{fill}</a:rPr>'
             if fill else f'<a:rPr lang="en-US"{size} dirty="0"/>')
    return f"<a:r>{props}<a:t>{_xml_text(text)}</a:t></a:r>"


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
    """Each placeholder shape: its ph element, transform, size and explicit ink."""
    text = layout_xml.decode("utf-8", "replace")
    found = []
    for match in re.finditer(r"<p:sp>.*?</p:sp>", text):
        block = match.group(0)
        ph = re.search(r"<p:ph\b[^>]*/>", block)
        if not ph:
            continue
        xfrm = re.search(r"<a:xfrm>.*?</a:xfrm>", block)
        text_body = block.partition("<p:txBody>")[2]
        fill = re.search(r"<a:solidFill>.*?</a:solidFill>", text_body)
        found.append({
            "ph": ph.group(0),
            "xfrm": xfrm.group(0) if xfrm else "",
            "pt": _declared_pt(block),
            "fill": fill.group(0) if fill else "",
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


def splice_slide(blob: bytes, written: bytes) -> bytes:
    """Keep a delivered deck's slides when one missing slide is filled in.

    `written` is the same deck written again with one previously missing
    slide now present. The delivered package is the base: every existing
    slide, note, layout, master and theme keeps its part name and bytes,
    and only the added slide (with its notes and chart) and the
    presentation's own index are new parts. Any other shape - a
    replacement, a reordered deck, two differences - returns `written`
    unchanged, so the caller always has a valid package.
    """
    old = read_parts(blob)
    new = read_parts(written)
    old_order = _slide_order(old)
    new_order = _slide_order(new)
    position = _one_insertion(
        [old[name] for name in old_order], [new[name] for name in new_order])
    if position is None:
        return written
    source = new_order[position]
    rels = new.get(_rels_for(source), b"").decode("utf-8")
    for target in re.findall(r'Target="(\.\./slideLayouts/[^"]+)"', rels):
        if "ppt/" + target[3:] not in old:
            # A different shell: the added slide would point at a layout
            # the delivered package does not carry. Keep the full write.
            return written
    number = _next_number(old, "ppt/slides/slide", ".xml")
    slide_name = f"ppt/slides/slide{number}.xml"
    old[slide_name] = new[source]
    if _copy_slide_rels(old, new, source, slide_name):
        _ensure_notes_master(old)
    _add_slide_to_presentation(old, slide_name, position)
    _override(old, "/" + slide_name, _SLIDE_TYPE)
    return pack_zip(old)


def _one_insertion(old_rows: list[bytes], new_rows: list[bytes]) -> int | None:
    """Where one row was inserted into a sequence, or None for any other change.

    Removing exactly one row from `new_rows` must give `old_rows` back. The
    first such position wins; identical neighbouring rows make more than
    one answer possible, and every answer keeps the same bytes in order.
    """
    if len(new_rows) != len(old_rows) + 1:
        return None
    for position in range(len(new_rows)):
        if new_rows[:position] + new_rows[position + 1:] == old_rows:
            return position
    return None


def _next_number(parts: dict, stem: str, suffix: str) -> int:
    """The lowest free number for parts named `{stem}{n}{suffix}`."""
    pattern = re.compile(re.escape(stem) + r"(\d+)" + re.escape(suffix))
    used = [int(match.group(1)) for name in parts if (match := pattern.fullmatch(name))]
    return max(used or [0]) + 1


def _rels_for(name: str) -> str:
    """The relationship part that belongs beside one part."""
    folder, base = name.rsplit("/", 1)
    return f"{folder}/_rels/{base}.rels"


def _copy_slide_rels(old: dict, new: dict, source: str, slide_name: str) -> bool:
    """Copy a slide's relationships, taking its notes and chart along.

    A relationship to the layout stays as it is: both packages come from
    the same shell. Notes and charts are copied under fresh names and the
    targets are rewritten to them. Returns true when a notes slide was
    copied, so the caller can make sure a notes master exists.
    """
    rels_name = _rels_for(source)
    rels = new.get(rels_name, b"").decode("utf-8")
    took_notes = False

    def rewrite(match: re.Match) -> str:
        nonlocal took_notes
        start, target, end = match.groups()
        if target.startswith("../notesSlides/"):
            source_notes = "ppt/" + target[3:]
            notes_name = ("ppt/notesSlides/notesSlide"
                          f"{_next_number(old, 'ppt/notesSlides/notesSlide', '.xml')}.xml")
            old[notes_name] = new[source_notes]
            notes_rels = new.get(_rels_for(source_notes), b"").decode("utf-8")
            notes_rels = re.sub(
                r'(Target="\.\./slides/)slide\d+\.xml(")',
                rf"\g<1>{slide_name.rsplit('/', 1)[1]}\g<2>", notes_rels)
            old[_rels_for(notes_name)] = notes_rels.encode("utf-8")
            _override(old, "/" + notes_name, _NOTES_TYPE)
            took_notes = True
            return start + "../notesSlides/" + notes_name.rsplit("/", 1)[1] + end
        if target.startswith("../charts/"):
            source_chart = "ppt/" + target[3:]
            chart_name = f"ppt/charts/chart{_next_number(old, 'ppt/charts/chart', '.xml')}.xml"
            old[chart_name] = new[source_chart]
            _override(old, "/" + chart_name, _CHART_TYPE)
            return start + "../charts/" + chart_name.rsplit("/", 1)[1] + end
        return match.group(0)

    rels = re.sub(r'(Target=")([^"]+)(")', rewrite, rels)
    old[_rels_for(slide_name)] = rels.encode("utf-8")
    return took_notes


def _add_slide_to_presentation(parts: dict, slide_name: str, position: int) -> None:
    """Insert one slide's sldId at `position` (1-based), with its relationship."""
    rels_name = "ppt/_rels/presentation.xml.rels"
    rels = parts[rels_name].decode("utf-8")
    used = [int(number) for number in re.findall(r'Id="rId(\d+)"', rels)]
    rid = f"rId{max(used or [0]) + 1}"
    target = slide_name.split("ppt/", 1)[1]
    rels = rels.replace(
        "</Relationships>",
        f'<Relationship Id="{rid}" Type="{_SLIDE_REL}" Target="{target}"/></Relationships>',
    )
    parts[rels_name] = rels.encode("utf-8")
    presentation = parts["ppt/presentation.xml"].decode("utf-8")
    ids = [int(number) for number in re.findall(r'<p:sldId id="(\d+)"', presentation)]
    entry = f'<p:sldId id="{max(ids or [255]) + 1}" r:id="{rid}"/>'
    match = re.search(r"(<p:sldIdLst>)(.*?)(</p:sldIdLst>)", presentation, re.DOTALL)
    if match is None:
        presentation = presentation.replace(
            "</p:sldMasterIdLst>", f"</p:sldMasterIdLst><p:sldIdLst>{entry}</p:sldIdLst>")
    else:
        entries = re.findall(r"<p:sldId [^>]*/>", match.group(2))
        entries.insert(max(position - 1, 0), entry)
        presentation = (
            presentation[:match.start()] + match.group(1)
            + "".join(entries) + match.group(3) + presentation[match.end():]
        )
    if "ppt/notesMasters/notesMaster1.xml" in parts and "<p:notesMasterIdLst>" not in presentation:
        notes_rid = _notes_master_rid(parts)
        if notes_rid:
            presentation = presentation.replace(
                "</p:sldMasterIdLst>",
                '</p:sldMasterIdLst><p:notesMasterIdLst>'
                f'<p:notesMasterId id="2147483648" r:id="{notes_rid}"/>'
                "</p:notesMasterIdLst>",
            )
    parts["ppt/presentation.xml"] = presentation.encode("utf-8")


def _notes_master_rid(parts: dict) -> str:
    """The presentation relationship id that names the notes master."""
    rels = parts.get("ppt/_rels/presentation.xml.rels", b"").decode("utf-8")
    for attrs in re.findall(r"<Relationship\b([^>]*)/?>", rels):
        if "notesMaster" in attrs:
            found = re.search(r'Id="([^"]+)"', attrs)
            if found:
                return found.group(1)
    return ""
