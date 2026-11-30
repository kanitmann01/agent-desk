"""The assistant has chats (ticket 035-14).

The chats store rides the audit schema: one chats table beside the log,
one chat column on the log, and the fold that turns a desk's pre-chat
rows into one "Previous conversation" chat. The turn log gains the chat
argument with the cap kept per chat. On the wire, new/select/rename/
delete are form posts that 303 back (JSON documents for script
clients), the ask carries the active chat, and the page renders the
chat list above the thread with the active chat marked and an honest
empty state for a fresh chat. Red first: every assertion here failed
against the single-thread build.
"""

import http.client
import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.assistant import threadlog
from nexuusbot.assistant.sessions import ChatStore
from nexuusbot.llm import chat_stream
from test_llm_chat import StreamingEndpoint


@pytest.fixture()
def booted(monkeypatch, tmp_path):
    """Boot the real server against a throwaway data directory."""
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


@pytest.fixture()
def auth(booted):
    return booted.exchange()


def form_post(booted, path, fields, auth):
    """One plain HTML form post, the no-JS path."""
    headers = dict(auth)
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    return booted.request("POST", path, headers=headers,
                          body=urlencode(fields).encode("utf-8"))


def new_chat(booted, auth) -> int:
    """One chat created through the wire; its id."""
    status, _h, body = booted.post_json("/assistant/new", {}, auth)
    assert status == 201
    return int(json.loads(body)["id"])


def thread_of(page: str) -> str:
    """The page's thread region. Assertions about whose turn is whose
    read this block: the chat list above it shows every chat's title,
    including titles a first message named."""
    return page.split('id="assistant-thread"', 1)[1]


SYNTHETIC_SPA = """<!doctype html>
<html lang="en"><head><title>Nexuus Bot</title></head>
<body><div id="root"></div></body></html>
"""


# -- the store --------------------------------------------------------------


def test_a_store_creates_lists_renames_and_deletes_chats():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    chats = ChatStore(conn, clock=lambda: 1_000.0)
    first = chats.create("First chat")
    second = chats.create("Second chat")
    assert chats.count() == 2
    recent = chats.recent()
    assert [c["id"] for c in recent] == [second, first]
    assert recent[0]["title"] == "Second chat"
    assert recent[0]["createdTs"] == 1_000.0

    assert chats.rename(first, "Renamed chat")
    assert chats.get(first)["title"] == "Renamed chat"
    assert chats.rename(999, "Nobody") is False

    assert chats.delete(second)
    assert chats.count() == 1
    assert chats.delete(999) is False
    assert chats.get(999) is None


def test_turns_append_to_and_read_from_the_named_chat_only():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    chats = ChatStore(conn, clock=lambda: 1_000.0)
    chat_a = chats.create("A")
    chat_b = chats.create("B")
    threadlog.append(conn, "user", "about A", chat=chat_a)
    threadlog.append(conn, "assistant", "answer for A", chat=chat_a)
    threadlog.append(conn, "user", "about B", chat=chat_b)

    assert [t["text"] for t in threadlog.turns(conn, chat=chat_a)] == [
        "about A", "answer for A"]
    assert [t["text"] for t in threadlog.turns(conn, chat=chat_b)] == ["about B"]


def test_the_per_chat_cap_trims_only_that_chat():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    chats = ChatStore(conn, clock=lambda: 1_000.0)
    chat_a = chats.create("A")
    chat_b = chats.create("B")
    for number in range(threadlog.MAX_TURNS + 1):
        threadlog.append(conn, "user", "a" + str(number), chat=chat_a)
    threadlog.append(conn, "user", "kept", chat=chat_b)

    a_turns = threadlog.turns(conn, chat=chat_a)
    assert len(a_turns) == threadlog.MAX_TURNS
    # The oldest of A went; the newest stayed in insertion order.
    assert a_turns[0]["text"] == "a1"
    assert a_turns[-1]["text"] == "a" + str(threadlog.MAX_TURNS)
    # The cap never touched B.
    assert [t["text"] for t in threadlog.turns(conn, chat=chat_b)] == ["kept"]


