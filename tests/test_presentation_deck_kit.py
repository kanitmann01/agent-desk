"""Deck Kit: one deck template with a layout and one type scale per role.

The template is the role-based design the 039 spec asks for: every entry in
the schema's ROLE_BODY_FIELDS has its own layout, every content layout shares
the same title box, and a deck that mixes all seventeen roles writes without a
shape crossing the slide.
"""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from nexuusbot.presentations.ooxml import (
    DECK_KIT_FAMILIES,
    DECK_KIT_FONTS,
    DECK_KIT_LAYOUT_TABLE,
    DECK_KIT_PALETTE,
    DECK_KIT_REGIONS,
    DECK_KIT_TEMPLATE,
    DECK_KIT_TYPE_SCALE,
    _DECK_KIT_HEADING,
    build_deck_kit_shell,
    deck_kit_recipe,
)
from nexuusbot.presentations.tools import ROLE_BODY_FIELDS
from nexuusbot.presentations.writer import (
    _sample_slide,
    package_problems,
    read_parts,
    slide_texts,
    write_deck,
)

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "registry" / "plugins" / "presentation-templates"
EVIDENCE = ROOT / "docs" / "evidence" / "2026-12-07-039-4-role-design"
EMU = 914400
SLIDE_W = 13.333
SLIDE_H = 7.5
MARGIN = 0.5

DECK_KIT_LAYOUT_NAMES = [row["layout"] for row in DECK_KIT_LAYOUT_TABLE]


def _mixed_outline() -> dict:
    """One slide per schema role, each in the role's accepted sample shape."""
    slides = []
    for index, role in enumerate(ROLE_BODY_FIELDS, start=1):
        slide = _sample_slide(role, "The mixed role deck", index)
        if role == "title":
            slide.update(title="The mixed role deck",
                         subtitle="One deck, every role")
        elif role == "agenda":
            slide["bullets"] = ["Context", "Evidence", "Decision"]
        slides.append(slide)
    return {"title": "The mixed role deck", "slides": slides}


def _shape_boxes(parts: dict) -> list[tuple[str, float, float, float, float]]:
    """Every explicitly placed shape in the written slides, in inches.

    A placeholder with no transform inherits its layout's box, so it is not a
    drawn box here; the layout test covers those.
    """
    boxes = []
    for name, data in parts.items():
        if not re.fullmatch(r"ppt/slides/slide\d+\.xml", name):
            continue
        for match in re.finditer(
                r'<a:off x="(\d+)" y="(\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/>',
                data.decode("utf-8")):
            x, y, cx, cy = (value / EMU for value in map(int, match.groups()))
            if cx == 0 and cy == 0:
                continue
            boxes.append((name, x, y, cx, cy))
    return boxes


