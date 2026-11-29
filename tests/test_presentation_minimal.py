"""The Minimal template: fourteen layouts, palette, floors, fit for its roles.

The seam is the builder and the package it writes, the same seam the
Executive review tests drive. The Minimal shells are pinned by the sha256
of each OOXML part (part bytes are stable everywhere, the zip container's
deflate stream is not, see test_presentation_packs). The template's
character is large type and white space, for a talk: a statement cover, a
section divider that carries one oversized number, one figure that fills
a slide, a quote, and few elements on any slide.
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
    MINIMAL_FONTS,
    MINIMAL_PALETTE,
    MINIMAL_REGIONS,
    MINIMAL_TYPE_SCALE,
    SAMPLE_TEXT,
    build_minimal_shell,
    build_shell,
    minimal_recipe,
    read_parts,
)
from nexuusbot.presentations.fit import fit_outline, slot_budget, _bullet_lines
from nexuusbot.presentations.thumbs import thumbnail_from_render
from nexuusbot.presentations.writer import package_problems, slide_texts, write_deck

EVIDENCE = ROOT / "docs" / "evidence" / "2026-11-28-presentation-templates" / "031-5-minimal"

# The fourteen layouts, one per slide role, in shell order: the twelve the
# templates share, then the Minimal template's own quote, then the closing.
MINIMAL_LAYOUT_NAMES = [
    "Title Slide", "Agenda", "Divider", "Bullets", "Columns", "Comparison",
    "Table", "Metrics", "Bignum", "Bars", "Timeline", "Matrix", "Quote",
    "Closing",
]

# The Minimal shells, pinned part by part. Regenerate with:
#   python -c "..." (recorded in docs/evidence/2026-11-28-presentation-templates/031-5-minimal)
MINIMAL_PART_SHA256 = {
    "dark": {
        "[Content_Types].xml": "a3579aa2164b343691b8fbe5775a604cd6d2e3aadcf3b474544333cbd93cb49c",
        "_rels/.rels": "b565c9400b93135bbb5ec294b47b8785b74bdbb1b69239415ca89565577acde7",
        "docProps/app.xml": "ed20df79fdf7382ce5ac0bb44800a51285c37ed4ac500324a68c5a7a6bb0df10",
        "docProps/core.xml": "dba4aef06ee4a80cbbb4c6e40c50273fb29745700360dee0a068dee2f2509a63",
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
        "ppt/slideLayouts/slideLayout1.xml": "c287c30bee5e3b4d38efa22def636b769eed4f52f8783c374c6779fee814a953",
        "ppt/slideLayouts/slideLayout10.xml": "1941eace1e921ad1e480f0117abe935d3e71094fc929e0bbd5ac3c16a861593e",
        "ppt/slideLayouts/slideLayout11.xml": "ff3aa46f9bb829baf64919af60e359cffb59d333a0e672eebe11ceb257c1bf09",
        "ppt/slideLayouts/slideLayout12.xml": "311719b8424563a3c618d5bcae0485893e3958fa07a04aea97af9cc66915d25a",
        "ppt/slideLayouts/slideLayout13.xml": "fb8a4b8890a177d41e831948ac68f2d85e4707574b931e13589c1d5f0c8466ce",
        "ppt/slideLayouts/slideLayout14.xml": "5ece82f46050684d1a063c92736895ca44c08e8f9fbd87a9c1850262a77d5a0d",
        "ppt/slideLayouts/slideLayout2.xml": "b37775cc66100c7d9318a87ee5f8f9cfdbfb7bd6e65e729a07c6077365d533b3",
        "ppt/slideLayouts/slideLayout3.xml": "400e3e2ca7006177eefbbd625b73acac78d256ede91a8334c6e444420989f006",
        "ppt/slideLayouts/slideLayout4.xml": "c05fbc378ed72b62818526005d471b0fca1d2d2a45f0b4f9690690c65695e681",
        "ppt/slideLayouts/slideLayout5.xml": "7d5822a0fae01c687de3bd74982eff906c79b4d0c2970d3a67c216fd1dff8375",
        "ppt/slideLayouts/slideLayout6.xml": "442d1f2f7bba39c362d2ba766aa29e3e38514476653857491108de18fa77ff40",
        "ppt/slideLayouts/slideLayout7.xml": "78a634747979fa509409891865d495f57d145537e8016059ffc5063b7f0f858c",
        "ppt/slideLayouts/slideLayout8.xml": "88ee2f7a4e1e4987af9b4733b99001a756a7bba8e8579241827c61ddfc224bb1",
        "ppt/slideLayouts/slideLayout9.xml": "5973da01b3fd55797263130af3ab07f154e3af4d2af23c78734ec3fa6d684ccd",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": "73b21b009963637775680d64b4d328e6fb8932ed9d6856eda1471c1b11312e1d",
        "ppt/slideMasters/slideMaster1.xml": "2ec9cf7deae44d382b34a63120f7308fad3e2f41b9e6eb35eb7d601251c5f410",
        "ppt/slides/_rels/slide1.xml.rels": "4603dbf1423124c3ade361d93d92bf369e57701c904107ce24e1b73ba0b549a3",
        "ppt/slides/slide1.xml": "bf9301edcdd9f0a4ca9c0eabe907028973d52a03d88fd7441fa3e9b9a69f608c",
        "ppt/theme/theme1.xml": "a2e604606f48e2fa273892453c2994a3a0279311caf6ee0558c34b534de80c4d",
    },
    "light": {
        "[Content_Types].xml": "a3579aa2164b343691b8fbe5775a604cd6d2e3aadcf3b474544333cbd93cb49c",
        "_rels/.rels": "b565c9400b93135bbb5ec294b47b8785b74bdbb1b69239415ca89565577acde7",
        "docProps/app.xml": "ed20df79fdf7382ce5ac0bb44800a51285c37ed4ac500324a68c5a7a6bb0df10",
        "docProps/core.xml": "dba4aef06ee4a80cbbb4c6e40c50273fb29745700360dee0a068dee2f2509a63",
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
        "ppt/slideLayouts/slideLayout1.xml": "a70844be44390aab3c718f97efe7b4c1eddb6b4e7328b39b975d76ea37369b21",
        "ppt/slideLayouts/slideLayout10.xml": "e86ac0bd640cb283b3a4805124e29ce69a3d53efaa5146e4f5b4b78ef7c8df80",
        "ppt/slideLayouts/slideLayout11.xml": "c798b97fd75658a260dd420965ffa052300eb08f6d03083a408738bedc77a3db",
        "ppt/slideLayouts/slideLayout12.xml": "95fcde7f16fe437d8726ab2744ba62f1277feb3db843d2b94c9e3cd8940650d0",
        "ppt/slideLayouts/slideLayout13.xml": "97acfb9d27d88df4cade9005bb5d8274fdbcdd4cbd86f15bcb0cd415d643b2cc",
        "ppt/slideLayouts/slideLayout14.xml": "a5c10bb23024c8a1ec57b77a7a37f57b0947ed15391d77f7dc65edbb9bffb687",
        "ppt/slideLayouts/slideLayout2.xml": "c59663d93c4f7ff8aba310d2cacb9b61e046d21518f498ed1baffda1b0ca7483",
        "ppt/slideLayouts/slideLayout3.xml": "7ad3d675e65fa34264689bd51d203a28e13ca97b867aa8a92ff765619f77233a",
        "ppt/slideLayouts/slideLayout4.xml": "a77e0af7c1c7998ab90ec2223b438bba06c152bb516ffbe3624f3d1e0db099b1",
        "ppt/slideLayouts/slideLayout5.xml": "0dbca481cea1b201b52065b66fcffa1066207e7b6c0e7258f4ae4a9084eb62f6",
        "ppt/slideLayouts/slideLayout6.xml": "290b2e8abd12de39371ae7f1ded4a1477bf99b15fdcee318f5f2c350ba1511a2",
        "ppt/slideLayouts/slideLayout7.xml": "39181ad3dd1b5bab7c313047f85a6cb7405c2a665002b95ae73fd62703dcf8b1",
        "ppt/slideLayouts/slideLayout8.xml": "b8c2e88f79d11b46f4117edac18f16c235503b1dc59b0ed0c8d12cb050da1702",
        "ppt/slideLayouts/slideLayout9.xml": "a9f4a9ad8f4ee15dbec0f69a55a519b13e05d3de264b0abb5cdeb1f7086254cc",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": "73b21b009963637775680d64b4d328e6fb8932ed9d6856eda1471c1b11312e1d",
        "ppt/slideMasters/slideMaster1.xml": "712fa53363d06ab3a2bdf69552df7bea9cd241c909ff78e72223b53854bb268b",
        "ppt/slides/_rels/slide1.xml.rels": "4603dbf1423124c3ade361d93d92bf369e57701c904107ce24e1b73ba0b549a3",
        "ppt/slides/slide1.xml": "72af0c0a3913b4658e8e1236243962bb23f9ae7a7ce41e117c0b11b745bf8695",
        "ppt/theme/theme1.xml": "bc1c2ccd562126ea85139301e0e6cc17a214faa3927be7df808948c1d57c7d94",
    },
}

# The spec's floors for the Minimal type scale: titles 28 and up, prose 16
# and up, cells, captions and footers 12 and up. The ticket adds its own
# two display floors: the cover title at 44 and the divider's number at 96.
MINIMAL_FLOORS = {
    "display": 28, "section_numeral": 28, "heading": 28, "body": 16,
    "subtitle": 16, "agenda_item": 16, "closing_ask": 16,
    "columns_heading": 16, "columns_point": 16, "quote_text": 16,
    "quote_attribution": 12, "table_header": 12, "table_cell": 12,
    "footer": 12, "metric_value": 28, "metric_label": 16,
    "metric_change": 12, "bignum_value": 28, "bignum_label": 16,
    "bignum_sentence": 16, "bar_value": 12, "bar_label": 12,
    "timeline_date": 12, "timeline_text": 12, "matrix_axis": 16,
    "matrix_label": 12,
}
MINIMAL_TICKET_FLOORS = {"display": 44, "section_numeral": 96}


def test_the_minimal_shells_are_deterministic_and_pinned():
    """Both variants build twice the same, and every part's sha256 is pinned."""
    for variant, pinned in MINIMAL_PART_SHA256.items():
        first = build_minimal_shell(variant=variant)
        assert first == build_minimal_shell(variant=variant)
        parts = read_parts(first)
        seen = {name: hashlib.sha256(data).hexdigest() for name, data in parts.items()}
        assert seen == pinned, variant


