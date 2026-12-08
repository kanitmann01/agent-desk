"""Approvals vocabulary on inbox cards (ticket #41), ported from the
teammate's approvals module: editable drafts, snooze with auto-return on
evaluation (their tick), more-info with an instruction. The store-level
behavior runs on a frozen clock; the routes run over the real HTTP seam.
"""

import json
import sqlite3
import sys
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.inbox.service import evaluate
from nexuusbot.inbox.snooze import SNOOZE_TOMORROW, snooze_until
from nexuusbot.inbox.store import InboxStore

MORNING = datetime(2026, 11, 11, 9, 0, 0).astimezone()


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start.timestamp()

    def __call__(self) -> float:
        return self.now

    def advance_to(self, when: datetime) -> None:
        self.now = when.timestamp()

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _store(clock) -> InboxStore:
    return InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)


# -- snooze math ---------------------------------------------------------

def test_snooze_one_hour_adds_exactly_one_hour():
    at = datetime(2026, 11, 11, 14, 30).astimezone()
    assert snooze_until(at, "1h") == (at + timedelta(hours=1)).timestamp()


def test_snooze_tomorrow_is_always_the_next_days_morning():
    # "Tomorrow" is literal: the next calendar day's 08:00 local, the
    # moment quiet hours end, whenever you snooze.
    afternoon = datetime(2026, 11, 11, 14, 0).astimezone()
    assert snooze_until(afternoon, SNOOZE_TOMORROW) == \
        datetime(2026, 11, 12, 8, 0, 0).astimezone().timestamp()
    # Before 08:00 included: tomorrow means tomorrow, not this morning.
    early = datetime(2026, 11, 11, 6, 30).astimezone()
    assert snooze_until(early, SNOOZE_TOMORROW) == \
        datetime(2026, 11, 12, 8, 0, 0).astimezone().timestamp()


def test_snooze_tomorrow_pins_eight_local_across_spring_forward():
    # 2027-03-14 is the US spring-forward. The wall hour must stay 08:00:
    # computing the day first and pinning the hour after keeps the offset
    # honest on zones that shift (and is ordinary arithmetic on UTC).
    eve = datetime(2027, 3, 13, 14, 0).astimezone()
    until = snooze_until(eve, SNOOZE_TOMORROW)
    back = datetime.fromtimestamp(until)  # naive, this machine's local
    assert (back.year, back.month, back.day) == (2027, 3, 14)
    assert (back.hour, back.minute) == (8, 0)


def test_snooze_rejects_an_unknown_choice():
    with pytest.raises(ValueError):
        snooze_until(MORNING, "next week")


# -- store: draft, snooze, more-info ------------------------------------

def test_edit_draft_updates_the_card_and_keeps_it_waiting():
    clock = FakeClock(MORNING)
    store = _store(clock)
    card = store.add("suggestion", "origin", "title", draft="first draft")
    updated = store.edit_draft(card.id, "the polished draft")
    assert updated.draft == "the polished draft"
    assert updated.status == "waiting"
    assert store.get(card.id).draft == "the polished draft"


def test_cards_may_be_created_with_a_draft():
    store = _store(FakeClock(MORNING))
    card = store.add("suggestion", "origin", "title", draft="day one draft")
    assert store.get(card.id).draft == "day one draft"


def test_a_store_from_an_earlier_build_gains_the_new_columns():
    # The previous release's cards table, without draft or snoozed_until.
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS cards ("
        " id TEXT PRIMARY KEY, kind TEXT NOT NULL, origin TEXT NOT NULL,"
        " title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '',"
        " action_label TEXT NOT NULL DEFAULT '', status TEXT NOT NULL,"
        " created_ts REAL NOT NULL, window_hours REAL, notified_ts REAL,"
        " dismissed_ts REAL, accepted_ts REAL,"
        " meta TEXT NOT NULL DEFAULT '{}')"
    )
    conn.execute(
        "INSERT INTO cards (id, kind, origin, title, status, created_ts, meta)"
        " VALUES ('old-1', 'suggestion', 'origin', 'title', 'waiting', 1.0, '{}')"
    )
    store = InboxStore(conn, FakeClock(MORNING))  # ensure_schema migrates
    card = store.get("old-1")
    assert card.draft == ""
    assert card.snoozed_until is None
    store.snooze("old-1", MORNING.timestamp() + 60)
    assert store.get("old-1").snoozed_until == MORNING.timestamp() + 60