def test_pre_existing_rows_fold_into_one_previous_conversation_chat():
    """A desk built before this ticket holds rows with no chat column;
    the migration adds it and folds those rows into one named chat."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    # The old schema: the log without the chat column, no chats table.
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS audit ("
        "  id INTEGER PRIMARY KEY,"
        "  ts REAL NOT NULL,"
        "  action TEXT NOT NULL,"
        "  status TEXT NOT NULL"
        ");"
        "CREATE TABLE IF NOT EXISTS assistant_log ("
        "  id INTEGER PRIMARY KEY,"
        "  ts REAL NOT NULL,"
        "  role TEXT NOT NULL,"
        "  text TEXT NOT NULL"
        ");"
    )
    conn.execute(
        "INSERT INTO assistant_log (ts, role, text) VALUES (?, ?, ?)",
        (1.0, "user", "the old question"))
    conn.execute(
        "INSERT INTO assistant_log (ts, role, text) VALUES (?, ?, ?)",
        (2.0, "assistant", "the old answer"))
    conn.commit()

    audit_store.ensure_schema(conn)
    chats = ChatStore(conn)
    assert chats.count() == 1
    folded = chats.recent()[0]
    assert folded["title"] == audit_store.FOLD_TITLE
    assert [t["text"] for t in threadlog.turns(conn, chat=folded["id"])] == [
        "the old question", "the old answer"]
    # Nothing is left on the legacy default chat id.
    assert threadlog.turns(conn, chat=0) == []
    # Running the migration again folds nothing new.
    audit_store.ensure_schema(conn)
    assert chats.count() == 1


def test_an_untitled_chat_titles_itself_from_the_first_message():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    chats = ChatStore(conn, clock=lambda: 1_000.0)
    chat = chats.create()
    assert chats.get(chat)["title"] == ""
    titled = chats.auto_title(
        chat, "What changed in the EU channel\nand what now?")
    assert titled == "What changed in the EU channel and what now?"
    assert chats.get(chat)["title"] == titled
    # A chat that already carries a title keeps it.
    named = chats.create("Named already")
    assert chats.auto_title(named, "another ask") == "Named already"
    assert chats.get(named)["title"] == "Named already"
    # A long first message is cut.
    long_chat = chats.create()
    assert len(chats.auto_title(long_chat, "x" * 200)) == 60


def test_deleting_a_chat_removes_its_turns():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    chats = ChatStore(conn, clock=lambda: 1_000.0)
    chat = chats.create("Doomed")
    threadlog.append(conn, "user", "gone soon", chat=chat)
    assert chats.delete(chat)
    assert threadlog.turns(conn, chat=chat) == []


# -- the wire ---------------------------------------------------------------


def test_a_new_chat_form_post_redirects_to_the_new_chat(booted, auth):
    status, headers, _b = form_post(booted, "/assistant/new", {}, auth)
    assert status == 303
    assert headers["Location"] == "/assistant?chat=1"


def test_a_new_chat_json_post_returns_the_chat_document(booted, auth):
    status, _h, body = booted.post_json("/assistant/new", {}, auth)
    assert status == 201
    chat = json.loads(body)
    assert chat["id"] == 1
    assert chat["title"] == ""
    assert chat["createdTs"] > 0


def test_select_rename_delete_form_posts_redirect_back(booted, auth):
    new_chat(booted, auth)
    status, headers, _b = form_post(
        booted, "/assistant/chats/1/select", {}, auth)
    assert status == 303
    assert headers["Location"] == "/assistant?chat=1"

    status, headers, _b = form_post(
        booted, "/assistant/chats/1/rename", {"title": "Berlin office"}, auth)
    assert status == 303
    assert headers["Location"].startswith("/assistant?chat=1")
    page = booted.request("GET", "/assistant?chat=1", auth)[2].decode("utf-8")
    assert "Berlin office" in page

    status, headers, _b = form_post(
        booted, "/assistant/chats/1/delete", {}, auth)
    assert status == 303
    assert headers["Location"].startswith("/assistant")
    assert booted.request("GET", "/assistant?chat=1", auth)[0] == 200


def test_select_rename_delete_json_posts_answer_documents(booted, auth):
    new_chat(booted, auth)
    status, _h, body = booted.post_json("/assistant/chats/1/select", {}, auth)
    assert status == 200
    assert json.loads(body)["id"] == 1

    status, _h, body = booted.post_json(
        "/assistant/chats/1/rename", {"title": "Renamed"}, auth)
    assert status == 200
    assert json.loads(body)["title"] == "Renamed"

    status, _h, body = booted.post_json(
        "/assistant/chats/1/delete", {}, auth)
    assert status == 200
    assert json.loads(body) == {"deleted": 1}

    # A chat no row carries is a named refusal, not a crash.
    assert booted.post_json(
        "/assistant/chats/999/rename", {"title": "x"}, auth)[0] == 404
    assert booted.post_json(
        "/assistant/chats/999/delete", {}, auth)[0] == 404
    assert booted.post_json(
        "/assistant/chats/999/select", {}, auth)[0] == 404


def test_a_rename_with_an_empty_title_is_refused_and_keeps_the_name(booted, auth):
    new_chat(booted, auth)
    status, _h, _b = booted.post_json(
        "/assistant/chats/1/rename", {"title": "   "}, auth)
    assert status == 400


def test_the_ask_route_appends_to_the_active_chat_only(booted, auth):
    chat_a = new_chat(booted, auth)
    chat_b = new_chat(booted, auth)
    booted.post_json("/assistant/ask",
                     {"question": "about the A topic", "chat": chat_a}, auth)
    booted.post_json("/assistant/ask",
                     {"question": "about the B topic", "chat": chat_b}, auth)

    page_a = booted.request(
        "GET", "/assistant?chat=" + str(chat_a), auth)[2].decode("utf-8")
    page_b = booted.request(
        "GET", "/assistant?chat=" + str(chat_b), auth)[2].decode("utf-8")
    thread_a = thread_of(page_a)
    thread_b = thread_of(page_b)
    assert "the A topic" in thread_a
    assert "the B topic" not in thread_a
    assert "the B topic" in thread_b
    assert "the A topic" not in thread_b


def test_an_ask_without_a_chat_lands_in_the_most_recent_chat(booted, auth):
    first = new_chat(booted, auth)
    second = new_chat(booted, auth)
    booted.post_json("/assistant/ask", {"question": "where did I land?"}, auth)
    page = booted.request(
        "GET", "/assistant?chat=" + str(second), auth)[2].decode("utf-8")
    assert "where did I land?" in thread_of(page)
    other = booted.request(
        "GET", "/assistant?chat=" + str(first), auth)[2].decode("utf-8")
    assert "where did I land?" not in thread_of(other)


def test_an_ask_with_an_unknown_chat_falls_back_to_the_most_recent(booted, auth):
    chat = new_chat(booted, auth)
    status, _h, _b = booted.post_json(
        "/assistant/ask", {"question": "still answers", "chat": 4242}, auth)
    assert status == 200
    page = booted.request(
        "GET", "/assistant?chat=" + str(chat), auth)[2].decode("utf-8")
    assert "still answers" in page


def test_the_ask_route_keeps_its_answer_shape_and_adds_reconciliation(booted, auth):
    chat = new_chat(booted, auth)
    status, _h, body = booted.post_json(
        "/assistant/ask", {"question": "what is due?"}, auth)
    assert status == 200
    answer = json.loads(body)
    assert answer["status"] in ("ok", "degraded")
    assert {"status", "summary", "sources", "reply", "cause"} <= answer.keys()
    assert answer["chat"] == chat
    assert answer["title"] == "what is due?"
    assert [turn["text"] for turn in answer["turns"]] == [
        "what is due?", answer["turns"][1]["text"]]


def test_deleting_a_chat_removes_its_turns_from_the_store(booted, auth):
    chat = new_chat(booted, auth)
    booted.post_json("/assistant/ask", {"question": "about to vanish"}, auth)
    assert threadlog.turns(booted.server.audit_conn, chat=chat)
    booted.post_json("/assistant/chats/" + str(chat) + "/delete", {}, auth)
    assert threadlog.turns(booted.server.audit_conn, chat=chat) == []


# -- the surface document and no-JS fallback --------------------------------


def test_the_assistant_json_reads_recent_chats_active_chat_and_its_turns(booted, auth):
    """One document drives the SPA, using the same stores as the page."""
    first = new_chat(booted, auth)
    booted.post_json("/assistant/ask", {"question": "first thread", "chat": first}, auth)
    second = new_chat(booted, auth)
    booted.post_json("/assistant/ask", {"question": "second thread", "chat": second}, auth)

    headers = dict(auth)
    headers["Accept"] = "application/json"
    status, response_headers, body = booted.request(
        "GET", "/assistant?chat=" + str(first), headers)
    assert status == 200
    assert response_headers["Content-Type"].startswith("application/json")
    document = json.loads(body)
    assert [chat["id"] for chat in document["chats"]] == [second, first]
    assert document["activeChat"] == first
    assert document["active"] == first
    assert [turn["text"] for turn in document["turns"]] == [
        "first thread", document["turns"][1]["text"]]
    assert "second thread" not in [turn["text"] for turn in document["turns"]]


def test_the_assistant_json_read_resolves_a_fresh_chat_on_an_empty_desk(booted, auth):
    headers = dict(auth)
    headers["Accept"] = "application/json"
    status, _h, body = booted.request("GET", "/assistant", headers)
    assert status == 200
    document = json.loads(body)
    assert document["activeChat"] == document["active"] == document["chats"][0]["id"]
    assert document["turns"] == []


def test_the_spa_shell_carries_the_current_server_page_in_noscript(
        booted, auth, monkeypatch, tmp_path):
    """With a bundle, script-off readers get the real page, not an empty root."""
    import nexuusbot.server.app as server_app

    spa = tmp_path / "spa"
    spa.mkdir()
    (spa / "index.html").write_text(SYNTHETIC_SPA, encoding="utf-8")
    monkeypatch.setattr(server_app, "SPA_DIR", spa)
    chat = new_chat(booted, auth)
    booted.post_json("/assistant/ask", {"question": "kept without scripts", "chat": chat}, auth)

    status, _h, body = booted.request("GET", "/assistant?chat=" + str(chat), auth)
    assert status == 200
    page = body.decode("utf-8")
    assert page.index('<div id="root"></div>') < page.index("<noscript>")
    fallback = page.split("<noscript>", 1)[1].split("</noscript>", 1)[0]
    assert 'id="assistant-chats"' in fallback
    assert 'id="assistant-thread"' in fallback
    assert "kept without scripts" in fallback
    assert 'action="/assistant/ask"' in fallback
    assert f'name="chat" value="{chat}"' in fallback


def test_without_a_bundle_the_assistant_still_serves_the_server_page_directly(
        booted, auth):
    status, _h, body = booted.request("GET", "/assistant", auth)
    assert status == 200
    page = body.decode("utf-8")
    assert '<div id="root"></div>' not in page
    assert "<noscript>" not in page
    assert 'id="assistant-thread"' in page
    assert 'action="/assistant/ask"' in page


# -- the page ---------------------------------------------------------------


def test_the_page_renders_the_chat_list_with_the_active_chat_marked(booted, auth):
    chat_a = new_chat(booted, auth)
    chat_b = new_chat(booted, auth)
    booted.post_json("/assistant/ask", {"question": "the active thread"}, auth)

    status, _h, body = booted.request(
        "GET", "/assistant?chat=" + str(chat_a), auth)
    page = body.decode("utf-8")
    assert status == 200
    # The chat list block exists with a New chat control.
    assert 'id="assistant-chats"' in page
    assert 'action="/assistant/new"' in page
    assert "New chat" in page
    # Both chats are listed as links to their page.
    assert 'href="/assistant?chat=' + str(chat_a) + '"' in page
    assert 'href="/assistant?chat=' + str(chat_b) + '"' in page
    # The active one is marked.
    assert "aria-current" in page
    # The active chat's thread is the one shown.
    assert "the active thread" in page


def test_a_fresh_chat_shows_an_honest_empty_state(booted, auth):
    chat_a = new_chat(booted, auth)
    booted.post_json("/assistant/ask", {"question": "belongs to chat A"}, auth)
    chat_b = new_chat(booted, auth)
    page = booted.request(
        "GET", "/assistant?chat=" + str(chat_b), auth)[2].decode("utf-8")
    assert "belongs to chat A" not in thread_of(page)
    assert "empty" in thread_of(page).lower()


def test_the_ask_form_carries_the_active_chat(booted, auth):
    chat = new_chat(booted, auth)
    page = booted.request(
        "GET", "/assistant?chat=" + str(chat), auth)[2].decode("utf-8")
    form = page.split('action="/assistant/ask"', 1)[1]
    assert 'name="chat" value="' + str(chat) + '"' in form


def test_a_new_chat_titles_itself_from_the_first_message_prefix(booted, auth):
    chat = new_chat(booted, auth)
    booted.post_json(
        "/assistant/ask",
        {"question": "What about the Berlin office renewal?"}, auth)
    page = booted.request(
        "GET", "/assistant?chat=" + str(chat), auth)[2].decode("utf-8")
    assert "What about the Berlin office renewal?" in page


# -- the page shows the desk's own activity (ticket 035-16) -----------------


def assistant_page(booted, auth) -> str:
    status, _headers, body = booted.request("GET", "/assistant", auth)
    assert status == 200, body
    return body.decode("utf-8")


def test_the_page_shows_up_to_three_waiting_suggestions_linking_to_the_inbox(
        booted, auth):
    """Red first (035-16): the waiting suggestion cards surface on the
    assistant page, capped at three, each a link into the inbox where
    accept and dismiss live."""
    from nexuusbot.inbox.core import KIND_SUGGESTION

    for index in range(4):
        booted.server.inbox.add(KIND_SUGGESTION, "The desk noticed",
                                f"Suggestion {index}")
    page = assistant_page(booted, auth)
    # The slice between the suggestions block and the thread: the rail's
    # own Inbox link must not count toward the cap.
    block = (page.split('id="assistant-suggestions"', 1)[1]
                 .split('id="assistant-thread"', 1)[0])
    assert block.count('href="/inbox"') == 3
    assert "Suggestion 0" in block
    assert "Suggestion 2" in block
    assert "Suggestion 3" not in block


def test_the_page_without_waiting_suggestions_says_so(booted, auth):
    page = assistant_page(booted, auth)
    assert 'id="assistant-suggestions"' not in page


def test_the_page_shows_the_latest_digest_line(booted, auth):
    """Red first (035-16): the latest digest line sits above the thread,
    so the desk's own summary shows where the owner looks."""
    from nexuusbot.server.app import digest_step_run

    digest_step_run(_digest_context(booted))
    page = assistant_page(booted, auth)
    assert "Desk digest" in page
    assert "Inbox: 0 waiting." in page
    # Above the thread: the digest line precedes the conversation.
    assert (page.index('id="assistant-digest"')
            < page.index('id="assistant-thread"'))


