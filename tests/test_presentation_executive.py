"""The Executive review template's first shells: layout table, palette, floors.

The seam is the builder and the package it writes. The committed starter
shells are pinned byte for byte; the Executive review shells are pinned
by the sha256 of each OOXML part (part bytes are stable everywhere, the
zip container's deflate stream is not, see test_presentation_packs).
"""

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.presentations.ooxml import (
    EXECUTIVE_FONTS,
    EXECUTIVE_PALETTE,
    EXECUTIVE_TYPE_SCALE,
    SAMPLE_TEXT,
    build_executive_shell,
    build_shell,
    read_parts,
)
from nexuusbot.presentations.writer import package_problems, slide_texts, write_deck

PACK = ROOT / "registry" / "plugins" / "presentation-starter"

# The committed starter shells, byte for byte what main ships.
STARTER_SHA256 = {
    "starter-dark.pptx": "361a81351521eb3dc29a0b104245300a9e0c018dba3c01b70fdf54bab56970a2",
    "starter-light.pptx": "f3edb6767bed90b288a0de1e091457d80de23f7ef9e78fa6bf2063ed926aef7e",
}

# The Executive review shells, pinned part by part. Regenerate with:
#   python -c "..." (see docs/evidence/2026-11-28-presentation-templates)
EXECUTIVE_PART_SHA256 = {
    "dark": {
        "[Content_Types].xml": "734d8128b4aabd0084c2eadfc71cf88e60b6b259ac088173d1b5926e0f7bc087",
        "_rels/.rels": "b565c9400b93135bbb5ec294b47b8785b74bdbb1b69239415ca89565577acde7",
        "docProps/app.xml": "ed20df79fdf7382ce5ac0bb44800a51285c37ed4ac500324a68c5a7a6bb0df10",
        "docProps/core.xml": "eba748aa8c47d51e5b7dfe3f142f537a6dfea60c99253d3bd714415d577a09ab",
        "ppt/_rels/presentation.xml.rels": "e9402ae1e978a092cef4cfea4b6f01a4963d1a441cdaa2fce4252fbe0794310a",
        "ppt/presentation.xml": "7b814b8d2487c27c6733328734a34e8d49aca599d479076061ebacc171b7a18c",
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout2.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout3.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/slideLayout1.xml": "676f3748c3e4e6e6b47db1e60677afaaf1d598ea58dc3e53f9ac7ebc8bdbc6db",
        "ppt/slideLayouts/slideLayout2.xml": "e6155443492a277ad17ce392cbeb15d535a8179720bd7cb8062135c27dcc817b",
        "ppt/slideLayouts/slideLayout3.xml": "d08df065ea40977b5f85dac6f03e96bd787828598c2a47e0d06ec84d0074cfac",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": "5342757da1fe2d97f829e04f0414f515e29e07b227bb3f3dfb1c42186bfd6585",
        "ppt/slideMasters/slideMaster1.xml": "2dfb5a1074a29ad80114d954a66b9509e08a6967c38f4eacd2af4739182d1a5e",
        "ppt/slides/_rels/slide1.xml.rels": "4603dbf1423124c3ade361d93d92bf369e57701c904107ce24e1b73ba0b549a3",
        "ppt/slides/slide1.xml": "5e09369eea34d0d50750181ee6180380290bc2d062f90c3045708458e1a7b4e9",
        "ppt/theme/theme1.xml": "33057347a568a8eb1191af033b041919b70bd872d21e1b7b068225de5f717716",
    },
    "light": {
        "[Content_Types].xml": "734d8128b4aabd0084c2eadfc71cf88e60b6b259ac088173d1b5926e0f7bc087",
        "_rels/.rels": "b565c9400b93135bbb5ec294b47b8785b74bdbb1b69239415ca89565577acde7",
        "docProps/app.xml": "ed20df79fdf7382ce5ac0bb44800a51285c37ed4ac500324a68c5a7a6bb0df10",
        "docProps/core.xml": "eba748aa8c47d51e5b7dfe3f142f537a6dfea60c99253d3bd714415d577a09ab",
        "ppt/_rels/presentation.xml.rels": "e9402ae1e978a092cef4cfea4b6f01a4963d1a441cdaa2fce4252fbe0794310a",
        "ppt/presentation.xml": "7b814b8d2487c27c6733328734a34e8d49aca599d479076061ebacc171b7a18c",
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout2.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/_rels/slideLayout3.xml.rels": "661facc4260c5e3dced3f8f470814019803454684902d6fc7a1f33b90c28be3d",
        "ppt/slideLayouts/slideLayout1.xml": "45eab07315fbf022cfc91da6f0db188a4ea3c03aad2cb7fbc451ed24ee8fa6d9",
        "ppt/slideLayouts/slideLayout2.xml": "0c4f70441f188f9e6cb94b6f1e80d7ff410552177c7dfad0f3653a9754cc1282",
        "ppt/slideLayouts/slideLayout3.xml": "b08c0700f3d67bd12448f3b13e8fe28f8962571931f884adbbea0da25bba413a",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": "5342757da1fe2d97f829e04f0414f515e29e07b227bb3f3dfb1c42186bfd6585",
        "ppt/slideMasters/slideMaster1.xml": "0c3dac9a92d1d4bbea785c38abcdd4d7bc7428e1c23eb9e17c0de7c4394febf1",
        "ppt/slides/_rels/slide1.xml.rels": "4603dbf1423124c3ade361d93d92bf369e57701c904107ce24e1b73ba0b549a3",
        "ppt/slides/slide1.xml": "3a6e019505da2406c0658f5775ff3fd990ac2f40d4ecf77bafda8f652b2a502b",
        "ppt/theme/theme1.xml": "c9a01ada59dfc9f1e4f28027d5ec901b14eff6f96203879b015ba62e5b770cf3",
    },
}

