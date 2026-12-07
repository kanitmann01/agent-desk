"""Minimal .pptx shells, built with the standard library from layout tables.

Every shell comes from `build_shell_from_table`: a layout table (the boxes
of each role, in inches, with the type each box draws) and a template (its
palette, theme slots, fonts, mark and footer). `build_shell` is the starter
committed in the registry, byte for byte what main ships; `build_executive_shell`
is the Executive review template's fourteen layouts, one per slide role;
`build_minimal_shell` is the Minimal template's fourteen: large type and
white space for a talk, a statement cover, an oversized divider number, a
figure that fills a slide, a quote. Dark and light differ only by colour.
Nothing here is a brand palette.
"""

from __future__ import annotations

import io
import zipfile
from xml.sax.saxutils import escape

EMU = 914400
SLIDE_CX = 12192000
SLIDE_CY = 6858000

LAYOUT_TITLE = "Title Slide"
LAYOUT_DIVIDER = "Divider"
LAYOUT_CONTENT = "Content"
LAYOUT_CLOSING = "Closing"
SAMPLE_TEXT = "Title goes here"
CLOSING_TEXT = "Thank you"

# The narrative every role-rich shipped recipe plans against. Keeping the
# starter's section ids lets the existing planner and mock use one contract.
DEFAULT_SECTIONS = (
    {"id": "context", "title": "Context"},
    {"id": "findings", "title": "Findings"},
    {"id": "next", "title": "What we do next"},
)

# Neutral greys. Not taken from any company template.
_DARK_BG = "1C1C1F"
_LIGHT_BG = "F7F7F5"
_DARK_INK = "F4F4F2"
_LIGHT_INK = "1C1C1F"
_MARK = "5C6B73"

_SLIDE_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
_LAYOUT_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"
_MASTER_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"
_THEME_TYPE = "application/vnd.openxmlformats-officedocument.theme+xml"
_PRES_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"

_REL_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
_REL_CORE = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
_REL_APP = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties"
_REL_MASTER = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster"
_REL_LAYOUT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout"
_REL_SLIDE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"
_REL_THEME = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme"


def emu(inches: float) -> int:
    """English Metric Units for one length in inches."""
    return int(round(inches * EMU))


def pack_zip(parts: dict[str, bytes]) -> bytes:
    """Zip parts with a fixed timestamp so the same tree is the same file."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name in sorted(parts):
            info = zipfile.ZipInfo(filename=name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            archive.writestr(info, parts[name])
    return buf.getvalue()


def read_parts(blob: bytes) -> dict[str, bytes]:
    """Every part in a package, keyed by its zip name."""
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _xml(body: str) -> bytes:
    """One XML part, with the declaration Office expects."""
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + body
    ).encode("utf-8")


def _rels(pairs: list[tuple[str, str, str]]) -> bytes:
    """A relationships part. Each triple is id, type, target."""
    rows = "".join(
        f'<Relationship Id="{rid}" Type="{rtype}" Target="{target}"/>'
        for rid, rtype, target in pairs
    )
    return _xml(
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{rows}</Relationships>"
    )


def _run(text: str, size_pt: int, ink: str, font: str = "Arial",
         spc: int = 0) -> str:
    """One text run at `size_pt` in `font`, coloured `ink`.

    `spc` is letter spacing in hundredths of a point: a label's tracking.
    """
    safe = escape(text)
    spacing = f' spc="{spc}"' if spc else ""
    return (
        f'<a:r><a:rPr lang="en-US" sz="{size_pt * 100}"{spacing} dirty="0">'
        f'<a:solidFill><a:srgbClr val="{ink}"/></a:solidFill>'
        f'<a:latin typeface="{font}"/></a:rPr>'
        f"<a:t>{safe}</a:t></a:r>"
    )


def _shape(shape_id: int, name: str, x: int, y: int, cx: int, cy: int,
           paragraphs: str, placeholder: str = "",
           body_attrs: str = "") -> str:
    """One shape. `placeholder` is the inner ph element, or empty for art.

    `body_attrs` carries body properties the text needs, such as a
    vertical reading direction for an axis label.
    """
    nv = "<p:nvPr/>" if not placeholder else f"<p:nvPr>{placeholder}</p:nvPr>"
    return (
        "<p:sp><p:nvSpPr>"
        f'<p:cNvPr id="{shape_id}" name="{escape(name)}"/>'
        '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
        f"{nv}</p:nvSpPr><p:spPr>"
        f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        "</p:spPr><p:txBody>"
        f"<a:bodyPr{body_attrs}/><a:lstStyle/>"
        f"{paragraphs}</p:txBody></p:sp>"
    )


def _fill_shape(shape_id: int, name: str, x: int, y: int, cx: int, cy: int,
                colour: str) -> str:
    """A filled rectangle with no text: a thin rule, a cross, a marker."""
    return (
        "<p:sp><p:nvSpPr>"
        f'<p:cNvPr id="{shape_id}" name="{escape(name)}"/>'
        "<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>"
        f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{colour}"/></a:solidFill>'
        "</p:spPr></p:sp>"
    )


def _label_shape(shape_id: int, name: str, text: str, box: tuple, size_pt: int,
                 ink: str, font: str, *, spc: int = 0, vert: bool = False,
                 algn: str = "") -> str:
    """A label: a small tracked text box on the layout, never a placeholder.

    `vert` reads the text bottom to top (an axis name on the left edge);
    `algn` is a paragraph alignment such as "r" for a right-hand axis name.
    """
    x, y, w, h = box
    body_attrs = ' vert="vert270"' if vert else ""
    p_pr = f'<a:pPr algn="{algn}"/>' if algn else ""
    paragraph = f"<a:p>{p_pr}{_run(text, size_pt, ink, font, spc)}</a:p>"
    return _shape(shape_id, name, emu(x), emu(y), emu(w), emu(h), paragraph,
                  body_attrs=body_attrs)


def _mark(colour: str) -> str:
    """A bar on the layout. The writer leaves this shape alone."""
    return _fill_shape(90, "Mark", 0, 0, SLIDE_CX, emu(0.12), colour)


def _paragraph(inner: str) -> str:
    """Wrap one run (or several) in a paragraph."""
    return f"<a:p>{inner}</a:p>"


def _layout(name: str, shapes: str, bg: str, mark: str) -> bytes:
    """One named layout: the mark (or nothing), then the shapes, on `bg`."""
    return _xml(
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'type="obj" preserve="1">'
        f'<p:cSld name="{escape(name)}">'
        "<p:bg><p:bgPr>"
        f'<a:solidFill><a:srgbClr val="{bg}"/></a:solidFill><a:effectLst/>'
        "</p:bgPr></p:bg>"
        "<p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f"{mark}{shapes}"
        "</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"
        "</p:sldLayout>"
    )


def _slide(shapes: str, bg: str) -> bytes:
    """One slide part. The sample slide is the only one a fresh shell has."""
    return _xml(
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld>"
        "<p:bg><p:bgPr>"
        f'<a:solidFill><a:srgbClr val="{bg}"/></a:solidFill><a:effectLst/>'
        "</p:bgPr></p:bg><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f"{shapes}</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>"
    )


def _title_shape(text: str, ink: str, box: tuple, size: int, ph: str,
                 font: str = "Arial") -> str:
    """A title placeholder at `box` (inches: x, y, w, h). `ph` is the ph element."""
    x, y, w, h = box
    return _shape(
        2, "Title", emu(x), emu(y), emu(w), emu(h),
        _paragraph(_run(text, size, ink, font)),
        placeholder=ph,
    )


def _body_shape(ink: str, box: tuple, size: int, font: str = "Arial") -> str:
    """The content layout's body placeholder, empty until a run fills it."""
    x, y, w, h = box
    return _shape(
        3, "Body", emu(x), emu(y), emu(w), emu(h),
        _paragraph(_run("", size, ink, font)),
        placeholder='<p:ph type="body" idx="1"/>',
    )


def build_shell(*, variant: str = "dark", body_placeholder: bool = True) -> bytes:
    """One neutral starter shell. `variant` is "dark" or "light".

    Content has a body placeholder when `body_placeholder` is true. The
    title-only fixture used by the writer passes false: the body is a
    text box the writer places, not a placeholder. The bytes are the
    committed starter's bytes, so this must not drift from the layout
    table build.
    """
    return build_shell_from_table(
        STARTER_LAYOUT_TABLE, STARTER_TEMPLATE,
        variant=variant, body_placeholder=body_placeholder,
    )


