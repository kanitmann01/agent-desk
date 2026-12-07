"""Workbook data pack and source receipts (039-5).

The adapter reads the excel-watch payload the desk already gathers, and a
slide keeps the receipts for the fields its claim used. The known sample row
is the first deal in the sample workbook: Harborlight Freight renewal.
"""

from __future__ import annotations

import sqlite3

from nexuusbot.excel.watcher import ExcelWatch
from nexuusbot.presentations.datapacks import workbook_pack
from nexuusbot.presentations.ooxml import build_deck_kit_shell, deck_kit_recipe
from nexuusbot.presentations.pipeline import (
    fill_prompt,
    gather,
    outline_from_fill,
    outline_from_plan,
    plan_outline,
)
from nexuusbot.presentations.writer import slide_texts, write_deck
from nexuusbot.server import demo_data

RECIPE = {
    "id": "briefing",
    "sections": [
        {"id": "snapshot", "title": "Snapshot"},
        {"id": "performance", "title": "Performance"},
        {"id": "next", "title": "Next"},
    ],
    "slides": [{"role": "bullets", "repeat": "1-6 per section"}],
}

# The first data row of the sample workbook, field by field.
KNOWN_ROW = "Harborlight Freight renewal"
KNOWN_RECEIPTS = [
    {"source": "excel-report", "workbook": "sample-sales.xlsx",
     "field": "Deal", "value": KNOWN_ROW, "row": KNOWN_ROW},
    {"source": "excel-report", "workbook": "sample-sales.xlsx",
     "field": "Region", "value": "AMER", "row": KNOWN_ROW},
    {"source": "excel-report", "workbook": "sample-sales.xlsx",
     "field": "Stage", "value": "Prospect", "row": KNOWN_ROW},
    {"source": "excel-report", "workbook": "sample-sales.xlsx",
     "field": "Amount", "value": "19920", "row": KNOWN_ROW},
    {"source": "excel-report", "workbook": "sample-sales.xlsx",
     "field": "Close date", "value": "2026-01-15", "row": KNOWN_ROW},
    {"source": "excel-report", "workbook": "sample-sales.xlsx",
     "field": "Owner", "value": "Avery Kim", "row": KNOWN_ROW},
]


def _sample_status(tmp_path) -> dict:
    """The sample workbook registered on a real watch and read once."""
    workbook = tmp_path / "sample-sales.xlsx"
    workbook.write_bytes(demo_data.sample_workbook_bytes())
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False))
    watch.register(str(workbook))
    return watch.status()


def test_the_sample_workbook_row_carries_its_fields_as_receipts(tmp_path):
    """A known sample row: every field is a receipt naming the workbook,
    the header and the value as the workbook shows it."""
    pack = workbook_pack(_sample_status(tmp_path), RECIPE["sections"])
    first = pack["claims"]["snapshot"][0]
    assert pack["title"] == "sample-sales"
    assert first["claim"].startswith(f"{KNOWN_ROW}: ")
    assert first["receipts"] == KNOWN_RECEIPTS


def test_the_adapter_follows_the_watch_delta_when_it_has_one(tmp_path):
    """A changed workbook is about what changed: added rows win over the
    grid, and each row is dealt to the next section in order."""
    status = {
        "configured": True,
        "path": "C:/desk/pipeline.xlsx",
        "grid": {"columns": ["Region", "Amount"], "rows": [["North", 1000.0]]},
        "delta": {"added": [["South", 2500.0]], "removed": [], "unchanged": 3},
    }
    pack = workbook_pack(status, [{"id": "a"}, {"id": "b"}])
    assert pack["title"] == "pipeline"
    assert [claim["claim"] for claim in pack["claims"]["a"]] == [
        "South: Region South, Amount 2500"]
    assert pack["claims"]["b"] == []
    for receipt in pack["claims"]["a"][0]["receipts"]:
        assert receipt["source"] == "excel-report"
        assert receipt["workbook"] == "pipeline.xlsx"


def test_an_unread_workbook_makes_an_empty_pack_not_an_invented_one():
    """No grid, or a grid with no rows, is nothing to say."""
    assert workbook_pack(None) == {}
    assert workbook_pack({"grid": {"columns": ["Region"], "rows": []}}) == {}