def test_the_minimal_shell_carries_the_fourteen_layouts():
    """One layout per role, read from the layout table, in order."""
    parts = read_parts(build_minimal_shell(variant="dark"))
    names = []
    for index in range(1, len(MINIMAL_LAYOUT_NAMES) + 1):
        layout = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
        names.append(re.search(r'<p:cSld name="([^"]*)"', layout).group(1))
    assert names == MINIMAL_LAYOUT_NAMES
    master = parts["ppt/slideMasters/slideMaster1.xml"].decode("utf-8")
    assert master.count("<p:sldLayoutId ") == len(MINIMAL_LAYOUT_NAMES)
    # Minimal carries no mark: no edge bar on any layout.
    for index in range(1, len(MINIMAL_LAYOUT_NAMES) + 1):
        assert 'name="Mark"' not in parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")


def test_the_minimal_shell_uses_palette_colours_only():
    """Every colour in both variants is a palette value, and every role appears."""
    for variant, palette in MINIMAL_PALETTE.items():
        parts = read_parts(build_minimal_shell(variant=variant))
        used = set()
        for data in parts.values():
            used.update(re.findall(rb'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', data))
        used = {value.decode("ascii").upper() for value in used}
        assert used == set(palette.values()), variant


def test_no_minimal_type_is_below_its_floor():
    """The scale sits inside the spec's limits and the shells draw what it says."""
    for role, size in MINIMAL_TYPE_SCALE.items():
        assert size >= MINIMAL_FLOORS[role], role
    for role, floor in MINIMAL_TICKET_FLOORS.items():
        assert MINIMAL_TYPE_SCALE[role] >= floor, role
    assert MINIMAL_FONTS["display"] == "Segoe UI Light"
    assert MINIMAL_FONTS["text"] == "Segoe UI"
    for variant in ("dark", "light"):
        parts = read_parts(build_minimal_shell(variant=variant))
        for name, data in parts.items():
            for size in re.findall(rb'\bsz="(\d+)"', data):
                assert int(size) >= 1200, (variant, name)
        # The statement cover: 44 pt or more, in the light display face.
        cover = parts["ppt/slideLayouts/slideLayout1.xml"].decode("utf-8")
        assert 'sz="4400"' in cover
        assert 'typeface="Segoe UI Light"' in cover
        # The divider's oversized number is drawn by the writer at the
        # scale's size; the recipe names it, the specimen renders prove it.
        assert MINIMAL_TYPE_SCALE["section_numeral"] >= 96
        agenda = parts["ppt/slideLayouts/slideLayout2.xml"].decode("utf-8")
        assert 'sz="3200"' in agenda  # heading
        assert 'sz="1800"' in agenda  # the agenda body placeholder, prose floor