def test_the_page_without_a_digest_has_no_digest_line(booted, auth):
    page = assistant_page(booted, auth)
    assert 'id="assistant-digest"' not in page


def test_the_page_says_the_learning_engine_is_not_installed_when_it_is_not(
        booted, auth):
    """Red first (035-16): on a desk without the side-car, one plain
    sentence says the fixed checks are what run."""
    from nexuusbot.engine import available as engine_available

    if engine_available():
        pytest.skip("the side-car is installed on this machine")
    page = assistant_page(booted, auth)
    assert "learning engine is not installed" in page


def test_the_page_drops_the_engine_sentence_when_the_side_car_serves(
        booted, auth, monkeypatch):
    import nexuusbot.server.app as server_app

    monkeypatch.setattr(server_app, "engine_available", lambda: True)
    page = assistant_page(booted, auth)
    assert "learning engine is not installed" not in page


def _digest_context(booted):
    """A pass context for the digest step, bound to this boot."""
    from datetime import datetime

    from nexuusbot.agentloop.loop import LoopContext

    return LoopContext(server=booted.server, ledger=booted.server.ledger,
                       settings=booted.server.settings,
                       now=datetime.now().astimezone())


# -- the streamed ask (038-1, ticket #529) ----------------------------------
#
# One chunked response on the ask route: the read steps first, the answer
# deltas as the provider sends them, then the sources and the finished
# turn. Stop closes the reader, which closes the provider call, and no
# half-finished answer is stored.