def test_a_future_snooze_hides_the_card_from_waiting():
    clock = FakeClock(MORNING)
    store = _store(clock)
    card = store.add("suggestion", "origin", "title")
    store.snooze(card.id, clock() + 3600)
    assert store.waiting() == []
    # The card is not gone, and not decided: only hidden until due.
    assert store.get(card.id).status == "waiting"
    # Dedupe callers (briefs, the consolidator) still see it, so hiding
    # a card for an hour cannot mint a twin.
    assert [c.id for c in store.waiting(include_snoozed=True)] == [card.id]


def test_a_due_snooze_is_visible_again_and_evaluation_clears_it():
    clock = FakeClock(MORNING)
    store = _store(clock)
    card = store.add("suggestion", "origin", "title")
    store.snooze(card.id, clock() + 60)
    clock.advance(120)
    # Due (snoozed_until in the past): visible in the waiting set again.
    assert [c.id for c in store.waiting()] == [card.id]
    returned = []
    evaluate(store, MORNING + timedelta(seconds=120),
             on_snooze_return=returned.append)
    assert [c.id for c in returned] == [card.id]
    assert store.get(card.id).snoozed_until is None
    assert store.get(card.id).status == "waiting"


def test_evaluation_does_not_return_a_snooze_that_is_still_running():
    clock = FakeClock(MORNING)
    store = _store(clock)
    card = store.add("suggestion", "origin", "title")
    store.snooze(card.id, clock() + 3600)
    returned = []
    evaluate(store, MORNING, on_snooze_return=returned.append)
    assert returned == []
    assert store.get(card.id).snoozed_until == clock() + 3600


def test_a_due_snooze_is_reported_once_no_matter_how_often_evaluation_runs():
    # /inbox and /widgets/inbox can evaluate concurrently; the clear is
    # conditional (only a still-snoozed row counts), so a return is
    # reported, and logged, exactly once.
    clock = FakeClock(MORNING)
    store = _store(clock)
    card = store.add("suggestion", "origin", "title")
    store.snooze(card.id, clock() - 1)  # already due
    assert [c.id for c in store.return_due_snoozes()] == [card.id]
    assert store.return_due_snoozes() == []


def test_more_info_attaches_the_instruction_and_returns_the_card():
    clock = FakeClock(MORNING)
    store = _store(clock)
    card = store.add("suggestion", "origin", "title")
    store.snooze(card.id, clock() + 3600)
    updated = store.more_info(card.id, "show the totals first")
    assert updated.meta["instruction"] == "show the totals first"
    assert updated.snoozed_until is None
    assert updated.status == "waiting"


# -- card payload --------------------------------------------------------

def test_card_payload_exposes_draft_and_snooze_state():
    clock = FakeClock(MORNING)
    store = _store(clock)
    card = store.add("suggestion", "origin", "title", draft="the draft")
    payload = store.get(card.id).to_json(clock())
    assert payload["draft"] == "the draft"
    assert payload["snoozedUntil"] is None
    store.snooze(card.id, clock() + 3600)
    payload = store.get(card.id).to_json(clock())
    assert payload["snoozedUntil"] == clock() + 3600


# -- HTTP seam: the three actions ----------------------------------------

@pytest.fixture()
def env(tmp_path):
    clock = FakeClock(MORNING)
    store = _store(clock)
    booted = server_harness.Booted(inbox_store=store)
    booted.clock = clock
    try:
        yield booted
    finally:
        booted.close()


@pytest.fixture()
def auth(env):
    return env.exchange()


