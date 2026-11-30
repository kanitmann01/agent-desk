"""Wizard view tests: the four states, the approval summary, the CSP line.

Pure render tests, no server: each page must read correctly, escape
every dynamic value, and hold the offline line (no inline styles, no
absolute URLs) on its own, the way the strict Content-Security-Policy
needs it.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.server.wizard_view import (  # noqa: E402
    approval_summary,
    preview_lines,
    render_wizard_page,
)

VERSION = "0.1.0-test"

DRAFT = {
    "id": "morning-sales",
    "name": "Morning sales",
    "description": "Shows the sales delta every morning.",
    "permissions": {
        "filesystem": {"read": ["${workspace}/reports/*.xlsx"], "write": []},
        "network": {"allow": []},
        "shell": "none",
    },
}

QUESTIONS_SESSION = {
    "id": "wiz-42",
    "state": "questions",
    "description": "A widget that shows how sales changed overnight.",
    "questions": [
        {
            "question": "Which file should it read?",
            "options": ["The sales workbook", "The calendar file"],
            "default": "The sales workbook",
        },
        {
            "question": "How should the numbers be grouped?",
            "options": ["By region", "By product", "In one total"],
            "default": "By region",
        },
    ],
}


def _preview_session() -> dict:
    return {
        "id": "wiz-9",
        "state": "preview",
        "description": "A widget that shows how sales changed overnight.",
        "draft": DRAFT,
        "ui_schema": {"title": "Overnight sales", "columns": ["region", "delta"]},
        "sample_rows": [
            {"region": "DACH", "delta": "+4.2%"},
            {"region": "Nordics", "delta": "0.0%"},
        ],
    }


def test_questions_state_renders_one_question_per_page():
    """One question at a time (spec 035-11): the walk asks only the first
    choice the session has not answered, with the submit labeled for what
    it does."""
    page = render_wizard_page(QUESTIONS_SESSION, VERSION)
    assert "Which file should it read?" in page
    assert "How should the numbers be grouped?" not in page
    assert page.count('type="radio"') == 2
    # The offered default is pre-selected, so a plain post always carries
    # an answer.
    assert 'value="The sales workbook" checked' in page
    # One plain form, posting to the answer endpoint, with a Next button
    # and the walk's place named.
    assert page.count('action="/wizard/wiz-42/answer"') == 1
    assert 'method="post"' in page
    assert 'name="question" value="0"' in page
    assert page.count("Next</button>") == 1
    assert "Ask</button>" not in page
    assert "Question 1 of 2" in page


def test_the_walk_advances_one_question_at_a_time():
    """After the source is answered the page names the open question:
    the detail form is the only one, at its place in the walk."""
    session = _csv_walk({"source": "A CSV file"})
    page = render_wizard_page(session, VERSION)
    assert "Which file should it read?" in page
    assert "What should this tile watch?" not in page
    detail_index = next(i for i, q in enumerate(session["questions"])
                        if q["id"] == "detail")
    assert f'name="question" value="{detail_index}"' in page
    assert "Question 2 of" in page


def test_an_autofilled_session_names_the_fill_and_shows_the_choices():
    """The walk page for a description-filled session (with or without an
    AI connection): the fill note renders, and the filled choice of the
    open question is the pre-selected radio, changeable in place."""
    session = dict(QUESTIONS_SESSION, autofilled=True,
                   reasons={"detail": "matched the words in your description"})
    page = render_wizard_page(session, VERSION)
    assert "Filled in from your description" in page
    assert 'value="The sales workbook" checked' in page


def test_a_question_without_options_names_its_free_text_input():
    """The no-options fallback input carries the question as its name.

    A screen reader on a degraded session must announce what the field
    asks, never an unnamed text box (spec 017 workstream 8c).
    """
    session = {
        "id": "wiz-7",
        "state": "questions",
        "description": "A widget that watches one number.",
        "questions": [
            {"question": "Which workbook column holds the number?",
             "options": [], "default": ""},
        ],
    }
    page = render_wizard_page(session, VERSION)
    assert '<input type="text" name="answer"' in page
    assert 'aria-label="Which workbook column holds the number?"' in page


def test_describing_state_echoes_the_description_and_keeps_asking():
    session = dict(QUESTIONS_SESSION, state="describing")
    page = render_wizard_page(session, VERSION)
    assert "You asked for" in page
    assert "A widget that shows how sales changed overnight." in page
    assert 'action="/wizard/wiz-42/answer"' in page
    assert "Which file should it read?" in page


def test_describing_with_nothing_yet_offers_the_entry_form():
    page = render_wizard_page({"id": "wiz-1", "state": "describing"}, VERSION)
    assert 'name="description"' in page
    assert 'action="/wizard/wiz-1/answer"' in page


def test_preview_state_shows_rows_summary_and_the_two_actions():
    page = render_wizard_page(_preview_session(), VERSION)
    # The would-be widget, labeled as a preview of sample data.
    assert "Preview, sample data" in page
    assert "DACH | +4.2%" in page
    assert "Nordics | 0.0%" in page
    # The consolidated approval summary block.
    assert "What it does" in page
    assert "Shows the sales delta every morning." in page
    assert "${workspace}/reports/*.xlsx" in page
    assert "Runs no code" in page
    assert "Opens no network connection" in page
    assert "Delete it from the Plugins surface, or delete the app folder." in page
    # Approve posts to approve; escalate posts to escalate.
    assert 'action="/wizard/wiz-9/approve"' in page
    assert 'action="/wizard/wiz-9/escalate"' in page
    assert "Escalate it" in page


def test_preview_what_it_does_uses_the_description_sentence_not_the_widget_id():
    description = (
        "A plugin that reads my watched sales workbook and shows regional "
        "pipeline movement, grouped by region and change since last read."
    )
    session = {
        "id": "wiz-human",
        "state": "preview",
        "description": description,
        "draft": {
            "id": "wizard-a-plugin-that-reads-my-watched-sales-wor",
            "name": "Regional Pipeline Movement",
            "permissions": {
                "filesystem": {"read": [], "write": ["${pluginData}"]},
                "network": {"allow": []},
                "shell": "none",
            },
            "config": {"kinds": ["workbook"]},
        },
        "ui_schema": {"title": "Regional Pipeline Movement", "elements": []},
        "sample_rows": [],
    }

    page = render_wizard_page(session, VERSION)

    assert "What it does" in page
    assert description in page
    assert "Workbook setup is still required" in page
    assert "choose Region as the label column" in page
    assert "previous one" in page
    assert "wizard-a-plugin-that-reads-my-watched-sales-wor" not in page


def test_approved_state_shows_summary_pilot_note_and_dashboard_link():
    session = {
        "id": "wiz-9",
        "state": "approved",
        "draft": DRAFT,
        "installed": {"ok": True, "id": "morning-sales", "version": "0.1.0"},
    }
    page = render_wizard_page(session, VERSION)
    assert "Shows the sales delta every morning." in page
    assert "in pilot mode" in page
    assert "Remove it from the Plugins surface" in page
    assert 'href="/"' in page


def test_approved_state_shows_the_installed_plugin_and_the_setup_step():
    """The finish line (T1): the installed plugin's id and version, the
    pilot badge, and the primary call to action. A config-backed draft
    points at its manage surface, where its setup lives."""
    session = {
        "id": "wiz-9",
        "state": "approved",
        "draft": dict(DRAFT, config={"kinds": ["workbook"]}),
        "installed": {"ok": True, "id": "morning-sales",
                      "version": "0.1.0", "pilot": True},
    }
    page = render_wizard_page(session, VERSION)
    assert '<span class="mono">morning-sales</span>' in page
    assert '<span class="mono">0.1.0</span>' in page
    assert "badge-pilot" in page
    assert 'href="/marketplace/plugin/morning-sales/manage"' in page
    assert "Set up its data" in page


def test_approved_state_without_config_points_at_the_marketplace():
    """A draft without config kinds cannot be set up from its manage
    surface, so the link says what it does: open the plugin in the
    marketplace (T1, honest copy)."""
    session = {
        "id": "wiz-9",
        "state": "approved",
        "draft": DRAFT,
        "installed": {"ok": True, "id": "morning-sales", "version": "0.1.0"},
    }
    page = render_wizard_page(session, VERSION)
    assert "Open in the marketplace" in page
    assert 'href="/marketplace/plugin/morning-sales"' in page
    assert "Set up its data" not in page
    assert "/manage" not in page


def test_escalated_state_shows_dead_end_and_user_words():
    session = {
        "id": "wiz-3",
        "state": "escalated",
        "description": "Email the report to my team every Friday.",
        "cannot": "Sending mail is outside the declarative vocabulary.",
    }
    page = render_wizard_page(session, VERSION)
    assert "Sending mail is outside the declarative vocabulary." in page
    assert "Email the report to my team every Friday." in page
    assert "feature request" in page
    assert 'href="/"' in page


def test_approval_summary_lists_reads_and_never_lines():
    summary = approval_summary(DRAFT)
    assert summary["does"] == "Shows the sales delta every morning."
    assert summary["reads"] == ["${workspace}/reports/*.xlsx"]
    assert "Runs no code" in summary["never"]
    assert "Opens no network connection" in summary["never"]
    assert "Writes no files" in summary["never"]
    assert summary["remove"] == "Delete it from the Plugins surface, or delete the app folder."


def test_approval_summary_names_the_setup_handoff_for_a_workbook_build():
    """A config-backed draft reads no glob at approval time (T2): its
    data is a workbook the user picks per instance in setup, so the
    summary says that instead of naming a path. The never lines are
    untouched: plugin data writes are still not file writes."""
    summary = approval_summary(dict(DRAFT, config={"kinds": ["workbook"]}))
    assert summary["reads"] == ["a workbook you pick in setup"]
    assert summary["never"] == approval_summary(DRAFT)["never"]
    assert summary["does"] == approval_summary(DRAFT)["does"]


def test_approval_summary_never_claims_what_permissions_allow():
    wide = {
        "name": "Wide",
        "permissions": {
            "filesystem": {"read": ["a*.csv"], "write": ["${pluginData}"]},
            "network": {"allow": []},
            "shell": "none",
        },
    }
    summary = approval_summary(wide)
    assert summary["reads"] == ["a*.csv"]
    assert "Writes no files" not in summary["never"]


def test_preview_lines_columns_shape_renders_one_line_per_row():
    lines = preview_lines(
        {"title": "Overnight sales", "columns": ["region", "delta"]},
        [
            {"region": "DACH", "delta": "+4.2%"},
            {"region": "Nordics", "delta": "0.0%"},
        ],
    )
    assert lines == ["Overnight sales", "DACH | +4.2%", "Nordics | 0.0%"]


def test_preview_lines_fields_shape_renders_key_value_lines():
    lines = preview_lines(
        {"title": "Account card", "fields": ["balance", "owner"]},
        [{"balance": 1240, "owner": "Priya"}],
    )
    assert lines == ["Account card", "balance: 1240", "owner: Priya"]


def test_preview_lines_tolerates_missing_pieces():
    assert preview_lines({}, []) == []
    assert preview_lines({"title": "T", "columns": ["a"]}, []) == ["T"]
    assert preview_lines({"title": "T", "fields": ["a"]}, []) == ["T"]


def test_pages_hold_the_csp_line():
    sessions = [
        {"id": "wiz-1", "state": "describing"},
        QUESTIONS_SESSION,
        _preview_session(),
        {"id": "wiz-9", "state": "approved", "draft": DRAFT},
        {"id": "wiz-3", "state": "escalated", "description": "Text."},
    ]
    for session in sessions:
        page = render_wizard_page(session, VERSION)
        assert "style=" not in page, session["state"]
        assert "http://" not in page, session["state"]
        assert "https://" not in page, session["state"]


def test_dynamic_values_are_escaped():
    session = {
        "id": "wiz-x",
        "state": "questions",
        "description": '<script>alert("pwned")</script> show sales',
        "questions": [
            {
                "question": 'Read "Q4" & totals <here>?',
                "options": ['File "a<b>.xlsx"', "Other"],
                "default": 'File "a<b>.xlsx"',
            }
        ],
    }
    page = render_wizard_page(session, VERSION)
    assert "<script>" not in page
    assert "&lt;script&gt;" in page
    assert "Read &quot;Q4&quot; &amp; totals &lt;here&gt;?" in page
    assert "<b>" not in page


# ---- custom answers (the typed "Something else", spec 034-3) ---------------
# The walk renders one question per page (spec 035-11), so each session
# here carries the answers that put the question under test in front.

CSV_WORDS = "Sales totals from my csv exports every morning."


def _csv_walk(answers: dict) -> dict:
    """A csv walk session standing at the first unanswered question, the
    way the server hands one over: the questions are the real ones the
    answers leave open."""
    from nexuusbot.wizard.core import questions_for_answers

    return {
        "id": "wiz-8",
        "state": "questions",
        "description": CSV_WORDS,
        "answers": dict(answers),
        "questions": questions_for_answers(answers),
    }


def _question_at(session: dict, field: str) -> int:
    return next(i for i, q in enumerate(session["questions"])
                if q["id"] == field)


def _with_refusal(session: dict, field: str, reason: str,
                  typed: str = "") -> dict:
    """The session with a refusal recorded on one question, as the server
    leaves it after refusing a typed answer."""
    session["questions"] = [dict(q) for q in session["questions"]]
    target = session["questions"][_question_at(session, field)]
    target["custom_refusal"] = reason
    if typed:
        target["custom_typed"] = typed
    return session


def test_the_detail_question_offers_a_something_else_input():
    """The questions whose composer can honor a typed answer carry the
    "Something else" field beside their choices; source, show and look
    never do, because their answers stay members of the closed tables."""
    page = render_wizard_page(_csv_walk({"source": "A CSV file"}), VERSION)
    assert page.count('name="answer_custom"') == 1
    assert "Something else" in page
    # The typed field never replaces the offered choices: they stay radios.
    assert page.count('type="radio"') == 3
    assert page.count('aria-invalid') == 0


def test_the_update_question_offers_a_something_else_input():
    detail_and_show = {"source": "A CSV file", "detail": "reports/*.csv",
                       "show": "The latest figure"}
    page = render_wizard_page(_csv_walk(detail_and_show), VERSION)
    assert "When should it update?" in page
    assert page.count('name="answer_custom"') == 1
    assert "Something else" in page


def test_the_web_address_question_types_into_the_custom_field():
    """A web source's detail has no options at all: its whole answer is the
    typed custom field, named by the question for screen readers, with the
    full-URL hint as its placeholder."""
    answers = {"source": "A web page"}
    from nexuusbot.wizard.core import questions_for_answers

    session = {
        "id": "wiz-6",
        "state": "questions",
        "description": "A tile that reads a web page.",
        "answers": answers,
        "questions": questions_for_answers(answers),
    }
    page = render_wizard_page(session, VERSION)
    assert page.count('name="answer_custom"') == 1
    assert 'aria-label="Which web address should it read?"' in page
    assert 'placeholder="https://example.com/data.json"' in page
    # The address form offers no radios of its own.
    assert page.count('type="radio"') == 0


def test_a_refused_custom_answer_keeps_the_typed_text_and_marks_the_input():
    """The honest refusal sits beside the typed input it corrects, the
    field is marked invalid for a screen reader, and the typed text stays
    so it can be corrected."""
    session = _csv_walk({"source": "A CSV file"})
    session = _with_refusal(
        session, "detail",
        "A file pattern must sit inside the workspace: relative, no .. and "
        "no spaces, like reports/*.csv.",
        typed="C:/data/secret.csv")
    page = render_wizard_page(session, VERSION)
    assert "must sit inside the workspace" in page
    assert 'value="C:/data/secret.csv"' in page
    assert 'name="answer_custom"' in page
    assert 'aria-invalid="true"' in page
    # Beside the input: the alert renders inside the same form, directly
    # after the field it corrects.
    field_at = page.index('name="answer_custom"')
    alert_at = page.index('role="alert"')
    assert field_at < alert_at < page.index("</form>", field_at)


def test_the_schedule_refusal_lists_its_legal_choices():
    """A refused schedule names the schedules the desk can build, beside
    the field that needs correcting."""
    from nexuusbot.wizard.core import SCHEDULE_REFUSAL

    detail_and_show = {"source": "A CSV file", "detail": "reports/*.csv",
                       "show": "The latest figure"}
    session = _with_refusal(
        _csv_walk(detail_and_show), "update", SCHEDULE_REFUSAL,
        typed="every 30 minutes")
    page = render_wizard_page(session, VERSION)
    assert "Type a refresh schedule the desk can build" in page
    # The refusal carries the legal choices with it.
    assert "Each morning at 8" in page
    assert 'value="every 30 minutes"' in page
    assert 'aria-invalid="true"' in page


def test_refusal_copy_is_escaped():
    detail_and_show = {"source": "A CSV file", "detail": "reports/*.csv",
                       "show": "The latest figure"}
    session = _with_refusal(
        _csv_walk(detail_and_show), "update", '<script>bad()</script>',
        typed='"><script>')
    page = render_wizard_page(session, VERSION)
    assert "<script>" not in page
    assert "&lt;script&gt;" in page

    preview = {
        "id": "wiz-y",
        "state": "preview",
        "draft": {"name": "<b>bold name</b>"},
        "ui_schema": {"title": "<script>bad()</script>", "columns": ["a"]},
        "sample_rows": [{"a": "<img src=x>"}],
    }
    page = render_wizard_page(preview, VERSION)
    assert "<script>" not in page
    assert "&lt;script&gt;bad()&lt;/script&gt;" in page
    assert "<img" not in page
    assert "&lt;img src=x&gt;" in page
    assert "&lt;b&gt;bold name&lt;/b&gt;" in page