def test_the_minimal_shell_is_a_sound_package():
    """Everything but the sample slide, which the writer drops, checks out."""
    for variant in ("dark", "light"):
        problems = package_problems(build_minimal_shell(variant=variant))
        assert problems == [f"leftover template text: {SAMPLE_TEXT}"], variant


def test_every_minimal_box_stays_inside_the_half_inch_margin():
    """Nothing crosses the margin: every box of every layout, footer included.

    Each box of the Minimal layout table (all fourteen rows, body
    placeholders included), every content region the recipe names, and the
    master's footer box must sit inside 0.5 to 12.83 by 0.5 to 7.0 inches
    on the 13.33 by 7.5 inch slide.
    """
    from nexuusbot.presentations.ooxml import MINIMAL_LAYOUT_TABLE, MINIMAL_TEMPLATE

    margin = 0.5
    right = 13.333 - margin
    bottom = 7.5 - margin
    boxes = []
    for row in MINIMAL_LAYOUT_TABLE:
        boxes.append(row["title"])
        if row.get("body"):
            boxes.append(row["body"])
    for region in MINIMAL_REGIONS.values():
        boxes.append({"x": region[0], "y": region[1], "w": region[2], "h": region[3]})
    footer_x, footer_y, footer_w, footer_h = MINIMAL_TEMPLATE["footer_box"]
    boxes.append({"x": footer_x, "y": footer_y, "w": footer_w, "footer_h": footer_h})
    for box in boxes:
        assert box["x"] >= margin and box["y"] >= margin, box
        assert box["x"] + box["w"] <= right, box
        assert box["y"] + box.get("h", box.get("footer_h")) <= bottom, box