def test_the_planner_keeps_receipts_and_the_fill_prompt_names_them(tmp_path):
    """The story planner carries the pack's receipts onto the slide it
    planned, and the model is told the source and field before it writes."""
    pack = workbook_pack(_sample_status(tmp_path), RECIPE["sections"])
    outline = plan_outline(RECIPE, pack)
    entry = outline["sections"][0]["slides"][0]
    assert entry["receipts"][0]["field"] == "Deal"
    prompt = fill_prompt(
        {"index": 1, "total": 3, "role": entry["role"], "claim": entry["claim"],
         "receipts": entry["receipts"]},
        [], "the Q3 review",
    )
    assert "Receipts for this slide (name the source and field):" in prompt
    assert "sample-sales.xlsx field Amount: 19920" in prompt


def test_every_data_slide_of_a_workbook_deck_names_its_source_and_field(tmp_path):
    """The whole path from the sample workbook: plan, fill, outline. Every
    data slide keeps receipts and its notes print the workbook and field."""
    status = _sample_status(tmp_path)
    pack = workbook_pack(status, RECIPE["sections"])
    outline = plan_outline(RECIPE, pack)
    sources = gather([], status, None, {"excel-report"})
    planned = [
        {"id": section["id"], "title": section["title"], "slides": section["slides"]}
        for section in outline["sections"]
    ]
    filled = [
        [{"role": slide["role"], "title": slide["claim"],
          "bullets": ["The quarter held."], "citations": [1]}
         for slide in section["slides"]]
        for section in outline["sections"]
    ]
    deck = outline_from_fill("the Q3 review", RECIPE, planned, filled, sources)
    content = [slide for slide in deck["slides"]
               if slide["role"] not in ("title", "section", "closing")]
    assert content
    for slide in content:
        assert slide["receipts"], slide
        assert all(receipt["workbook"] == "sample-sales.xlsx"
                   for receipt in slide["receipts"])
        assert "sample-sales.xlsx field" in slide["notes"]
    blob = write_deck(build_deck_kit_shell(variant="dark"),
                      deck_kit_recipe("dark"), deck)
    notes = [row["notes"] for row in slide_texts(blob)
             if "field" in row["notes"]]
    assert len(notes) == len(content)
    for note in notes:
        assert "sample-sales.xlsx field" in note


def _filled_from(outline: dict) -> list:
    """What the model answers, one fill per planned slide."""
    return [
        [{"role": slide["role"], "title": slide["claim"],
          "bullets": ["The quarter held."], "citations": [1]}
         for slide in section["slides"]]
        for section in outline["sections"]
    ]


def _content_slides(deck: dict) -> list[dict]:
    return [slide for slide in deck["slides"]
            if slide["role"] not in ("title", "section", "closing")]


def test_the_fill_names_the_outline_entrys_fields_when_the_plan_has_none(tmp_path):
    """The server's shape: the plan comes from the model and carries no
    receipts while the outline built from the pack does. The prompt names the
    field, and the filled slide and its notes must name it too."""
    status = _sample_status(tmp_path)
    pack = workbook_pack(status, RECIPE["sections"])
    outline = plan_outline(RECIPE, pack)
    sources = gather([], status, None, {"excel-report"})
    # parse_plan's shape: a role and a title, no receipts.
    planned = [
        {"id": section["id"], "title": section["title"],
         "slides": [{"role": slide["role"], "title": slide["claim"]}
                    for slide in section["slides"]]}
        for section in outline["sections"]
    ]
    assert not any("receipts" in slide
                   for section in planned for slide in section["slides"])

    entry = outline["sections"][0]["slides"][0]
    prompt = fill_prompt(
        {"index": entry["index"], "total": 3, "role": entry["role"],
         "claim": entry["claim"], "receipts": entry["receipts"]},
        [], "the Q3 review",
    )
    assert "sample-sales.xlsx field" in prompt

    deck = outline_from_fill("the Q3 review", RECIPE, planned,
                             _filled_from(outline), sources, outline=outline)
    content = _content_slides(deck)
    assert content
    for slide in content:
        assert slide["receipts"], slide
        assert "sample-sales.xlsx field" in slide["notes"]