def build_shell_from_table(table: tuple, template: dict, *, variant: str = "dark",
                           body_placeholder: bool = True) -> bytes:
    """One shell from a layout table and a template.

    `table` rows are the boxes of each role, in inches, and the type each
    box draws; the row marked `"sample": True` gives the sample slide the
    writer later drops. `template` carries the palette (background and
    text per variant), the theme colour slots per variant, the fonts, the
    mark colour or None for no mark, and the footer and document label.
    """
    if variant not in ("dark", "light"):
        raise ValueError(f"unknown variant {variant}")
    palette = template["palette"][variant]
    bg = palette["background"]
    ink = palette["text"]
    heading = template["fonts"][0]
    body_face = template["fonts"][-1]
    name = template["name"]
    mark = _mark(template["mark"]) if template.get("mark") else ""
    parts: dict[str, bytes] = {}
    layout_rels = []
    sample = ""
    layouts = []
    for row in table:
        title = row["title"]
        box = (title["x"], title["y"], title["w"], title["h"])
        text = title.get("text", "")
        # A row may name its own face: a display title (a statement cover)
        # draws in the display face, the other titles in the heading face.
        face = title.get("font", heading)
        shapes = _title_shape(text, ink, box, title["pt"],
                              f'<p:ph type="{title["ph"]}"/>', face)
        if row.get("sample"):
            sample = _title_shape(SAMPLE_TEXT, ink, box, title["pt"],
                                  f'<p:ph type="{title["ph"]}"/>', face)
        shape_id = 5
        kicker = row.get("kicker")
        if kicker:
            label = kicker.get("text") or template.get("kicker_text") or ""
            shapes += _label_shape(shape_id, "Kicker", label,
                                   (kicker["x"], kicker["y"], kicker["w"], kicker["h"]),
                                   kicker["pt"], palette.get("muted", ink), heading,
                                   spc=kicker.get("spc", 150))
            shape_id += 1
        subtitle = row.get("subtitle")
        if subtitle:
            # subTitle: the schema's spelling; one wrong letter and
            # PowerPoint refuses the whole package as corrupt. The
            # subtitle has its own id and name, as the writer's subtitle
            # box does; _title_shape would reuse the title's id 2.
            sx, sy, sw, sh = (subtitle["x"], subtitle["y"],
                              subtitle["w"], subtitle["h"])
            shapes += _shape(
                4, "Subtitle", emu(sx), emu(sy), emu(sw), emu(sh),
                _paragraph(_run(subtitle.get("text", ""), subtitle["pt"], ink, body_face)),
                placeholder='<p:ph type="subTitle"/>',
            )
        rule = row.get("rule")
        if rule:
            shapes += _fill_shape(shape_id, "Rule", emu(rule["x"]), emu(rule["y"]),
                                  emu(rule["w"]), emu(rule["h"]), palette.get("muted", ink))
            shape_id += 1
        for axis in row.get("axes") or []:
            shapes += _label_shape(shape_id, f"Axis {axis['text']}", axis["text"],
                                   (axis["x"], axis["y"], axis["w"], axis["h"]),
                                   axis["pt"], palette.get("muted", ink), heading,
                                   spc=axis.get("spc", 150), vert=axis.get("vert", False),
                                   algn=axis.get("align", axis.get("algn", "")))
            shape_id += 1
        field = row.get("field")
        if field:
            half = 0.007
            fx, fy, fw, fh = field["x"], field["y"], field["w"], field["h"]
            shapes += _fill_shape(shape_id, "Matrix cross vertical",
                                  emu(fx + fw / 2 - half), emu(fy), emu(half * 2), emu(fh),
                                  palette.get("muted", ink))
            shape_id += 1
            shapes += _fill_shape(shape_id, "Matrix cross horizontal",
                                  emu(fx), emu(fy + fh / 2 - half), emu(fw), emu(half * 2),
                                  palette.get("muted", ink))
        body = row.get("body")
        if body and body_placeholder:
            shapes += _body_shape(ink, (body["x"], body["y"], body["w"], body["h"]),
                                  body["pt"], body_face)
        layouts.append((row["layout"], shapes))
    for index, (layout_name, shapes) in enumerate(layouts, start=1):
        path = f"ppt/slideLayouts/slideLayout{index}.xml"
        parts[path] = _layout(layout_name, shapes, bg, mark)
        parts[f"ppt/slideLayouts/_rels/slideLayout{index}.xml.rels"] = _rels([
            ("rId1", _REL_MASTER, "../slideMasters/slideMaster1.xml"),
        ])
        layout_rels.append((f"rId{index}", _REL_LAYOUT, f"../slideLayouts/slideLayout{index}.xml"))

    footer_x, footer_y, footer_w, footer_h = template["footer_box"]
    master_shapes = _shape(
        4, "Footer", emu(footer_x), emu(footer_y), emu(footer_w), emu(footer_h),
        _paragraph(_run(name, 12, ink, heading)),
    )
    parts["ppt/slideMasters/slideMaster1.xml"] = _xml(
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        f'<p:cSld name="{escape(name)}"><p:spTree>'
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f"{master_shapes}</p:spTree></p:cSld>"
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" '
        'accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" '
        'accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        "<p:sldLayoutIdLst>"
        + "".join(
            f'<p:sldLayoutId id="{2147483649 + i}" r:id="rId{i + 1}"/>'
            for i in range(len(layouts))
        )
        + "</p:sldLayoutIdLst></p:sldMaster>"
    )
    parts["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = _rels(
        layout_rels + [(f"rId{len(layouts) + 1}", _REL_THEME, "../theme/theme1.xml")]
    )
    parts["ppt/theme/theme1.xml"] = _theme(name, template["fonts"],
                                           template["colours"][variant])
    parts["ppt/slides/slide1.xml"] = _slide(sample, bg)
    parts["ppt/slides/_rels/slide1.xml.rels"] = _rels([
        ("rId1", _REL_LAYOUT, "../slideLayouts/slideLayout1.xml"),
    ])
    parts["ppt/presentation.xml"] = _xml(
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'saveSubsetFonts="1">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        '<p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>'
        f'<p:sldSz cx="{SLIDE_CX}" cy="{SLIDE_CY}" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )
    parts["ppt/_rels/presentation.xml.rels"] = _rels([
        ("rId1", _REL_MASTER, "slideMasters/slideMaster1.xml"),
        ("rId2", _REL_SLIDE, "slides/slide1.xml"),
    ])
    parts["docProps/core.xml"] = _xml(
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{escape(name)}</dc:title><dc:creator>Nexuus Bot</dc:creator>"
        "<cp:lastModifiedBy>Nexuus Bot</cp:lastModifiedBy>"
        "</cp:coreProperties>"
    )
    parts["docProps/app.xml"] = _xml(
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        "<Application>Nexuus Bot</Application></Properties>"
    )
    parts["_rels/.rels"] = _rels([
        ("rId1", _REL_OFFICE, "ppt/presentation.xml"),
        ("rId2", _REL_CORE, "docProps/core.xml"),
        ("rId3", _REL_APP, "docProps/app.xml"),
    ])
    overrides = [
        ("/ppt/presentation.xml", _PRES_TYPE),
        ("/ppt/slideMasters/slideMaster1.xml", _MASTER_TYPE),
        ("/ppt/theme/theme1.xml", _THEME_TYPE),
        ("/ppt/slides/slide1.xml", _SLIDE_TYPE),
        ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml"),
        ("/docProps/app.xml", "application/vnd.openxmlformats-officedocument.extended-properties+xml"),
    ]
    for index in range(1, len(layouts) + 1):
        overrides.append((f"/ppt/slideLayouts/slideLayout{index}.xml", _LAYOUT_TYPE))
    rows = "".join(
        f'<Override PartName="{name_}" ContentType="{ctype}"/>' for name_, ctype in overrides
    )
    parts["[Content_Types].xml"] = _xml(
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f"{rows}</Types>"
    )
    return pack_zip(parts)


def build_executive_shell(*, variant: str = "dark") -> bytes:
    """The Executive review shell: fourteen layouts, one per slide role.

    Clean and corporate: no mark, no edge bar, Segoe UI throughout, and a
    real table layout, a metrics strip, shape-drawn exhibits and pillars.
    """
    return build_shell_from_table(EXECUTIVE_LAYOUT_TABLE, EXECUTIVE_TEMPLATE,
                                  variant=variant)


def executive_recipe(variant: str = "dark") -> dict:
    """The Executive review's recipe rule per role: layouts, boxes, colours.

    The writer takes its inks, fills and point sizes from the rule's
    slots, so this is the one place the template's palette and type
    scale meet the roles. The pack that ships in ticket 031-7 serves
    this document as its recipe JSON.
    """
    if variant not in EXECUTIVE_PALETTE:
        raise ValueError(f"unknown variant {variant}")
    palette = EXECUTIVE_PALETTE[variant]
    scale = EXECUTIVE_TYPE_SCALE
    figures = EXECUTIVE_FONTS["figures"]

    def table_slots():
        """The grid's region and colours: an accent header, text-ink cells."""
        return {"region": [0.9, 1.7, 11.5, 4.6],
                "headerFill": palette["accent"], "headerInk": palette["background"],
                "cellInk": palette["text"],
                "headerPt": scale["table_header"], "cellPt": scale["table_cell"]}

    def takeaway_slots():
        """The takeaway line under a table: the slide's one accent element."""
        return {"region": EXECUTIVE_REGIONS["takeaway"], "ink": palette["accent"],
                "pt": scale["body"]}

    return {
        "id": "executive-review",
        "name": "Executive review",
        "sections": [dict(section) for section in DEFAULT_SECTIONS],
        "slides": [
            {"role": "title", "layout": "Title Slide",
             "slots": {"title": {"maxChars": 60},
                       "subtitle": {"region": EXECUTIVE_REGIONS["subtitle"],
                                    "ink": palette["muted"], "pt": scale["subtitle"]}}},
            {"role": "agenda", "layout": "Agenda",
             "slots": {"title": {"maxChars": 60},
                       "body": {"region": [0.9, 1.7, 11.5, 4.6],
                                "minPt": scale["agenda_item"]}}},
            {"role": "section", "layout": "Divider",
             "slots": {"title": {"maxChars": 40}}},
            {"role": "bullets", "layout": "Bullets",
             "slots": {"title": {"maxChars": 60},
                       "body": {"region": [0.9, 1.7, 11.5, 4.6],
                                "minPt": scale["body"]}}},
            {"role": "columns", "layout": "Columns",
             "slots": {"title": {"maxChars": 60},
                       "columns": {"region": EXECUTIVE_REGIONS["columns"],
                                   "headingInk": palette["accent"],
                                   "pointInk": palette["text"],
                                   "headingPt": scale["columns_heading"],
                                   "pointPt": scale["columns_point"]}}},
            {"role": "comparison", "layout": "Comparison",
             "slots": {"title": {"maxChars": 60}, "table": table_slots(),
                       "takeaway": takeaway_slots()}},
            {"role": "table", "layout": "Table",
             "slots": {"title": {"maxChars": 60}, "table": table_slots(),
                       "takeaway": takeaway_slots()}},
            {"role": "metrics", "layout": "Metrics",
             "slots": {"title": {"maxChars": 60},
                       "metrics": {"region": EXECUTIVE_REGIONS["metrics"],
                                   "valueInk": palette["accent"],
                                   "labelInk": palette["text"],
                                   "changeInk": palette["muted"],
                                   "valuePt": scale["metric_value"],
                                   "labelPt": scale["metric_label"],
                                   "changePt": scale["metric_change"],
                                   "font": figures}}},
            {"role": "bignum", "layout": "Bignum",
             "slots": {"title": {"maxChars": 60},
                       "bignum": {"region": EXECUTIVE_REGIONS["bignum"],
                                  "valueInk": palette["accent"],
                                  "labelInk": palette["muted"],
                                  "sentenceInk": palette["text"],
                                  "valuePt": scale["bignum_value"],
                                  "labelPt": scale["bignum_label"],
                                  "sentencePt": scale["bignum_sentence"],
                                  "font": figures}}},
            {"role": "bars", "layout": "Bars",
             "slots": {"title": {"maxChars": 60},
                       "bars": {"region": EXECUTIVE_REGIONS["bars"],
                                "barFill": palette["accent"],
                                "axisFill": palette["muted"],
                                "valueInk": palette["text"],
                                "labelInk": palette["muted"],
                                "valuePt": scale["bar_value"],
                                "labelPt": scale["bar_label"],
                                "font": figures}}},
            {"role": "timeline", "layout": "Timeline",
             "slots": {"title": {"maxChars": 60},
                       "timeline": {"region": EXECUTIVE_REGIONS["timeline"],
                                    "lineFill": palette["muted"],
                                    "tickFill": palette["accent"],
                                    "dateInk": palette["text"],
                                    "textInk": palette["muted"],
                                    "datePt": scale["timeline_date"],
                                    "textPt": scale["timeline_text"],
                                    "font": figures}}},
            {"role": "matrix", "layout": "Matrix",
             "slots": {"title": {"maxChars": 60},
                       "matrix": {"region": EXECUTIVE_REGIONS["matrix"],
                                  "axisFill": palette["muted"],
                                  "axisInk": palette["muted"],
                                  "itemInk": palette["text"],
                                  "dotFill": palette["accent"],
                                  "axisPt": scale["matrix_axis"],
                                  "itemPt": scale["matrix_label"]}}},
            {"role": "pillars", "layout": "Pillars",
             "slots": {"title": {"maxChars": 60},
                       "pillars": {"region": EXECUTIVE_REGIONS["pillars"],
                                   "bandFill": palette["accent_tint"],
                                   "headingInk": palette["text"],
                                   "lineInk": palette["text"],
                                   "headingPt": scale["pillar_heading"],
                                   "linePt": scale["pillar_line"]}}},
            {"role": "closing", "layout": "Closing", "fixed": True,
             "slots": {"asks": {"region": EXECUTIVE_REGIONS["closing_asks"],
                                "ink": palette["text"], "pt": scale["closing_ask"]}}},
        ],
    }


def minimal_recipe(variant: str = "dark") -> dict:
    """The Minimal template's recipe rule per role: layouts, boxes, colours.

    The writer takes its inks, fills and point sizes from the rule's
    slots, so this is the one place the template's palette and type
    scale meet the roles. The divider's rule names the box its oversized
    number draws in; the bignum and quote rules name the box their text
    fits (the fit budget reads it). The pack that ships in ticket 031-7
    serves this document as its recipe JSON.
    """
    if variant not in MINIMAL_PALETTE:
        raise ValueError(f"unknown variant {variant}")
    palette = MINIMAL_PALETTE[variant]
    scale = MINIMAL_TYPE_SCALE
    text_face = MINIMAL_FONTS["text"]
    display_face = MINIMAL_FONTS["display"]

    def table_slots():
        """The grid's region and colours: an accent header, text-ink cells."""
        return {"region": MINIMAL_REGIONS["table"],
                "headerFill": palette["accent"], "headerInk": palette["background"],
                "cellInk": palette["text"],
                "headerPt": scale["table_header"], "cellPt": scale["table_cell"]}

    def takeaway_slots():
        """The takeaway line under a grid, in the text ink."""
        return {"region": MINIMAL_REGIONS["takeaway"], "ink": palette["text"],
                "pt": scale["body"]}

    return {
        "id": "minimal",
        "name": "Minimal",
        "sections": [dict(section) for section in DEFAULT_SECTIONS],
        "slides": [
            {"role": "title", "layout": "Title Slide",
             "slots": {"title": {"maxChars": 60},
                       "subtitle": {"region": MINIMAL_REGIONS["subtitle"],
                                    "ink": palette["muted"], "pt": scale["subtitle"]}}},
            {"role": "agenda", "layout": "Agenda",
             "slots": {"title": {"maxChars": 60},
                       "body": {"region": [0.9, 1.8, 11.5, 4.5],
                                "minPt": scale["agenda_item"]}}},
            {"role": "section", "layout": "Divider",
             "slots": {"title": {"maxChars": 40},
                       "num": {"region": MINIMAL_REGIONS["section_num"],
                               "ink": palette["accent"], "pt": scale["section_numeral"],
                               "font": display_face}}},
            {"role": "bullets", "layout": "Bullets",
             "slots": {"title": {"maxChars": 60},
                       "body": {"region": [0.9, 1.8, 11.5, 4.5],
                                "minPt": scale["body"]}}},
            {"role": "columns", "layout": "Columns",
             "slots": {"title": {"maxChars": 60},
                       "columns": {"region": MINIMAL_REGIONS["columns"],
                                   "headingInk": palette["text"],
                                   "pointInk": palette["text"],
                                   "headingPt": scale["columns_heading"],
                                   "pointPt": scale["columns_point"]}}},
            {"role": "comparison", "layout": "Comparison",
             "slots": {"title": {"maxChars": 60}, "table": table_slots(),
                       "takeaway": takeaway_slots()}},
            {"role": "table", "layout": "Table",
             "slots": {"title": {"maxChars": 60}, "table": table_slots(),
                       "takeaway": takeaway_slots()}},
            {"role": "metrics", "layout": "Metrics",
             "slots": {"title": {"maxChars": 60},
                       "metrics": {"region": MINIMAL_REGIONS["metrics"],
                                   "valueInk": palette["accent"],
                                   "labelInk": palette["text"],
                                   "changeInk": palette["muted"],
                                   "valuePt": scale["metric_value"],
                                   "labelPt": scale["metric_label"],
                                   "changePt": scale["metric_change"],
                                   "font": text_face}}},
            {"role": "bignum", "layout": "Bignum",
             "slots": {"title": {"maxChars": 60},
                       "bignum": {"region": MINIMAL_REGIONS["bignum"],
                                  "valueInk": palette["accent"],
                                  "labelInk": palette["muted"],
                                  "sentenceInk": palette["text"],
                                  "valuePt": scale["bignum_value"],
                                  "labelPt": scale["bignum_label"],
                                  "sentencePt": scale["bignum_sentence"],
                                  "font": display_face},
                       "body": {"region": MINIMAL_REGIONS["bignum_sentence"],
                                "minPt": scale["bignum_sentence"]}}},
            {"role": "bars", "layout": "Bars",
             "slots": {"title": {"maxChars": 60},
                       "bars": {"region": MINIMAL_REGIONS["bars"],
                                "barFill": palette["accent"],
                                "axisFill": palette["muted"],
                                "valueInk": palette["text"],
                                "labelInk": palette["muted"],
                                "valuePt": scale["bar_value"],
                                "labelPt": scale["bar_label"],
                                "font": text_face}}},
            {"role": "timeline", "layout": "Timeline",
             "slots": {"title": {"maxChars": 60},
                       "timeline": {"region": MINIMAL_REGIONS["timeline"],
                                    "lineFill": palette["muted"],
                                    "tickFill": palette["accent"],
                                    "dateInk": palette["text"],
                                    "textInk": palette["muted"],
                                    "datePt": scale["timeline_date"],
                                    "textPt": scale["timeline_text"],
                                    "font": text_face}}},
            {"role": "matrix", "layout": "Matrix",
             "slots": {"title": {"maxChars": 60},
                       "matrix": {"region": MINIMAL_REGIONS["matrix"],
                                  "axisFill": palette["muted"],
                                  "axisInk": palette["muted"],
                                  "itemInk": palette["text"],
                                  "dotFill": palette["accent"],
                                  "axisPt": scale["matrix_axis"],
                                  "itemPt": scale["matrix_label"]}}},
            {"role": "quote", "layout": "Quote",
             "slots": {"title": {"maxChars": 60},
                       "quote": {"region": MINIMAL_REGIONS["quote"],
                                 "ink": palette["text"], "pt": scale["quote_text"],
                                 "font": display_face,
                                 "attrRegion": MINIMAL_REGIONS["quote_attribution"],
                                 "attrInk": palette["accent"],
                                 "attrPt": scale["quote_attribution"]},
                       "body": {"region": MINIMAL_REGIONS["quote"],
                                "minPt": scale["quote_text"]}}},
            {"role": "closing", "layout": "Closing", "fixed": True,
             "slots": {"asks": {"region": MINIMAL_REGIONS["closing_asks"],
                                "ink": palette["text"], "pt": scale["closing_ask"]}}},
        ],
    }


# A layout table: one row per layout the shell carries, the boxes of each
# role in inches and the type each box draws (the spec's floors: a title is
# never under 28 pt, a body never under 16 pt, a body placeholder box is
# the writer's fill target). The row marked "sample" gives the shell its
# sample slide, which the writer drops.
STARTER_LAYOUT_TABLE = (
    {"layout": LAYOUT_TITLE,
     "title": {"x": 0.7, "y": 2.6, "w": 11.9, "h": 1.1, "pt": 32, "ph": "ctrTitle"},
     "sample": True},
    {"layout": LAYOUT_DIVIDER,
     "title": {"x": 0.7, "y": 2.8, "w": 11.9, "h": 1.1, "pt": 28, "ph": "title"}},
    {"layout": LAYOUT_CONTENT,
     "title": {"x": 0.7, "y": 0.45, "w": 11.9, "h": 1.1, "pt": 24, "ph": "title"},
     "body": {"x": 0.9, "y": 1.7, "w": 11.5, "h": 4.6, "pt": 14}},
    {"layout": LAYOUT_CLOSING,
     "title": {"x": 0.7, "y": 2.8, "w": 11.9, "h": 1.1, "pt": 32, "ph": "ctrTitle",
               "text": CLOSING_TEXT}},
)

EXECUTIVE_LAYOUT_TABLE = (
    {"layout": LAYOUT_TITLE,
     "title": {"x": 0.7, "y": 2.4, "w": 11.9, "h": 1.1, "pt": 40, "ph": "ctrTitle"},
     "sample": True},
    {"layout": "Agenda",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"},
     "body": {"x": 0.9, "y": 1.7, "w": 11.5, "h": 4.6, "pt": 16}},
    {"layout": LAYOUT_DIVIDER,
     "title": {"x": 0.7, "y": 2.8, "w": 11.9, "h": 1.1, "pt": 28, "ph": "title"}},
    {"layout": "Bullets",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"},
     "body": {"x": 0.9, "y": 1.7, "w": 11.5, "h": 4.6, "pt": 16}},
    {"layout": "Columns",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": "Comparison",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": "Table",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": "Metrics",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": "Bignum",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": "Bars",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": "Timeline",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": "Matrix",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": "Pillars",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": LAYOUT_CLOSING,
     "title": {"x": 0.7, "y": 2.8, "w": 11.9, "h": 1.1, "pt": 32, "ph": "ctrTitle",
               "text": CLOSING_TEXT}},
)

# The content regions each role draws into, in inches, all inside the
# half-inch margin (checked by tests). A role's recipe rule may name its
# own region; these are the template's.
EXECUTIVE_REGIONS = {
    "columns": [0.9, 1.9, 11.5, 4.4],
    "metrics": [0.9, 2.3, 11.5, 3.2],
    "bignum": [0.9, 1.8, 11.5, 3.9],
    "bars": [0.9, 1.8, 11.5, 4.5],
    "timeline": [0.9, 2.4, 11.5, 3.2],
    "matrix": [1.6, 1.8, 10.2, 4.2],
    "pillars": [0.9, 1.9, 11.5, 4.4],
    "subtitle": [0.7, 3.6, 11.9, 0.8],
    "closing_asks": [2.9, 4.2, 7.5, 1.6],
    "takeaway": [0.9, 6.45, 11.5, 0.45],
}

# The Executive review palette. Five colour roles: background, text, accent,
# muted, and two tints of the accent. Dark and light are two sets of values
# for the same roles. Every role meets a 4.5:1 contrast against its
# background in both variants (checked by tests, not remembered).
EXECUTIVE_PALETTE = {
    "dark": {
        "background": "14171C",
        "text": "F0F3F5",
        "accent": "6E9EBB",
        "muted": "98A4AD",
        "accent_tint": "A9C6D6",
        "accent_deep": "4A7089",
    },
    "light": {
        "background": "F7F8F9",
        "text": "1B2126",
        "accent": "2E6284",
        "muted": "5C6B76",
        "accent_tint": "B7D0DD",
        "accent_deep": "1E455C",
    },
}

# The Executive review type scale, inside the spec's limits: titles 28 pt
# and up, prose 16 pt and up, table cells, captions and footers 12 pt and
# up, nothing below 12 pt. Figures stand large: the strip values and the
# bignum draw big, in the figures face.
EXECUTIVE_TYPE_SCALE = {
    "display": 40,        # the title layout's title
    "heading": 28,        # a content slide's title
    "body": 16,           # prose the writer draws
    "subtitle": 16,       # the title slide's subtitle
    "agenda_item": 16,    # an agenda line
    "closing_ask": 16,    # a closing ask
    "columns_heading": 16,
    "columns_point": 16,
    "pillar_heading": 16,
    "pillar_line": 16,
    "table_header": 14,   # a table's header row
    "table_cell": 14,     # a table's data cells
    "footer": 12,         # the master footer
    "metric_value": 28,   # a key figure's value, large
    "metric_label": 16,
    "metric_change": 14,  # the change line, a caption
    "bignum_value": 72,   # the one figure, largest type on the slide
    "bignum_label": 16,
    "bignum_sentence": 16,
    "bar_value": 12,      # the number over a bar
    "bar_label": 12,      # the category under the baseline
    "timeline_date": 14,
    "timeline_text": 14,
    "matrix_axis": 16,
    "matrix_label": 14,
}
EXECUTIVE_FONTS = {"heading": "Segoe UI", "body": "Segoe UI", "figures": "Consolas"}

# The Executive review theme slots, mapped from the palette roles: text,
# background, muted, and the accent with its two tints.
_EXECUTIVE_SLOTS = {
    variant: {
        "dk1": colours["text"],
        "lt1": colours["background"],
        "dk2": colours["muted"],
        "lt2": colours["accent_tint"],
        "accent1": colours["accent"],
        "accent2": colours["accent_tint"],
        "accent3": colours["accent_deep"],
        "accent4": colours["accent"],
        "accent5": colours["accent_deep"],
        "accent6": colours["accent_tint"],
        "hlink": colours["accent"],
        "folHlink": colours["accent_deep"],
    }
    for variant, colours in EXECUTIVE_PALETTE.items()
}

# Text is dk1 because the master maps tx1 to dk1. Dark and light each get
# their own ink and ground, the same way the Executive theme does; one
# shared scheme painted dark text onto the dark ground.
_STARTER_ACCENTS = {
    "dk2": "3A3A3E", "lt2": "E4E4E1",
    "accent1": "5C6B73", "accent2": "8A9BA3", "accent3": "4F5D64",
    "accent4": "B7C4C9", "accent5": "6E7C84", "accent6": "D5DCDE",
    "hlink": "5C6B73", "folHlink": "8A9BA3",
}
_STARTER_PALETTE = {
    "dark": {"background": _DARK_BG, "text": _DARK_INK},
    "light": {"background": _LIGHT_BG, "text": _LIGHT_INK},
}
_STARTER_SLOTS = {
    variant: {"dk1": colours["text"], "lt1": colours["background"], **_STARTER_ACCENTS}
    for variant, colours in _STARTER_PALETTE.items()
}

STARTER_TEMPLATE = {
    "name": "Starter",
    "palette": _STARTER_PALETTE,
    "colours": _STARTER_SLOTS,
    "fonts": ("Arial", "Arial"),
    "mark": _MARK,
    # The committed starter's footer box, kept where main has it.
    "footer_box": (0.7, 7.05, 6, 0.3),
}

EXECUTIVE_TEMPLATE = {
    "name": "Executive review",
    "palette": EXECUTIVE_PALETTE,
    "colours": _EXECUTIVE_SLOTS,
    "fonts": (EXECUTIVE_FONTS["heading"], EXECUTIVE_FONTS["body"]),
    "mark": None,
    # Inside the half-inch margin nothing may cross: the footer sits above
    # the 7.0 inch line (the starter's committed footer predates that rule).
    "footer_box": (0.7, 6.6, 6, 0.3),
}


MINIMAL_FONTS = {"display": "Segoe UI Light", "text": "Segoe UI"}

MINIMAL_LAYOUT_TABLE = (
    {"layout": LAYOUT_TITLE,
     "title": {"x": 0.7, "y": 2.4, "w": 11.9, "h": 1.4, "pt": 44, "ph": "ctrTitle",
               "font": MINIMAL_FONTS["display"]},
     "sample": True},
    {"layout": "Agenda",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"},
     "body": {"x": 0.9, "y": 1.8, "w": 11.5, "h": 4.5, "pt": 18}},
    {"layout": LAYOUT_DIVIDER,
     "title": {"x": 0.7, "y": 3.9, "w": 11.9, "h": 1.3, "pt": 32, "ph": "title"}},
    {"layout": "Bullets",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"},
     "body": {"x": 0.9, "y": 1.8, "w": 11.5, "h": 4.5, "pt": 18}},
    {"layout": "Columns",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": "Comparison",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": "Table",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": "Metrics",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": "Bignum",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": "Bars",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": "Timeline",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": "Matrix",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": "Quote",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 32, "ph": "title"}},
    {"layout": LAYOUT_CLOSING,
     "title": {"x": 0.7, "y": 2.6, "w": 11.9, "h": 1.2, "pt": 40, "ph": "ctrTitle",
               "text": CLOSING_TEXT}},
)