def _luminance(colour: str) -> float:
    channels = []
    for offset in (0, 2, 4):
        value = int(colour[offset:offset + 2], 16) / 255
        channels.append(value / 12.92 if value <= 0.03928
                        else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast(first: str, second: str) -> float:
    a, b = _luminance(first), _luminance(second)
    high, low = max(a, b), min(a, b)
    return (high + 0.05) / (low + 0.05)


def test_the_shell_carries_one_layout_per_schema_role():
    """Every role has its own named layout, and the master lists them all."""
    parts = read_parts(build_deck_kit_shell(variant="dark"))
    names = []
    for index in range(1, len(DECK_KIT_LAYOUT_NAMES) + 1):
        layout = parts[f"ppt/slideLayouts/slideLayout{index}.xml"].decode("utf-8")
        names.append(re.search(r'<p:cSld name="([^"]*)"', layout).group(1))
    assert names == DECK_KIT_LAYOUT_NAMES
    master = parts["ppt/slideMasters/slideMaster1.xml"].decode("utf-8")
    assert master.count("<p:sldLayoutId ") == len(DECK_KIT_LAYOUT_NAMES)


def test_every_schema_role_has_a_rule_on_its_own_layout():
    """The recipe covers ROLE_BODY_FIELDS exactly, one distinct layout each."""
    recipe = deck_kit_recipe("dark")
    rules = recipe["slides"]
    assert [rule["role"] for rule in rules] == list(ROLE_BODY_FIELDS)
    layouts = [rule["layout"] for rule in rules]
    assert len(set(layouts)) == len(layouts)
    assert set(layouts) == set(DECK_KIT_LAYOUT_NAMES)


def test_content_layouts_share_one_title_box():
    """Typography does not jump between roles: one heading box for all."""
    for row in DECK_KIT_LAYOUT_TABLE:
        if row["layout"] in ("Title Slide", "Divider", "Closing"):
            continue
        assert row["title"] == _DECK_KIT_HEADING, row["layout"]


def test_the_type_scale_is_one_table_inside_the_spec_floors():
    """Every size the roles draw comes from the one scale, at or above its floor."""
    floors = {
        "body": 16, "subtitle": 16, "agenda_item": 16, "closing_ask": 16,
        "columns_heading": 16, "columns_point": 16, "pillar_heading": 16,
        "pillar_line": 16, "step_number": 12, "step_text": 16,
        "quote_text": 16, "quote_attribution": 12, "table_header": 12,
        "table_cell": 12, "footer": 12, "metric_value": 16, "metric_label": 16,
        "metric_change": 12, "bignum_value": 16, "bignum_label": 16,
        "bignum_sentence": 16, "bar_value": 12, "bar_label": 12,
        "timeline_date": 12, "timeline_text": 12, "matrix_axis": 12,
        "matrix_label": 12, "display": 28, "section": 28, "heading": 28,
    }
    assert set(DECK_KIT_TYPE_SCALE) == set(floors)
    for role, size in DECK_KIT_TYPE_SCALE.items():
        assert size >= floors[role], role


def test_the_palette_meets_the_contrast_floor():
    """Text and muted ink clear 4.5:1 on the ground, accent too."""
    for variant, palette in DECK_KIT_PALETTE.items():
        for ink in ("text", "muted", "accent"):
            assert _contrast(palette[ink], palette["background"]) >= 4.5, (variant, ink)


def test_every_deck_kit_box_stays_inside_the_half_inch_margin():
    """Layout boxes, recipe regions and the footer all sit inside the margin."""
    right = SLIDE_W - MARGIN
    bottom = SLIDE_H - MARGIN
    boxes = []
    for row in DECK_KIT_LAYOUT_TABLE:
        boxes.append(row["title"])
        if row.get("body"):
            boxes.append(row["body"])
    boxes.extend({"x": region[0], "y": region[1], "w": region[2], "h": region[3]}
                 for region in DECK_KIT_REGIONS.values())
    footer_x, footer_y, footer_w, footer_h = DECK_KIT_TEMPLATE["footer_box"]
    boxes.append({"x": footer_x, "y": footer_y, "w": footer_w, "h": footer_h})
    for box in boxes:
        assert box["x"] >= MARGIN and box["y"] >= MARGIN, box
        assert box["x"] + box["w"] <= right, box
        assert box["y"] + box["h"] <= bottom, box


def test_a_mixed_role_deck_renders_without_overflowing_a_slide():
    """All seventeen roles in one deck: no drawn shape leaves the slide."""
    blob = write_deck(build_deck_kit_shell(variant="dark"),
                      deck_kit_recipe("dark"), _mixed_outline())
    assert package_problems(blob) == []
    assert len(slide_texts(blob)) == len(ROLE_BODY_FIELDS)
    boxes = _shape_boxes(read_parts(blob))
    assert boxes
    for name, x, y, width, height in boxes:
        assert x >= MARGIN - 0.01, (name, x, y, width, height)
        assert y >= MARGIN - 0.01, (name, x, y, width, height)
        assert x + width <= SLIDE_W - MARGIN + 0.01, (name, x, y, width, height)
        assert y + height <= SLIDE_H - MARGIN + 0.01, (name, x, y, width, height)


def test_a_mixed_role_deck_draws_only_the_one_type_scale_and_faces():
    """Every explicit run size is a scale value; every face is the template's."""
    blob = write_deck(build_deck_kit_shell(variant="dark"),
                      deck_kit_recipe("dark"), _mixed_outline())
    parts = read_parts(blob)
    scale = set(DECK_KIT_TYPE_SCALE.values())
    faces = set(DECK_KIT_FONTS.values())
    for name, data in parts.items():
        if not re.fullmatch(r"ppt/slides/slide\d+\.xml", name):
            continue
        text = data.decode("utf-8")
        for size in re.findall(r'\bsz="(\d+)"', text):
            assert int(size) // 100 in scale, (name, size)
        for face in re.findall(r'<a:latin typeface="([^"]+)"', text):
            assert face in faces, (name, face)


def test_the_shipped_deck_kit_assets_match_the_builder():
    """The registry shell, recipe and thumb are the code's own output."""
    for variant in ("dark", "light"):
        shell = PACK / "shells" / f"deck-kit-{variant}.pptx"
        assert read_parts(shell.read_bytes()) == read_parts(
            build_deck_kit_shell(variant=variant))
        recipe = json.loads((PACK / "recipes" / f"deck-kit-{variant}.json").read_text(
            encoding="utf-8"))
        expected = deck_kit_recipe(variant)
        expected["id"] = f"deck-kit-{variant}"
        expected["name"] = f"Deck Kit ({variant})"
        assert recipe == expected
        thumb = (PACK / "thumbs" / f"deck-kit-{variant}.png").read_bytes()
        assert thumb == (EVIDENCE / "thumbs" / f"{variant}.png").read_bytes()
        width, height = struct.unpack(">II", thumb[16:24])
        assert (width, height) == (320, 180)


def test_the_five_narrative_roles_cover_every_schema_role_once():
    """Title, claim, evidence, chart and takeaway partition ROLE_BODY_FIELDS."""
    seen = [role for roles in DECK_KIT_FAMILIES.values() for role in roles]
    assert len(seen) == len(set(seen))
    assert set(seen) == set(ROLE_BODY_FIELDS)
    assert list(DECK_KIT_FAMILIES) == ["title", "claim", "evidence", "chart", "takeaway"]