def test_a_plan_that_carries_receipts_keeps_them_through_outline_from_plan(tmp_path):
    """The other server shape: receipts ride on the plan, and the conversion
    to planned slides must not drop them before the fill ever sees them."""
    status = _sample_status(tmp_path)
    pack = workbook_pack(status, RECIPE["sections"])
    planned = [
        {"id": section["id"], "title": section["title"],
         "slides": [{"role": slide["role"], "title": slide["claim"],
                     "receipts": slide["receipts"]}
                    for slide in section["slides"]]}
        for section in plan_outline(RECIPE, pack)["sections"]
    ]
    outline = outline_from_plan(planned, RECIPE)
    first = outline["sections"][0]["slides"][0]
    assert first["receipts"][0]["field"] == "Deal"
    assert first["receipts"][0]["workbook"] == "sample-sales.xlsx"
    # A plan made without a pack stays without receipts: no empty key.
    bare = outline_from_plan(
        [{"id": "one", "title": "One", "slides": [{"role": "bullets", "title": "A"}]}],
        RECIPE,
    )
    assert "receipts" not in bare["sections"][0]["slides"][0]


def test_a_mapping_delta_names_the_role_columns_not_the_sheet_header():
    """Under a saved mapping the watch projects the rows into the five roles
    but keeps the sheet's own header, so the delta's columns are the roles.
    Naming the sheet header would point every value at a neighbour's field."""
    status = {
        "configured": True,
        "path": "C:/desk/pipeline.xlsx",
        "state": "healthy",
        "mapping": {"sheet": "Deals", "columns": {"deal": "Opportunity"}},
        "grid": {"columns": ["Owner", "Area"], "rows": [["Avery", "EMEA"]]},
        "delta": {"added": [["Harborlight renewal", "AMER", "Prospect",
                             19920.0, "2026-01-15"]],
                  "removed": [], "unchanged": 2},
    }
    pack = workbook_pack(status, [{"id": "a"}])
    receipts = pack["claims"]["a"][0]["receipts"]
    assert [receipt["field"] for receipt in receipts] == [
        "deal", "region", "stage", "amount", "close"]
    assert [receipt["value"] for receipt in receipts] == [
        "Harborlight renewal", "AMER", "Prospect", "19920", "2026-01-15"]


def test_a_reading_that_is_not_current_makes_an_empty_pack():
    """A locked, unreadable or stale watch keeps its last good grid; the pack
    must not present it as the workbook. A live reading still speaks."""
    grid = {"columns": ["Region"], "rows": [["North"]]}
    for state in ("stale", "locked", "unreadable", "not_configured"):
        assert workbook_pack({"state": state, "grid": grid}) == {}, state
    for state in ("healthy", "first_snapshot"):
        assert workbook_pack({"state": state, "grid": grid}) != {}, state


def test_a_receipt_quotes_the_workbook_not_a_normalized_value():
    """The currency mark, the comma and the leading zero are the workbook's
    formatting: a receipt cites a value the sheet really holds."""
    status = {"state": "healthy",
              "grid": {"columns": ["Deal", "Amount", "Code"],
                       "rows": [["Harborlight", "$1,234", "007"]]}}
    pack = workbook_pack(status, [{"id": "a"}])
    claim = pack["claims"]["a"][0]
    assert [receipt["value"] for receipt in claim["receipts"]] == [
        "Harborlight", "$1,234", "007"]
    assert "Amount $1,234" in claim["claim"]


def test_a_blank_header_names_no_field_and_a_short_row_is_not_padded():
    """An unlabelled column cannot cite a field, and a row shorter than the
    header row ends where it ends."""
    status = {"state": "healthy",
              "grid": {"columns": ["Deal", "", "Amount"],
                       "rows": [["Harborlight"], ["Second", "junk", 500.0]]}}
    pack = workbook_pack(status, [{"id": "a"}])
    rows = pack["claims"]["a"]
    assert [receipt["field"] for receipt in rows[0]["receipts"]] == ["Deal"]
    assert [receipt["field"] for receipt in rows[1]["receipts"]] == [
        "Deal", "Amount"]


def test_a_missing_cell_says_nothing():
    """A cell with nothing in it is not the word None."""
    status = {"state": "healthy",
              "grid": {"columns": ["Deal", "Amount", "Code"],
                       "rows": [["Harborlight", None, ""]]}}
    pack = workbook_pack(status, [{"id": "a"}])
    receipts = pack["claims"]["a"][0]["receipts"]
    assert [receipt["field"] for receipt in receipts] == ["Deal"]