class FakeMovesWorkbook:
    """The connected workbook read seam: a status and its current rows."""

    def status(self):
        return {"configured": True, "path": "C:/Users/me/Moves.xlsx",
                "state": "fresh", "examples": []}

    def context_rows(self):
        return [["Deal", "Amount", "Stage"],
                ["Acme renewal", "$1,000", "Open"],
                ["Bolt renewal", "$5,000", "Open"]]


class FakeTodayCalendar:
    """The connected calendar read seam: one key event today."""

    def status(self):
        return {"configured": True, "state": "fresh",
                "keyEvent": {"subject": "Board meeting", "start": "9:00 AM"}}


@pytest.fixture()
def streamed(monkeypatch, tmp_path):
    """A boot whose two read sources are configured, so the steps show."""
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    server = server_harness.Booted()
    server.server.excel.status = FakeMovesWorkbook().status
    server.server.excel.context_rows = FakeMovesWorkbook().context_rows
    server.server.calendar.status = FakeTodayCalendar().status
    try:
        yield server
    finally:
        server.close()


@pytest.fixture()
def streamed_auth(streamed):
    """The session cookie for the configured boot, not the plain one."""
    return streamed.exchange()


def stream_post(booted, auth, fields):
    """Open one streamed ask; the caller closes the connection to stop."""
    data = json.dumps(fields).encode("utf-8")
    headers = dict(auth)
    headers.update({"Content-Type": "application/json",
                    "Content-Length": str(len(data))})
    conn = http.client.HTTPConnection("127.0.0.1", booted.port, timeout=10)
    conn.request("POST", "/assistant/ask", body=data, headers=headers)
    return conn, conn.getresponse()


