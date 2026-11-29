"""The Working session template: fourteen layouts, rendered roles, fit.

The seam is the builder and the package it writes, as in
test_presentation_executive. The committed starter shells stay pinned in
their own file; the Working session shells are pinned by the sha256 of
each OOXML part (part bytes are stable everywhere, the zip container's
deflate stream is not). The kicker, the matrix axes and the step order
are checked on the parts themselves; the rendered proof lives under
docs/evidence/2026-11-28-presentation-templates/working-session/.
"""

import hashlib
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.presentations.ooxml import (
    WORKING_FONTS,
    WORKING_LAYOUT_TABLE,
    WORKING_PALETTE,
    WORKING_TEMPLATE,
    WORKING_TYPE_SCALE,
    SAMPLE_TEXT,
    build_shell,
    build_working_shell,
    read_parts,
    working_recipe,
)
from nexuusbot.presentations.writer import package_problems, slide_texts, write_deck
from test_presentation_executive import STARTER_SHA256

PACK = ROOT / "registry" / "plugins" / "presentation-starter"
THUMBS = ROOT / "docs" / "evidence" / "2026-11-28-presentation-templates" / "working-session" / "thumbs"

# The Working session shells, pinned part by part. Regenerate with:
#   python -c "import sys; sys.path.insert(0, 'src');
#   from nexuusbot.presentations.ooxml import *; ..."
# (see docs/evidence/2026-11-28-presentation-templates/working-session)
WORKING_PART_SHA256 = {
    "dark": {
        "[Content_Types].xml": "a3579aa2164b343691b8fbe5775a604cd6d2e3aadcf3b474544333cbd93cb49c",
        "_rels/.rels": "b565c9400b93135bbb5ec294b47b8785b74bdbb1b69239415ca89565577acde7",
        "docProps/app.xml": "ed20df79fdf7382ce5ac0bb44800a51285c37ed4ac500324a68c5a7a6bb0df10",
        "docProps/core.xml": "b237faa6558ed7d3d4a6e8b6090305112b4f9ed44eca790274cbe26ebeddbc4b",
        "ppt/_rels/presentation.xml.rels": "e9402ae1e978a092cef4cfea4b6f01a4963d1a441cdaa2fce4252fbe0794310a",
        "ppt/presentation.xml": "7b814b8d2487c27c6733328734a34e8d49aca599d479076061ebacc171b7a18c",
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout10.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout11.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout12.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout13.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout14.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout2.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout3.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout4.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout5.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout6.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout7.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout8.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout9.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/slideLayout1.xml": "d39ef8fced253553dbc4e44a7fda2a3deb92be52be09e45dfed7d4b175fa7591",
        "ppt/slideLayouts/slideLayout10.xml": "369db84cbf4ddd980442fa61aeeb8d94ff20d5a2a2ca2386e3b5ab4ad71dd26d",
        "ppt/slideLayouts/slideLayout11.xml": "27176cf97441c48d4ef5531a2ce7fc954500da83e2cc7ec1287b95d0f528d2ce",
        "ppt/slideLayouts/slideLayout12.xml": "006c194d5f63d17cde4302478a1dc38fd6243a67bc4cf55e56ad5fbb205e8d24",
        "ppt/slideLayouts/slideLayout13.xml": "dacb1a6b4c0c035edb45323149aaeb0b5ed57603b3a9423ca822125163879ab2",
        "ppt/slideLayouts/slideLayout14.xml": "fe4fce668a9d1df6950b5b2c1175332b96513ddb0ed754b4b399f180d2d74666",
        "ppt/slideLayouts/slideLayout2.xml": "20d339810773b6db569ec4358551bca29260377d2ec05f94c061b59e1fc3ef2d",
        "ppt/slideLayouts/slideLayout3.xml": "390697c5b7185f626d4b1bb830c8ce57cc57a7f3d84289c43768b35284fc9778",
        "ppt/slideLayouts/slideLayout4.xml": "fd412ded76564ceadba36ae4dfba87f68fad1e15bf89f05fa02db0ff86a6a18c",
        "ppt/slideLayouts/slideLayout5.xml": "6bd7977d01cd5edce51f33be92d11a71ca3b6c4fd48f520bf06bdc70c9490d6e",
        "ppt/slideLayouts/slideLayout6.xml": "725c6bec1c2bcfe3f440d7576aff5aaf07cd52d89a463a9cd957eb5e730a28e5",
        "ppt/slideLayouts/slideLayout7.xml": "0f93fd4c11f766103b0897bfc59e42d52889572a7476f4fdefc5913b7719afe8",
        "ppt/slideLayouts/slideLayout8.xml": "92825b03c5742190cf3329ecf4257d4fd649e39957b52e99017ace3ec43e7764",
        "ppt/slideLayouts/slideLayout9.xml": "8870f887762078ea00efa20931fe07cc6fe147789c03c9192b196a280f71394e",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": "73b21b009963637775680d64b4d328e6fb8932ed9d6856eda1471c1b11312e1d",
        "ppt/slideMasters/slideMaster1.xml": "5776805d9ff44b625d3017760e30d7c0e83241459e64fcb877f77edda1644e2c",
        "ppt/slides/_rels/slide1.xml.rels": "4603dbf1423124c3ade361d93d92bf369e57701c904107ce24e1b73ba0b549a3",
        "ppt/slides/slide1.xml": "e939fb7ecd62d479644e9fca6c41a545c137d5ec6a00d258e7e9cb22fd4af7a6",
        "ppt/theme/theme1.xml": "114e92d5ecc61d306f2fac11c564a1465868c300c44a1cbba2eb094828171474",
    },
    "light": {
        "[Content_Types].xml": "a3579aa2164b343691b8fbe5775a604cd6d2e3aadcf3b474544333cbd93cb49c",
        "_rels/.rels": "b565c9400b93135bbb5ec294b47b8785b74bdbb1b69239415ca89565577acde7",
        "docProps/app.xml": "ed20df79fdf7382ce5ac0bb44800a51285c37ed4ac500324a68c5a7a6bb0df10",
        "docProps/core.xml": "b237faa6558ed7d3d4a6e8b6090305112b4f9ed44eca790274cbe26ebeddbc4b",
        "ppt/_rels/presentation.xml.rels": "e9402ae1e978a092cef4cfea4b6f01a4963d1a441cdaa2fce4252fbe0794310a",
        "ppt/presentation.xml": "7b814b8d2487c27c6733328734a34e8d49aca599d479076061ebacc171b7a18c",
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout10.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout11.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout12.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout13.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout14.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout2.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout3.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout4.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout5.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout6.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout7.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout8.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout9.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/slideLayout1.xml": "b4d38eaebc3f4149bc03fd7b0191beff147b531c296c5600ce9b95e23942db64",
        "ppt/slideLayouts/slideLayout10.xml": "d050f259b99737f07f3565d8ca0ef6a8a70e39f12c9341af7d59ecf625f3194e",
        "ppt/slideLayouts/slideLayout11.xml": "6f3fa0d09ca518b68f8aa8ff8708b7ef61b2e7619f21f98510355a93633a3ec8",
        "ppt/slideLayouts/slideLayout12.xml": "595d78569401103c4739201e5317b18473130bd2e7adbd67a4326661cc5699b6",
        "ppt/slideLayouts/slideLayout13.xml": "c6a99f2013eb3ae0cacc998116f7b62312980f42cdb69234bd0a0f1b4b679ecd",
        "ppt/slideLayouts/slideLayout14.xml": "a5fcd2b60f46fa950d8a89fb9c6b3f3ad22be02d6d8705c10c6e8732b226315a",
        "ppt/slideLayouts/slideLayout2.xml": "d0b04f70fa704d7ddb67b42e3712cdf7f9b3b4ef6395ab7b2170bd75b251ae56",
        "ppt/slideLayouts/slideLayout3.xml": "adacd987b2fc5fbcbe9b8f6c92b027c0165dd8212bdb609b82e704c0fa8ca12c",
        "ppt/slideLayouts/slideLayout4.xml": "da90a5ac78bb7c17175ab70fd6e2d02dec45a6a7ce83e78f0a9653e888b24720",
        "ppt/slideLayouts/slideLayout5.xml": "8511f46e725400c40bc9028eec070e504021e3154a2df6958accdb491571849b",
        "ppt/slideLayouts/slideLayout6.xml": "4c07f849d9bd6a9a3d2ac7ed04062157cccb90d64c7ae3d1f2f5262e0614af82",
        "ppt/slideLayouts/slideLayout7.xml": "0a42cec22523d09ad21f42dd52281067e3c8c4fcc542f3c7ef21a0bcc0b2c4c3",
        "ppt/slideLayouts/slideLayout8.xml": "217b2dd95a5f09201cd1cb1f002b54bb5678c3b846c4645c0a68bc2fd57a1a30",
        "ppt/slideLayouts/slideLayout9.xml": "5a50bbfb3ab6d5e9d5437a19e7df762e600d1926188a961908b75d3cb5b28223",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": "73b21b009963637775680d64b4d328e6fb8932ed9d6856eda1471c1b11312e1d",
        "ppt/slideMasters/slideMaster1.xml": "d399bde81e868a9ab887efca8f3b5958b912eda58cf626e6fb0c70ec22999644",
        "ppt/slides/_rels/slide1.xml.rels": "4603dbf1423124c3ade361d93d92bf369e57701c904107ce24e1b73ba0b549a3",
        "ppt/slides/slide1.xml": "11023477b66ccd37383d598ed46ef7f799bfdfbe1d160229f43b0c7b45831bf4",
        "ppt/theme/theme1.xml": "03787885a6068f78185d939d1ab4220a0d77376229c56550ba5fbe108f3ef6f2",
    },
}

