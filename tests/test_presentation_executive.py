"""The Executive review template's first shells: layout table, palette, floors.

The seam is the builder and the package it writes. The committed starter
shells are pinned byte for byte; the Executive review shells are pinned
by the sha256 of each OOXML part (part bytes are stable everywhere, the
zip container's deflate stream is not, see test_presentation_packs).
"""

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.presentations.ooxml import (
    EXECUTIVE_FONTS,
    EXECUTIVE_PALETTE,
    EXECUTIVE_REGIONS,
    EXECUTIVE_TYPE_SCALE,
    SAMPLE_TEXT,
    build_executive_shell,
    build_shell,
    executive_recipe,
    read_parts,
)
from nexuusbot.presentations.thumbs import thumbnail_from_render
from nexuusbot.presentations.writer import package_problems, slide_texts, write_deck

PACK = ROOT / "registry" / "plugins" / "presentation-starter"
EVIDENCE = ROOT / "docs" / "evidence" / "2026-11-28-presentation-templates" / "031-3-executive"

# The fourteen layouts, one per slide role, in shell order.
EXECUTIVE_LAYOUT_NAMES = [
    "Title Slide", "Agenda", "Divider", "Bullets", "Columns", "Comparison",
    "Table", "Metrics", "Bignum", "Bars", "Timeline", "Matrix", "Pillars",
    "Closing",
]

# The committed starter shells, byte for byte what main ships.
STARTER_SHA256 = {
    "starter-dark.pptx": "361a81351521eb3dc29a0b104245300a9e0c018dba3c01b70fdf54bab56970a2",
    "starter-light.pptx": "f3edb6767bed90b288a0de1e091457d80de23f7ef9e78fa6bf2063ed926aef7e",
}