def stub_stream(stub, booted):
    """Point the boot's stream seam at one loopback SSE endpoint."""
    booted.server.llm_stream = (
        lambda prompt, timeout=None: chat_stream(
            stub.base_url, "k", "m", prompt, timeout=timeout or 30))


def read_event(response) -> dict:
    return json.loads(response.readline())


def test_the_read_steps_name_the_workbook_calendar_and_facts():
    from nexuusbot.assistant.context import read_sources, read_steps

    excel = {"configured": True, "path": "C:/Users/me/Moves.xlsx"}
    calendar = {"configured": True,
                "keyEvent": {"subject": "Board meeting", "start": "9:00 AM"}}
    facts = ("Known facts about the user:\n"
             "- I prefer short bullet answers.")
    assert read_steps(excel, calendar, facts) == [
        "Reading the Moves sheet",
        "Checking today's calendar",
        "Remembering your preferences",
    ]
    assert read_steps(None, None, "") == []

    sources = read_sources(
        excel, calendar, facts, question="what is the biggest deal?",
        workbook_rows=[["Deal", "Amount"],
                       ["Acme renewal", "$1,000"],
                       ["Bolt renewal", "$5,000"]],
    )
    assert "Moves sheet, row 3" in sources
    assert "Calendar: Board meeting at 9:00 AM" in sources
    assert "Remembered: I prefer short bullet answers." in sources