# The spec's floors for the Working session type scale.
WORKING_FLOORS = {
    "display": 28, "section": 28, "heading": 28, "body": 16,
    "label": 12, "kicker": 12, "table_header": 12, "table_cell": 12, "footer": 12,
}

CONTENT_LAYOUTS = (
    "Agenda", "Section", "Bullets", "Columns", "Comparison", "Table",
    "Metrics", "Bars", "Timeline", "Matrix", "Steps", "Pillars",
)
LAYOUT_ORDER = ["Title Slide", *CONTENT_LAYOUTS, "Closing"]


def test_the_committed_starter_shells_are_byte_for_byte_main():
    """The starter's two shells are unchanged: sha256 against main's files."""
    for name, digest in STARTER_SHA256.items():
        blob = (PACK / "shells" / name).read_bytes()
        assert hashlib.sha256(blob).hexdigest() == digest, name


def test_the_starter_still_comes_from_its_layout_table():
    """The table-driven builder still writes the committed starter's parts."""
    dark = (PACK / "shells" / "starter-dark.pptx").read_bytes()
    light = (PACK / "shells" / "starter-light.pptx").read_bytes()
    assert read_parts(dark) == read_parts(build_shell(variant="dark", body_placeholder=True))
    assert read_parts(light) == read_parts(build_shell(variant="light", body_placeholder=True))