# The Executive review shells, pinned part by part. Regenerate with:
#   python -c "..." (see docs/evidence/2026-11-28-presentation-templates)
EXECUTIVE_PART_SHA256 = {
    "dark": {
        "[Content_Types].xml": "a3579aa2164b343691b8fbe5775a604cd6d2e3aadcf3b474544333cbd93cb49c",
        "_rels/.rels": "b565c9400b93135bbb5ec294b47b8785b74bdbb1b69239415ca89565577acde7",
        "docProps/app.xml": "ed20df79fdf7382ce5ac0bb44800a51285c37ed4ac500324a68c5a7a6bb0df10",
        "docProps/core.xml": "eba748aa8c47d51e5b7dfe3f142f537a6dfea60c99253d3bd714415d577a09ab",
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
        "ppt/slideLayouts/slideLayout1.xml": "676f3748c3e4e6e6b47db1e60677afaaf1d598ea58dc3e53f9ac7ebc8bdbc6db",
        "ppt/slideLayouts/slideLayout10.xml": "99f346f3a522a33e905fa4dc548bde9b47e05acb72f917c80696edfdb92edba2",
        "ppt/slideLayouts/slideLayout11.xml": "4d7e657bc829b1e280a28a9f3e61262885854cf6e177724d2b0c6b596a7ca8e7",
        "ppt/slideLayouts/slideLayout12.xml": "ef622babe3a8b2831f16d01d02c227bfd81575aad2a2fcc53d3e78d5b8f0aa26",
        "ppt/slideLayouts/slideLayout13.xml": "d2aa6ed25325d84d515d4d72884876d1f5ed5572aa9195efd67b626f7614351a",
        "ppt/slideLayouts/slideLayout14.xml": "d08df065ea40977b5f85dac6f03e96bd787828598c2a47e0d06ec84d0074cfac",
        "ppt/slideLayouts/slideLayout2.xml": "d0156dca613faf964cf5fac8df525aac2b10a916d743c191ecf5a1a32c3928a5",
        "ppt/slideLayouts/slideLayout3.xml": "7a99b7901b884dd7dfa4b8816856eb7030da8f5638ba499dcf9c4bf6d9c93ce5",
        "ppt/slideLayouts/slideLayout4.xml": "477372e881d64df60a332d659fd23659c98aebab9de3fc9903e4c5eedb00dc1a",
        "ppt/slideLayouts/slideLayout5.xml": "beb49a40b1d301f7345408b0e33a9a9ee102f343c4b1429a35ab3078cd261b77",
        "ppt/slideLayouts/slideLayout6.xml": "5c0f828fdc58b37db7bc913ef72efef77722d4b68448f69df481f1572cfe8262",
        "ppt/slideLayouts/slideLayout7.xml": "e6155443492a277ad17ce392cbeb15d535a8179720bd7cb8062135c27dcc817b",
        "ppt/slideLayouts/slideLayout8.xml": "6b8f9d8ff103f4c2fca17ccc847ca59478b01b36504dda36a3155fbefa82bea4",
        "ppt/slideLayouts/slideLayout9.xml": "6e27d0cea422bbf73a2b23f63b1957acbe81fc95da495b58df4d6a4066fc87d9",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": "73b21b009963637775680d64b4d328e6fb8932ed9d6856eda1471c1b11312e1d",
        "ppt/slideMasters/slideMaster1.xml": "ea90481e9cad0ef027bd904261a9f3e00ebda8e5f88b8005a6511348b53b75a0",
        "ppt/slides/_rels/slide1.xml.rels": "4603dbf1423124c3ade361d93d92bf369e57701c904107ce24e1b73ba0b549a3",
        "ppt/slides/slide1.xml": "5e09369eea34d0d50750181ee6180380290bc2d062f90c3045708458e1a7b4e9",
        "ppt/theme/theme1.xml": "33057347a568a8eb1191af033b041919b70bd872d21e1b7b068225de5f717716",
    },
    "light": {
        "[Content_Types].xml": "a3579aa2164b343691b8fbe5775a604cd6d2e3aadcf3b474544333cbd93cb49c",
        "_rels/.rels": "b565c9400b93135bbb5ec294b47b8785b74bdbb1b69239415ca89565577acde7",
        "docProps/app.xml": "ed20df79fdf7382ce5ac0bb44800a51285c37ed4ac500324a68c5a7a6bb0df10",
        "docProps/core.xml": "eba748aa8c47d51e5b7dfe3f142f537a6dfea60c99253d3bd714415d577a09ab",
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
        "ppt/slideLayouts/slideLayout1.xml": "45eab07315fbf022cfc91da6f0db188a4ea3c03aad2cb7fbc451ed24ee8fa6d9",
        "ppt/slideLayouts/slideLayout10.xml": "00d0c456dd755aace3bb5f8e1fc33156d6aef97b946a18b7a50e01badbbabe12",
        "ppt/slideLayouts/slideLayout11.xml": "83d70ee1c2deee0cb8f810b558bce75060dc90add48aab37c170fb2bc799e58a",
        "ppt/slideLayouts/slideLayout12.xml": "4eb98efb67030ae226eb2ea1fdf931e5b57b3553a151f6988d0c739cf74ed598",
        "ppt/slideLayouts/slideLayout13.xml": "286d767bee1b8a15fc91e9762d3acf69d970e96f69ed6b27f75e7fee490da314",
        "ppt/slideLayouts/slideLayout14.xml": "b08c0700f3d67bd12448f3b13e8fe28f8962571931f884adbbea0da25bba413a",
        "ppt/slideLayouts/slideLayout2.xml": "f77bd285e13c7df19943fd7485c827556ed66c1a5b8133eb571c08b691681d04",
        "ppt/slideLayouts/slideLayout3.xml": "09aab2566ea2b15f16c7ea89eb8948b4e8a3849597fad41407ded49bf0aa1947",
        "ppt/slideLayouts/slideLayout4.xml": "e32d131d9a239a6cb50790d66a6d065294ccfa70cd3b85d3bfaebce66283917c",
        "ppt/slideLayouts/slideLayout5.xml": "de3d2c90a73ce56afc252fa488b8c0b116612628f4848a23120f52ea2c27f28d",
        "ppt/slideLayouts/slideLayout6.xml": "00ff1ad0af9690b3397d4f4265b80f507fb7176429a3a5c40ec4c10f01c4371f",
        "ppt/slideLayouts/slideLayout7.xml": "0c4f70441f188f9e6cb94b6f1e80d7ff410552177c7dfad0f3653a9754cc1282",
        "ppt/slideLayouts/slideLayout8.xml": "4af6860f0ad8db11737dae32e8f582aba841ee2570b595d3a944f4c9da25d157",
        "ppt/slideLayouts/slideLayout9.xml": "2a52d636ca8083e5884063795d7a72b5754407093c2b513d9bcf5a2ac9047d57",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": "73b21b009963637775680d64b4d328e6fb8932ed9d6856eda1471c1b11312e1d",
        "ppt/slideMasters/slideMaster1.xml": "0b7381856eec75f0bed632d82fd70999695eb008e6cd7979688e2f3524afffc0",
        "ppt/slides/_rels/slide1.xml.rels": "4603dbf1423124c3ade361d93d92bf369e57701c904107ce24e1b73ba0b549a3",
        "ppt/slides/slide1.xml": "3a6e019505da2406c0658f5775ff3fd990ac2f40d4ecf77bafda8f652b2a502b",
        "ppt/theme/theme1.xml": "c9a01ada59dfc9f1e4f28027d5ec901b14eff6f96203879b015ba62e5b770cf3",
    },
}

