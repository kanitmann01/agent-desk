"""Mail over HTTP: the gate, the off state, the draft flow, the outbox.

The seam tests drive the real server: the mail toggle (default off), the
folder setting, digest and follow-up cards under the inbox budget, the
reply draft flow (draft card, edit, accept writes the threaded .eml,
dismiss writes nothing, and a decide-once guard for every card), the
capabilities card and the what-this-touches statement. The DLP
invariant is proven live here: a capture stub sits where a model
adapter would be, and the whole mail flow must not produce one prompt.
"""

import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest

import server_harness
from nexuusbot.inbox.store import InboxStore
from nexuusbot.mail.core import read_eml_folder_reported
from nexuusbot.mail.store import MailStore
from nexuusbot.mail.watcher import Adapters, MailWatch
from nexuusbot.server import app as server_app
from nexuusbot.server import demo_data
from nexuusbot.settings import SettingsStore

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "mail"

# The fixtures were written for the donor's frozen sample moment; the
# server-side mail watch freezes the same clock so the digest and
# follow-up sets stay the donor's sets on any day the suite runs.
SAMPLE_NOW = datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc).timestamp()

DRAFT_BODY = "Sounds good, let us lock the numbers tomorrow."


def eml_bytes(message_id: str, subject: str, sender: str, to: str, date: str) -> bytes:
    """One .eml as bytes, the fixtures' shape."""
    lines = [
        f"From: {sender}",
        f"To: {to}",
        f"Subject: {subject}",
        f"Date: {date}",
        f"Message-ID: {message_id}",
        "MIME-Version: 1.0",
        "Content-Type: text/plain; charset=utf-8",
        "",
        "placeholder body",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


class CaptureLlm:
    """The stub adapter: records every prompt. The mail flow must leave
    it untouched."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "a reply no mail flow should ever need"


def frozen_mail_bundle():
    """A deterministic watch plus the ONE inbox and settings store the
    boot will use (the watch files cards into the server's inbox, the
    decide hooks mark handled in the server's mail store). The folder
    still comes from the settings at poll time, so the settings flow is
    exercised end to end (exactly how _default_mail_watch wires it)."""
    settings = SettingsStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), lambda: SAMPLE_NOW)
    store = MailStore(sqlite3.connect(":memory:", check_same_thread=False), lambda: SAMPLE_NOW)
    watch = MailWatch(
        inbox=inbox,
        store=store,
        adapters=Adapters(read_folder=read_eml_folder_reported, clock=lambda: SAMPLE_NOW),
        folder_provider=lambda: settings.get("mail_folder"),
        self_address_provider=lambda: settings.get("mail_self_address"),
    )
    return watch, inbox, store, settings


@pytest.fixture()
def env(tmp_path, monkeypatch):
    # _enable_mail turns the digest on through the real toggle, which
    # starts one poll right away: the folder pins keep that poll away
    # from any real mail folder, and AGENTDESK_DATA keeps the feeder
    # status path off the real profile folder.
    monkeypatch.delenv("AGENTDESK_MAIL_FOLDER", raising=False)
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    outbox = tmp_path / "outbox"
    watch, inbox, store, settings = frozen_mail_bundle()
    booted = server_harness.Booted(
        llm=CaptureLlm(), outbox_dir=outbox, mail=watch, inbox_store=inbox,
        mail_store=store, settings_store=settings)
    booted.outbox = outbox
    booted.data_dir = tmp_path
    try:
        yield booted
    finally:
        booted.close()


@pytest.fixture()
def auth(env):
    return env.exchange()


def _enable_mail(env, auth, folder=None):
    """The settings dance: toggle on, then (optionally) the folder and the
    user's own address, exactly as a real configuration does."""
    status, _h, body = env.post_json("/settings/toggle", {"key": "mail_enabled"}, auth)
    assert status == 200
    assert json.loads(body)["value"] is True
    if folder is not None:
        status, _h, body = env.post_json("/settings/mail/folder", {"folder": str(folder)}, auth)
        assert status == 200
    status, _h, body = env.post_json(
        "/settings/mail/address", {"address": "employee@example.com"}, auth)
    assert status == 200
    return json.loads(body)


def _mail_cards(env):
    return [c for c in env.server.inbox.waiting() if c.kind.startswith("mail_")]


# -- the gate and the off state -------------------------------------------


def test_mail_endpoints_require_a_session(env):
    status, _h, _b = env.request("GET", "/mail", env.host_header())
    assert status == 401
    status, _h, _b = env.post_json("/mail/retest", {}, env.host_header())
    assert status == 401


def test_mail_off_by_default_and_the_page_says_so_honestly(env, auth):
    assert env.server.settings.get("mail_enabled") is False
    assert env.server.inbox.waiting() == []  # no mail cards while off
    status, _h, body = env.request("GET", "/mail", auth)
    page = body.decode("utf-8")
    assert status == 200
    assert "off" in page.lower()
    assert "/settings" in page  # the honest enable pointer
    assert "message-{0}" not in page  # no per-message draft forms while off
    # The off state says how to point it at a real folder, in one sentence.
    assert (
        "To use your own mail, export messages from your mail app as .eml "
        "files into one folder, then choose that folder in settings."
    ) in page
    # And it names the sample folder as the no-export way to try it.
    assert "sample mail folder" in page


def test_sample_data_then_mail_on_files_the_sample_digest_in_one_click(env, auth):
    """The acceptance: sample data on, then one mail toggle click.

    The seed already writes header-only sample mail; the sample wiring
    points the mail setting at that folder, so the toggle's own first
    poll files a digest with no folder export and no second step.
    """
    sample_mail = demo_data.sample_mail_folder(env.data_dir)
    status, _h, _b = env.post_json("/settings/toggle", {"key": "sample_data"}, auth)
    assert status == 200
    assert env.server.settings.get("mail_folder") == str(sample_mail)
    assert _mail_cards(env) == []  # mail is still off: nothing read

    status, _h, body = env.post_json("/settings/toggle", {"key": "mail_enabled"}, auth)
    assert status == 200
    assert json.loads(body)["value"] is True
    digests = [c for c in _mail_cards(env) if c.kind == "mail_digest"]
    assert len(digests) == 1
    assert all("Sample" in thread for thread in digests[0].meta["threads"])
    status, _h, body = env.request("GET", "/mail", auth)
    page = body.decode("utf-8")
    assert status == 200
    assert "Sample: Q4 plan" in page
    assert str(sample_mail) in page


def test_mail_on_then_sample_data_files_the_sample_digest_in_one_click(env, auth):
    """The other order: mail on first (unconfigured), then Sample data on.

    The same sample wiring attaches the folder and re-reads it, so the
    digest lands in the Sample data click with no extra step.
    """
    status, _h, _b = env.post_json("/settings/toggle", {"key": "mail_enabled"}, auth)
    assert status == 200
    assert _mail_cards(env) == []  # no folder yet, so nothing to read

    sample_mail = demo_data.sample_mail_folder(env.data_dir)
    status, _h, _b = env.post_json("/settings/toggle", {"key": "sample_data"}, auth)
    assert status == 200
    assert env.server.settings.get("mail_folder") == str(sample_mail)
    digests = [c for c in _mail_cards(env) if c.kind == "mail_digest"]
    assert len(digests) == 1
    assert all("Sample" in thread for thread in digests[0].meta["threads"])


def test_off_means_no_watcher_and_no_cards(env, auth):
    status, _h, body = env.post_json("/mail/retest", {}, auth)
    assert status == 409
    assert json.loads(body)["reconnect"] == "/settings"
    status, _h, _b = env.post_json(
        f"/mail/{quote('<desk-3@example.com>', safe='')}/draft",
        {"body": "hi"}, auth)
    assert status == 409
    assert env.server.inbox.waiting() == []
    # Toggling on constructs the watch; toggling off stops it for good.
    _enable_mail(env, auth, folder=FIXTURES)
    assert env.server.mail is not None
    status, _h, body = env.post_json("/settings/toggle", {"key": "mail_enabled"}, auth)
    assert json.loads(body)["value"] is False
    status, _h, _b = env.post_json("/mail/retest", {}, auth)
    assert status == 409
    status, _h, page = env.request("GET", "/mail", auth)
    assert "off" in page.decode("utf-8").lower()


# -- toggling on end to end ------------------------------------------------


def test_toggle_on_polls_the_folder_and_files_cards(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    status, _h, body = env.post_json("/mail/retest", {}, auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["state"] == "watching"
    assert payload["folder"] == str(FIXTURES)
    kinds = sorted(c.kind for c in _mail_cards(env))
    assert kinds == [
        "mail_digest", "mail_follow_up", "mail_follow_up", "mail_follow_up",
    ]
    digest = next(c for c in _mail_cards(env) if c.kind == "mail_digest")
    assert digest.meta["threads"] == ["Budget notes", "Desk request", "Lunch"]
    # A poll touched the folder, read-only, and said so in the audit.
    entries = [e["action"] for e in _audit_entries(env)]
    assert "mail.poll" in entries


def test_the_mail_page_shows_the_digest_and_follow_ups(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    env.post_json("/mail/retest", {}, auth)
    status, _h, body = env.request("GET", "/mail", auth)
    page = body.decode("utf-8")
    assert status == 200
    assert "Budget notes" in page
    assert "West renewal" in page
    assert "/mail/retest" in page
    assert "Draft reply" in page


def test_a_malformed_file_does_not_break_the_mail_page(env, auth, tmp_path):
    """An unknown encoded-word charset in one file used to raise out of
    the page render (500). The folder read isolates bad files, so the
    poll files the good threads and the page renders."""
    mailbox = tmp_path / "mailbox"
    mailbox.mkdir()
    (mailbox / "good.eml").write_bytes(eml_bytes(
        "<g1@example.com>", "Patch review", "a@example.com",
        "employee@example.com", "Wed, 11 Nov 2026 09:00:00 GMT"))
    bad = eml_bytes("<bad@example.com>", "placeholder", "b@example.com",
                    "employee@example.com", "Wed, 11 Nov 2026 10:00:00 GMT")
    (mailbox / "bad.eml").write_bytes(bad.replace(
        b"Subject: placeholder", b"Subject: =?x-unknown?Q?Secret_plan?="))
    _enable_mail(env, auth, folder=mailbox)
    status, _h, _b = env.post_json("/mail/retest", {}, auth)
    assert status == 200
    page_status, _h, body = env.request("GET", "/mail", auth)
    assert page_status == 200
    assert "Patch review" in body.decode("utf-8")
    assert [c.kind for c in _mail_cards(env)] == ["mail_digest"]


def test_the_whole_mail_flow_sends_nothing_to_any_model(env, auth):
    """The DLP invariant, live: not one prompt may be produced by the
    mail flow, and no fixture body may appear in any prompt ever."""
    _enable_mail(env, auth, folder=FIXTURES)
    env.post_json("/mail/retest", {}, auth)
    env.request("GET", "/mail", auth)
    message_id = "<desk-3@example.com>"
    status, _h, body = env.post_json(
        f"/mail/{quote(message_id, safe='')}/draft", {"body": DRAFT_BODY}, auth)
    card_id = json.loads(body)["id"]
    status, _h, _b = env.post_json(f"/inbox/cards/{card_id}/accept", {}, auth)
    assert status == 200
    capture = env.server.llm
    assert capture.prompts == []


def test_no_fixture_body_text_lands_in_any_prompt_or_outbox_file(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    env.post_json("/mail/retest", {}, auth)
    status, _h, body = env.post_json(
        f"/mail/{quote('<desk-3@example.com>', safe='')}/draft",
        {"body": DRAFT_BODY}, auth)
    card_id = json.loads(body)["id"]
    env.post_json(f"/inbox/cards/{card_id}/accept", {}, auth)
    capture = env.server.llm
    for prompt in capture.prompts:
        assert "Desk request note" not in prompt
    files = list(env.outbox.glob("*.eml"))
    assert len(files) == 1
    written = files[0].read_bytes().decode("utf-8")
    assert "Desk request note" not in written  # only the user's own body
    assert DRAFT_BODY in written


# -- the reply draft flow ---------------------------------------------------


def _draft_card(env, auth, message_id="<desk-3@example.com>", body=DRAFT_BODY):
    status, _h, body_out = env.post_json(
        f"/mail/{quote(message_id, safe='')}/draft", {"body": body}, auth)
    assert status == 201
    return json.loads(body_out)


def test_draft_card_carries_metadata_and_the_user_text(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    card = _draft_card(env, auth)
    assert card["kind"] == "suggestion"
    assert card["draft"] == DRAFT_BODY
    meta = card["meta"]["mailDraft"]
    assert meta["messageId"] == "<desk-3@example.com>"
    assert meta["to"] == "b@example.com"  # reply-all minus self
    assert meta["subject"] == "Re: Desk request"
    assert "mail.draft" in [e["action"] for e in _audit_entries(env)]


def test_draft_without_body_or_unknown_message_is_rejected(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    status, _h, body = env.post_json(
        f"/mail/{quote('<desk-3@example.com>', safe='')}/draft", {}, auth)
    assert status == 400
    status, _h, _b = env.post_json(
        f"/mail/{quote('<nope@example.com>', safe='')}/draft",
        {"body": "x"}, auth)
    assert status == 404


def test_accepting_a_draft_writes_a_threaded_eml_to_the_outbox(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    card = _draft_card(env, auth)
    status, _h, _b = env.post_json(f"/inbox/cards/{card['id']}/accept", {}, auth)
    assert status == 200
    files = list(env.outbox.glob("*.eml"))
    assert len(files) == 1
    text = files[0].read_bytes().decode("utf-8")
    headers = text.split("\r\n\r\n", 1)[0]
    assert "In-Reply-To: <desk-3@example.com>" in headers
    assert "To: b@example.com" in headers
    assert "Subject: Re: Desk request" in headers
    assert "Message-ID: <reply-" in headers
    assert DRAFT_BODY in text
    assert "mail.sent" in [e["action"] for e in _audit_entries(env)]


def test_editing_the_draft_then_accepting_writes_the_edited_text(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    card = _draft_card(env, auth)
    status, _h, _b = env.post_json(
        f"/inbox/cards/{card['id']}/edit", {"draft": "Edited reply."}, auth)
    assert status == 200
    env.post_json(f"/inbox/cards/{card['id']}/accept", {}, auth)
    files = list(env.outbox.glob("*.eml"))
    assert len(files) == 1
    assert "Edited reply." in files[0].read_bytes().decode("utf-8")


def test_dismissing_a_draft_writes_nothing(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    card = _draft_card(env, auth)
    status, _h, _b = env.post_json(f"/inbox/cards/{card['id']}/dismiss", {}, auth)
    assert status == 200
    assert list(env.outbox.glob("*.eml")) == []
    assert "mail.sent" not in [e["action"] for e in _audit_entries(env)]


def test_a_smuggled_header_in_the_draft_metadata_is_refused_on_accept(env, auth):
    """The generic cards route stores meta as given, so an
    authenticated caller can plant a mailDraft whose to carries a
    smuggled "\\r\\nBcc:" line. The accept path refuses it: the reply
    file is never written, the card stays waiting, and the answer says
    why (the write_reply guard's clean error)."""
    _enable_mail(env, auth, folder=FIXTURES)
    status, _h, body = env.post_json("/inbox/cards", {
        "kind": "suggestion",
        "origin": "planted card",
        "title": "Reply draft: Re: North contract",
        "actionLabel": "Write to outbox",
        "draft": DRAFT_BODY,
        "meta": {"mailDraft": {
            "messageId": "<north-1@example.com>",
            "to": "a@example.com\r\nBcc: x@y.z",
            "subject": "Re: North contract",
        }},
    }, auth)
    assert status == 201
    card_id = json.loads(body)["id"]
    status, _h, payload = env.post_json(f"/inbox/cards/{card_id}/accept", {}, auth)
    assert status == 400
    assert "line break" in json.loads(payload)["error"]
    assert list(env.outbox.glob("*.eml")) == []  # nothing to send later
    assert env.server.inbox.get(card_id).status == "waiting"  # not accepted


def test_a_failed_outbox_write_leaves_the_card_waiting(env, auth, monkeypatch):
    _enable_mail(env, auth, folder=FIXTURES)
    card = _draft_card(env, auth)

    def boom(outbox, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(server_app, "write_reply", boom)
    status, _h, body = env.post_json(f"/inbox/cards/{card['id']}/accept", {}, auth)
    assert status == 500
    assert env.server.inbox.get(card["id"]).status == "waiting"  # not accepted
    assert list(env.outbox.glob("*.eml")) == []


# -- the decide-once replay guard (all kinds) -------------------------------


def test_accepting_twice_is_refused_and_writes_one_file(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    card = _draft_card(env, auth)
    status, _h, _b = env.post_json(f"/inbox/cards/{card['id']}/accept", {}, auth)
    assert status == 200
    assert len(list(env.outbox.glob("*.eml"))) == 1
    status, _h, body = env.post_json(f"/inbox/cards/{card['id']}/accept", {}, auth)
    assert status == 409
    assert len(list(env.outbox.glob("*.eml"))) == 1  # the replay wrote nothing


def test_accept_then_dismiss_is_refused_for_any_kind(env, auth):
    card = env.server.inbox.add(kind="suggestion", origin="test origin", title="t")
    env.post_json(f"/inbox/cards/{card.id}/accept", {}, auth)
    status, _h, _b = env.post_json(f"/inbox/cards/{card.id}/dismiss", {}, auth)
    assert status == 409
    status, _h, _b = env.post_json(f"/inbox/cards/{card.id}/accept", {}, auth)
    assert status == 409
    assert env.server.inbox.get(card.id).status == "accepted"


def test_form_replay_redirects_instead_of_erroring(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    card = _draft_card(env, auth)
    form_headers = {"Content-Type": "application/x-www-form-urlencoded", **auth}
    env.post_json(f"/inbox/cards/{card['id']}/accept", {}, form_headers)
    status, headers, _b = env.post_json(
        f"/inbox/cards/{card['id']}/accept", {}, form_headers)
    assert status == 303  # a double-clicked form lands back on the inbox
    # The replay answers with the refusal as a sentence, not a bare page.
    assert headers["Location"].startswith("/inbox?notice_kind=alert&notice=")
    assert "already%20decided" in headers["Location"]
    assert len(list(env.outbox.glob("*.eml"))) == 1


def test_inbox_page_labels_mail_cards(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    env.post_json("/mail/retest", {}, auth)
    status, _h, body = env.request("GET", "/inbox", auth)
    page = body.decode("utf-8")
    assert status == 200
    assert "Mail digest" in page
    assert "Needs a reply" in page


def test_deciding_a_follow_up_marks_the_thread_handled(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    env.post_json("/mail/retest", {}, auth)
    follow = next(c for c in _mail_cards(env) if c.kind == "mail_follow_up")
    thread = follow.meta["thread"]
    env.post_json(f"/inbox/cards/{follow.id}/dismiss", {}, auth)
    assert env.server.mail_store.is_handled(thread)
    # A later poll does not re-mint the handled thread's card.
    env.post_json("/mail/retest", {}, auth)
    assert thread not in [c.title for c in _mail_cards(env) if c.kind == "mail_follow_up"]
    # The page shows the handled state.
    status, _h, page = env.request("GET", "/mail", auth)
    assert "handled" in page.decode("utf-8").lower()


def test_a_snoozed_card_is_still_decidable(env, auth):
    """A snooze is not a decision: the card stays waiting, so a decided
    guard must not block a user who snoozes and then acts."""
    card = env.server.inbox.add(kind="suggestion", origin="test origin", title="t")
    env.server.inbox.snooze(card.id, env.server.inbox.now_ts() + 3600)
    status, _h, _b = env.post_json(f"/inbox/cards/{card.id}/accept", {}, auth)
    assert status == 200


# -- settings page, capabilities card, touches ------------------------------


def test_settings_page_lists_the_mail_toggle_and_folder_field(env, auth):
    status, _h, body = env.request("GET", "/settings", auth)
    page = body.decode("utf-8")
    assert status == 200
    assert "mail_enabled" in page
    assert "/settings/mail/folder" in page
    assert "/mail" in page  # the settings rail link to the mail page


def test_capabilities_card_reflects_off_watching_and_error(env, auth):
    def mail_word():
        status, _h, body = env.request("GET", "/capabilities", auth)
        page = body.decode("utf-8")
        marker = page[page.index("id='card-mail'"):]
        return marker.split("stamp")[1].split(">")[1].split("<")[0]

    _enable_mail(env, auth)  # on, but no folder yet
    assert mail_word() == "unconfigured"
    env.post_json("/settings/mail/folder", {"folder": str(FIXTURES)}, auth)
    assert mail_word() == "watching"
    env.post_json("/settings/toggle", {"key": "mail_enabled"}, auth)  # off again
    assert mail_word() == "off"


def test_capabilities_card_shows_error_when_folder_is_missing(env, auth):
    _enable_mail(env, auth)
    env.server.settings.set("mail_folder", str(env.server.outbox_dir.parent / "missing-mail"))
    env.post_json("/mail/retest", {}, auth)
    status, _h, body = env.request("GET", "/capabilities", auth)
    page = body.decode("utf-8")
    assert "id='card-mail'" in page
    assert "error" in page[page.index("id='card-mail'"):][:400]


def test_touches_page_states_mail_honestly(env, auth):
    status, _h, body = env.request("GET", "/what-this-touches", auth)
    page = body.decode("utf-8")
    assert status == 200
    assert "mail.poll" in page
    assert "mail.draft" in page
    assert "mail.sent" in page
    assert "headers" in page
    assert "off by default" in page
    assert "never" in page  # "never read" / "never sent" in the statements


def _post_mail_form(env, path, fields, auth):
    body = urlencode(fields).encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(body)),
        **auth,
    }
    return env.request("POST", path, headers, body)


def _redirect_notice(headers):
    location = urlsplit(headers["Location"])
    query = parse_qs(location.query)
    return location.path, query.get("notice", [""])[0], query.get("notice_kind", ["status"])[0]


def test_mail_folder_save_via_form_repoints_the_watch_and_redirects_with_a_notice(env, auth):
    _enable_mail(env, auth)
    env.server.settings.set("mail_folder", str(env.server.outbox_dir.parent / "deleted-sample-mail"))
    env.server.mail.retest()
    assert env.server.mail.status()["state"] == "error"
    status, resp_headers, response_body = _post_mail_form(
        env, "/settings/mail/folder", {"folder": str(FIXTURES)}, auth)
    assert status == 303
    assert response_body == b""
    path, notice, kind = _redirect_notice(resp_headers)
    assert (path, notice, kind) == ("/settings", "The mail folder is saved.", "status")
    assert env.server.settings.get("mail_folder") == str(FIXTURES)
    assert env.server.mail.status()["folder"] == str(FIXTURES)
    assert env.server.mail.status()["state"] == "watching"
    page = env.request("GET", "/settings?notice=" + quote(notice), auth)[2].decode("utf-8")
    assert notice in page


def test_mail_address_save_via_form_redirects_with_a_notice(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    status, resp_headers, response_body = _post_mail_form(
        env, "/settings/mail/address", {"address": "employee@example.com"}, auth)
    assert status == 303
    assert response_body == b""
    path, notice, kind = _redirect_notice(resp_headers)
    assert (path, notice, kind) == ("/settings", "Your mail address is saved.", "status")
    assert env.server.settings.get("mail_self_address") == "employee@example.com"
    assert env.server.mail.status()["selfDetection"] is True


@pytest.mark.parametrize("path,field,key,value", [
    ("/settings/mail/folder", "folder", "mail_folder", str(FIXTURES)),
    ("/settings/mail/address", "address", "mail_self_address", "employee@example.com"),
])
def test_mail_setting_json_posts_keep_the_json_contract(env, auth, path, field, key, value):
    _enable_mail(env, auth)
    status, _headers, body = env.post_json(path, {field: value}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["key"] == key
    assert payload["value"] == value
    if key == "mail_folder":
        assert payload["mailStatus"]["state"] == "watching"
    assert env.server.settings.get(key) == value


@pytest.mark.parametrize("path,field,word", [
    ("/settings/mail/folder", "folder", "folder"),
    ("/settings/mail/address", "address", "address"),
])
def test_mail_setting_form_without_its_value_gets_a_friendly_redirect(
        env, auth, path, field, word):
    _enable_mail(env, auth, folder=FIXTURES)
    key = "mail_folder" if field == "folder" else "mail_self_address"
    previous = env.server.settings.get(key)
    status, headers, response_body = _post_mail_form(env, path, {}, auth)
    assert status == 303
    assert response_body == b""
    redirect_path, notice, kind = _redirect_notice(headers)
    assert redirect_path == "/settings"
    assert kind == "alert"
    assert word in notice.lower()
    assert "expected {" not in notice
    assert env.server.settings.get(key) == previous
    page = env.request("GET", headers["Location"].split("#", 1)[0], auth)[2].decode("utf-8")
    assert notice in page


@pytest.mark.parametrize("path,field,word", [
    ("/settings/mail/folder", "folder", "folder"),
    ("/settings/mail/address", "address", "address"),
])
def test_mail_setting_json_without_its_value_gets_a_friendly_json_error(
        env, auth, path, field, word):
    status, _headers, body = env.post_json(path, {}, auth)
    assert status == 400
    error = json.loads(body)["error"]
    assert word in error.lower()
    assert "expected {" not in error


def test_mail_address_form_with_a_line_break_gets_a_friendly_redirect(env, auth):
    _enable_mail(env, auth, folder=FIXTURES)
    status, headers, response_body = _post_mail_form(
        env, "/settings/mail/address", {"address": "you@example.com\r\nBcc: other@example.com"}, auth)
    assert status == 303
    assert response_body == b""
    _path, notice, kind = _redirect_notice(headers)
    assert kind == "alert"
    assert "line break" in notice
    assert env.server.settings.get("mail_self_address") == "employee@example.com"


@pytest.mark.parametrize("as_form", [False, True])
def test_saving_an_empty_mail_folder_clears_the_choice_and_the_watch(
        env, auth, as_form):
    _enable_mail(env, auth, folder=FIXTURES)
    if as_form:
        status, headers, _body = _post_mail_form(
            env, "/settings/mail/folder", {"folder": "   "}, auth)
        assert status == 303
        _path, notice, kind = _redirect_notice(headers)
        assert kind == "status"
        assert "cleared" in notice.lower()
    else:
        status, _headers, body = env.post_json("/settings/mail/folder", {"folder": ""}, auth)
        assert status == 200
        payload = json.loads(body)
        assert payload["key"] == "mail_folder"
        assert payload["value"] == ""
        assert payload["mailStatus"]["state"] == "unconfigured"
    assert env.server.settings.get("mail_folder") == ""
    assert env.server.mail.status()["state"] == "unconfigured"
    assert env.server.mail.status()["configured"] is False
    page = env.request("GET", "/mail", auth)[2].decode("utf-8")
    assert "No mail folder is chosen" in page
    assert "Choose folder" in page
    assert "href='/settings#mail-folder'" in page


def test_missing_folder_gets_recovery_actions_and_the_last_successful_read(env, auth, tmp_path):
    _enable_mail(env, auth, folder=FIXTURES)
    missing = tmp_path / "deleted-sample-mail"
    env.server.settings.set("mail_folder", str(missing))
    status, _headers, body = env.post_json("/mail/retest", {}, auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["state"] == "error"
    assert payload["folder"] == str(missing)
    assert payload["cause"] == (
        "Nexuus can't find your mail folder. Choose the folder in Settings, then try again.")
    assert payload["lastSuccessfulReadTs"] == SAMPLE_NOW
    assert payload["lastSuccessfulFolder"] == str(FIXTURES)
    status, headers, _body = _post_mail_form(env, "/mail/retest", {}, auth)
    assert status == 303
    _path, notice, kind = _redirect_notice(headers)
    assert kind == "alert"
    assert notice == payload["cause"]
    page = env.request("GET", "/mail", auth)[2].decode("utf-8")
    assert "Nexuus can't find your mail folder" in page
    assert "Choose folder" in page
    assert "href='/settings#mail-folder'" in page
    assert "Retry" in page
    assert "Last successful read" in page
    assert datetime.fromtimestamp(SAMPLE_NOW).astimezone().strftime("%Y-%m-%d %H:%M") in page
    assert str(missing) in page
    assert "WinError" not in page
    assert "Budget notes" not in page  # stale mail is not presented as a current read


def _audit_entries(env):
    from nexuusbot.assistant import audit as audit_store
    return audit_store.entries(env.server.audit_conn, 100)


def test_toggling_mail_rewires_the_plugin_runner(env, auth):
    """The runner's mail-digest binding follows the watcher the toggle
    owns (#64): on, plugin cards read the live watcher; off, the digest
    is paused and no plugin card reads the folder at all."""
    assert env.server.plugins is not None
    assert env.server.plugins.runner.mail is None  # off: no binding

    _enable_mail(env, auth)
    assert env.server.plugins.runner.mail is env.server.mail

    env.post_json("/settings/toggle", {"key": "mail_enabled"}, auth)  # off
    assert env.server.plugins.runner.mail is None


def test_settings_page_carries_the_mail_address_field_next_to_the_folder(env, auth):
    status, _h, body = env.request("GET", "/settings", auth)
    page = body.decode("utf-8")
    assert status == 200
    assert "/settings/mail/address" in page
    assert 'id="mail-self-address"' in page


def test_without_an_address_follow_ups_stay_off_and_the_mail_page_says_so(env, auth):
    """The honest disabled state: the digest files, no follow-up card can
    claim 'nothing from you', and the page names the missing setting."""
    status, _h, _b = env.post_json("/settings/toggle", {"key": "mail_enabled"}, auth)
    env.post_json("/settings/mail/folder", {"folder": str(FIXTURES)}, auth)
    status, _h, body = env.post_json("/mail/retest", {}, auth)
    payload = json.loads(body)
    assert payload["selfDetection"] is False
    assert [c.kind for c in _mail_cards(env)] == ["mail_digest"]
    _status, _h, page = env.request("GET", "/mail", auth)
    assert "self-detection is off" in page.decode("utf-8")


def test_saving_the_address_turns_self_detection_on_for_the_watch(env, auth):
    status, _h, _b = env.post_json("/settings/toggle", {"key": "mail_enabled"}, auth)
    env.post_json("/settings/mail/folder", {"folder": str(FIXTURES)}, auth)
    env.post_json("/mail/retest", {}, auth)
    assert [c.kind for c in _mail_cards(env)] == ["mail_digest"]
    status, _h, body = env.post_json(
        "/settings/mail/address", {"address": "employee@example.com"}, auth)
    assert status == 200
    assert env.server.settings.get("mail_self_address") == "employee@example.com"
    # The save retried the watch, so the fixture mailbox's follow-ups file
    # under the now-configured address without any restart.
    kinds = sorted(c.kind for c in _mail_cards(env))
    assert kinds == [
        "mail_digest", "mail_follow_up", "mail_follow_up", "mail_follow_up",
    ]


# -- folder validation, normalization, native picker, and settings status ---


def test_mail_folder_save_rejects_missing_file_and_nul_without_overwriting(env, auth, tmp_path):
    """Invalid folder paths return 400 and leave a previously valid folder intact."""
    _enable_mail(env, auth, folder=FIXTURES)
    assert env.server.settings.get("mail_folder") == str(FIXTURES)

    missing = tmp_path / "does-not-exist"
    status, _h, body = env.post_json("/settings/mail/folder", {"folder": str(missing)}, auth)
    assert status == 400
    assert "can't find" in json.loads(body)["error"].lower()
    assert env.server.settings.get("mail_folder") == str(FIXTURES)

    a_file = tmp_path / "single.eml"
    a_file.write_bytes(b"From: a@example.com\r\nSubject: Hi\r\n\r\nbody")
    status, _h, body = env.post_json("/settings/mail/folder", {"folder": str(a_file)}, auth)
    assert status == 400
    assert "file, not a folder" in json.loads(body)["error"].lower()
    assert env.server.settings.get("mail_folder") == str(FIXTURES)

    status, _h, body = env.post_json("/settings/mail/folder", {"folder": f"{FIXTURES}\x00bad"}, auth)
    assert status == 400
    assert json.loads(body)["error"]
    assert env.server.settings.get("mail_folder") == str(FIXTURES)


def test_mail_folder_save_normalizes_paths_and_returns_mail_status(env, auth, tmp_path, monkeypatch):
    """Quoted, ~, and file:// folder paths normalize cleanly and report message counts."""
    home = tmp_path / "fake-home"
    mailbox = home / "Mail Exports"
    mailbox.mkdir(parents=True)
    (mailbox / "ok.eml").write_bytes(eml_bytes(
        "<m1@example.com>", "Weekly note", "a@example.com",
        "employee@example.com", "Wed, 11 Nov 2026 09:00:00 GMT"))
    bad = eml_bytes(
        "<bad@example.com>", "placeholder", "b@example.com",
        "employee@example.com", "Wed, 11 Nov 2026 10:00:00 GMT")
    (mailbox / "broken.eml").write_bytes(bad.replace(
        b"Subject: placeholder", b"Subject: =?x-unknown?Q?Oops?="))

    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    _enable_mail(env, auth)

    for raw in (f'"{mailbox}"', "~/Mail Exports", mailbox.as_uri()):
        status, _h, body = env.post_json("/settings/mail/folder", {"folder": raw}, auth)
        assert status == 200
        payload = json.loads(body)
        assert payload["key"] == "mail_folder"
        assert payload["value"] == str(mailbox)
        assert env.server.settings.get("mail_folder") == str(mailbox)
        mail_status = payload["mailStatus"]
        assert mail_status["state"] == "watching"
        assert mail_status["folder"] == str(mailbox)
        assert mail_status["messageCount"] == 1
        assert mail_status["unparsedFiles"] == 1
        assert mail_status["enabled"] is True
        assert mail_status["overriddenByMicrosoft"] is False


def test_mail_folder_save_while_disabled_does_not_poll_or_file_cards(env, auth):
    """Saving a folder when mail_enabled is false stores it cleanly without filing cards."""
    assert env.server.settings.get("mail_enabled") is False
    status, _h, body = env.post_json("/settings/mail/folder", {"folder": str(FIXTURES)}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["value"] == str(FIXTURES)
    assert payload["mailStatus"]["state"] == "off"
    assert payload["mailStatus"]["enabled"] is False
    assert _mail_cards(env) == []


def test_mail_folder_pick_handles_picked_cancelled_and_unavailable(env, auth):
    """POST /settings/mail/pick saves picked folders, ignores cancels, and reports errors."""
    from nexuusbot.plugins.config import ConfigError

    _enable_mail(env, auth)

    env.server.mail_picker = lambda: str(FIXTURES)
    status, _h, body = env.post_json("/settings/mail/pick", {}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["key"] == "mail_folder"
    assert payload["value"] == str(FIXTURES)
    assert payload["mailStatus"]["state"] == "watching"
    assert payload["mailStatus"]["messageCount"] > 0
    assert env.server.settings.get("mail_folder") == str(FIXTURES)

    env.server.mail_picker = lambda: None
    status, _h, body = env.post_json("/settings/mail/pick", {}, auth)
    assert status == 200
    assert json.loads(body) == {"cancelled": True}

    def broken_picker():
        raise ConfigError("config:picker-unavailable", server_app._FOLDER_PICKER_UNAVAILABLE)

    env.server.mail_picker = broken_picker
    status, _h, body = env.post_json("/settings/mail/pick", {}, auth)
    assert status == 400
    assert json.loads(body)["error"] == server_app._FOLDER_PICKER_UNAVAILABLE


def test_pick_mail_folder_on_macos_uses_osascript(monkeypatch):
    """On macOS, pick_mail_folder parses osascript output, -128 cancel, and errors."""
    from nexuusbot.plugins.config import ConfigError

    monkeypatch.setattr(server_app.sys, "platform", "darwin")
    calls = []

    class FakeCompleted:
        def __init__(self, returncode, stdout="", stderr=""):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr

    def fake_run_picked(cmd, **kwargs):
        calls.append(cmd)
        return FakeCompleted(0, stdout="/Users/alice/Mail Exports/\n")

    monkeypatch.setattr(server_app.subprocess, "run", fake_run_picked)
    assert server_app.pick_mail_folder() == "/Users/alice/Mail Exports/"
    assert calls[0][0] == "osascript"
    assert "choose folder" in calls[0][2]

    monkeypatch.setattr(
        server_app.subprocess, "run",
        lambda cmd, **k: FakeCompleted(1, stderr="execution error: User canceled. (-128)\n"),
    )
    assert server_app.pick_mail_folder() is None

    monkeypatch.setattr(
        server_app.subprocess, "run",
        lambda cmd, **k: FakeCompleted(1, stderr="osascript: syntax error"),
    )
    with pytest.raises(ConfigError) as caught:
        server_app.pick_mail_folder()
    assert caught.value.code == "config:picker-unavailable"
    assert caught.value.message == server_app._FOLDER_PICKER_UNAVAILABLE


def test_settings_json_includes_mail_status(env, auth):
    """GET /settings with Accept: application/json includes the mailStatus block."""
    _enable_mail(env, auth, folder=FIXTURES)
    headers = {**auth, "Accept": "application/json"}
    status, _h, body = env.request("GET", "/settings", headers)
    assert status == 200
    doc = json.loads(body)
    assert doc["mailFolder"] == str(FIXTURES)
    mail_status = doc["mailStatus"]
    assert mail_status["state"] == "watching"
    assert mail_status["folder"] == str(FIXTURES)
    assert mail_status["messageCount"] > 0
    assert mail_status["unparsedFiles"] == 0
    assert mail_status["enabled"] is True
    assert mail_status["overriddenByMicrosoft"] is False