def test_the_working_shells_are_deterministic_and_pinned():
    """Both variants build twice the same, and every part's sha256 is pinned."""
    for variant, pinned in WORKING_PART_SHA256.items():
        first = build_working_shell(variant=variant)
        assert first == build_working_shell(variant=variant)
        parts = read_parts(first)
        seen = {name: hashlib.sha256(data).hexdigest() for name, data in parts.items()}
        assert seen == pinned, variant


def test_the_working_shell_carries_the_fourteen_layouts():
    """One layout per role, in role order, and no edge bar anywhere."""
    parts = read_parts(build_working_shell(variant="dark"))
    names = []
    for index in range(1, 15):
        layout = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
        names.append(re.search(r'<p:cSld name="([^"]*)"', layout).group(1))
    assert names == LAYOUT_ORDER
    master = parts["ppt/slideMasters/slideMaster1.xml"].decode("utf-8")
    assert master.count("<p:sldLayoutId ") == 14
    for index in range(1, 15):
        layout = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
        assert 'name="Mark"' not in layout  # thin rules, not an edge bar
        assert "gradFill" not in layout  # no gradient anywhere


def test_every_working_layout_box_stays_inside_the_half_inch_margin():
    """Nothing crosses the margin: every box of every row, footer included.

    The layout table's boxes (title, kicker, subtitle, rule, axes, field,
    body) and the master's footer must sit inside 0.5 to 12.83 by 0.5 to
    7.0 inches on the 13.33 by 7.5 inch slide.
    """
    margin = 0.5
    right = 13.333 - margin
    bottom = 7.5 - margin
    boxes = []
    for row in WORKING_LAYOUT_TABLE:
        for key in ("title", "subtitle", "kicker", "rule", "field"):
            if row.get(key):
                boxes.append(row[key])
        boxes.extend(row.get("axes") or [])
        if row.get("body"):
            boxes.append(row["body"])
    boxes.append({"x": 0.7, "y": 6.6, "w": 6.0, "h": 0.3})  # the footer box
    assert len(boxes) >= 30  # every row contributed what it declares
    for box in boxes:
        assert box["x"] >= margin and box["y"] >= margin, box
        assert box["x"] + box["w"] <= right, box
        assert box["y"] + box["h"] <= bottom, box


def test_no_working_type_is_below_its_floor():
    """The scale sits inside the spec's limits and the shells draw what it says."""
    for role, size in WORKING_TYPE_SCALE.items():
        assert size >= WORKING_FLOORS[role], role
    assert WORKING_FONTS["heading"] == "Franklin Gothic Medium"
    assert WORKING_FONTS["body"] == "Arial"
    for variant in ("dark", "light"):
        parts = read_parts(build_working_shell(variant=variant))
        for name, data in parts.items():
            for size in re.findall(rb'\bsz="(\d+)"', data):
                assert int(size) >= 1200, (variant, name)
        title = parts["ppt/slideLayouts/slideLayout1.xml"].decode("utf-8")
        assert 'sz="3600"' in title  # display
        agenda = parts["ppt/slideLayouts/slideLayout2.xml"].decode("utf-8")
        assert 'sz="2800"' in agenda  # heading
        assert 'sz="1600"' in agenda  # the body placeholder's prose floor
        bullets = parts["ppt/slideLayouts/slideLayout4.xml"].decode("utf-8")
        assert 'sz="1600"' in bullets  # bullets inherit the same prose floor


def test_the_cover_subtitle_uses_the_schema_spelling():
    """The subtitle placeholder's type is the schema's subTitle.

    The enum value is subTitle, capital T: a package whose layout writes
    type="subtitle" parses fine, passes the package checks, and is still
    refused by PowerPoint as corrupt (0x80070570), which is how the first
    specimen render failed.
    """
    for variant in ("dark", "light"):
        parts = read_parts(build_working_shell(variant=variant))
        cover = parts["ppt/slideLayouts/slideLayout1.xml"].decode("utf-8")
        assert '<p:ph type="subTitle"/>' in cover, variant
        assert '<p:cNvPr id="4" name="Subtitle"/>' in cover, variant
        assert 'type="subtitle"' not in cover, variant


