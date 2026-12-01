"""The inbox action does what its label says (spec 020).

A card whose recommendation meta carries a local href is a link to that
page. It must not be rendered as the accept button: accepting consumes
the card and lands nowhere, while the label promised a page.
"""

import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.inbox.core import KIND_SUGGESTION
from nexuusbot.inbox.store import InboxStore
from nexuusbot.server.inbox_view import card_html, render_inbox_page
from nexuusbot.server.pages import APP_JS, STYLES

NOW = 1763650000.0


def _card(href, label, *, kind=KIND_SUGGESTION, meta=None):
    inbox = InboxStore(
        sqlite3.connect(":memory:", check_same_thread=False), lambda: NOW)
    details = dict(meta or {})
    if href:
        details["recommendation"] = {"href": href}
    return inbox.add(
        kind,
        "A meeting is coming.",
        "Prep the Q3 review",
        action_label=label,
        meta=details,
    )


def test_a_recommendation_with_a_page_renders_a_link():
    markup = card_html(_card("/assistant", "Prep in Assistant"), NOW)
    assert "<a class='btn btn-primary' href='/assistant'>Prep in Assistant</a>" in markup
    assert "data-accept" not in markup


def test_a_card_without_a_page_still_renders_accept():
    markup = card_html(_card(None, "Accept"), NOW)
    assert "data-accept=" in markup
    assert ">Accept</button>" in markup


def test_non_mail_card_has_one_primary_and_no_reply_draft():
    markup = card_html(_card("/agents", "Open Agents"), NOW)
    assert markup.count("btn-primary") == 1
    assert "<details class='card-secondary'>" in markup
    assert ">Dismiss</button>" in markup
    assert ">Snooze</button>" in markup
    assert "Ask for more info" in markup
    assert "Draft a reply" not in markup
    assert "<textarea" not in markup
    assert "class='card-source' href='/agents'>Open source</a>" in markup


def test_mail_card_keeps_reply_draft_and_links_its_message():
    markup = card_html(_card(None, "Handled", kind="mail_follow_up",
                             meta={"messageId": "message-1"}), NOW)
    assert "Draft a reply" in markup
    assert "<textarea" in markup
    assert "class='card-source' href='/mail/message-1'>Open source</a>" in markup


def test_the_card_shows_the_stored_more_info_instruction():
    markup = card_html(
        _card(None, "Accept",
              meta={"instruction": "Which numbers should the reply cite?"}),
        NOW)
    assert "Asked for more info:" in markup
    assert "Which numbers should the reply cite?" in markup


def test_the_more_info_field_is_required():
    markup = card_html(_card(None, "Accept"), NOW)
    field = re.search(r"<input[^>]*name='instruction'[^>]*>", markup)
    assert field is not None
    assert "required" in field.group(0)


def test_card_time_carries_the_epoch_for_browser_local_formatting():
    markup = card_html(_card(None, "Accept"), NOW)
    assert f"data-created-ts='{NOW}'" in markup
    assert "Waiting since " in markup


def test_page_body_count_matches_badge_and_dismissed_clear_is_dangerous():
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), lambda: NOW)
    waiting = inbox.add(KIND_SUGGESTION, "A reason.", "Waiting card")
    dismissed = inbox.add(KIND_SUGGESTION, "A reason.", "Dismissed card")
    inbox.dismiss(dismissed.id)
    page = render_inbox_page([waiting], [dismissed], "test", NOW)
    assert "1 waiting card" in page
    assert '<span class="sh-count">1</span>' in page
    assert "Clear all dismissed" in page
    assert "btn btn-danger" in page


def test_inbox_script_uses_browser_local_time_and_inline_undo_count_sync():
    assert "data-inbox-time" in APP_JS
    assert "at.getHours()" in APP_JS and "at.getMinutes()" in APP_JS
    assert "data-undo-dismiss" in APP_JS
    assert "function syncInboxCount()" in APP_JS
    assert "min-height:44px" in STYLES
    assert ".card-secondary summary" in STYLES


def test_a_mail_send_card_says_it_cannot_be_undone_before_the_accept_button():
    """Accepting a mail draft is the ask-first mail.send action: the card
    must say there is no undo before the owner presses it."""
    markup = card_html(_card(None, "Write to outbox", meta={"mailDraft": {
        "messageId": "<north-1@example.com>",
        "to": "a@example.com",
        "subject": "Re: North contract",
    }, "draft": "The numbers hold."}), NOW)
    assert "This cannot be undone." in markup
    assert markup.index("This cannot be undone.") < markup.index("data-accept=")


def test_an_accept_card_without_a_mail_draft_claims_no_undo_answer():
    markup = card_html(_card(None, "Accept"), NOW)
    assert "cannot be undone" not in markup