# The content regions each role draws into, in inches, all inside the
# half-inch margin (checked by tests). The divider's number box and the
# quote's boxes belong to this template's own two roles' character: an
# oversized numeral over a small section title, and one large quotation.
MINIMAL_REGIONS = {
    "columns": [0.9, 1.9, 11.5, 4.4],
    "metrics": [0.9, 2.4, 11.5, 3.0],
    "bignum": [0.9, 1.7, 11.5, 4.6],
    "bignum_sentence": [2.15, 4.05, 9.0, 1.1],
    "bars": [0.9, 1.9, 11.5, 4.4],
    "timeline": [0.9, 2.5, 11.5, 3.1],
    "matrix": [1.6, 1.9, 10.2, 4.1],
    "subtitle": [0.7, 4.0, 11.9, 0.8],
    "closing_asks": [2.9, 4.3, 7.5, 1.6],
    "takeaway": [0.9, 6.45, 11.5, 0.45],
    "table": [0.9, 1.7, 11.5, 4.6],
    "quote": [1.7, 2.0, 9.9, 2.9],
    "quote_attribution": [1.7, 5.2, 9.9, 0.5],
    "section_num": [0.7, 1.2, 11.9, 2.4],
}

# The Minimal palette. Five colour roles: background, text, accent, muted,
# and two tints of the accent. Warm graphite ground, one terracotta
# accent, used on one element per slide. Dark and light are two sets of
# values for the same roles. Every ink meets a 4.5:1 contrast against its
# background in both variants (checked by tests, not remembered).
MINIMAL_PALETTE = {
    "dark": {
        "background": "141210",
        "text": "F5F2ED",
        "accent": "D89A78",
        "muted": "A39C92",
        "accent_tint": "EFC3A8",
        "accent_deep": "9C6248",
    },
    "light": {
        "background": "FAF8F5",
        "text": "201C18",
        "accent": "A34A28",
        "muted": "6B655D",
        "accent_tint": "EAD3C4",
        "accent_deep": "7C3418",
    },
}