def test_every_working_part_has_unique_shape_ids():
    """Every cNvPr id is unique inside its XML part.

    The cover used to give both its title and subtitle id 2, which the
    package checks and LibreOffice tolerated but the OOXML shape tree
    does not. This assertion fails on that cover and protects every
    layout, master and slide part in both variants.
    """
    for variant in ("dark", "light"):
        for name, data in read_parts(build_working_shell(variant=variant)).items():
            if not name.endswith(".xml"):
                continue
            ids = re.findall(rb'<p:cNvPr\b[^>]*\bid="(\d+)"', data)
            assert len(ids) == len(set(ids)), (variant, name, ids)


def test_the_working_shell_uses_palette_colours_only():
    """Every colour in both variants is a palette value."""
    for variant, palette in WORKING_PALETTE.items():
        parts = read_parts(build_working_shell(variant=variant))
        used = set()
        for data in parts.values():
            used.update(re.findall(rb'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', data))
        used = {value.decode("ascii").upper() for value in used}
        assert used <= set(palette.values()), variant


def test_working_dark_and_light_differ_only_in_colour():
    """With every srgbClr normalised, both variants are the same bytes."""
    dark = read_parts(build_working_shell(variant="dark"))
    light = read_parts(build_working_shell(variant="light"))
    assert set(dark) == set(light)
    for name in dark:
        left = re.sub(rb'<a:srgbClr val="[0-9A-Fa-f]{6}"/>', b'<a:srgbClr val="CCCCCC"/>', dark[name])
        right = re.sub(rb'<a:srgbClr val="[0-9A-Fa-f]{6}"/>', b'<a:srgbClr val="CCCCCC"/>', light[name])
        assert left == right, name


def test_no_working_layout_underlines_its_title():
    """No underlined run anywhere, and no rule inside the title's band."""
    for variant in ("dark", "light"):
        parts = read_parts(build_working_shell(variant=variant))
        for name, data in parts.items():
            assert b'u="sng"' not in data, name
    for row in WORKING_LAYOUT_TABLE:
        title, rule = row.get("title"), row.get("rule")
        if title and rule:
            # the separator rule keeps a clear gap below the title box
            assert rule["y"] >= title["y"] + title["h"] + 0.12, row["layout"]


def test_the_kicker_is_a_label_above_every_content_title():
    """A kicker box sits above each content title, styled as a label.

    Smaller than the title, at or above the 12 pt floor, not a
    placeholder (so it cannot be read as a second title), and painted in
    the muted role. The cover and the closing carry no kicker.
    """
    for row in WORKING_LAYOUT_TABLE:
        layout = row["layout"]
        kicker, title = row.get("kicker"), row.get("title")
        if layout in CONTENT_LAYOUTS:
            assert kicker, layout
            assert kicker["y"] + kicker["h"] <= title["y"], layout
            assert kicker["pt"] < title["pt"], layout
            assert WORKING_FLOORS["kicker"] <= kicker["pt"] < title["pt"], layout
        else:
            assert not kicker, layout
    for variant in ("dark", "light"):
        parts = read_parts(build_working_shell(variant=variant))
        for index, layout in enumerate(LAYOUT_ORDER, start=1):
            xml = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
            kickers = re.findall(r'<p:cNvPr id="\d+" name="Kicker"/>', xml)
            if layout in CONTENT_LAYOUTS:
                assert len(kickers) == 1, (variant, layout)
                block = re.search(r"<p:sp><p:nvSpPr><p:cNvPr id=\"\d+\" name=\"Kicker\"/>.*?</p:sp>", xml, re.DOTALL).group(0)
                kicker = next(row["kicker"] for row in WORKING_LAYOUT_TABLE
                              if row["layout"] == layout)
                offset = re.search(r'<a:off x="(\d+)" y="(\d+)"/>', block)
                assert offset, (variant, layout)
                assert (int(offset.group(1)) / 914400, int(offset.group(2)) / 914400) == (
                    kicker["x"], kicker["y"]), (variant, layout)
                assert f'sz="{kicker["pt"] * 100}"' in block, (variant, layout)
                assert "<p:ph" not in block, layout  # art, not a placeholder
                assert WORKING_TEMPLATE["kicker_text"] in block, layout
                assert f'<a:srgbClr val="{WORKING_PALETTE[variant]["muted"]}"/>' in block, layout
            else:
                assert not kickers, (variant, layout)