def test_no_minimal_layout_uses_a_gradient_or_an_underlined_title():
    """No gradFill anywhere, and no underline on any run of the shell."""
    for variant in ("dark", "light"):
        parts = read_parts(build_minimal_shell(variant=variant))
        for name, data in parts.items():
            assert b"gradFill" not in data, (variant, name)
            assert not re.search(rb'<a:rPr[^>]*\bu="', data), (variant, name)


def test_dark_and_light_differ_only_in_colour():
    """Recolouring dark with light's palette values gives light, box for box."""
    dark = read_parts(build_minimal_shell(variant="dark"))
    light = read_parts(build_minimal_shell(variant="light"))
    roles = ("background", "text", "accent", "muted", "accent_tint", "accent_deep")
    mapping = {
        MINIMAL_PALETTE["dark"][role].encode("ascii"):
            MINIMAL_PALETTE["light"][role].encode("ascii")
        for role in roles
    }
    recoloured = {}
    for name, data in dark.items():
        for old, new in mapping.items():
            data = data.replace(old, new)
        recoloured[name] = data
    assert recoloured == light


def test_the_minimal_palette_meets_the_contrast_floor():
    """Body text, header text and muted are at least 4.5:1 against their ground."""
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

    for variant, palette in MINIMAL_PALETTE.items():
        assert ratio(palette["text"], palette["background"]) >= 4.5, variant
        # The grid's header row: background-coloured text on the accent fill.
        assert ratio(palette["background"], palette["accent"]) >= 4.5, variant
        assert ratio(palette["muted"], palette["background"]) >= 4.5, variant


def test_minimal_layouts_carry_no_rule_and_no_accent_element():
    """The shell's layouts are placeholders only: the white space is the design.

    A rule is a filled rectangle; an accent element is any shape painted
    or inked in the accent. The fourteen layouts carry neither: every
    shape on a layout is a title or body placeholder in the text ink on
    the background, so the accent appears only where a slide's own one
    element puts it (the test over the written cap deck below).
    """
    accent = {value.upper() for value in MINIMAL_PALETTE["dark"].values()
              if value.upper() != MINIMAL_PALETTE["dark"]["background"].upper()
              and value.upper() != MINIMAL_PALETTE["dark"]["text"].upper()}
    for variant in ("dark", "light"):
        palette = MINIMAL_PALETTE[variant]
        accents = {palette["accent"], palette["muted"],
                   palette["accent_tint"], palette["accent_deep"]}
        parts = read_parts(build_minimal_shell(variant=variant))
        for index in range(1, len(MINIMAL_LAYOUT_NAMES) + 1):
            layout = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
            for shape in re.findall(r"<p:sp>.*?</p:sp>", layout):
                assert "<p:ph" in shape, (variant, index, shape[:120])
            used = {value.upper() for value in
                    re.findall(r'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', layout)}
            body_fills = used - {palette["background"].upper(), palette["text"].upper()}
            assert not body_fills & accents, (variant, index, body_fills)


# ---------------------------------------------------------------------------
# The fourteen roles, laid out to their caps from the spec.

