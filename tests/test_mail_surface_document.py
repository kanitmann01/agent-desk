"""The Mail surface's JSON document (ticket 037-10, issue #608).

GET /mail answers a fetch client (Accept: application/json) with one
document: the folder state and cause, the digest, the follow-ups, the
message headers, the handled marks, the folder status around them, and
the off reason and notice the server page prints. Without the header the
server page is unchanged, and no new route is added.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.mail.core import read_eml_folder_reported
from nexuusbot.mail.watcher import Adapters, MailWatch

NOW = datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)
NOW_TS = NOW.timestamp()

# The keys the document promises by name: the page's whole view, then the
# page state around it.
VIEW_KEYS = [
    "state", "cause", "folder", "messages", "unparsedFiles", "digest",
    "followUps", "selfDetection", "handled", "followUpDays",
    "lastSuccessfulReadTs", "lastSuccessfulFolder",
]
PAGE_KEYS = ["off", "offReason", "notice", "noticeKind"]

MESSAGE_KEYS = [
    "id", "inReplyTo", "from", "to", "cc", "subject", "dateTs", "thread",
    "importance",
]


def eml(message_id: str, subject: str, date: str, sender: str = "a@example.com",
        to: str = "employee@example.com") -> bytes:
    """One metadata-only .eml, the shape the folder reader parses."""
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


def _get(booted, path: str, accept: str = ""):
    headers = booted.exchange()
    if accept:
        headers["Accept"] = accept
    return booted.request("GET", path, headers)


def _document(booted, path: str = "/mail"):
    status, headers, body = _get(booted, path, "application/json")
    assert status == 200, path
    assert headers["Content-Type"].startswith("application/json"), path
    return json.loads(body)


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        if server.server.mail is not None:
            server.server.mail.stop_polling()
        server.close()


@pytest.fixture()
def mailbox(tmp_path):
    """A mailbox with one active thread, one old thread, and one old
    thread already marked handled. The watcher's clock is frozen at NOW,
    so the digest and follow-up sets are exact."""
    folder = tmp_path / "mail"
    folder.mkdir()
    (folder / "active.eml").write_bytes(eml(
        "<active@example.com>", "Active thread",
        "Wed, 11 Nov 2026 11:00:00 GMT"))
    (folder / "old.eml").write_bytes(eml(
        "<old@example.com>", "Old thread",
        "Fri, 06 Nov 2026 12:00:00 GMT"))
    (folder / "handled.eml").write_bytes(eml(
        "<handled@example.com>", "Handled thread",
        "Fri, 06 Nov 2026 12:00:00 GMT"))
    return folder


@pytest.fixture()
def watching(booted, mailbox):
    """The real watcher over the tmp mailbox, switched on through the real
    settings, with one thread already marked handled."""
    booted.server.settings.set("mail_folder", str(mailbox))
    booted.server.mail_store.mark_handled("Handled thread")
    booted.server.mail = MailWatch(
        inbox=booted.server.inbox,
        store=booted.server.mail_store,
        adapters=Adapters(
            read_folder=read_eml_folder_reported, clock=lambda: NOW_TS),
        folder_provider=lambda: booted.server.settings.get("mail_folder"),
        self_address="employee@example.com",
    )
    booted.server.settings.set("mail_enabled", True)
    return booted


def test_mail_off_is_the_document_with_its_reason(booted):
    document = _document(booted)
    for key in VIEW_KEYS + PAGE_KEYS:
        assert key in document, f"/mail JSON is missing {key!r}"
    assert document["off"] is True
    assert document["state"] == "off"
    assert document["offReason"].startswith("Mail digest is off.")
    assert document["messages"] == []
    assert document["digest"] == []
    assert document["followUps"] == []
    assert document["handled"] == []


def test_mail_on_without_a_watcher_says_why_it_is_off(booted):
    booted.server.settings.set("mail_enabled", True)
    document = _document(booted)
    assert document["off"] is True
    assert document["state"] == "off"
    assert "not available on this machine" in document["offReason"]


def test_mail_json_read_carries_every_page_section(watching):
    document = _document(watching)
    for key in VIEW_KEYS + PAGE_KEYS:
        assert key in document, f"/mail JSON is missing {key!r}"
    assert document["off"] is False
    assert document["offReason"] == ""
    assert document["state"] == "watching"
    assert document["folder"].endswith("mail")
    assert document["selfDetection"] is True
    assert document["followUpDays"] == 2
    # The digest is the active thread; the follow-up is the old one, and
    # the handled mark keeps its thread out of both.
    assert [row["thread"] for row in document["digest"]] == ["Active thread"]
    assert [row["thread"] for row in document["followUps"]] == ["Old thread"]
    assert document["handled"] == ["Handled thread"]
    # Every message is the header record, under documented names.
    assert len(document["messages"]) == 3
    assert list(document["messages"][0]) == MESSAGE_KEYS
    active = next(m for m in document["messages"] if m["thread"] == "Active thread")
    assert active["subject"] == "Active thread"
    assert active["from"] == "a@example.com"
    assert active["to"] == "employee@example.com"
    assert active["dateTs"] == NOW_TS - 3600


def test_mail_json_read_carries_the_notice(watching):
    document = _document(
        watching, "/mail?notice=Folder%20read%20again&notice_kind=alert")
    assert document["notice"] == "Folder read again"
    assert document["noticeKind"] == "alert"


def test_mail_unconfigured_folder_is_representable(watching):
    watching.server.settings.set("mail_folder", "")
    document = _document(watching)
    assert document["off"] is False
    assert document["state"] == "unconfigured"
    assert document["folder"] is None
    assert document["messages"] == []
    assert document["digest"] == [] and document["followUps"] == []


def test_mail_missing_folder_is_an_honest_error(watching, tmp_path):
    watching.server.settings.set("mail_folder", str(tmp_path / "gone"))
    document = _document(watching)
    assert document["off"] is False
    assert document["state"] == "error"
    assert document["cause"]
    assert document["messages"] == []
    assert document["digest"] == [] and document["followUps"] == []


def test_mail_page_without_the_header_is_the_plain_fallback(watching):
    """037-16: the rendered mail view is gone; no build answers the one plain
    page, and the document keeps the threads the page listed."""
    status, headers, body = _get(watching, "/mail")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    assert "<h1>Mail</h1>" in page
    assert "The interface files are not built in this checkout" in page
    subjects = {message["subject"] for message in _document(watching)["messages"]}
    assert {"Active thread", "Old thread", "Handled thread"} <= subjects


@pytest.mark.parametrize("unparsed", [0, 1, 2, 3])
def test_mail_document_carries_the_unparsed_file_count(unparsed):
    """The count the deleted server page printed is the document's own key
    (037-16); the SPA writes the sentence from it."""
    from nexuusbot.server.app import DashboardHandler

    view = {
        "state": "watching",
        "cause": "",
        "folder": "/Users/alice/Mail",
        "messages": [],
        "unparsedFiles": unparsed,
        "digest": [],
        "followUps": [],
        "selfDetection": True,
        "handled": [],
        "followUpDays": 2,
        "lastSuccessfulReadTs": None,
        "lastSuccessfulFolder": "/Users/alice/Mail",
    }
    document = DashboardHandler._mail_document(
        None, view, off_reason="", notice="", notice_kind="status")
    assert document["unparsedFiles"] == unparsed


def test_mail_surface_answers_the_tab_contract(booted, spa_build):
    """With a build /mail is the SPA shell, a JSON client still gets the
    document, and without the build the server page answers (037-11)."""
    server_harness.assert_tab_contract(
        booted, "/mail",
        ["state", "off", "offReason", "digest", "followUps", "messages",
         "handled", "folder"],
        spa=spa_build, server_marker="<h1>Mail</h1>")


def test_mail_subpaths_and_posts_are_never_the_spa_shell(watching, spa_build):
    """Only /mail itself is the shell: a subpath or a POST keeps the
    server's own answer even while the bundle is installed (037-11)."""
    spa_build.serve()
    status, _h, body = _get(watching, "/mail/anything")
    assert status == 404
    page = body.decode("utf-8").replace("\r\n", "\n")
    assert page != spa_build.shell
    assert '<div id="root">' not in page

    auth = watching.exchange()
    status, _h, body = watching.post_json("/mail/anything", {}, auth)
    assert status == 404
    page = body.decode("utf-8").replace("\r\n", "\n")
    assert page != spa_build.shell
    assert '<div id="root">' not in page

    # The draft route keeps its own JSON answer for an unknown message.
    status, headers, body = watching.post_json(
        "/mail/nothing/draft", {"body": "x"}, auth)
    assert status == 404
    assert headers["Content-Type"].startswith("application/json")
    assert json.loads(body)["error"].startswith("no message")

    # A query still belongs to the tab's own address, so it is the shell.
    status, _h, body = _get(watching, "/mail?notice=Folder+read+again")
    assert status == 200
    assert body.decode("utf-8").replace("\r\n", "\n") == spa_build.shell