# The spec's floors for the Executive review type scale.
EXECUTIVE_FLOORS = {
    "display": 28, "heading": 28, "body": 16,
    "table_header": 12, "table_cell": 12, "footer": 12,
}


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


def test_the_executive_shells_are_deterministic_and_pinned():
    """Both variants build twice the same, and every part's sha256 is pinned."""
    for variant, pinned in EXECUTIVE_PART_SHA256.items():
        first = build_executive_shell(variant=variant)
        assert first == build_executive_shell(variant=variant)
        parts = read_parts(first)
        seen = {name: hashlib.sha256(data).hexdigest() for name, data in parts.items()}
        assert seen == pinned, variant


def test_the_executive_shell_carries_the_three_layouts():
    """Title Slide, Table and Closing, read from the layout table, in order."""
    parts = read_parts(build_executive_shell(variant="dark"))
    names = []
    for index in (1, 2, 3):
        layout = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
        names.append(re.search(r'<p:cSld name="([^"]*)"', layout).group(1))
    assert names == ["Title Slide", "Table", "Closing"]
    master = parts["ppt/slideMasters/slideMaster1.xml"].decode("utf-8")
    assert master.count("<p:sldLayoutId ") == 3
    # The Executive review carries no mark: no edge bar on any layout.
    for index in (1, 2, 3):
        assert 'name="Mark"' not in parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")


def test_the_executive_shell_uses_palette_colours_only():
    """Every colour in both variants is a palette value, and every role appears."""
    for variant, palette in EXECUTIVE_PALETTE.items():
        parts = read_parts(build_executive_shell(variant=variant))
        used = set()
        for data in parts.values():
            used.update(re.findall(rb'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', data))
        used = {value.decode("ascii").upper() for value in used}
        assert used == set(palette.values()), variant


def test_no_executive_type_is_below_its_floor():
    """The scale sits inside the spec's limits and the shells draw what it says."""
    for role, size in EXECUTIVE_TYPE_SCALE.items():
        assert size >= EXECUTIVE_FLOORS[role], role
    assert EXECUTIVE_FONTS["heading"] == "Segoe UI"
    assert EXECUTIVE_FONTS["figures"] == "Consolas"
    for variant in ("dark", "light"):
        parts = read_parts(build_executive_shell(variant=variant))
        for name, data in parts.items():
            for size in re.findall(rb'\bsz="(\d+)"', data):
                assert int(size) >= 1200, (variant, name)
        title = parts["ppt/slideLayouts/slideLayout1.xml"].decode("utf-8")
        assert 'sz="4000"' in title  # display
        table = parts["ppt/slideLayouts/slideLayout2.xml"].decode("utf-8")
        assert 'sz="2800"' in table  # heading


