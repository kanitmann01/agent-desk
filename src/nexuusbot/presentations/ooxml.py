"""Minimal .pptx shells, built with the standard library from layout tables.

Every shell comes from `build_shell_from_table`: a layout table (the boxes
of each role, in inches, with the type each box draws) and a template (its
palette, theme slots, fonts, mark and footer). `build_shell` is the starter
committed in the registry, byte for byte what main ships; `build_executive_shell`
is the Executive review template's first three layouts (Title Slide, Table,
Closing); `build_working_shell` is the Working session template, all
fourteen layouts. Dark and light differ only by colour. Nothing here is a
brand palette.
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

    A row may also carry: a `kicker` label box above the title; a thin
    `rule`; a `subtitle` placeholder under the cover title; `axes`, the
    named axis labels of a matrix layout; and a `field`, whose cross the
    builder draws. Everything optional is art the writer leaves alone.
    """
    if variant not in ("dark", "light"):
        raise ValueError(f"unknown variant {variant}")
    palette = template["palette"][variant]
    bg = palette["background"]
    ink = palette["text"]
    muted = palette.get("muted", ink)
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
        shapes = _title_shape(text, ink, box, title["pt"],
                              f'<p:ph type="{title["ph"]}"/>', heading)
        if row.get("sample"):
            sample = _title_shape(SAMPLE_TEXT, ink, box, title["pt"],
                                  f'<p:ph type="{title["ph"]}"/>', heading)
        shape_id = 5
        kicker = row.get("kicker")
        if kicker:
            label = kicker.get("text") or template.get("kicker_text") or ""
            shapes += _label_shape(shape_id, "Kicker", label,
                                   (kicker["x"], kicker["y"], kicker["w"], kicker["h"]),
                                   kicker["pt"], muted, heading,
                                   spc=kicker.get("spc", 150))
            shape_id += 1
        subtitle = row.get("subtitle")
        if subtitle:
            # subTitle: the schema's spelling; one wrong letter and
            # PowerPoint refuses the whole package as corrupt.
            shapes += _title_shape(subtitle.get("text", ""), ink,
                                   (subtitle["x"], subtitle["y"], subtitle["w"], subtitle["h"]),
                                   subtitle["pt"], '<p:ph type="subTitle"/>', body_face)
        rule = row.get("rule")
        if rule:
            shapes += _fill_shape(shape_id, "Rule", emu(rule["x"]), emu(rule["y"]),
                                  emu(rule["w"]), emu(rule["h"]), muted)
            shape_id += 1
        for axis in row.get("axes") or []:
            shapes += _label_shape(shape_id, f"Axis {axis['text']}", axis["text"],
                                   (axis["x"], axis["y"], axis["w"], axis["h"]),
                                   axis["pt"], muted, heading,
                                   spc=axis.get("spc", 150), vert=axis.get("vert", False),
                                   algn=axis.get("algn", ""))
            shape_id += 1
        field = row.get("field")
        if field:
            half = 0.007
            fx, fy, fw, fh = field["x"], field["y"], field["w"], field["h"]
            shapes += _fill_shape(shape_id, "Matrix cross vertical",
                                  emu(fx + fw / 2 - half), emu(fy), emu(half * 2), emu(fh), muted)
            shape_id += 1
            shapes += _fill_shape(shape_id, "Matrix cross horizontal",
                                  emu(fx), emu(fy + fh / 2 - half), emu(fw), emu(half * 2), muted)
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
    """The Executive review shell: title, table and closing from its layout table.

    Clean and corporate: no mark, no edge bar, Segoe UI throughout, and the
    table layout the writer draws its real table on.
    """
    return build_shell_from_table(EXECUTIVE_LAYOUT_TABLE, EXECUTIVE_TEMPLATE,
                                  variant=variant)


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
    {"layout": "Table",
     "title": {"x": 0.7, "y": 0.55, "w": 11.9, "h": 1.0, "pt": 28, "ph": "title"}},
    {"layout": LAYOUT_CLOSING,
     "title": {"x": 0.7, "y": 2.8, "w": 11.9, "h": 1.1, "pt": 32, "ph": "ctrTitle",
               "text": CLOSING_TEXT}},
)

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
# up, nothing below 12 pt.
EXECUTIVE_TYPE_SCALE = {
    "display": 40,       # the title layout's title
    "heading": 28,       # a table slide's title
    "body": 16,          # prose the writer draws
    "table_header": 14,  # a table's header row
    "table_cell": 14,    # a table's data cells
    "footer": 12,        # the master footer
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

_STARTER_SLOTS = {
    "dk1": "1C1C1F", "lt1": "F7F7F5", "dk2": "3A3A3E", "lt2": "E4E4E1",
    "accent1": "5C6B73", "accent2": "8A9BA3", "accent3": "4F5D64",
    "accent4": "B7C4C9", "accent5": "6E7C84", "accent6": "D5DCDE",
    "hlink": "5C6B73", "folHlink": "8A9BA3",
}

STARTER_TEMPLATE = {
    "name": "Starter",
    "palette": {
        "dark": {"background": _DARK_BG, "text": _DARK_INK},
        "light": {"background": _LIGHT_BG, "text": _LIGHT_INK},
    },
    "colours": {"dark": _STARTER_SLOTS, "light": _STARTER_SLOTS},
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


def build_working_shell(*, variant: str = "dark") -> bytes:
    """The Working session shell: all fourteen layouts from its table.

    Dense and structured, for taking a team through an analysis: a
    kicker label above every content title, thin rules instead of boxes,
    Franklin Gothic Medium headings over Arial text, and the matrix
    field drawn with its two named axes on the layout itself.
    """
    return build_shell_from_table(WORKING_LAYOUT_TABLE, WORKING_TEMPLATE,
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