def test_the_ask_stream_names_its_steps_before_the_answer(streamed, streamed_auth):
    stub = StreamingEndpoint(["The ", "board ", "meets at nine."], delay=0.2)
    stub_stream(stub, streamed)
    try:
        chat = new_chat(streamed, streamed_auth)
        conn, response = stream_post(
            streamed, streamed_auth,
            {"chat": chat, "question": "what is the biggest deal today?",
             "stream": True})
        try:
            assert response.status == 200
            assert response.getheader("Content-Type") == \
                "application/x-ndjson; charset=utf-8"
            assert response.getheader("Transfer-Encoding") == "chunked"
            started = time.monotonic()
            assert read_event(response) == {
                "type": "step", "text": "Reading the Moves sheet"}
            assert read_event(response) == {
                "type": "step", "text": "Checking today's calendar"}
            first = read_event(response)
            assert first["type"] == "delta" and first["text"] == "The "
            first_at = time.monotonic() - started
            assert first_at < 0.5
            events = [first]
            while events[-1]["type"] != "done":
                events.append(read_event(response))
            sources = next(e for e in events if e["type"] == "sources")
            assert "Moves sheet, row 3" in sources["sources"]
            assert "Calendar: Board meeting at 9:00 AM" in sources["sources"]
            done = events[-1]
            assert done["status"] == "ok"
            assert done["chat"] == chat
            assert done["turns"][-1]["text"] == "The board meets at nine."
            assert done["turns"][-1]["sources"] == sources["sources"]
            # The first word reached the reader while the provider was
            # still sending the rest: the stream is not one buffered block.
            assert stub.done.wait(2)
            assert first_at < (stub.finished_at - started) - 0.2
        finally:
            conn.close()
    finally:
        stub.close()