def test_the_matrix_layout_names_both_axes():
    """The matrix layout carries two axis labels and the field cross.

    IMPACT runs up the left edge, EFFORT sits under the field; both are
    art labels at the 12 pt floor, and the cross divides the field.
    """
    index = LAYOUT_ORDER.index("Matrix") + 1
    row = WORKING_LAYOUT_TABLE[index - 1]
    axes = row.get("axes") or []
    assert [axis["text"] for axis in axes] == ["IMPACT", "EFFORT"]
    field = row["field"]
    for variant in ("dark", "light"):
        parts = read_parts(build_working_shell(variant=variant))
        xml = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
        assert '<a:bodyPr vert="vert270"/>' in xml  # IMPACT reads bottom to top
        for axis in axes:
            block = re.search(
                rf'<p:cNvPr id="\d+" name="Axis {re.escape(axis["text"])}"/>.*?</p:sp>',
                xml, re.DOTALL).group(0)
            assert f'<a:t>{axis["text"]}</a:t>' in block, (variant, axis["text"])
            assert f'<a:srgbClr val="{WORKING_PALETTE[variant]["muted"]}"/>' in block
        crosses = re.findall(r'name="Matrix cross [a-z]+"', xml)
        assert len(crosses) == 2, variant
        # the cross divides the field: one vertical line, one horizontal
        vertical = re.search(r'<p:cNvPr id="\d+" name="Matrix cross vertical"/>.*?<a:ext cx="(\d+)" cy="(\d+)"/>', xml, re.DOTALL)
        horizontal = re.search(r'<p:cNvPr id="\d+" name="Matrix cross horizontal"/>.*?<a:ext cx="(\d+)" cy="(\d+)"/>', xml, re.DOTALL)
        assert int(vertical.group(1)) < int(vertical.group(2))  # tall and thin
        assert int(horizontal.group(1)) > int(horizontal.group(2))  # wide and thin
        # both axis labels sit outside the field: no box overlaps an item's room
        for axis in axes:
            overlaps = not (
                axis["x"] + axis["w"] <= field["x"] or axis["x"] >= field["x"] + field["w"]
                or axis["y"] + axis["h"] <= field["y"] or axis["y"] >= field["y"] + field["h"]
            )
            assert not overlaps, axis["text"]