# The Minimal type scale, inside the spec's limits: titles 28 pt and up,
# prose 16 pt and up, table cells, captions and footers 12 pt and up,
# nothing below 12 pt. This template's own floors sit higher: a statement
# cover at 44 pt, an oversized divider number at 96 pt, and the one figure
# that fills a slide at 72 pt. Display sizes draw in the display face.
MINIMAL_TYPE_SCALE = {
    "display": 44,         # the cover's statement title
    "section_numeral": 96, # the divider's oversized number
    "heading": 32,         # a content slide's title
    "body": 18,            # prose the writer draws
    "subtitle": 18,
    "agenda_item": 18,
    "closing_ask": 18,
    "columns_heading": 18,
    "columns_point": 18,
    "quote_text": 32,      # the quote, in the display face
    "quote_attribution": 16,
    "table_header": 14,    # a table's header row
    "table_cell": 14,      # a table's data cells
    "footer": 12,          # the master footer
    "metric_value": 36,    # a key figure's value, large
    "metric_label": 16,
    "metric_change": 14,   # the change line, a caption
    "bignum_value": 72,    # the one figure, largest type on its slide
    "bignum_label": 18,
    "bignum_sentence": 18,
    "bar_value": 12,       # the number over a bar
    "bar_label": 12,       # the category under the baseline
    "timeline_date": 14,
    "timeline_text": 14,
    "matrix_axis": 16,
    "matrix_label": 14,
}