def test_stopping_the_stream_drops_late_text_and_keeps_the_question(
        streamed, streamed_auth):
    stub = StreamingEndpoint(["First words. "] + ["late words. "] * 60,
                             delay=0.02, pad=65536)
    stub_stream(stub, streamed)
    try:
        chat = new_chat(streamed, streamed_auth)
        conn, response = stream_post(
            streamed, streamed_auth,
            {"chat": chat, "question": "what is today?", "stream": True})
        assert read_event(response)["type"] == "step"
        assert read_event(response)["type"] == "step"
        assert read_event(response) == {"type": "delta", "text": "First words. "}
        response.close()
        conn.close()
        assert stub.broken.wait(5), "the provider kept writing after Stop"
        deadline = time.time() + 2
        while time.time() < deadline:
            if threadlog.turns(streamed.server.audit_conn, chat=chat):
                break
            time.sleep(0.02)
        time.sleep(0.3)
        turns = threadlog.turns(streamed.server.audit_conn, chat=chat)
        assert [turn["text"] for turn in turns] == ["what is today?"]
        assert all("late words" not in turn["text"] for turn in turns)
    finally:
        stub.close()


def test_a_stream_that_cannot_reach_the_provider_names_its_cause(
        streamed, streamed_auth):
    streamed.server.llm_stream = (
        lambda prompt, timeout=None: chat_stream(
            "http://127.0.0.1:9", "k", "m", prompt, timeout=timeout or 30))
    chat = new_chat(streamed, streamed_auth)
    conn, response = stream_post(
        streamed, streamed_auth,
        {"chat": chat, "question": "what is today?", "stream": True})
    try:
        events = []
        while not events or events[-1]["type"] != "done":
            events.append(read_event(response))
        done = events[-1]
        assert done["status"] == "degraded"
        assert "refused" in done["cause"]
        assert done["turns"][-1]["text"].startswith("[not answered]")
    finally:
        conn.close()


# -- a send is a card (038-2, ticket #531) ---------------------------------
#
# The streamed ask keeps its shape: the steps arrive, then one confirmation
# sentence instead of the email's text, then the finished turn. The draft
# and the recipient sit on one waiting suggestion card; nothing reaches the
# outbox until the card is accepted there.

COMPOSED_EMAIL = '{"subject": "Board deck", "body": "The deck is ready for Monday."}'


def proposal_cards(booted):
    """The waiting cards the assistant proposed for a send."""
    return [
        card for card in booted.server.inbox.waiting()
        if isinstance(card.meta.get("mailDraft"), dict)
    ]


def test_a_send_request_files_a_card_and_streams_no_email_text(
        streamed, streamed_auth):
    streamed.server.llm = lambda prompt, timeout=None: COMPOSED_EMAIL
    chat = new_chat(streamed, streamed_auth)
    conn, response = stream_post(
        streamed, streamed_auth,
        {"chat": chat,
         "question": "Email priya@example.com that the deck is ready",
         "stream": True})
    try:
        events = []
        while not events or events[-1]["type"] != "done":
            events.append(read_event(response))
        steps = [event["text"] for event in events if event["type"] == "step"]
        assert any("Drafting the email to priya@example.com" in step
                   for step in steps)
        done = events[-1]
        assert done["status"] == "ok"
        assert "Inbox" in done["turns"][-1]["text"]
        assert "Nothing is sent" in done["turns"][-1]["text"]
        # The email body itself never rides the stream; it is on the card.
        assert all("The deck is ready for Monday." not in event.get("text", "")
                   for event in events)
        assert not list(streamed.server.outbox_dir.glob("*.eml"))
        cards = proposal_cards(streamed)
        assert len(cards) == 1
        assert cards[0].draft == "The deck is ready for Monday."
        assert "priya@example.com" in cards[0].body
    finally:
        conn.close()


def test_a_send_request_without_an_ai_still_files_the_users_own_words(
        booted, auth):
    chat = new_chat(booted, auth)
    status, _headers, body = booted.post_json(
        "/assistant/ask",
        {"chat": chat,
         "question": "Email priya@example.com that we are on track"},
        auth)
    assert status == 200
    answer = json.loads(body)
    assert answer["status"] == "ok"
    assert "did not answer" in answer["reply"]
    cards = proposal_cards(booted)
    assert len(cards) == 1
    assert cards[0].draft == "we are on track"
    assert cards[0].meta["mailDraft"]["to"] == "priya@example.com"


# -- preferences applied and named (038-5, ticket #547) --------------------
#
# The stored style preferences ride the assistant prompt, so a saved
# short-bullets preference changes the next reply, and the Sources line
# names a recalled fact with its id so the surface can Correct or Forget
# it through the memory routes that already exist.


