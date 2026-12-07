"""Workbook data pack and source receipts (039-5).

The adapter reads the excel-watch payload the desk already gathers, and a
slide keeps the receipts for the fields its claim used. The known sample row
is the first deal in the sample workbook: Harborlight Freight renewal.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from nexuusbot.calendar.watcher import Adapters as CalendarAdapters
from nexuusbot.calendar.watcher import CalendarBridge
from nexuusbot.excel.watcher import ExcelWatch
from nexuusbot.inbox.store import InboxStore
from nexuusbot.mail.core import read_eml_folder_reported
from nexuusbot.mail.store import MailStore
from nexuusbot.mail.watcher import Adapters as MailAdapters
from nexuusbot.mail.watcher import MailWatch
from nexuusbot.presentations.datapacks import (
    calendar_pack,
    inbox_pack,
    mail_pack,
    workbook_pack,
)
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


# -- calendar and inbox packs (039-6) --------------------------------------

NOW = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)


def _sample_calendar_view() -> dict:
    """The sample calendar behind a real bridge, read once without a model."""
    raw = demo_data.sample_calendar_bytes(NOW)
    adapters = CalendarAdapters(
        read_calendar=lambda: ("sample-calendar.json", raw),
        clock=lambda: NOW.timestamp(),
    )
    bridge = CalendarBridge(
        sqlite3.connect(":memory:", check_same_thread=False),
        adapters, llm=lambda _prompt: "",
    )
    bridge.poll(breakdown=False)
    # The day view is the render payload a caller actually holds; it keeps
    # the calendar path so a receipt can name the file it came from.
    return bridge.day_view()


def _sample_mail_view(tmp_path) -> dict:
    """The sample mail folder through the same watcher the mail page uses."""
    now = datetime.now().timestamp()
    demo_data.seed(None, tmp_path)
    folder = demo_data.sample_mail_folder(tmp_path)
    watch = MailWatch(
        inbox=InboxStore(sqlite3.connect(":memory:", check_same_thread=False),
                         lambda: now),
        store=MailStore(sqlite3.connect(":memory:", check_same_thread=False),
                        lambda: now),
        adapters=MailAdapters(read_folder=read_eml_folder_reported,
                              clock=lambda: now),
        folder_provider=lambda: str(folder),
        self_address="employee@example.com",
    )
    return watch.view()


def test_the_sample_calendar_event_carries_its_fields_as_receipts():
    """A known sample event: every field is a receipt naming the calendar,
    the field and the value the calendar file holds."""
    pack = calendar_pack(_sample_calendar_view(), RECIPE["sections"])
    first = pack["claims"]["snapshot"][0]
    assert pack["title"] == "sample-calendar"
    assert first["claim"].startswith("Q4 pipeline review: ")
    fields = {receipt["field"]: receipt["value"] for receipt in first["receipts"]}
    assert fields["subject"] == "Q4 pipeline review"
    assert fields["location"] == "Room Beaufort"
    assert fields["attendees"] == "6"
    assert "start" in fields
    for receipt in first["receipts"]:
        assert receipt["source"] == "calendar"
        assert receipt["calendar"] == "sample-calendar.json"
        assert receipt["event"] == "Q4 pipeline review"


def test_the_sample_mail_thread_carries_its_fields_as_receipts(tmp_path):
    """A known sample thread: the digest row's fields are receipts naming
    the mailbox, the field and the thread they belong to."""
    pack = inbox_pack(_sample_mail_view(tmp_path), RECIPE["sections"])
    claims = [claim for rows in pack["claims"].values() for claim in rows]
    first = next(claim for claim in claims
                 if claim["claim"].startswith("Sample: Q4 plan: "))
    assert pack["title"] == "sample-mail"
    fields = {receipt["field"]: receipt["value"] for receipt in first["receipts"]}
    assert fields["thread"] == "Sample: Q4 plan"
    assert fields["count"] == "1"
    assert fields["lastFrom"] == "sender@example.com"
    assert "lastTs" in fields
    for receipt in first["receipts"]:
        assert receipt["source"] == "mail"
        assert receipt["mailbox"] == "sample-mail"
        assert receipt["thread"] == "Sample: Q4 plan"


def test_calendar_and_inbox_entries_reach_the_planner_with_their_receipts():
    """The planner already understands a pack: both new adapters' receipts
    ride on the planned slide, so the fill can name the source and field."""
    calendar = calendar_pack(_sample_calendar_view(), RECIPE["sections"])
    outline = plan_outline(RECIPE, calendar)
    receipt = outline["sections"][0]["slides"][0]["receipts"][0]
    assert receipt["source"] == "calendar"
    assert receipt["field"] == "subject"

    inbox = inbox_pack(
        {"state": "watching", "folder": "C:/desk/sample-mail",
         "digestThreads": ["Sample: Q4 plan"]},
        RECIPE["sections"],
    )
    outline = plan_outline(RECIPE, inbox)
    receipt = outline["sections"][0]["slides"][0]["receipts"][0]
    assert receipt["source"] == "mail"
    assert receipt["field"] == "thread"
    assert receipt["value"] == "Sample: Q4 plan"


def test_two_events_with_one_title_are_two_claims_and_a_repeat_is_one():
    """Identity is the event, not its title: a second stand-up is a second
    claim, while the same event listed twice stays one claim."""
    payload = {
        "state": "healthy",
        "path": "C:/desk/calendar_sync.json",
        "events": [
            {"id": "a", "subject": "Standup",
             "start": "2026-12-07T09:00:00+00:00",
             "end": "2026-12-07T09:15:00+00:00"},
            {"id": "b", "subject": "Standup",
             "start": "2026-12-07T15:00:00+00:00",
             "end": "2026-12-07T15:15:00+00:00"},
            {"id": "a", "subject": "Standup",
             "start": "2026-12-07T09:00:00+00:00",
             "end": "2026-12-07T09:15:00+00:00"},
        ],
    }
    claims = calendar_pack(payload, [{"id": "a"}])["claims"]["a"]
    assert len(claims) == 2


def test_two_untitled_id_rows_with_one_title_stay_apart_by_their_time():
    """Without an id, the subject and start are the identity: two lunches
    at different hours are two claims, the same slot twice is one."""
    payload = {"state": "healthy", "events": [
        {"subject": "Lunch", "start": "12:00"},
        {"subject": "Lunch", "start": "13:00"},
        {"subject": "Lunch", "start": "12:00"},
    ]}
    claims = calendar_pack(payload, [{"id": "a"}])["claims"]["a"]
    assert len(claims) == 2


def test_the_sample_day_view_is_one_claim_per_meeting():
    """A real day view names the same meeting three ways: the key event
    carries an id, the next fortnight an ISO instant, the today rows only
    an hour. Identity crosses those shapes, so three meetings stay three
    claims instead of seven."""
    pack = calendar_pack(_sample_calendar_view(), RECIPE["sections"])
    claims = [claim for rows in pack["claims"].values() for claim in rows]
    subjects = sorted(claim["claim"].split(": ", 1)[0] for claim in claims)
    assert subjects == ["Care plan check-in",
                        "Harborlight Freight renewal call",
                        "Q4 pipeline review"]


def test_same_title_meetings_at_different_hours_stay_separate_across_lists():
    """Two stand-ups on one day are two events even when each appears in
    the key event, the next fortnight and the today rows: the hour tells
    them apart while the repeated rows collapse."""
    payload = {
        "state": "healthy",
        "path": "C:/desk/calendar_sync.json",
        "keyEvent": {
            "id": "e1", "subject": "Standup",
            "start": "2026-12-07T09:00:00+00:00",
            "end": "2026-12-07T09:15:00+00:00",
        },
        "upcoming": [
            {"time": "2026-12-07T09:00:00+00:00", "title": "Standup"},
            {"time": "2026-12-07T15:00:00+00:00", "title": "Standup"},
        ],
        "todayRows": [
            {"primary": "Standup", "secondary": "09:00"},
            {"primary": "Standup", "secondary": "15:00"},
        ],
    }
    claims = [claim for rows in
              calendar_pack(payload, RECIPE["sections"])["claims"].values()
              for claim in rows]
    assert len(claims) == 2


def test_an_unreadable_start_still_collapses_a_repeated_event():
    """When a start cannot be read, the subject is all there is: the same
    event listed again, with or without a time, stays one claim."""
    payload = {"state": "healthy", "events": [
        {"subject": "All hands", "start": "TBD"},
        {"subject": "All hands", "start": "TBD"},
        {"subject": "All hands", "start": "2026-12-07T09:00:00+00:00"},
    ]}
    claims = calendar_pack(payload, [{"id": "a"}])["claims"]["a"]
    assert len(claims) == 1


def test_an_event_without_a_subject_gets_no_invented_subject_receipt():
    """A row that names no subject is not called Busy: the receipts carry
    only fields the source really has."""
    payload = {"state": "healthy", "path": "cal.json", "events": [
        {"id": "a", "start": "2026-12-07T09:00:00+00:00",
         "end": "2026-12-07T09:30:00+00:00"},
    ]}
    claim = calendar_pack(payload, [{"id": "a"}])["claims"]["a"][0]
    fields = [receipt["field"] for receipt in claim["receipts"]]
    assert "subject" not in fields
    assert fields == ["start", "end"]


def test_an_empty_digest_does_not_suppress_message_threads():
    """The digest decides which threads exist only when it has rows; an
    empty one leaves the messages as the read's thread list."""
    payload = {
        "state": "watching", "folder": "C:/desk/inbox", "digest": [],
        "messages": [{"thread": "Sample: Q4 plan",
                      "sender": "sender@example.com",
                      "date_ts": 1_700_000_000.0}],
    }
    claim = inbox_pack(payload, [{"id": "a"}])["claims"]["a"][0]
    assert claim["receipts"][0]["thread"] == "Sample: Q4 plan"