# The Minimal theme slots, mapped from the palette roles the way the
# Executive review maps them: text, background, muted, and the accent
# with its two tints.
_MINIMAL_SLOTS = {
    variant: {
        "dk1": colours["text"],
        "lt1": colours["background"],
        "dk2": colours["muted"],
        "lt2": colours["accent_tint"],
        "accent1": colours["accent"],
        "accent2": colours["accent_tint"],
        "accent3": colours["accent_deep"],
        "accent4": colours["accent"],
        "accent5": colours["accent_deep"],
        "accent6": colours["accent_tint"],
        "hlink": colours["accent"],
        "folHlink": colours["accent_deep"],
    }
    for variant, colours in MINIMAL_PALETTE.items()
}

MINIMAL_TEMPLATE = {
    "name": "Minimal",
    "palette": MINIMAL_PALETTE,
    "colours": _MINIMAL_SLOTS,
    "fonts": (MINIMAL_FONTS["text"], MINIMAL_FONTS["text"]),
    "mark": None,
    # Inside the half-inch margin nothing may cross: the footer sits above
    # the 7.0 inch line, as the Executive review's does.
    "footer_box": (0.7, 6.6, 6, 0.3),
}


def build_minimal_shell(*, variant: str = "dark") -> bytes:
    """The Minimal shell: fourteen layouts, one per slide role.

    Large type and white space, for a talk: a statement cover in the
    display face, a divider whose number the writer draws at 96 pt, and
    no mark, no rule and no accent element on any layout.
    """
    return build_shell_from_table(MINIMAL_LAYOUT_TABLE, MINIMAL_TEMPLATE,
                                  variant=variant)