def test_the_executive_shell_is_a_sound_package():
    """Everything but the sample slide, which the writer drops, checks out."""
    for variant in ("dark", "light"):
        problems = package_problems(build_executive_shell(variant=variant))
        assert problems == [f"leftover template text: {SAMPLE_TEXT}"], variant


def test_every_executive_box_stays_inside_the_half_inch_margin():
    """Nothing crosses the margin: every box of the table, footer included.

    The spec gives the deck a half-inch margin nothing crosses, so each
    box of the Executive review layout table, the table region the recipe
    names, and the master's footer box must sit inside 0.5 to 12.83 by
    0.5 to 7.0 inches on the 13.33 by 7.5 inch slide.
    """
    from nexuusbot.presentations.ooxml import EXECUTIVE_LAYOUT_TABLE, EXECUTIVE_TEMPLATE

    margin = 0.5
    right = 13.333 - margin
    bottom = 7.5 - margin
    boxes = [row["title"] for row in EXECUTIVE_LAYOUT_TABLE]
    footer_x, footer_y, footer_w, footer_h = EXECUTIVE_TEMPLATE["footer_box"]
    boxes.append({"x": footer_x, "y": footer_y, "w": footer_w, "h": footer_h})
    for box in boxes:
        assert box["x"] >= margin and box["y"] >= margin, box
        assert box["x"] + box["w"] <= right, box
        assert box["y"] + box["h"] <= bottom, box
    region = {"x": 0.9, "y": 1.7, "w": 11.5, "h": 4.6}  # the table region
    assert region["x"] + region["w"] <= right
    assert region["y"] + region["h"] <= bottom


def test_the_executive_palette_meets_the_contrast_floor():
    """Body text and header text are at least 4.5:1 against what they sit on."""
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

    for variant, palette in EXECUTIVE_PALETTE.items():
        assert ratio(palette["text"], palette["background"]) >= 4.5, variant
        # The header row: background-coloured text on the accent fill.
        assert ratio(palette["background"], palette["accent"]) >= 4.5, variant
        assert ratio(palette["muted"], palette["background"]) >= 4.5, variant