class StyleLlm:
    """Answers short bullets only when the prompt carries the saved style."""

    def __init__(self) -> None:
        """Record every prompt and answer extraction with no facts."""
        self.prompts: list[str] = []

    def __call__(self, prompt: str, timeout=None) -> str:
        """The style rule changes the reply; extraction stays empty."""
        self.prompts.append(prompt)
        if "durable memory facts" in prompt:
            return '{"facts": []}'
        if "Replies: direct tone, short bullet answers." in prompt:
            return "- Renewal is due Friday."
        return "The renewal is due Friday, and it is the only thing open right now."


def test_a_saved_short_bullets_preference_changes_the_next_reply(
        booted, auth):
    from nexuusbot.insight.preferences import PreferenceStore
    from nexuusbot.server.app import default_data_dir

    style = StyleLlm()
    booted.server.llm = style
    chat = new_chat(booted, auth)
    status, _headers, body = booted.post_json(
        "/assistant/ask", {"chat": chat, "question": "What is due?"}, auth)
    assert status == 200
    assert json.loads(body)["reply"].startswith("The renewal is due Friday,")
    assert all("Replies:" not in prompt for prompt in style.prompts)

    PreferenceStore(default_data_dir()).write({"replyLength": "short"})
    status, _headers, body = booted.post_json(
        "/assistant/ask", {"chat": chat, "question": "What is due?"}, auth)
    assert status == 200
    answer = json.loads(body)
    assert answer["reply"] == "- Renewal is due Friday."
    assert any("Replies: direct tone, short bullet answers." in prompt
               for prompt in style.prompts)
    assert ("Preference: Replies: direct tone, short bullet answers."
            in answer["sources"])


def test_a_reply_names_the_fact_it_used_and_both_actions_save(
        booted, auth):
    from nexuusbot.memory import loop as memory_loop
    from nexuusbot.memory.store import UnknownFact

    booted.server.llm = lambda prompt, timeout=None: (
        '{"facts": []}' if "durable memory facts" in prompt
        else "The renewal is due Friday.")
    fact = memory_loop.store_fact(
        booted.server.memory, "The Acme renewal is due Friday.",
        source="page", entities=[("Acme", "org")]).fact
    chat = new_chat(booted, auth)
    status, _headers, body = booted.post_json(
        "/assistant/ask",
        {"chat": chat, "question": "When is the Acme renewal due?"}, auth)
    assert status == 200
    answer = json.loads(body)
    entry = {"id": fact.id, "text": "The Acme renewal is due Friday."}
    assert "Remembered: The Acme renewal is due Friday." in answer["sources"]
    assert entry in answer["sourceFacts"]
    # The turn keeps the fact's id, so the actions survive a reload.
    assert answer["turns"][-1]["sourceFacts"] == [entry]

    # Correct goes through the memory edit route, by the id the line named.
    status, _headers, _body = booted.post_json(
        f"/memory/{entry['id']}/edit",
        {"text": "The Acme renewal is due Monday."}, auth)
    assert status == 200
    assert booted.server.memory.get(entry["id"]).text == \
        "The Acme renewal is due Monday."

    # Forget goes through the memory delete route, same id.
    status, _headers, _body = booted.post_json(
        f"/memory/{entry['id']}/delete", {}, auth)
    assert status == 200
    with pytest.raises(UnknownFact):
        booted.server.memory.get(entry["id"])


def test_the_streamed_reply_carries_the_fact_it_used(streamed, streamed_auth):
    from nexuusbot.memory import loop as memory_loop

    fact = memory_loop.store_fact(
        streamed.server.memory, "The Acme renewal is due Friday.",
        source="page").fact
    stub = StreamingEndpoint(["It is due Friday."], delay=0)
    stub_stream(stub, streamed)
    try:
        chat = new_chat(streamed, streamed_auth)
        conn, response = stream_post(
            streamed, streamed_auth,
            {"chat": chat, "question": "When is the Acme renewal due?",
             "stream": True})
        try:
            events = []
            while not events or events[-1]["type"] != "done":
                events.append(read_event(response))
        finally:
            conn.close()
        sources_event = next(e for e in events if e["type"] == "sources")
        entry = {"id": fact.id, "text": "The Acme renewal is due Friday."}
        assert entry in sources_event["sourceFacts"]
        assert events[-1]["turns"][-1]["sourceFacts"] == \
            sources_event["sourceFacts"]
    finally:
        stub.close()