def build_working_shell(*, variant: str = "dark") -> bytes:
    """The Working session shell: all fourteen layouts from its table.

    Dense and structured, for taking a team through an analysis: a
    kicker label above every content title, thin rules instead of boxes,
    Franklin Gothic Medium headings over Arial text, and the matrix
    field drawn with its two named axes on the layout itself.
    """
    return build_shell_from_table(WORKING_LAYOUT_TABLE, WORKING_TEMPLATE,
                                  variant=variant)


def build_deck_kit_shell(*, variant: str = "dark") -> bytes:
    """The Deck Kit shell: one layout for every role the schema knows.

    A single warm, paper-quiet template that is not a copy of the
    Executive review, the Working session or Minimal: Segoe UI headings
    over Segoe UI text, Georgia for the quotation, one amber accent, and
    a layout named for each entry in ROLE_BODY_FIELDS so a mixed-role
    deck never falls back to a generic content layout.
    """
    return build_shell_from_table(DECK_KIT_LAYOUT_TABLE, DECK_KIT_TEMPLATE,
                                  variant=variant)


# The Working session palette. Five colour roles: background, text,
# accent, muted, and two tints of the accent. Dark and light are two
# sets of values for the same roles, warm where the Executive review is
# cool. Text and muted clear 4.5:1 against their background in both
# variants, and the header ink clears 4.5:1 on the accent fill (checked
# by tests, not remembered).
WORKING_PALETTE = {
    "dark": {
        "background": "16130E",
        "text": "F2EEE4",
        "accent": "C9A96A",
        "muted": "A89F8B",
        "accent_tint": "E3CD9E",
        "accent_deep": "8F6F35",
    },
    "light": {
        "background": "F5F1E6",
        "text": "231D12",
        "accent": "7A5E26",
        "muted": "6E6553",
        "accent_tint": "E2D3AC",
        "accent_deep": "5C4718",
    },
}

# The Working session type scale, inside the spec's limits: titles 28 pt
# and up, prose 16 pt and up, labels (the kicker, axis names, captions,
# table cells, footers) 12 pt and up, nothing below 12 pt. Dense, so the
# table draws at the smaller floor the spec allows.
WORKING_TYPE_SCALE = {
    "display": 36,       # the cover's title
    "section": 32,       # a section divider's title
    "heading": 28,       # a content layout's title
    "body": 16,          # prose and list items
    "label": 14,         # matrix item labels
    "kicker": 12,        # the label above the title
    "table_header": 12,  # a table's header row
    "table_cell": 12,    # a table's data cells
    "footer": 12,        # the master footer
}

WORKING_FONTS = {
    "heading": "Franklin Gothic Medium",
    "body": "Arial",
    "quotes": "Georgia",  # reserved: this template has no quote layout
}

# The Working session theme slots, mapped from the palette roles the way
# the Executive review maps them.
_WORKING_SLOTS = {
    variant: {
        "dk1": colours["text"],
        "lt1": colours["background"],
        "dk2": colours["muted"],
        "lt2": colours["accent_tint"],
        "accent1": colours["accent"],
        "accent2": colours["accent_tint"],
        "accent3": colours["accent_deep"],
        "accent4": colours["accent"],
        "accent5": colours["accent_deep"],
        "accent6": colours["accent_tint"],
        "hlink": colours["accent"],
        "folHlink": colours["accent_deep"],
    }
    for variant, colours in WORKING_PALETTE.items()
}

# The shared header block of a content layout: the kicker label above the
# title, the title, and the thin rule that closes the header band. The
# rule keeps a clear gap under the title box, so it separates the header
# from the body and never reads as a title underline.
_WORKING_KICKER = {"x": 0.7, "y": 0.5, "w": 6.0, "h": 0.28, "pt": 12}
_WORKING_HEADING = {"x": 0.7, "y": 0.85, "w": 11.93, "h": 0.95, "pt": 28,
                    "ph": "title"}
_WORKING_RULE = {"x": 0.7, "y": 1.98, "w": 11.93, "h": 0.014}
_WORKING_BODY = {"x": 0.7, "y": 2.15, "w": 11.93, "h": 4.3, "pt": 16}
_WORKING_FIELD = {"x": 1.35, "y": 2.35, "w": 9.9, "h": 3.85}


def _working_content(layout: str, *, body: dict | None = None,
                     axes: list | None = None, field: dict | None = None) -> dict:
    """One content layout row: kicker, title, rule, and whatever it carries."""
    row = {"layout": layout, "kicker": _WORKING_KICKER, "title": _WORKING_HEADING,
           "rule": _WORKING_RULE}
    if body is not None:
        row["body"] = body
    if axes is not None:
        row["axes"] = axes
    if field is not None:
        row["field"] = field
    return row


# One row per role, in role order: the twelve shared roles plus `steps`
# and `pillars`. The matrix's field and axes live on the layout: IMPACT
# reads up the left edge, EFFORT sits right-aligned under the field, and
# the cross divides the quadrants the writer's items are placed into.
WORKING_LAYOUT_TABLE = (
    {"layout": LAYOUT_TITLE,
     "title": {"x": 0.7, "y": 2.5, "w": 11.93, "h": 1.3, "pt": 36, "ph": "ctrTitle"},
     "subtitle": {"x": 0.7, "y": 3.95, "w": 9.5, "h": 0.6, "pt": 18},
     "sample": True},
    _working_content("Agenda", body=_WORKING_BODY),
    {"layout": "Section",
     "kicker": {"x": 0.7, "y": 2.5, "w": 6.0, "h": 0.28, "pt": 12},
     "title": {"x": 0.7, "y": 2.9, "w": 11.93, "h": 1.1, "pt": 32, "ph": "title"}},
    _working_content("Bullets", body=_WORKING_BODY),
    _working_content("Columns"),
    _working_content("Comparison"),
    _working_content("Table"),
    _working_content("Metrics"),
    _working_content("Bars"),
    _working_content("Timeline"),
    _working_content("Matrix",
                     axes=[{"text": "IMPACT", "x": 0.72, "y": 4.1, "w": 0.35, "h": 0.35,
                            "pt": 12, "vert": True},
                           {"text": "EFFORT", "x": 8.0, "y": 6.28, "w": 4.63, "h": 0.28,
                            "pt": 12, "algn": "r"}],
                     field=_WORKING_FIELD),
    _working_content("Steps"),
    _working_content("Pillars"),
    {"layout": LAYOUT_CLOSING,
     "title": {"x": 0.7, "y": 2.8, "w": 11.93, "h": 1.1, "pt": 32, "ph": "ctrTitle",
               "text": CLOSING_TEXT}},
)

WORKING_TEMPLATE = {
    "name": "Working session",
    "palette": WORKING_PALETTE,
    "colours": _WORKING_SLOTS,
    "fonts": (WORKING_FONTS["heading"], WORKING_FONTS["body"]),
    "mark": None,
    # Inside the half-inch margin nothing may cross: the footer sits above
    # the 7.0 inch line, as the Executive review's does.
    "footer_box": (0.7, 6.6, 6, 0.3),
    # The running label above every content title. It is part of the
    # layout, styled as a label, never a second title.
    "kicker_text": "WORKING SESSION",
}