def _cap_outline() -> dict:
    """One slide per role, every role at the cap the spec gives it."""
    return {
        "title": "Say one thing well",
        "slides": [
            {"role": "title", "title": "Say one thing well",
             "subtitle": "A talk in three sections, no more"},
            {"role": "agenda", "title": "Where the talk goes",
             "bullets": [f"Point {index} of the talk" for index in range(1, 9)]},
            {"role": "section", "title": "Where the quarter landed"},
            {"role": "bullets", "title": "Three conclusions carry the talk",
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
                        "items": [{"label": f"Bet {index}", "x": 0.15 * index,
                                   "y": 0.8 - 0.12 * index}
                                  for index in range(1, 7)]}},
            {"role": "quote", "title": "What the room said",
             "quote": {"quote": "The desk turned a one-line brief into the talk we gave.",
                       "attribution": "A manager, after the first walk"}},
            {"role": "closing", "asks": ["Approve the plan", "Fund pillar two",
                                         "Review in January"]},
        ],
    }


def _cap_expected() -> list[list[str]]:
    """What inspect reads back from the cap deck, slide by slide, in order."""
    return [
        ["Say one thing well", "A talk in three sections, no more"],
        ["Where the talk goes", *[f"Point {index} of the talk" for index in range(1, 9)]],
        ["Where the quarter landed", "01"],
        ["Three conclusions carry the talk",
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
        ["What the room said",
         "The desk turned a one-line brief into the talk we gave.",
         "A manager, after the first walk"],
        ["Thank you", "Approve the plan", "Fund pillar two", "Review in January"],
    ]


def test_every_role_laid_out_to_its_cap_reads_back_in_order():
    """A fourteen-slide deck at every cap: the inspect read-back is the outline."""
    shell = build_minimal_shell(variant="dark")
    blob = write_deck(shell, minimal_recipe("dark"), _cap_outline())
    assert package_problems(blob) == []
    seen = [row["texts"] for row in slide_texts(blob)]
    assert seen == _cap_expected()


def test_a_written_deck_uses_palette_colours_only():
    """Every explicit colour on the fourteen written slides and charts is a palette value."""
    blob = write_deck(build_minimal_shell(variant="dark"),
                      minimal_recipe("dark"), _cap_outline())
    parts = read_parts(blob)
    used = set()
    for name, data in parts.items():
        if "/slides/" in name or "/charts/" in name:
            used.update(value.decode("ascii").upper()
                        for value in re.findall(rb'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', data))
    assert used <= set(MINIMAL_PALETTE["dark"].values())


def test_a_written_divider_carries_the_oversized_number():
    """The section divider draws its number at 96 pt in the display face."""
    blob = write_deck(build_minimal_shell(variant="dark"),
                      minimal_recipe("dark"), _cap_outline())
    divider = read_parts(blob)["ppt/slides/slide3.xml"].decode("utf-8")
    assert "01" in divider
    assert 'sz="9600"' in divider
    assert 'typeface="Segoe UI Light"' in divider


def test_a_written_bignum_value_uses_the_display_face():
    """The big number's run carries Segoe UI Light, not the prose face."""
    blob = write_deck(build_minimal_shell(variant="dark"),
                      minimal_recipe("dark"), _cap_outline())
    bignum = read_parts(blob)["ppt/slides/slide9.xml"].decode("utf-8")
    value = re.search(r'<p:cNvPr id="4" name="Value"/>.*?</p:sp>', bignum).group(0)
    assert "4.2M" in value
    assert 'typeface="Segoe UI Light"' in value


def test_a_slide_draws_at_most_one_rule_and_one_accent_element():
    """The cap deck stays spare: the exhibits' own rules, one accent per slide.

    A rule is a filled rectangle flatter than a fifth of an inch; the
    exhibits draw exactly their own (the timeline's line, the matrix's
    axes) and no other slide draws one. The bars are a native chart now,
    so their accent bars and muted baseline live in the chart part, and
    the slide itself draws neither. The accent work sits on one element
    per slide: the divider's number, the big number's value, the chart's
    series, the timeline's ticks, the matrix's dots, the metrics' values,
    a grid's header band, the quote's attribution.
    """
    palette = MINIMAL_PALETTE["dark"]
    accent = palette["accent"]
    # A rule is a flat rectangle (under a twentieth of an inch tall, any
    # width). The exhibits draw exactly their own: the timeline's line,
    # the matrix's horizontal axis. The bars' baseline is chart XML.
    rules_per_slide = {11: 1, 12: 1}  # timeline, matrix
    accents_per_slide = {
        1: set(), 2: set(), 4: set(), 5: set(), 14: set(),
        3: {"Section number"},
        6: set(), 7: set(),  # a grid's accent header band lives in its table part
        8: {"Value 1", "Value 2", "Value 3", "Value 4"},
        9: {"Value"},
        10: set(),  # the bars' accent lives in the chart part
        11: {f"Tick {index}" for index in range(1, 7)},
        12: {f"Dot {index}" for index in range(1, 7)},
        13: {"Attribution"},
    }
    blob = write_deck(build_minimal_shell(variant="dark"),
                      minimal_recipe("dark"), _cap_outline())
    parts = read_parts(blob)
    for slide_number in range(1, 15):
        xml = parts[f"ppt/slides/slide{slide_number}.xml"].decode("utf-8")
        shapes = []
        for block in re.findall(r"<p:sp>.*?</p:sp>", xml):
            name = re.search(r'name="([^"]*)"', block).group(1)
            fill = re.search(r'<a:solidFill><a:srgbClr val="([0-9A-Fa-f]{6})"/></a:solidFill>'
                             r"</p:spPr>", block)
            ink = re.findall(r'<a:rPr[^>]*>.*?<a:srgbClr val="([0-9A-Fa-f]{6})"/>', block)
            xfrm = re.search(
                r'<a:off x="(\d+)" y="(\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/>', block)
            thin = False
            if xfrm:
                w_in = int(xfrm.group(3)) / 914400
                h_in = int(xfrm.group(4)) / 914400
                thin = h_in <= 0.05  # flat: a rule, not a tick or a dot
            shapes.append((name, fill.group(1).upper() if fill else None,
                           {value.upper() for value in ink}, thin))
        rules = [name for name, _fill, _ink, thin in shapes if thin]
        assert len(rules) == rules_per_slide.get(slide_number, 0), (slide_number, rules)
        wanted = accents_per_slide[slide_number]
        seen = {name for name, fill, ink, _thin in shapes
                if (fill and fill == accent.upper()) or accent.upper() in ink}
        assert seen == wanted, (slide_number, seen, wanted)
    # The chart carries what the bars slide no longer draws as shapes:
    # the accent-filled series and the muted category-axis baseline.
    chart = parts["ppt/charts/chart1.xml"].decode("utf-8")
    assert "<c:barChart>" in chart
    assert f'<a:srgbClr val="{accent.upper()}"/>' in chart
    assert (f'<c:spPr><a:ln w="9525"><a:solidFill>'
            f'<a:srgbClr val="{palette["muted"]}"/></a:solidFill></a:ln></c:spPr>') in chart
    assert 'name="Chart"' in parts["ppt/slides/slide10.xml"].decode("utf-8")


def test_the_committed_thumbnails_are_fresh_renders_at_320_by_180():
    """Each committed thumb is the render pass's slide, downscaled by the one command."""
    for variant in ("dark", "light"):
        thumb = EVIDENCE / "thumbs" / f"{variant}.png"
        render = EVIDENCE / "specimen" / variant / "preview" / "slide-09.png"
        blob = thumb.read_bytes()
        width, height = struct.unpack(">II", blob[16:24])
        assert (width, height) == (320, 180), variant
        fresh = thumbnail_from_render(render.read_bytes())
        assert hashlib.sha256(blob).hexdigest() == hashlib.sha256(fresh).hexdigest(), variant


# ---------------------------------------------------------------------------
# Fit for the roles this template adds: a sentence too long for its box
# shortens once and then moves to the next slide, and the fit notes say so.

MINIMAL_TEXT_RECIPE = minimal_recipe("dark")


def test_a_long_bignum_sentence_shortens_once_then_moves_to_the_next_slide():
    """The sentence under the number: one shorten, the rest on a continuation."""
    seen = []

    def shorten(text, limit, timeout):
        seen.append(limit)
        return text

    long_sentence = "word " * 80
    outline = {
        "title": "One number",
        "slides": [{"role": "bignum", "title": "One result carries the year",
                    "bignum": {"value": "4.2M", "label": "Revenue in Q3",
                               "sentence": long_sentence.strip()}}],
    }
    fitted, notes = fit_outline(outline, MINIMAL_TEXT_RECIPE, shorten, 30, [], min_pt=14)
    slides = [slide for slide in fitted["slides"] if slide["role"] == "bignum"]
    assert len(seen) == 1  # shortened once, not twice
    assert len(slides) == 2  # the rest moved to the next slide
    assert notes[0] == "One result carries the year (shortened)"
    assert notes[1] == "One result carries the year (cont.)"
    assert slides[1]["title"] == "One result carries the year (cont.)"
    # The figure and its label stay on the continuation as the context.
    assert slides[1]["bignum"]["value"] == "4.2M"
    assert slides[1]["bignum"]["label"] == "Revenue in Q3"
    # The text the two slides carry is the whole sentence, once.
    assert " ".join(slide["bignum"]["sentence"] for slide in slides) == long_sentence.strip()
    # Each piece fits its box at the size the template draws.
    budget = slot_budget(MINIMAL_REGIONS["bignum_sentence"], MINIMAL_TYPE_SCALE["bignum_sentence"])
    for slide in slides:
        assert _bullet_lines(slide["bignum"]["sentence"], budget["charsPerLine"]) <= budget["lines"]


def test_a_bignum_sentence_that_fits_is_left_alone():
    """A sentence inside its box draws no shorten and no continuation."""
    def shorten(text, limit, timeout):
        raise AssertionError("fit must not shorten a sentence that fits")

    outline = {
        "title": "One number",
        "slides": [{"role": "bignum", "title": "One result carries the year",
                    "bignum": {"value": "4.2M", "label": "Revenue in Q3",
                               "sentence": "The quarter closed above plan."}}],
    }
    fitted, notes = fit_outline(outline, MINIMAL_TEXT_RECIPE, shorten, 30, [])
    assert notes == []
    assert fitted["slides"][0]["bignum"]["sentence"] == "The quarter closed above plan."


def test_a_long_quote_shortens_once_then_moves_to_the_next_slide():
    """The quote itself: one shorten, the rest on a continuation slide."""
    seen = []

    def shorten(text, limit, timeout):
        seen.append(limit)
        return text

    long_quote = "spoken " * 60
    outline = {
        "title": "The room",
        "slides": [{"role": "quote", "title": "What the room said",
                    "quote": {"quote": long_quote.strip(),
                              "attribution": "A manager, after the first walk"}}],
    }
    fitted, notes = fit_outline(outline, MINIMAL_TEXT_RECIPE, shorten, 30, [])
    slides = [slide for slide in fitted["slides"] if slide["role"] == "quote"]
    assert len(seen) == 1
    assert len(slides) == 2
    assert notes == ["What the room said (shortened)", "What the room said (cont.)"]
    assert slides[0]["quote"]["quote"] != long_quote.strip()
    # The attribution stays on the continuation as the context.
    assert slides[1]["quote"]["attribution"] == "A manager, after the first walk"
    assert " ".join(slide["quote"]["quote"] for slide in slides) == long_quote.strip()
    budget = slot_budget(MINIMAL_REGIONS["quote"], MINIMAL_TYPE_SCALE["quote_text"])
    for slide in slides:
        assert _bullet_lines(slide["quote"]["quote"], budget["charsPerLine"]) <= budget["lines"]


def test_a_written_continuation_still_validates():
    """A fitted bignum pair passes the package checks and reads back whole."""
    long_sentence = "word " * 80
    outline = {
        "title": "One number",
        "slides": [{"role": "bignum", "title": "One result carries the year",
                    "bignum": {"value": "4.2M", "label": "Revenue in Q3",
                               "sentence": long_sentence.strip()}}],
    }
    fitted, notes = fit_outline(outline, MINIMAL_TEXT_RECIPE, _identity, 30, [])
    assert notes, "the fixture must exercise the split"
    blob = write_deck(build_minimal_shell(variant="dark"),
                      MINIMAL_TEXT_RECIPE, fitted)
    assert package_problems(blob) == []
    seen = [row["texts"] for row in slide_texts(blob)]
    assert seen[0][0] == "One result carries the year"
    assert seen[1][0] == "One result carries the year (cont.)"


def _identity(text, limit, timeout):
    """The deterministic shorten: never invent text, let continuations split."""
    return text


# ---------------------------------------------------------------------------
# The tool seam for the Minimal template's own role.

def _tool_pack(tmp_path, variant="dark"):
    """A synthetic Minimal pack: builder shells plus the full recipe."""
    from nexuusbot.presentations.packs import TemplatePack

    pack_dir = tmp_path / "minimal"
    (pack_dir / "shells").mkdir(parents=True, exist_ok=True)
    (pack_dir / "recipes").mkdir(exist_ok=True)
    for face in ("dark", "light"):
        (pack_dir / "shells" / f"minimal-{face}.pptx").write_bytes(
            build_minimal_shell(variant=face))
    recipes = []
    for face in ("dark", "light"):
        # One recipe per variant: its table rules carry that variant's
        # palette, so header fills and cell inks match the shell written.
        recipe = {**minimal_recipe(face), "id": f"minimal-{face}",
                  "name": f"Minimal ({face})"}
        (pack_dir / "recipes" / f"minimal-{face}.json").write_text(
            json.dumps(recipe), encoding="utf-8")
        recipes.append(f"recipes/minimal-{face}.json")
    manifest = {
        "id": "presentation-minimal",
        "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": "minimal",
                "name": "Minimal",
                "variants": {"dark": "shells/minimal-dark.pptx",
                             "light": "shells/minimal-light.pptx"},
                "recipes": recipes,
            }],
            "tools": [{"name": "presentation_create"}, {"name": "presentation_inspect"}],
        },
    }
    (pack_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return TemplatePack(
        id="minimal", name="Minimal", version="0.1.0", digest="",
        root=pack_dir,
        variants={"dark": "shells/minimal-dark.pptx",
                  "light": "shells/minimal-light.pptx"},
        recipes=recipes, thumbs={}, source="test",
    )


def test_create_through_the_tools_writes_a_quote(tmp_path):
    """A quote slide goes through presentation_create and reads back whole."""
    from nexuusbot.presentations.tools import run_tool

    pack = _tool_pack(tmp_path)
    outline = {
        "title": "What the room said",
        "slides": [
            {"role": "title", "title": "What the room said"},
            {"role": "quote", "title": "What the room said",
             "quote": {"quote": "The desk turned a one-line brief into a talk.",
                       "attribution": "A manager"}},
            {"role": "closing"},
        ],
    }
    created = run_tool(
        "presentation_create",
        {"outline": outline, "template": "minimal", "recipe": "minimal-dark",
         "variant": "dark"},
        tmp_path, packs=[pack],
    )
    seen = run_tool("presentation_inspect", {"file": created["file"]},
                    tmp_path, packs=[pack])
    assert seen["ok"] is True and seen["problems"] == []
    assert seen["slides"][1]["texts"] == [
        "What the room said",
        "The desk turned a one-line brief into a talk.",
        "A manager",
    ]


def test_create_fits_a_300_character_quote_at_the_rule_size(tmp_path, monkeypatch):
    """The tool seam uses the quote's drawn size, not its generic 14 pt floor."""
    from nexuusbot.presentations import tools
    from nexuusbot.presentations.tools import run_tool

    observed = []
    real_fit = tools.fit_outline

    def capture(outline, recipe, shorten, timeout, sources=None, min_pt=None):
        fitted, notes = real_fit(outline, recipe, shorten, timeout, sources, min_pt)
        observed.append(notes)
        return fitted, notes

    monkeypatch.setattr(tools, "fit_outline", capture)
    pack = _tool_pack(tmp_path)
    long_quote = "word " * 59 + "words"
    assert len(long_quote) == 300
    outline = {
        "title": "What the room said",
        "slides": [{"role": "quote", "title": "What the room said",
                    "quote": {"quote": long_quote,
                              "attribution": "A manager"}}],
    }
    created = run_tool(
        "presentation_create",
        {"outline": outline, "template": "minimal", "recipe": "minimal-dark",
         "variant": "dark"},
        tmp_path, packs=[pack],
    )
    seen = run_tool("presentation_inspect", {"file": created["file"]},
                    tmp_path, packs=[pack])
    quote_slides = seen["slides"][1:]
    assert len(quote_slides) == 2
    assert created["slides"] == 3  # the cover, the quote, its continuation
    assert quote_slides[0]["texts"][0] == "What the room said"
    assert quote_slides[1]["texts"][0] == "What the room said (cont.)"
    assert observed == [[
        "What the room said (shortened)",
        "What the room said (cont.)",
    ]]
    assert seen["problems"] == []
    assert package_problems((tmp_path / created["file"]).read_bytes()) == []


def test_create_refuses_a_quote_without_its_text(tmp_path):
    """A quote slide with no quote is a 422 that names the role's shape."""
    import pytest

    from nexuusbot.presentations.tools import ToolError, run_tool

    pack = _tool_pack(tmp_path)
    outline = {
        "title": "An empty quote",
        "slides": [{"role": "quote", "title": "What the room said",
                    "quote": {"attribution": "nobody"}}],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create",
                 {"outline": outline, "template": "minimal",
                  "recipe": "minimal-dark", "variant": "dark"},
                 tmp_path, packs=[pack])
    assert caught.value.status == 422
    assert "quote" in caught.value.message


def test_create_refuses_a_role_the_minimal_recipe_does_not_have(tmp_path):
    """Pillars belong to the other templates; Minimal refuses it by name."""
    import pytest

    from nexuusbot.presentations.tools import ToolError, run_tool

    pack = _tool_pack(tmp_path)
    outline = {
        "title": "A wrong-template role",
        "slides": [{"role": "pillars", "title": "Not in Minimal",
                    "pillars": [
                        {"heading": f"Pillar {index}",
                         "bullets": ["one", "two"]}
                        for index in range(1, 4)
                    ]}],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create",
                 {"outline": outline, "template": "minimal",
                  "recipe": "minimal-dark", "variant": "dark"},
                 tmp_path, packs=[pack])
    assert caught.value.status == 422
    assert "minimal" in caught.value.message