def _add(env, auth, **overrides):
    payload = {
        "kind": "suggestion",
        "origin": "You asked for this breakdown 5 times in two weeks.",
        "title": "Turn the channel report into one click?",
        "body": "It would build the same table from channel-weekly.xlsx.",
        "actionLabel": "Accept skill",
        "draft": "Summarize channel-weekly.xlsx into a one-page table.",
    }
    payload.update(overrides)
    status, _h, body = env.post_json("/inbox/cards", payload, auth)
    assert status == 201
    return json.loads(body)


def test_edit_endpoint_updates_the_draft_and_audits_edited(env, auth):
    card = _add(env, auth)
    status, _h, body = env.post_json(
        f"/inbox/cards/{card['id']}/edit", {"draft": "the edited draft"}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["draft"] == "the edited draft"
    assert payload["status"] == "waiting"
    entries = json.loads(env.request("GET", "/audit/tail", auth)[2])["entries"]
    edit_rows = [e for e in entries if e["action"] == "inbox.edited"]
    assert len(edit_rows) == 1
    assert edit_rows[0]["target"] == card["id"]
    assert "the edited draft" in edit_rows[0]["detail"]


def test_edit_endpoint_keeps_a_plain_text_preview_not_the_markup(env, auth):
    card = _add(env, auth)
    env.post_json(f"/inbox/cards/{card['id']}/edit",
                  {"draft": "<b>channel</b> &nbsp; report\n\nsummary"}, auth)
    entries = json.loads(env.request("GET", "/audit/tail", auth)[2])["entries"]
    detail = [e for e in entries if e["action"] == "inbox.edited"][0]["detail"]
    assert "<b>" not in detail
    assert "channel report summary" in detail


def test_edit_endpoint_rejects_a_missing_draft(env, auth):
    card = _add(env, auth)
    status, _h, body = env.post_json(f"/inbox/cards/{card['id']}/edit", {}, auth)
    assert status == 400
    assert "draft" in json.loads(body)["error"]


def test_snooze_endpoint_hides_the_card_and_audits_snoozed(env, auth):
    card = _add(env, auth)
    status, _h, body = env.post_json(
        f"/inbox/cards/{card['id']}/snooze", {"choice": "1h"}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["snoozedUntil"] == env.clock() + 3600
    count = json.loads(env.request("GET", "/widgets/inbox", auth)[2])
    assert count["waiting"] == 0
    entries = json.loads(env.request("GET", "/audit/tail", auth)[2])["entries"]
    snooze_rows = [e for e in entries if e["action"] == "inbox.snoozed"]
    assert len(snooze_rows) == 1
    assert snooze_rows[0]["target"] == card["id"]


def test_snooze_endpoint_tomorrow_choice_uses_the_next_morning(env, auth):
    card = _add(env, auth)
    status, _h, body = env.post_json(
        f"/inbox/cards/{card['id']}/snooze", {"choice": "tomorrow"}, auth)
    assert status == 200
    expected = datetime(2026, 11, 12, 8, 0, 0).astimezone().timestamp()
    assert json.loads(body)["snoozedUntil"] == expected


def test_snooze_endpoint_rejects_an_unknown_choice(env, auth):
    card = _add(env, auth)
    status, _h, _b = env.post_json(
        f"/inbox/cards/{card['id']}/snooze", {"choice": "next week"}, auth)
    assert status == 400


def test_a_returned_snooze_is_audited_as_pending(env, auth):
    card = _add(env, auth)
    env.post_json(f"/inbox/cards/{card['id']}/snooze", {"choice": "1h"}, auth)
    env.clock.advance(2 * 3600)
    count = json.loads(env.request("GET", "/widgets/inbox", auth)[2])
    assert count["waiting"] == 1  # back in the visible waiting set
    entries = json.loads(env.request("GET", "/audit/tail", auth)[2])["entries"]
    pending_rows = [e for e in entries if e["action"] == "inbox.pending"]
    assert len(pending_rows) == 1
    assert pending_rows[0]["target"] == card["id"]


def test_more_info_endpoint_attaches_the_instruction_and_audits(env, auth):
    card = _add(env, auth)
    status, _h, body = env.post_json(
        f"/inbox/cards/{card['id']}/more-info",
        {"instruction": "show the margin column too"}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["meta"]["instruction"] == "show the margin column too"
    assert payload["status"] == "waiting"
    entries = json.loads(env.request("GET", "/audit/tail", auth)[2])["entries"]
    info_rows = [e for e in entries if e["action"] == "inbox.more-info"]
    assert len(info_rows) == 1
    assert "show the margin column too" in info_rows[0]["detail"]


def test_more_info_endpoint_rejects_an_empty_instruction(env, auth):
    card = _add(env, auth)
    status, _h, _b = env.post_json(
        f"/inbox/cards/{card['id']}/more-info", {"instruction": "  "}, auth)
    assert status == 400


def test_actions_accept_form_posts_and_redirect_back(env, auth):
    card = _add(env, auth)
    form = "draft=the+form+draft".encode("utf-8")
    status, headers, _b = env.request(
        "POST", f"/inbox/cards/{card['id']}/edit",
        {"Cookie": auth["Cookie"], "Host": f"127.0.0.1:{env.port}",
         "Content-Type": "application/x-www-form-urlencoded",
         "Content-Length": str(len(form))},
        body=form)
    assert status == 303
    # The no-JS post lands back on the inbox with the outcome as its notice.
    assert headers["Location"].startswith("/inbox?notice=")
    assert "The%20draft%20is%20saved." in headers["Location"]
    entries = json.loads(env.request("GET", "/audit/tail", auth)[2])["entries"]
    assert any(e["action"] == "inbox.edited" for e in entries)


def test_accept_and_dismiss_are_audited_with_the_decision_vocabulary(env, auth):
    card = _add(env, auth)
    env.post_json(f"/inbox/cards/{card['id']}/dismiss", {}, auth)
    other = _add(env, auth, title="second")
    env.post_json(f"/inbox/cards/{other['id']}/accept", {}, auth)
    entries = json.loads(env.request("GET", "/audit/tail", auth)[2])["entries"]
    assert any(e["action"] == "inbox.denied" and e["target"] == card["id"]
               for e in entries)
    assert any(e["action"] == "inbox.approved" and e["target"] == other["id"]
               for e in entries)


# -- inbox page forms ----------------------------------------------------

def test_inbox_page_renders_the_three_new_forms(env, auth):
    """The edit, snooze and more-info controls are the SPA's (037-16); the
    card document carries the fields those forms work on."""
    card = _add(env, auth, kind="mail_follow_up", draft="the draft lives here")
    status, _h, body = env.request(
        "GET", "/inbox", {**auth, "Accept": "application/json"})
    assert status == 200
    row = next(c for c in json.loads(body)["waiting"] if c["id"] == card["id"])
    assert row["draft"] == "the draft lives here"
    assert row["kind"] == "mail_follow_up"
    assert row["snoozedUntil"] is None


def test_every_card_kind_renders_its_own_label(env, auth):
    """The label is the SPA's map (037-16); the document carries the kind."""
    for kind in ("update_consent", "brief", "feature_request"):
        card = _add(env, auth, kind=kind, title=f"the {kind} card")
        status, _h, body = env.request(
            "GET", "/inbox", {**auth, "Accept": "application/json"})
        assert status == 200
        row = next(c for c in json.loads(body)["waiting"] if c["id"] == card["id"])
        assert row["kind"] == kind
        assert row["title"] == f"the {kind} card"


def test_snoozed_cards_are_hidden_from_the_inbox_page(env, auth):
    card = _add(env, auth)
    env.post_json(f"/inbox/cards/{card['id']}/snooze", {"choice": "1h"}, auth)
    page = env.request("GET", "/inbox", auth)[2].decode("utf-8")
    assert "Turn the channel report into one click?" not in page


def test_inbox_page_ages_cards_by_the_store_clock_not_the_wall_clock(env, auth):
    # The store's one-clock rule: the page judges windows and age by the
    # same clock that set them. The window below is far in the future by
    # wall time but passed by the (advanced) store clock.
    _add(env, auth, kind="brief", windowHours=24 * 400)
    env.clock.advance(24 * 401 * 3600)
    status, _h, body = env.request(
        "GET", "/inbox", {**auth, "Accept": "application/json"})
    assert status == 200
    assert all(card["expired"] for card in json.loads(body)["waiting"])


# -- the assistant proposes a send (038-2, ticket #531) --------------------
#
# The assistant's one write is a proposal: a send or write ask becomes one
# waiting suggestion card carrying the recipient and the draft. Nothing is
# written to the outbox until the card is accepted, and accepting reuses
# the mail card's own decision path.

COMPOSED_EMAIL = '{"subject": "Board deck", "body": "The deck is ready for Monday."}'


def _proposal_cards(booted):
    """The waiting cards the assistant proposed for a send."""
    return [
        card for card in booted.server.inbox.waiting()
        if isinstance(card.meta.get("mailDraft"), dict)
    ]


def _send_llm(prompt, timeout=None):
    """A model that answers the compose prompt with one JSON draft."""
    return COMPOSED_EMAIL


def test_a_send_request_files_one_card_with_the_recipient_and_the_draft():
    """Red first (038-2): the ask becomes one card, never a send."""
    from nexuusbot.assistant.propose import file_send_card, send_request, with_composed

    request = send_request("Email priya@example.com that the deck is ready")
    assert request is not None
    assert request.to == "priya@example.com"
    proposal = with_composed(request, COMPOSED_EMAIL)
    store = _store(FakeClock(MORNING))

    card = file_send_card(store, proposal, drafted_by_ai=True)

    assert card.kind == "suggestion"
    assert card.status == "waiting"
    assert card.draft == "The deck is ready for Monday."
    assert "priya@example.com" in card.body
    assert card.meta["mailDraft"] == {
        "messageId": "",
        "to": "priya@example.com",
        "subject": "Board deck",
        "thread": "",
    }
    # The origin says where accepting writes and that sending stays yours.
    assert "outbox" in card.origin
    assert "sending it stays yours" in card.origin


def test_a_question_that_is_not_a_send_request_never_proposes():
    from nexuusbot.assistant.propose import send_request

    assert send_request("What did Priya send me yesterday?") is None
    assert send_request("Write a summary of the board meeting") is None
    assert send_request("Where is the deck?") is None
    assert send_request("Email the deck to Priya") is not None
    team = send_request("Email the team that we are on track")
    assert team is not None
    assert team.to == "the team"
    assert team.draft == "we are on track"


def test_accepting_a_proposed_send_stages_it_once_and_dismissing_stages_nothing(
        tmp_path):
    booted = server_harness.Booted(llm=_send_llm)
    outbox = booted.server.outbox_dir
    try:
        auth = booted.exchange()
        status, _headers, body = booted.post_json(
            "/assistant/ask",
            {"question": "Email priya@example.com that the deck is ready"},
            auth)
        assert status == 200
        answer = json.loads(body)
        assert "Inbox" in answer["reply"]
        assert "Nothing is sent" in answer["reply"]

        cards = _proposal_cards(booted)
        assert len(cards) == 1
        card = cards[0]
        assert card.draft == "The deck is ready for Monday."
        assert "priya@example.com" in card.body
        # The card document names the recipient and carries the exact draft.
        status, _h, body = booted.request(
            "GET", "/inbox", {**auth, "Accept": "application/json"})
        assert status == 200
        row = next(c for c in json.loads(body)["waiting"] if c["id"] == card.id)
        assert "priya@example.com" in row["body"]
        assert row["draft"] == "The deck is ready for Monday."
        # Nothing has left the desk yet.
        assert list(outbox.glob("*.eml")) == []

        # The words are editable, and the accepted text is what is staged.
        status, _headers, _body = booted.post_json(
            f"/inbox/cards/{card.id}/edit",
            {"draft": "The deck is ready for Tuesday."}, auth)
        assert status == 200

        status, _headers, _body = booted.post_json(
            f"/inbox/cards/{card.id}/accept", {}, auth)
        assert status == 200
        files = list(outbox.glob("*.eml"))
        assert len(files) == 1
        text = files[0].read_bytes().decode("utf-8")
        headers = text.split("\r\n\r\n", 1)[0]
        assert "To: priya@example.com" in headers
        assert "Subject: Board deck" in headers
        # A new message is not a reply: no empty In-Reply-To header.
        assert "In-Reply-To" not in headers
        assert "The deck is ready for Tuesday." in text
        assert "Monday" not in text

        # Decide once: a second accept writes no second file.
        status, _headers, _body = booted.post_json(
            f"/inbox/cards/{card.id}/accept", {}, auth)
        assert status == 409
        assert len(list(outbox.glob("*.eml"))) == 1

        # A dismissed proposal leaves no file behind.
        status, _headers, _body = booted.post_json(
            "/assistant/ask",
            {"question": "Email priya@example.com about the same deck"},
            auth)
        assert status == 200
        other = _proposal_cards(booted)[0]
        assert booted.post_json(
            f"/inbox/cards/{other.id}/dismiss", {}, auth)[0] == 200
        assert len(list(outbox.glob("*.eml"))) == 1
    finally:
        booted.close()


# -- accepting a mail draft says exactly what happened (ticket #06) --------


def _mail_draft_card(booted):
    """One waiting reply card whose acceptance writes an .eml to the outbox."""
    return booted.server.inbox.add(
        "suggestion",
        "Your reply draft for this thread. Accepting writes the .eml to the "
        "local outbox folder; sending it stays yours.",
        "Reply draft: Re: Board deck",
        body="To: priya@example.com",
        action_label="Write to outbox",
        draft="The deck is ready for Monday.",
        meta={"mailDraft": {
            "messageId": "<original@example.com>",
            "to": "priya@example.com",
            "subject": "Re: Board deck",
            "thread": "<original@example.com>",
        }},
    )


@pytest.mark.parametrize("shape", ["form", "json"])
def test_accepting_a_mail_draft_says_outbox_and_nothing_was_sent(shape):
    """Ticket #06: the confirmation names the outbox and says nothing was sent."""
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        card = _mail_draft_card(booted)
        outbox = booted.server.outbox_dir
        if shape == "form":
            body = urllib.parse.urlencode({}).encode("utf-8")
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "Content-Length": str(len(body)),
            }
            headers.update(auth)
            status, response, _body = booted.request(
                "POST", f"/inbox/cards/{card.id}/accept", headers, body)
            assert status == 303
            notice = urllib.parse.parse_qs(
                response["Location"].partition("?")[2]).get("notice", [""])[0]
            # The confirmation as the owner sees it on the inbox page.
            status, _headers, page = booted.request(
                "GET", response["Location"], auth)
            assert status == 200
            markup = page.decode("utf-8")
            assert 'role="status" data-outcome="success"' in markup
            assert "Nothing was sent." in markup
            assert str(outbox) in markup
        else:
            status, _headers, body = booted.post_json(
                f"/inbox/cards/{card.id}/accept", {}, auth)
            assert status == 200
            notice = json.loads(body)["notice"]

        files = list(outbox.glob("*.eml"))
        assert len(files) == 1, "accepting writes one draft file and sends nothing"
        assert "outbox" in notice
        assert str(outbox) in notice
        assert files[0].name in notice
        assert "Nothing was sent." in notice
        # The draft file is the whole effect, and it stays in the outbox.
        assert files[0].read_bytes().decode("utf-8").split(
            "\r\n\r\n", 1)[1].startswith("The deck is ready for Monday.")
        assert booted.server.inbox.get(card.id).status != "waiting"
    finally:
        booted.close()
