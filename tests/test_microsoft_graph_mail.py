"""Mail headers from the connected account, in place of the .eml folder.

Recorded /me/messages pages replay through a fake get_json. The
collector must ask for headers only, page with nextLink, and hand back
Messages the existing writer turns into .eml files the watcher already
reads; while the account is connected the watch reads that folder, not
the one in Settings.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_microsoft_oauth import account, sign_in

from nexuusbot.feeder.runner import OutlookFeeder
from nexuusbot.mail.core import read_eml_folder_reported
from nexuusbot.microsoft.graph import NOT_CONNECTED_CAUSE, GraphMailCollector
from nexuusbot.server import app as server_app

FIXTURES = ROOT / "tests" / "fixtures" / "graph"
NOW = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc).timestamp()
SINCE = datetime(2026, 11, 22, 15, 0, tzinfo=timezone.utc)


def recorded():
    pages = [json.loads((FIXTURES / n).read_text(encoding="utf-8"))
             for n in ("messages_page1.json", "messages_page2.json")]
    calls = []

    def get_json(url, headers=None):
        calls.append(url)
        return pages[len(calls) - 1]

    return get_json, calls


def test_the_collector_maps_headers_and_asks_for_no_body():
    get_json, calls = recorded()
    messages = GraphMailCollector(lambda: True, get_json).collect(SINCE, 500)

    first, reply = messages
    assert first.id == "<BYAPR15MB2295@contoso.com>"
    assert first.sender == "Ana Ruiz <ana@northwind.com>"
    assert first.to == "Kanit Mann <kanit@contoso.com>"
    assert first.cc == "deals@contoso.com"
    assert first.importance == "high" and reply.importance == ""
    assert first.date_ts == datetime(2026, 11, 29, 14, 5, tzinfo=timezone.utc).timestamp()
    query = parse_qs(urlsplit(calls[0]).query)
    assert "body" not in query["$select"][0].lower()
    assert query["$filter"] == ["receivedDateTime ge 2026-11-22T15:00:00Z"]
    assert len(calls) == 2  # followed the nextLink


def test_without_an_account_the_collector_says_so():
    assert GraphMailCollector(lambda: False, None).available() == (False, NOT_CONNECTED_CAUSE)


def test_the_feeder_writes_eml_headers_the_watcher_reads(tmp_path):
    get_json, _ = recorded()
    folder = tmp_path / "outlook-mail"
    status = OutlookFeeder([GraphMailCollector(lambda: True, get_json)],
                           folder_provider=lambda: str(folder), status_path=tmp_path / "s.json",
                           clock=lambda: NOW).run_once()
    assert status["collector"] == "microsoft" and status["written"] == 2
    messages, unparsed = read_eml_folder_reported(folder)
    assert unparsed == 0
    assert {m.subject for m in messages} == {"Renewal terms for Northwind",
                                             "RE: Renewal terms for Northwind"}


def test_a_connected_account_takes_over_the_mail_folder(tmp_path):
    from nexuusbot.settings import SettingsStore
    import sqlite3
    import time

    settings = SettingsStore(sqlite3.connect(":memory:"), time.time)
    settings.set("mail_folder", str(tmp_path / "eml"))
    acct, _ = account()
    assert server_app._mail_folder(settings, acct) == str(tmp_path / "eml")
    assert server_app._mail_feeder_for(settings, acct, alerts=False) is None
    sign_in(acct)
    assert server_app._mail_folder(settings, acct) == str(
        server_app.default_data_dir() / server_app.GRAPH_MAIL_FOLDER)
    assert server_app._mail_feeder_for(settings, acct, alerts=False) is not None