# The spec's floors for the Executive review type scale: titles 28 and up,
# prose 16 and up, cells, captions, figures and footers 12 and up.
EXECUTIVE_FLOORS = {
    "display": 28, "heading": 28,
    "body": 16, "subtitle": 16, "agenda_item": 16, "closing_ask": 16,
    "columns_heading": 16, "columns_point": 16,
    "pillar_heading": 16, "pillar_line": 16,
    "metric_label": 16, "bignum_label": 16, "bignum_sentence": 16,
    "matrix_axis": 16,
    "table_header": 12, "table_cell": 12, "footer": 12,
    "metric_value": 12, "metric_change": 12,
    "bignum_value": 12, "bar_value": 12, "bar_label": 12,
    "timeline_date": 12, "timeline_text": 12,
    "matrix_label": 12,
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


def test_the_executive_shell_carries_the_fourteen_layouts():
    """One layout per role, read from the layout table, in order."""
    parts = read_parts(build_executive_shell(variant="dark"))
    names = []
    for index in range(1, len(EXECUTIVE_LAYOUT_NAMES) + 1):
        layout = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
        names.append(re.search(r'<p:cSld name="([^"]*)"', layout).group(1))
    assert names == EXECUTIVE_LAYOUT_NAMES
    master = parts["ppt/slideMasters/slideMaster1.xml"].decode("utf-8")
    assert master.count("<p:sldLayoutId ") == len(EXECUTIVE_LAYOUT_NAMES)
    # The Executive review carries no mark: no edge bar on any layout.
    for index in range(1, len(EXECUTIVE_LAYOUT_NAMES) + 1):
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
        agenda = parts["ppt/slideLayouts/slideLayout2.xml"].decode("utf-8")
        assert 'sz="2800"' in agenda  # heading
        assert 'sz="1600"' in agenda  # the agenda body placeholder, prose floor


def test_the_executive_shell_is_a_sound_package():
    """Everything but the sample slide, which the writer drops, checks out."""
    for variant in ("dark", "light"):
        problems = package_problems(build_executive_shell(variant=variant))
        assert problems == [f"leftover template text: {SAMPLE_TEXT}"], variant


def test_every_executive_box_stays_inside_the_half_inch_margin():
    """Nothing crosses the margin: every box of every layout, footer included.

    The spec gives the deck a half-inch margin nothing crosses, so each
    box of the Executive review layout table (all fourteen rows, body
    placeholders included), every content region the recipe names, and
    the master's footer box must sit inside 0.5 to 12.83 by 0.5 to 7.0
    inches on the 13.33 by 7.5 inch slide.
    """
    from nexuusbot.presentations.ooxml import EXECUTIVE_LAYOUT_TABLE, EXECUTIVE_TEMPLATE

    margin = 0.5
    right = 13.333 - margin
    bottom = 7.5 - margin
    boxes = []
    for row in EXECUTIVE_LAYOUT_TABLE:
        boxes.append(row["title"])
        if row.get("body"):
            boxes.append(row["body"])
    for region in EXECUTIVE_REGIONS.values():
        boxes.append({"x": region[0], "y": region[1], "w": region[2], "h": region[3]})
    footer_x, footer_y, footer_w, footer_h = EXECUTIVE_TEMPLATE["footer_box"]
    boxes.append({"x": footer_x, "y": footer_y, "w": footer_w, "h": footer_h})
    for box in boxes:
        assert box["x"] >= margin and box["y"] >= margin, box
        assert box["x"] + box["w"] <= right, box
        assert box["y"] + box["h"] <= bottom, box
    region = {"x": 0.9, "y": 1.7, "w": 11.5, "h": 4.6}  # the table region
    assert region["x"] + region["w"] <= right
    assert region["y"] + region["h"] <= bottom


def test_no_executive_layout_uses_a_gradient_or_an_underlined_title():
    """No gradFill anywhere, and no underline on any run of the shell."""
    for variant in ("dark", "light"):
        parts = read_parts(build_executive_shell(variant=variant))
        for name, data in parts.items():
            assert b"gradFill" not in data, (variant, name)
            assert not re.search(rb'<a:rPr[^>]*\bu="', data), (variant, name)


def test_dark_and_light_differ_only_in_colour():
    """Recolouring dark with light's palette values gives light, box for box."""
    dark = read_parts(build_executive_shell(variant="dark"))
    light = read_parts(build_executive_shell(variant="light"))
    roles = ("background", "text", "accent", "muted", "accent_tint", "accent_deep")
    mapping = {
        EXECUTIVE_PALETTE["dark"][role].encode("ascii"):
            EXECUTIVE_PALETTE["light"][role].encode("ascii")
        for role in roles
    }
    recoloured = {}
    for name, data in dark.items():
        for old, new in mapping.items():
            data = data.replace(old, new)
        recoloured[name] = data
    assert recoloured == light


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


# ---------------------------------------------------------------------------
# The fourteen roles, laid out to their caps from the spec.

def _cap_outline() -> dict:
    """One slide per role, every role at the cap the spec gives it."""
    return {
        "title": "Q3 landed above plan",
        "slides": [
            {"role": "title", "title": "Q3 landed above plan",
             "subtitle": "The quarter against every target we set"},
            {"role": "agenda", "title": "What the quarter covers",
             "bullets": [f"Point {index} of the agenda" for index in range(1, 9)]},
            {"role": "section", "title": "Where the quarter landed"},
            {"role": "bullets", "title": "Three conclusions carry the quarter",
             "bullets": [f"Conclusion {index}, stated in one line"
                         for index in range(1, 6)]},
            {"role": "columns", "title": "Three streams, compared",
             "columns": [
                 {"heading": f"Stream {index}",
                  "bullets": [f"Stream {index} point {point}" for point in range(1, 5)]}
                 for index in range(1, 4)
             ]},
            {"role": "comparison", "title": "Option B wins on cost and speed",
             "comparison": {
                 "criteria": [f"Criterion {index}" for index in range(1, 6)],
                 "options": [
                     {"name": f"Option {letter}",
                      "values": [f"{letter}{index}" for index in range(1, 6)]}
                     for letter in "ABC"
                 ],
             },
             "takeaway": "Option B is the recommendation."},
            {"role": "table", "title": "The quarter against its targets",
             "table": {
                 "header": ["Measure", "This quarter", "Target", "Change"],
                 "rows": [
                     [f"Measure {index}", f"{index}.0x", f"{index}.1x", "+1.0%"]
                     for index in range(1, 7)
                 ],
             },
             "takeaway": "Every measure landed within one percent of target."},
            {"role": "metrics", "title": "Four numbers carry the quarter",
             "metrics": [
                 {"label": f"Metric {index}", "value": f"{index}.5",
                  "unit": "x target", "change": f"+{index}.0%"}
                 for index in range(1, 5)
             ]},
            {"role": "bignum", "title": "One result carries the year",
             "bignum": {"value": "4.2M", "label": "Revenue in Q3",
                        "sentence": "The quarter closed five percent above plan."}},
            {"role": "bars", "title": "Revenue climbed eight months straight",
             "bars": {"label": "Revenue by month",
                      "values": [{"label": f"M{index}", "value": index}
                                 for index in range(1, 9)]}},
            {"role": "timeline", "title": "The rollout lands by June",
             "timeline": [
                 {"date": f"2027-0{index}", "text": f"Milestone {index} lands"}
                 for index in range(1, 7)
             ]},
            {"role": "matrix", "title": "Two bets sit in the sweet spot",
             "matrix": {"axes": {"x": "Effort", "y": "Reach"},
                        "items": [{"label": f"Bet {index}", "x": 0.15 * index, "y": 0.8 - 0.12 * index}
                                  for index in range(1, 7)]}},
            {"role": "pillars", "title": "The plan stands on four pillars",
             "pillars": [
                 {"heading": f"Pillar {index}",
                  "bullets": [f"Pillar {index} line {line}" for line in range(1, 4)]}
                 for index in range(1, 5)
             ]},
            {"role": "closing", "asks": ["Approve the plan", "Fund pillar two",
                                         "Review in January"]},
        ],
    }


def _cap_expected() -> list[list[str]]:
    """What inspect reads back from the cap deck, slide by slide, in order."""
    return [
        ["Q3 landed above plan", "The quarter against every target we set"],
        ["What the quarter covers", *[f"Point {index} of the agenda" for index in range(1, 9)]],
        ["Where the quarter landed"],
        ["Three conclusions carry the quarter",
         *[f"Conclusion {index}, stated in one line" for index in range(1, 6)]],
        ["Three streams, compared",
         *[text for index in range(1, 4) for text in
           (f"Stream {index}", *[f"Stream {index} point {point}" for point in range(1, 5)])]],
        ["Option B wins on cost and speed", "Criterion", "Option A", "Option B", "Option C",
         *[text for index in range(1, 6) for text in
           (f"Criterion {index}", f"A{index}", f"B{index}", f"C{index}")],
         "Option B is the recommendation."],
        ["The quarter against its targets", "Measure", "This quarter", "Target", "Change",
         *[text for index in range(1, 7) for text in
           (f"Measure {index}", f"{index}.0x", f"{index}.1x", "+1.0%")],
         "Every measure landed within one percent of target."],
        ["Four numbers carry the quarter",
         *[text for index in range(1, 5) for text in
           (f"{index}.5 x target", f"Metric {index}", f"+{index}.0%")]],
        ["One result carries the year", "4.2M", "Revenue in Q3",
         "The quarter closed five percent above plan."],
        ["Revenue climbed eight months straight",
         *[text for index in range(1, 9) for text in (str(index), f"M{index}")]],
        ["The rollout lands by June",
         *[text for index in range(1, 7) for text in
           (f"2027-0{index}", f"Milestone {index} lands")]],
        ["Two bets sit in the sweet spot", "Effort", "Reach",
         *[f"Bet {index}" for index in range(1, 7)]],
        ["The plan stands on four pillars",
         *[text for index in range(1, 5) for text in
           (f"Pillar {index}", *[f"Pillar {index} line {line}" for line in range(1, 4)])]],
        ["Thank you", "Approve the plan", "Fund pillar two", "Review in January"],
    ]


def test_every_role_laid_out_to_its_cap_reads_back_in_order():
    """A fourteen-slide deck at every cap: the inspect read-back is the outline."""
    shell = build_executive_shell(variant="dark")
    blob = write_deck(shell, executive_recipe("dark"), _cap_outline())
    assert package_problems(blob) == []
    seen = [row["texts"] for row in slide_texts(blob)]
    assert seen == _cap_expected()


def test_a_written_deck_uses_palette_colours_only():
    """Every explicit colour on the fourteen written slides is a palette value."""
    blob = write_deck(build_executive_shell(variant="dark"),
                      executive_recipe("dark"), _cap_outline())
    parts = read_parts(blob)
    used = set()
    for name, data in parts.items():
        if "/slides/" in name:
            used.update(value.decode("ascii").upper()
                        for value in re.findall(rb'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', data))
    assert used <= set(EXECUTIVE_PALETTE["dark"].values())


def test_the_committed_thumbnails_are_fresh_renders_at_320_by_180():
    """Each committed thumb is the render pass's slide, downscaled by the one command."""
    for variant in ("dark", "light"):
        thumb = EVIDENCE / "thumbs" / f"{variant}.png"
        render = EVIDENCE / "specimen" / variant / "preview" / "slide-08.png"
        blob = thumb.read_bytes()
        width, height = struct.unpack(">II", blob[16:24])
        assert (width, height) == (320, 180), variant
        fresh = thumbnail_from_render(render.read_bytes())
        assert hashlib.sha256(blob).hexdigest() == hashlib.sha256(fresh).hexdigest(), variant


# ---------------------------------------------------------------------------
# The outline tool seam for the new roles.

def _tool_pack(tmp_path, variant="dark"):
    """A synthetic Executive review pack: builder shells plus the full recipe."""
    from nexuusbot.presentations.packs import TemplatePack

    pack_dir = tmp_path / "executive"
    (pack_dir / "shells").mkdir(parents=True, exist_ok=True)
    (pack_dir / "recipes").mkdir(exist_ok=True)
    for face in ("dark", "light"):
        (pack_dir / "shells" / f"executive-{face}.pptx").write_bytes(
            build_executive_shell(variant=face))
    recipes = []
    for face in ("dark", "light"):
        # One recipe per variant: its table rules carry that variant's
        # palette, so header fills and cell inks match the shell written.
        recipe = {**executive_recipe(face), "id": f"executive-{face}",
                  "name": f"Executive review ({face})"}
        (pack_dir / "recipes" / f"executive-{face}.json").write_text(
            json.dumps(recipe), encoding="utf-8")
        recipes.append(f"recipes/executive-{face}.json")
    manifest = {
        "id": "presentation-executive",
        "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": "executive",
                "name": "Executive review",
                "variants": {"dark": "shells/executive-dark.pptx",
                             "light": "shells/executive-light.pptx"},
                "recipes": recipes,
            }],
            "tools": [{"name": "presentation_create"}, {"name": "presentation_inspect"}],
        },
    }
    (pack_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return TemplatePack(
        id="executive", name="Executive review", version="0.1.0", digest="",
        root=pack_dir,
        variants={"dark": "shells/executive-dark.pptx",
                  "light": "shells/executive-light.pptx"},
        recipes=recipes, thumbs={}, source="test",
    )


def test_create_through_the_tools_writes_a_new_role(tmp_path):
    """A metrics slide goes through presentation_create and reads back whole."""
    from nexuusbot.presentations.tools import run_tool

    pack = _tool_pack(tmp_path)
    outline = {
        "title": "Four numbers carry the quarter",
        "slides": [
            {"role": "title", "title": "Four numbers carry the quarter"},
            {"role": "metrics", "title": "Four numbers carry the quarter",
             "metrics": [{"label": "Revenue", "value": "4.2M", "unit": "",
                          "change": "+5.0%"},
                         {"label": "Margin", "value": "61%", "unit": "",
                          "change": "+3.0 pts"}]},
            {"role": "closing"},
        ],
    }
    created = run_tool(
        "presentation_create",
        {"outline": outline, "template": "executive", "recipe": "executive-dark",
         "variant": "dark"},
        tmp_path, packs=[pack],
    )
    seen = run_tool("presentation_inspect", {"file": created["file"]},
                    tmp_path, packs=[pack])
    assert seen["ok"] is True and seen["problems"] == []
    assert seen["slides"][1]["texts"] == [
        "Four numbers carry the quarter",
        "4.2M", "Revenue", "+5.0%",
        "61%", "Margin", "+3.0 pts",
    ]


def test_create_refuses_an_agenda_under_its_floor(tmp_path):
    """A two-item agenda is a 422 that names the agenda's shape."""
    import pytest

    from nexuusbot.presentations.tools import ToolError, run_tool

    pack = _tool_pack(tmp_path)
    outline = {
        "title": "A thin agenda",
        "slides": [{"role": "agenda", "title": "Too few",
                    "bullets": ["Only one thing", "And another"]}],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create",
                 {"outline": outline, "template": "executive",
                  "recipe": "executive-dark", "variant": "dark"},
                 tmp_path, packs=[pack])
    assert caught.value.status == 422
    assert "agenda" in caught.value.message
    assert "three to eight" in caught.value.message


def test_create_refuses_a_bar_exhibit_over_its_cap(tmp_path):
    """Nine bar values are a 422 that names the cap of eight."""
    import pytest

    from nexuusbot.presentations.tools import ToolError, run_tool

    pack = _tool_pack(tmp_path)
    outline = {
        "title": "A long exhibit",
        "slides": [{"role": "bars", "title": "Too many bars",
                    "bars": {"label": "Revenue by month",
                             "values": [{"label": f"M{index}", "value": index}
                                        for index in range(1, 10)]}}],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create",
                 {"outline": outline, "template": "executive",
                  "recipe": "executive-dark", "variant": "dark"},
                 tmp_path, packs=[pack])
    assert caught.value.status == 422
    assert "8" in caught.value.message


def test_create_refuses_a_role_the_recipe_does_not_have(tmp_path):
    """A role outside the recipe's template is a named refusal, not a silent slide."""
    import pytest

    from nexuusbot.presentations.tools import ToolError, run_tool

    outline = {
        "title": "A wrong-template role",
        "slides": [{"role": "bars", "title": "Not in the starter",
                    "bars": {"label": "Revenue",
                             "values": [{"label": "M1", "value": 1} for _ in range(3)]}}],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create", {"outline": outline}, tmp_path)
    assert caught.value.status == 422
    assert "starter" in caught.value.message