def working_recipe(variant: str = "dark") -> dict:
    """The Working session's role rules, in the shared writer's slot shape."""
    if variant not in WORKING_PALETTE:
        raise ValueError(f"unknown variant {variant}")
    palette = WORKING_PALETTE[variant]
    scale = WORKING_TYPE_SCALE
    region = [0.7, 2.15, 11.93, 4.3]
    grid = {"region": region, "headerFill": palette["accent"],
            "headerInk": palette["background"], "cellInk": palette["text"],
            "headerPt": scale["table_header"], "cellPt": scale["table_cell"]}
    return {
        "id": "working-tracer",
        "name": "Working session",
        "sections": [dict(section) for section in DEFAULT_SECTIONS],
        "slides": [
            {"role": "title", "layout": "Title Slide",
             "slots": {"title": {"maxChars": 60},
                       "subtitle": {"region": [0.7, 3.95, 9.5, 0.6],
                                    "ink": palette["muted"], "pt": 18}}},
            {"role": "agenda", "layout": "Agenda",
             "slots": {"body": {"region": region, "minPt": scale["body"]}}},
            {"role": "section", "layout": "Section"},
            {"role": "bullets", "layout": "Bullets",
             "slots": {"body": {"region": region, "minPt": scale["body"]}}},
            {"role": "columns", "layout": "Columns",
             "slots": {"columns": {"region": region, "headingInk": palette["text"],
                                   "pointInk": palette["text"], "headingPt": 16,
                                   "pointPt": 16, "rules": True,
                                   "ruleFill": palette["muted"]}}},
            {"role": "comparison", "layout": "Comparison",
             "slots": {"table": dict(grid)}},
            {"role": "table", "layout": "Table", "slots": {"table": dict(grid)}},
            {"role": "metrics", "layout": "Metrics",
             "slots": {"metrics": {"region": region, "valueInk": palette["text"],
                                   "labelInk": palette["text"], "changeInk": palette["muted"],
                                   "valuePt": 28, "labelPt": 16, "changePt": 12}}},
            {"role": "bars", "layout": "Bars",
             "slots": {"bars": {"region": region, "barFill": palette["accent"],
                                "axisFill": palette["muted"], "valueInk": palette["muted"],
                                "labelInk": palette["text"], "valuePt": 12, "labelPt": 12}}},
            {"role": "timeline", "layout": "Timeline",
             "slots": {"timeline": {"region": [0.7, 2.15, 11.93, 2.7],
                                    "lineFill": palette["muted"], "tickFill": palette["accent"],
                                    "dateInk": palette["muted"], "textInk": palette["text"],
                                    "datePt": 12, "textPt": 16}}},
            {"role": "matrix", "layout": "Matrix",
             "slots": {"matrix": {"region": [1.35, 2.35, 9.9, 3.85],
                                  "axisFill": palette["muted"], "axisInk": palette["muted"],
                                  "itemInk": palette["text"], "dotFill": palette["accent"],
                                  "axisPt": 12, "itemPt": 14, "axes_on_layout": True}}},
            {"role": "steps", "layout": "Steps",
             "slots": {"steps": {"region": region, "lineFill": palette["muted"],
                                 "markerFill": palette["accent"], "numberInk": palette["muted"],
                                 "textInk": palette["text"], "numberPt": 12, "textPt": 16}}},
            {"role": "pillars", "layout": "Pillars",
             "slots": {"pillars": {"region": region, "headingInk": palette["text"],
                                   "lineInk": palette["text"], "headingPt": 16, "linePt": 16,
                                   "rules": True, "ruleFill": palette["muted"]}}},
            {"role": "closing", "layout": "Closing", "fixed": True},
        ],
    }


# The Deck Kit palette. Five colour roles, as every template has: a warm
# paper ground, an ink, one amber accent with its tint and its deep pair.
# Dark and light are two sets of values for the same roles. Every ink
# meets a 4.5:1 contrast against its background (checked by tests).
DECK_KIT_PALETTE = {
    "dark": {
        "background": "14181A",
        "text": "F3F0E9",
        "accent": "E3B15F",
        "muted": "A7A093",
        "accent_tint": "F0D3A0",
        "accent_deep": "A9772D",
    },
    "light": {
        "background": "FBF9F4",
        "text": "1F2320",
        "accent": "8A5A12",
        "muted": "656158",
        "accent_tint": "E8D3AC",
        "accent_deep": "64400A",
    },
}

DECK_KIT_FONTS = {"display": "Georgia", "heading": "Segoe UI",
                  "body": "Segoe UI", "figures": "Consolas"}

# One type scale for every role, inside the spec's limits: titles 28 pt
# and up, prose 16 pt and up, captions, table cells and footers 12 pt and
# up. The roles draw from this one table, so a claim, an evidence grid and
# a chart share the same typography instead of each inventing its own.
DECK_KIT_TYPE_SCALE = {
    "display": 40,        # the cover's title
    "section": 32,        # a divider's title
    "heading": 28,        # a content slide's title
    "body": 16,           # prose the writer draws
    "subtitle": 16,
    "agenda_item": 16,
    "closing_ask": 16,
    "columns_heading": 16,
    "columns_point": 16,
    "pillar_heading": 16,
    "pillar_line": 16,
    "step_number": 14,
    "step_text": 16,
    "quote_text": 28,
    "quote_attribution": 14,
    "table_header": 14,
    "table_cell": 14,
    "footer": 12,
    "metric_value": 30,
    "metric_label": 16,
    "metric_change": 14,
    "bignum_value": 72,
    "bignum_label": 16,
    "bignum_sentence": 16,
    "bar_value": 12,
    "bar_label": 12,
    "timeline_date": 14,
    "timeline_text": 14,
    "matrix_axis": 16,
    "matrix_label": 14,
}

# The content regions each role draws into, in inches, all inside the
# half-inch margin. One set for every role, so the body column is the
# same width whichever layout a slide uses.
DECK_KIT_REGIONS = {
    "body": [0.9, 1.8, 11.5, 4.6],
    "columns": [0.9, 1.9, 11.5, 4.4],
    "metrics": [0.9, 2.3, 11.5, 3.2],
    "bignum": [0.9, 1.8, 11.5, 3.9],
    "bars": [0.9, 1.8, 11.5, 4.5],
    "timeline": [0.9, 2.4, 11.5, 3.2],
    "matrix": [1.6, 1.8, 10.2, 4.2],
    "pillars": [0.9, 1.9, 11.5, 4.4],
    "steps": [0.9, 2.2, 11.5, 4.2],
    "quote": [1.7, 2.0, 9.9, 2.9],
    "quote_attr": [1.7, 5.2, 9.9, 0.5],
    "subtitle": [0.7, 3.9, 11.9, 0.8],
    "closing_asks": [2.9, 4.2, 7.5, 1.6],
    "takeaway": [0.9, 6.45, 11.5, 0.45],
    "table": [0.9, 1.7, 11.5, 4.6],
}

# The five narrative roles the 039 brief names, each mapped onto the
# schema roles that serve it. Every schema role is in exactly one family,
# so a mixed deck reads as an argument: a title, a claim, the evidence for
# it, a chart when the numbers carry the point, and the takeaway.
DECK_KIT_FAMILIES = {
    "title": ("title", "section"),
    "claim": ("agenda", "bullets", "content", "bignum", "quote"),
    "evidence": ("columns", "comparison", "table", "metrics", "matrix",
                 "pillars", "steps"),
    "chart": ("bars", "timeline"),
    "takeaway": ("closing",),
}

_DECK_KIT_SLOTS = {
    variant: {
        "dk1": colours["text"],
        "lt1": colours["background"],
        "dk2": colours["muted"],
        "lt2": colours["accent_tint"],
        "accent1": colours["accent"],
        "accent2": colours["accent_tint"],
        "accent3": colours["accent_deep"],
        "accent4": colours["accent"],
        "accent5": colours["accent_deep"],
        "accent6": colours["accent_tint"],
        "hlink": colours["accent"],
        "folHlink": colours["accent_deep"],
    }
    for variant, colours in DECK_KIT_PALETTE.items()
}

DECK_KIT_TEMPLATE = {
    "name": "Deck Kit",
    "palette": DECK_KIT_PALETTE,
    "colours": _DECK_KIT_SLOTS,
    "fonts": (DECK_KIT_FONTS["heading"], DECK_KIT_FONTS["body"]),
    "mark": None,
    "footer_box": (0.7, 6.6, 6, 0.3),
}

# The shared header of every content layout: one title box, the same place
# and size in every role, so the typography does not jump between slides.
_DECK_KIT_HEADING = {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28,
                    "ph": "title"}
_DECK_KIT_BODY = {"x": 0.9, "y": 1.8, "w": 11.5, "h": 4.6, "pt": 16}


def _deck_kit_row(layout: str, *, body: bool = False, sample: bool = False,
                  title: dict | None = None) -> dict:
    """One layout row: the shared heading, plus a body only where it fills."""
    row = {"layout": layout, "title": dict(title or _DECK_KIT_HEADING)}
    if body:
        row["body"] = dict(_DECK_KIT_BODY)
    if sample:
        row["sample"] = True
    return row


# One row per role in ROLE_BODY_FIELDS, in schema order. Title and divider
# are furniture; every other layout is named for the role it serves, so a
# reader of the shell sees the same role names the fill prompt uses.
DECK_KIT_LAYOUT_TABLE = (
    _deck_kit_row(LAYOUT_TITLE, sample=True,
                  title={"x": 0.7, "y": 2.4, "w": 11.9, "h": 1.4, "pt": 40,
                         "ph": "ctrTitle", "font": DECK_KIT_FONTS["display"]}),
    _deck_kit_row("Agenda", body=True),
    _deck_kit_row(LAYOUT_DIVIDER,
                  title={"x": 0.7, "y": 3.2, "w": 11.9, "h": 1.2, "pt": 32,
                         "ph": "title"}),
    _deck_kit_row("Bullets", body=True),
    _deck_kit_row("Content", body=True),
    _deck_kit_row("Columns"),
    _deck_kit_row("Comparison"),
    _deck_kit_row("Table"),
    _deck_kit_row("Metrics"),
    _deck_kit_row("Bignum"),
    _deck_kit_row("Bars"),
    _deck_kit_row("Timeline"),
    _deck_kit_row("Matrix"),
    _deck_kit_row("Pillars"),
    _deck_kit_row("Steps"),
    _deck_kit_row("Quote"),
    _deck_kit_row(LAYOUT_CLOSING,
                  title={"x": 0.7, "y": 2.8, "w": 11.9, "h": 1.1, "pt": 32,
                         "ph": "ctrTitle", "text": CLOSING_TEXT}),
)