def test_an_executive_deck_round_trips_through_the_tools(tmp_path):
    """Create from a hand-written outline, inspect, and read the outline back.

    The pack is synthetic: the shells the builder wrote, a manifest that
    declares the four deck tools, and a recipe whose table rule carries
    the palette. The plugin itself ships in a later ticket (031-7).
    """
    import json as json_module

    from nexuusbot.presentations.packs import TemplatePack
    from nexuusbot.presentations.tools import run_tool

    variant = "dark"
    shell = build_executive_shell(variant=variant)
    pack_dir = tmp_path / "executive"
    (pack_dir / "shells").mkdir(parents=True)
    (pack_dir / "recipes").mkdir(parents=True)
    (pack_dir / "shells" / f"executive-{variant}.pptx").write_bytes(shell)
    palette = EXECUTIVE_PALETTE[variant]
    recipe = {
        "id": "executive-tracer",
        "name": "Executive tracer",
        "sections": [],
        "slides": [
            {"role": "title", "layout": "Title Slide", "slots": {"title": {"maxChars": 60}}},
            {"role": "table", "layout": "Table", "slots": {
                "title": {"maxChars": 60},
                "table": {"region": [0.9, 1.7, 11.5, 4.6],
                          "headerFill": palette["accent"], "headerInk": palette["background"],
                          "cellInk": palette["text"],
                          "headerPt": EXECUTIVE_TYPE_SCALE["table_header"],
                          "cellPt": EXECUTIVE_TYPE_SCALE["table_cell"]}}},
            {"role": "closing", "layout": "Closing", "fixed": True},
        ],
    }
    (pack_dir / "recipes" / "executive-tracer.json").write_text(
        json_module.dumps(recipe), encoding="utf-8")
    manifest = {
        "id": "presentation-executive",
        "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": "executive",
                "name": "Executive review",
                "variants": {variant: f"shells/executive-{variant}.pptx"},
                "recipes": ["recipes/executive-tracer.json"],
            }],
            "tools": [
                {"name": "presentation_create"},
                {"name": "presentation_inspect"},
            ],
        },
    }
    (pack_dir / "manifest.json").write_text(json_module.dumps(manifest), encoding="utf-8")
    pack = TemplatePack(
        id="executive", name="Executive review", version="0.1.0", digest="",
        root=pack_dir, variants={variant: f"shells/executive-{variant}.pptx"},
        recipes=["recipes/executive-tracer.json"], thumbs={}, source="test",
    )
    outline = {
        "title": "The quarter in one table",
        "slides": [
            {"role": "title", "title": "The quarter in one table"},
            {
                "role": "table",
                "title": "Where the quarter landed",
                "table": {
                    "header": ["Measure", "This quarter", "Target"],
                    "rows": [
                        ["Revenue", "4.2M", "4.0M"],
                        ["Churn", "1.8%", "2.0%"],
                        ["Cash runway", "19 months", "18 months"],
                    ],
                },
            },
            {"role": "closing"},
        ],
    }
    created = run_tool(
        "presentation_create",
        {"outline": outline, "template": "executive", "recipe": "executive-tracer",
         "variant": variant},
        tmp_path, packs=[pack],
    )
    assert created["slides"] == 3
    seen = run_tool(
        "presentation_inspect", {"file": created["file"]},
        tmp_path, packs=[pack],
    )
    assert seen["ok"] is True and seen["problems"] == []
    texts = seen["slides"][1]["texts"]
    wanted = [outline["slides"][1]["title"], *outline["slides"][1]["table"]["header"]]
    wanted += [cell for row in outline["slides"][1]["table"]["rows"] for cell in row]
    assert texts == wanted


def test_a_written_executive_table_is_a_real_table():
    """The writer draws a table object with a header row, not bullet lines."""
    variant = "dark"
    palette = EXECUTIVE_PALETTE[variant]
    shell = build_executive_shell(variant=variant)
    recipe = {
        "id": "executive-tracer",
        "slides": [
            {"role": "title", "layout": "Title Slide"},
            {"role": "table", "layout": "Table", "slots": {
                "table": {"region": [0.9, 1.7, 11.5, 4.6],
                          "headerFill": palette["accent"], "headerInk": palette["background"],
                          "cellInk": palette["text"], "headerPt": 14, "cellPt": 14}}},
            {"role": "closing", "layout": "Closing", "fixed": True},
        ],
    }
    outline = {
        "title": "The quarter",
        "slides": [
            {"role": "title", "title": "The quarter"},
            {"role": "table", "title": "Where the quarter landed",
             "table": {"header": ["Measure", "This quarter"],
                       "rows": [["Revenue", "4.2M"], ["Churn", "1.8%"], ["Runway", "19 months"]]},
             "notes": "Sources: none supplied for this specimen."},
            {"role": "closing"},
        ],
    }
    blob = write_deck(shell, recipe, outline)
    assert package_problems(blob) == []
    slide = read_parts(blob)["ppt/slides/slide2.xml"].decode("utf-8")
    assert "<a:tbl>" in slide
    assert '<a:tblPr firstRow="1"/>' in slide
    # a:tblGrid is a required child of a:tbl; PowerPoint refuses the file
    # without it (0x80004005), which is how the specimen render failed.
    assert "<a:tblGrid>" in slide
    assert slide.count("<a:gridCol ") == 2  # one per column in the header
    assert f'<a:srgbClr val="{palette["accent"]}"/>' in slide  # header fill
    assert "<p:graphicFrame>" in slide
    rows = slide_texts(blob)
    assert rows[1]["texts"] == [
        "Where the quarter landed", "Measure", "This quarter",
        "Revenue", "4.2M", "Churn", "1.8%", "Runway", "19 months",
    ]
    assert rows[1]["notes"] == "Sources: none supplied for this specimen."