def test_a_thread_from_a_follow_up_is_claimed_once_with_its_wait():
    """A follow-up names a thread the digest missed and adds the wait; a
    thread both lists keeps one claim."""
    payload = {
        "state": "watching",
        "folder": "C:/desk/inbox",
        "digest": [{"thread": "Sample: Q4 plan", "count": 2,
                    "lastFrom": "sender@example.com",
                    "lastTs": 1_700_000_000.0}],
        "followUps": [
            {"thread": "Sample: Q4 plan", "from": "sender@example.com",
             "dateTs": 1_700_000_000.0, "days": 3},
            {"thread": "Sample: Care plan pricing", "from": "finance@example.com",
             "dateTs": 1_699_000_000.0, "days": 3},
        ],
    }
    pack = inbox_pack(payload, [{"id": "a"}, {"id": "b"}])
    claims = pack["claims"]["a"] + pack["claims"]["b"]
    names = [claim["receipts"][0]["thread"] for claim in claims]
    assert names == ["Sample: Q4 plan", "Sample: Care plan pricing"]
    first = {receipt["field"]: receipt["value"]
             for receipt in claims[0]["receipts"]}
    assert first["count"] == "2"
    assert first["days"] == "3"


def test_an_unread_or_empty_source_makes_an_empty_pack():
    """No document, no event or no thread is nothing to say; a state that
    does not describe the source now is not presented as current."""
    assert calendar_pack(None) == {}
    assert calendar_pack({"state": "stale", "keyEvent": {"subject": "Old"}}) == {}
    assert calendar_pack({"state": "healthy", "events": []}) == {}
    assert inbox_pack(None) == {}
    assert inbox_pack({"state": "error", "digestThreads": ["Old"]}) == {}
    assert inbox_pack({"state": "watching", "digestThreads": []}) == {}


def test_the_inbox_adapter_has_the_mail_modules_name_too():
    """The same adapter answers to `mail_pack`: one implementation, the
    name a caller holding a MailWatch would look for."""
    payload = {"state": "watching", "folder": "C:/desk/inbox",
               "digestThreads": ["Sample: Q4 plan"]}
    assert mail_pack(payload) == inbox_pack(payload)