def deck_kit_recipe(variant: str = "dark") -> dict:
    """The Deck Kit's role rules: one layout per schema role, one type scale."""
    if variant not in DECK_KIT_PALETTE:
        raise ValueError(f"unknown variant {variant}")
    palette = DECK_KIT_PALETTE[variant]
    scale = DECK_KIT_TYPE_SCALE
    region = DECK_KIT_REGIONS["body"]
    figures = DECK_KIT_FONTS["figures"]

    def table_slots() -> dict:
        return {"region": DECK_KIT_REGIONS["table"],
                "headerFill": palette["accent"], "headerInk": palette["background"],
                "cellInk": palette["text"],
                "headerPt": scale["table_header"], "cellPt": scale["table_cell"]}

    def takeaway_slots() -> dict:
        return {"region": DECK_KIT_REGIONS["takeaway"], "ink": palette["accent"],
                "pt": scale["body"]}

    return {
        "id": "deck-kit",
        "name": "Deck Kit",
        "sections": [dict(section) for section in DEFAULT_SECTIONS],
        "slides": [
            {"role": "title", "layout": "Title Slide",
             "slots": {"title": {"maxChars": 60},
                       "subtitle": {"region": DECK_KIT_REGIONS["subtitle"],
                                    "ink": palette["muted"], "pt": scale["subtitle"]}}},
            {"role": "agenda", "layout": "Agenda",
             "slots": {"title": {"maxChars": 60},
                       "body": {"region": region, "minPt": scale["agenda_item"]}}},
            {"role": "section", "layout": "Divider",
             "slots": {"title": {"maxChars": 40}}},
            {"role": "bullets", "layout": "Bullets",
             "slots": {"title": {"maxChars": 60},
                       "body": {"region": region, "minPt": scale["body"]}}},
            {"role": "content", "layout": "Content",
             "slots": {"title": {"maxChars": 60},
                       "body": {"region": region, "minPt": scale["body"]}}},
            {"role": "columns", "layout": "Columns",
             "slots": {"title": {"maxChars": 60},
                       "columns": {"region": DECK_KIT_REGIONS["columns"],
                                   "headingInk": palette["accent"],
                                   "pointInk": palette["text"],
                                   "headingPt": scale["columns_heading"],
                                   "pointPt": scale["columns_point"]}}},
            {"role": "comparison", "layout": "Comparison",
             "slots": {"title": {"maxChars": 60}, "table": table_slots(),
                       "takeaway": takeaway_slots()}},
            {"role": "table", "layout": "Table",
             "slots": {"title": {"maxChars": 60}, "table": table_slots(),
                       "takeaway": takeaway_slots()}},
            {"role": "metrics", "layout": "Metrics",
             "slots": {"title": {"maxChars": 60},
                       "metrics": {"region": DECK_KIT_REGIONS["metrics"],
                                   "valueInk": palette["accent"],
                                   "labelInk": palette["text"],
                                   "changeInk": palette["muted"],
                                   "valuePt": scale["metric_value"],
                                   "labelPt": scale["metric_label"],
                                   "changePt": scale["metric_change"],
                                   "font": figures}}},
            {"role": "bignum", "layout": "Bignum",
             "slots": {"title": {"maxChars": 60},
                       "bignum": {"region": DECK_KIT_REGIONS["bignum"],
                                  "valueInk": palette["accent"],
                                  "labelInk": palette["muted"],
                                  "sentenceInk": palette["text"],
                                  "valuePt": scale["bignum_value"],
                                  "labelPt": scale["bignum_label"],
                                  "sentencePt": scale["bignum_sentence"],
                                  "font": figures}}},
            {"role": "bars", "layout": "Bars",
             "slots": {"title": {"maxChars": 60},
                       "bars": {"region": DECK_KIT_REGIONS["bars"],
                                "barFill": palette["accent"],
                                "axisFill": palette["muted"],
                                "valueInk": palette["text"],
                                "labelInk": palette["muted"],
                                "valuePt": scale["bar_value"],
                                "labelPt": scale["bar_label"],
                                "font": figures}}},
            {"role": "timeline", "layout": "Timeline",
             "slots": {"title": {"maxChars": 60},
                       "timeline": {"region": DECK_KIT_REGIONS["timeline"],
                                    "lineFill": palette["muted"],
                                    "tickFill": palette["accent"],
                                    "dateInk": palette["text"],
                                    "textInk": palette["muted"],
                                    "datePt": scale["timeline_date"],
                                    "textPt": scale["timeline_text"]}}},
            {"role": "matrix", "layout": "Matrix",
             "slots": {"title": {"maxChars": 60},
                       "matrix": {"region": DECK_KIT_REGIONS["matrix"],
                                  "axisFill": palette["muted"],
                                  "axisInk": palette["muted"],
                                  "itemInk": palette["text"],
                                  "dotFill": palette["accent"],
                                  "axisPt": scale["matrix_axis"],
                                  "itemPt": scale["matrix_label"]}}},
            {"role": "pillars", "layout": "Pillars",
             "slots": {"title": {"maxChars": 60},
                       "pillars": {"region": DECK_KIT_REGIONS["pillars"],
                                   "bandFill": palette["accent_tint"],
                                   "headingInk": palette["text"],
                                   "lineInk": palette["text"],
                                   "headingPt": scale["pillar_heading"],
                                   "linePt": scale["pillar_line"]}}},
            {"role": "steps", "layout": "Steps",
             "slots": {"title": {"maxChars": 60},
                       "steps": {"region": DECK_KIT_REGIONS["steps"],
                                 "lineFill": palette["muted"],
                                 "markerFill": palette["accent"],
                                 "numberInk": palette["muted"],
                                 "textInk": palette["text"],
                                 "numberPt": scale["step_number"],
                                 "textPt": scale["step_text"]}}},
            {"role": "quote", "layout": "Quote",
             "slots": {"title": {"maxChars": 60},
                       "quote": {"region": DECK_KIT_REGIONS["quote"],
                                 "attrRegion": DECK_KIT_REGIONS["quote_attr"],
                                 "ink": palette["text"],
                                 "attrInk": palette["accent"],
                                 "pt": scale["quote_text"],
                                 "attrPt": scale["quote_attribution"],
                                 "font": DECK_KIT_FONTS["display"]}}},
            {"role": "closing", "layout": "Closing", "fixed": True,
             "slots": {"asks": {"region": DECK_KIT_REGIONS["closing_asks"],
                                "ink": palette["text"], "pt": scale["closing_ask"]}}},
        ],
    }


def _theme(name: str, fonts: tuple, slots: dict) -> bytes:
    """A theme part: the palette's slots, the fonts, and the fixed shape styles."""
    major, minor = fonts
    return _xml(
        f'<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="{escape(name)}">'
        "<a:themeElements>"
        f'<a:clrScheme name="{escape(name)}">'
        + "".join(
            f'<a:{slot}><a:srgbClr val="{value}"/></a:{slot}>'
            for slot, value in slots.items()
        )
        + "</a:clrScheme>"
        f'<a:fontScheme name="{escape(name)}"><a:majorFont><a:latin typeface="{escape(major)}"/>'
        '<a:ea typeface=""/><a:cs typeface=""/></a:majorFont>'
        f'<a:minorFont><a:latin typeface="{escape(minor)}"/><a:ea typeface=""/><a:cs typeface=""/>'
        "</a:minorFont></a:fontScheme>"
        f'<a:fmtScheme name="{escape(name)}"><a:fillStyleLst>'
        '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
        '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
        '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
        "</a:fillStyleLst><a:lnStyleLst>"
        '<a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
        '<a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
        '<a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
        "</a:lnStyleLst><a:effectStyleLst>"
        "<a:effectStyle><a:effectLst/></a:effectStyle>"
        "<a:effectStyle><a:effectLst/></a:effectStyle>"
        "<a:effectStyle><a:effectLst/></a:effectStyle>"
        "</a:effectStyleLst><a:bgFillStyleLst>"
        '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
        '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
        '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
        "</a:bgFillStyleLst></a:fmtScheme></a:themeElements>"
        "<a:objectDefaults/><a:extraClrSchemeLst/></a:theme>"
    )