def test_the_working_palette_meets_the_contrast_floor():
    """Body text, muted labels and header text clear 4.5:1 in both variants."""
    def luminance(colour: str) -> float:
        value = int(colour, 16)
        channel = []
        for shift in (16, 8, 0):
            piece = ((value >> shift) & 255) / 255
            channel.append(piece / 12.92 if piece <= 0.04045
                           else ((piece + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channel[0] + 0.7152 * channel[1] + 0.0722 * channel[2]

    def ratio(a: str, b: str) -> float:
        first, second = luminance(a), luminance(b)
        high, low = max(first, second), min(first, second)
        return (high + 0.05) / (low + 0.05)

    for variant, palette in WORKING_PALETTE.items():
        assert ratio(palette["text"], palette["background"]) >= 4.5, variant
        assert ratio(palette["muted"], palette["background"]) >= 4.5, variant
        # the table header: background-coloured text on the accent fill
        assert ratio(palette["background"], palette["accent"]) >= 4.5, variant


def _working_recipe(variant: str) -> dict:
    """The Working session's shared role rules and this variant's palette."""
    return working_recipe(variant)


def _working_outline() -> dict:
    """Every role at its spec cap, the specimen the evidence pack renders."""
    return {
        "title": "Working session specimen",
        "slides": [
            {"role": "title", "title": "The analysis, end to end",
             "subtitle": "Everything the team looks at together"},
            {"role": "agenda", "title": "Where we are going",
             "bullets": ["Context", "Findings", "Options", "Trade-offs",
                         "Decision", "Owners", "Risks", "Next steps"]},
            {"role": "section", "title": "The findings"},
            {"role": "bullets", "title": "What the data says",
             "bullets": ["Volume is up a fifth", "Churn holds under two percent",
                         "Support waits shorten", "Costs track the plan",
                         "Hiring lands on plan"]},
            {"role": "columns", "title": "Three streams side by side",
             "columns": [
                 {"heading": "Demand", "bullets": ["Volume up", "Mix shifts", "Seasonality flat", "Pipeline fills"]},
                 {"heading": "Delivery", "bullets": ["Cycle time down", "Quality steady", "Backlog clears", "Hiring lands"]},
                 {"heading": "Cost", "bullets": ["Unit cost holds", "Cloud spend trims", "Licences fold", "Plan tracks"]},
             ]},
            {"role": "comparison", "title": "Build, buy or partner",
             "comparison": {
                 "criteria": ["Cost", "Speed", "Control", "Risk", "Fit"],
                 "options": [
                     {"name": "Build", "values": ["high", "slow", "full", "medium", "exact"]},
                     {"name": "Buy", "values": ["medium", "fast", "limited", "low", "close"]},
                     {"name": "Partner", "values": ["low", "medium", "shared", "medium", "close"]},
                 ],
             }},
            {"role": "table", "title": "The quarter by measure",
             "table": {
                 "header": ["Measure", "This quarter", "Target", "Change", "Owner"],
                 "rows": [
                     ["Revenue", "4.2M", "4.0M", "+5.0%", "Sales"],
                     ["Gross margin", "61%", "58%", "+3.0 pts", "Finance"],
                     ["Churn", "1.8%", "2.0%", "-0.2 pts", "Success"],
                     ["Runway", "19 months", "18 months", "+1 month", "Finance"],
                     ["Cycle time", "9 days", "10 days", "-1 day", "Delivery"],
                     ["CSAT", "4.4", "4.3", "+0.1", "Support"],
                 ],
             }},
            {"role": "metrics", "title": "The quarter in four figures",
             "metrics": [
                 {"label": "Revenue", "value": "4.2", "unit": "M", "change": "+5.0% vs target"},
                 {"label": "Gross margin", "value": "61", "unit": "%", "change": "+3.0 pts"},
                 {"label": "Churn", "value": "1.8", "unit": "%", "change": "-0.2 pts"},
                 {"label": "Runway", "value": "19", "unit": "months", "change": "+1 month"},
             ]},
            {"role": "bars", "title": "Volume by month",
             "bars": {"label": "Orders by month",
                      "values": [{"label": "Apr", "value": 31}, {"label": "May", "value": 34},
                                 {"label": "Jun", "value": 38}, {"label": "Jul", "value": 41},
                                 {"label": "Aug", "value": 39}, {"label": "Sep", "value": 44},
                                 {"label": "Oct", "value": 47}, {"label": "Nov", "value": 52}]}},
            {"role": "timeline", "title": "The plan to March",
             "timeline": [
                 {"date": "Dec", "text": "Spec frozen"},
                 {"date": "Jan", "text": "Pilot live"},
                 {"date": "Feb", "text": "Rollout"},
                 {"date": "Mar", "text": "Review"},
                 {"date": "Apr", "text": "Handover"},
                 {"date": "May", "text": "Retire old"},
             ]},
            {"role": "matrix", "title": "Where the work sits",
             "matrix": {"axes": {"x": "EFFORT", "y": "IMPACT"}, "items": [
                 {"label": "Quick wins", "x": 0.18, "y": 0.82},
                 {"label": "Big bets", "x": 0.78, "y": 0.8},
                 {"label": "Fill-ins", "x": 0.2, "y": 0.22},
                 {"label": "Question marks", "x": 0.8, "y": 0.2},
                 {"label": "Core", "x": 0.5, "y": 0.55},
                 {"label": "Watch", "x": 0.55, "y": 0.14},
             ]}},
            {"role": "steps", "title": "How a change ships",
             "steps": ["Draft", "Review", "Sign", "Pilot", "Roll", "Retire"]},
            {"role": "pillars", "title": "The plan stands on four pillars",
             "pillars": [
                 {"heading": "Demand", "bullets": ["Feed the pipeline", "Keep the mix", "Price with care"]},
                 {"heading": "Delivery", "bullets": ["Shorten the cycle", "Hold the quality", "Land the hiring"]},
                 {"heading": "Cost", "bullets": ["Trim the cloud bill", "Fold the licences", "Track the plan"]},
                 {"heading": "People", "bullets": ["Staff the pilot", "Share the on-call", "Grow the leads"]},
             ]},
            {"role": "closing"},
        ],
    }


def test_a_working_deck_round_trips_through_the_tools(tmp_path):
    """Create from a hand-written outline that uses every role, inspect, read back.

    The pack is synthetic, as in the executive test: the shells the
    builder wrote, a manifest declaring the deck tools, one recipe. The
    plugin itself ships in ticket 031-7.
    """
    from nexuusbot.presentations.packs import TemplatePack
    from nexuusbot.presentations.tools import ToolError, run_tool

    variant = "dark"
    pack_dir = tmp_path / "working"
    (pack_dir / "shells").mkdir(parents=True)
    (pack_dir / "recipes").mkdir(parents=True)
    for face in ("dark", "light"):
        (pack_dir / "shells" / f"working-{face}.pptx").write_bytes(
            build_working_shell(variant=face))
    recipe = _working_recipe(variant)
    (pack_dir / "recipes" / "working-tracer.json").write_text(
        json.dumps(recipe), encoding="utf-8")
    manifest = {
        "id": "presentation-working",
        "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": "working",
                "name": "Working session",
                "variants": {"dark": "shells/working-dark.pptx",
                             "light": "shells/working-light.pptx"},
                "recipes": ["recipes/working-tracer.json"],
            }],
            "tools": [
                {"name": "presentation_create"},
                {"name": "presentation_inspect"},
            ],
        },
    }
    (pack_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    pack = TemplatePack(
        id="working", name="Working session", version="0.1.0", digest="",
        root=pack_dir,
        variants={"dark": "shells/working-dark.pptx", "light": "shells/working-light.pptx"},
        recipes=["recipes/working-tracer.json"], thumbs={}, source="test",
    )
    outline = _working_outline()
    created = run_tool(
        "presentation_create",
        {"outline": outline, "template": "working", "recipe": "working-tracer",
         "variant": variant},
        tmp_path, packs=[pack],
    )
    assert created["slides"] == 14
    seen = run_tool(
        "presentation_inspect", {"file": created["file"]},
        tmp_path, packs=[pack],
    )
    assert seen["ok"] is True, seen["problems"]
    assert seen["problems"] == []
    texts = [row for row in seen["slides"]]
    assert len(texts) == 14
    # every item of every capped role is in the deck
    joined = "\n".join("\n".join(row["texts"]) for row in texts)
    for item in outline["slides"][1]["bullets"]:  # agenda at its cap of 8
        assert item in joined
    assert len(outline["slides"][3]["bullets"]) == 5  # bullets at its cap
    for item in outline["slides"][3]["bullets"]:
        assert item in joined
    for cell in outline["slides"][6]["table"]["rows"][5]:  # the table's last row
        assert cell in joined
    for item in outline["slides"][11]["steps"]:  # six steps in order
        assert item in joined
    for pillar in outline["slides"][12]["pillars"]:  # four pillars
        assert pillar["heading"] in joined
        for line in pillar["bullets"]:
            assert line in joined
    assert "The analysis, end to end" in joined
    assert "Everything the team looks at together" in joined  # the subtitle
    # no type drawn below a floor: explicit exhibit runs are 12 pt and up
    parts = read_parts((tmp_path / created["file"]).read_bytes())
    cover = parts["ppt/slides/slide1.xml"].decode("utf-8")
    assert 'sz="1800"' in cover  # the subtitle's size, written explicitly
    for name, data in parts.items():
        if "/slides/" in name:
            for size in re.findall(rb'\bsz="(\d+)"', data):
                assert int(size) >= 1200, (name, size)


def test_an_outline_over_a_role_cap_is_refused_with_the_cap_named(tmp_path):
    """Seven steps are refused at the tool with the cap in the reason."""
    from nexuusbot.presentations.packs import TemplatePack
    from nexuusbot.presentations.tools import ToolError, run_tool

    pack_dir = tmp_path / "working"
    (pack_dir / "shells").mkdir(parents=True)
    (pack_dir / "recipes").mkdir(parents=True)
    (pack_dir / "shells" / "working-dark.pptx").write_bytes(build_working_shell(variant="dark"))
    (pack_dir / "recipes" / "working-tracer.json").write_text(
        json.dumps(_working_recipe("dark")), encoding="utf-8")
    manifest = {
        "id": "presentation-working",
        "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": "working",
                "name": "Working session",
                "variants": {"dark": "shells/working-dark.pptx"},
                "recipes": ["recipes/working-tracer.json"],
            }],
            "tools": [{"name": "presentation_create"}],
        },
    }
    (pack_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    pack = TemplatePack(
        id="working", name="Working session", version="0.1.0", digest="",
        root=pack_dir, variants={"dark": "shells/working-dark.pptx"},
        recipes=["recipes/working-tracer.json"], thumbs={}, source="test",
    )
    outline = {
        "title": "Too many steps",
        "slides": [{"role": "steps", "title": "Seven moves",
                    "steps": ["a", "b", "c", "d", "e", "f", "g"]}],
    }
    try:
        run_tool("presentation_create", {"outline": outline, "template": "working",
                                         "recipe": "working-tracer", "variant": "dark"},
                 tmp_path, packs=[pack])
        raise AssertionError("an over-cap steps outline must be refused")
    except ToolError as exc:
        assert exc.status == 422
        assert "6" in exc.message and "steps" in exc.message


def test_a_written_working_deck_draws_steps_in_order():
    """The steps exhibit lays its markers out left to right, one to six."""
    recipe = _working_recipe("dark")
    outline = {"title": "Shipping", "slides": [
        {"role": "steps", "title": "How a change ships",
         "steps": ["Draft", "Review", "Sign", "Pilot", "Roll", "Retire"],
         "notes": "Sources: none supplied for this specimen."},
    ]}
    blob = write_deck(build_working_shell(variant="dark"), recipe, outline)
    assert package_problems(blob) == []
    xml = read_parts(blob)["ppt/slides/slide1.xml"].decode("utf-8")
    offsets = []
    for index in range(1, 7):
        marker = re.search(
            rf'<p:cNvPr id="\d+" name="Step {index} marker"/>.*?<a:off x="(\d+)"',
            xml, re.DOTALL)
        assert marker, index
        offsets.append(int(marker.group(1)))
        assert f"<a:t>{index}</a:t>" in xml  # the order is visible
    assert offsets == sorted(offsets) and len(set(offsets)) == 6
    for step in outline["slides"][0]["steps"]:
        assert step in xml
    rows = slide_texts(blob)
    assert rows[0]["notes"] == "Sources: none supplied for this specimen."


def test_a_written_working_matrix_places_every_item_inside_the_field():
    """Matrix items land inside the named field, labels clamped to it."""
    recipe = _working_recipe("dark")
    outline = {"title": "Positions", "slides": [
        {"role": "matrix", "title": "Where the work sits",
         "matrix": {"axes": {"x": "EFFORT", "y": "IMPACT"}, "items": [
             {"label": "Quick wins", "x": 0.18, "y": 0.82},
             {"label": "Big bets", "x": 0.78, "y": 0.8},
             {"label": "Edge case", "x": 0.0, "y": 0.0},
         ]}},
    ]}
    blob = write_deck(build_working_shell(variant="dark"), recipe, outline)
    assert package_problems(blob) == []
    xml = read_parts(blob)["ppt/slides/slide1.xml"].decode("utf-8")
    field = [1.35, 2.35, 9.9, 3.85]
    left, top = field[0], field[1]
    right, bottom_ = field[0] + field[2], field[1] + field[3]
    dots = re.findall(
        r'<p:cNvPr id="\d+" name="Dot \d+"/>.*?<a:off x="(\d+)" y="(\d+)"/>',
        xml)
    assert len(dots) == 3
    margin = 0.5
    for x_emu, y_emu in dots:
        x, y = int(x_emu) / 914400, int(y_emu) / 914400
        assert left <= x <= right and top <= y <= bottom_, (x, y)
        assert margin <= x and y >= margin  # and never outside the margin
    for label in ("Quick wins", "Big bets", "Edge case"):
        assert label in xml


def test_a_written_working_pillars_slide_separates_its_columns_with_rules():
    """Pillars draw as text columns with thin rules between, not boxes."""
    recipe = _working_recipe("dark")
    outline = {"title": "Pillars", "slides": [
        {"role": "pillars", "title": "Four pillars carry the plan",
         "pillars": [
             {"heading": "Demand", "bullets": ["Feed the pipeline", "Keep the mix"]},
             {"heading": "Delivery", "bullets": ["Shorten the cycle", "Hold the quality"]},
             {"heading": "Cost", "bullets": ["Trim the bill", "Fold the licences"]},
             {"heading": "People", "bullets": ["Staff the pilot", "Share the on-call"]},
         ]},
    ]}
    blob = write_deck(build_working_shell(variant="dark"), recipe, outline)
    assert package_problems(blob) == []
    xml = read_parts(blob)["ppt/slides/slide1.xml"].decode("utf-8")
    rules = re.findall(r'<p:cNvPr id="\d+" name="Pillar rule \d+"/>', xml)
    assert len(rules) == 3  # one thin rule between each pair of pillars
    for heading in ("Demand", "Delivery", "Cost", "People"):
        assert heading in xml
    assert "Feed the pipeline" in xml and "Share the on-call" in xml


def _emitted_run_size(xml: str, text: str) -> int:
    """The explicit point size on the run that emits this exact text."""
    ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
    for run in ET.fromstring(xml).findall(".//a:r", ns):
        node = run.find("a:t", ns)
        props = run.find("a:rPr", ns)
        if node is not None and node.text == text and props is not None:
            return int(props.attrib["sz"])
    raise AssertionError(text)


def test_written_working_exhibit_prose_stays_at_16_pt():
    """Column points, pillar lines and step text each emit 16 pt runs.

    Agenda and bullets inherit 16 pt from their layout body placeholders
    (asserted on those layouts above); these exhibit drawers write their
    sizes explicitly, so each point, line and step is checked directly.
    """
    recipe = _working_recipe("dark")
    outline = _working_outline()
    blob = write_deck(build_working_shell(variant="dark"), recipe, outline)
    parts = read_parts(blob)
    sizes = []
    for name, data in parts.items():
        sizes.extend(int(size) for size in re.findall(rb'\bsz="(\d+)"', data))
    assert sizes, "the specimen writes explicit sizes"
    assert min(sizes) >= 1200  # nothing below the 12 pt floor
    columns = parts["ppt/slides/slide5.xml"].decode("utf-8")
    for column in outline["slides"][4]["columns"]:
        for point in column["bullets"]:
            assert _emitted_run_size(columns, point) == 1600, point
    steps = parts["ppt/slides/slide12.xml"].decode("utf-8")
    for step in outline["slides"][11]["steps"]:
        assert _emitted_run_size(steps, step) == 1600, step
    pillars = parts["ppt/slides/slide13.xml"].decode("utf-8")
    for pillar in outline["slides"][12]["pillars"]:
        for line in pillar["bullets"]:
            assert _emitted_run_size(pillars, line) == 1600, line


def test_the_working_thumbnails_are_pinned_320_by_180_renders():
    """Both committed thumbnails are 320 by 180 and pinned by hash.

    One command regenerates them from a real render (see
    working-session/thumbs.py under the evidence pack); this test fails
    when the committed file drifts from what that command produced.
    """
    pins = {
        "working-dark.png": "6551a60b3f16ba33ece2e8c56ea8f240ac7acd10f6a40b49bb16d3434d6b8cf0",
        "working-light.png": "151b8e67f93b8693f47728891d4549a1885e14cb58d611b0eb206b6f02108132",
    }
    for name, digest in pins.items():
        path = THUMBS / name
        assert path.is_file(), name
        data = path.read_bytes()
        width, height = struct.unpack(">II", data[16:24])
        assert (width, height) == (320, 180), name
        assert hashlib.sha256(data).hexdigest() == digest, name
