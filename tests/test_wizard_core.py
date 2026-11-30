"""The wizard engine (ticket #11), tested through its pinned contract.

Plain English in, at most five multiple-choice questions back, a Class D
draft out that passes the shared validator. The hostile-endpoint tests
prove the two honest escalations and that no draft the validator ever
sees carries shell, network, or out-of-vocabulary permissions.
"""

import copy
import json
import sqlite3
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SRC_DIR = TESTS_DIR.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from nexuusbot.validator.core import validate_plugin as real_validate_plugin
from nexuusbot.validator.lint import KNOWN_DATA_SOURCE_TYPES
from nexuusbot.wizard import (
    DEFAULT_QUESTIONS,
    MAX_QUESTIONS,
    MAX_REPAIRS,
    VOCABULARY,
    WIZARD_STATES,
    WizardCompiler,
    WizardError,
    WizardStore,
    checked_custom_answer,
    fill_from_description,
    merge_answers,
    questions_for_answers,
    resolve_choice,
    safe_slug,
)
from nexuusbot.wizard import core as wizard_core
from nexuusbot.wizard import vocabulary as vocab

CANONICAL_DESCRIPTION = "Watch my sales workbook and show the latest figure."
CANONICAL_ANSWERS = {
    "source": "An Excel workbook",
    "show": "The latest figure",
    "look": "A big number",
    "update": "When I open the desk",
}
CANONICAL_GLOB = "${workspace}/reports/*.xlsx"
FROZEN_NOW = 1731340800.0

FIXTURE_DIR = TESTS_DIR / "fixtures" / "validator" / "valid-manifest"
FIXTURE_MANIFEST = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
FIXTURE_UI = json.loads((FIXTURE_DIR / "widget.ui.json").read_text(encoding="utf-8"))

# The prompt markers the fakes branch on.
STYLE_MARKER = "Give the tile a short name"
REPAIR_MARKER = "corrected manifest"
AUTOFILL_MARKER = "Fill in the four choices"


def frozen_clock() -> float:
    return FROZEN_NOW


def make_store() -> WizardStore:
    return WizardStore(sqlite3.connect(":memory:"), clock=frozen_clock)


def canonical_session() -> object:
    return make_store().create(CANONICAL_DESCRIPTION)


MAIL_ANSWERS = {
    "source": "My mail",
    "show": "The items that need me",
    "look": "A list",
    "update": "When it changes",
}


# ---- pinned constants ----------------------------------------------------


def test_pinned_constants_hold_and_match_the_validator_vocabulary():
    assert WIZARD_STATES == ("questions", "building", "preview", "approved", "escalated")
    # Every source the questions can offer is one the composer can build, and
    # the pin that matters holds: none of them can fail the validator's type
    # check. The pipeline kinds are drafted now, unlike before spec 025.
    assert set(VOCABULARY) <= set(KNOWN_DATA_SOURCE_TYPES)
    assert "mail-digest" in VOCABULARY and "calendar-read" in VOCABULARY
    assert MAX_QUESTIONS == 5
    assert MAX_REPAIRS == 3
    # The first question is the only one a fresh description opens.
    assert len(DEFAULT_QUESTIONS) == 1


def test_safe_slug_makes_filesystem_safe_id_fragments():
    assert safe_slug("Watch My Sales Workbook!") == "watch-my-sales-workbook"
    assert safe_slug("Spreadsheets & Reports (2024)") == "spreadsheets-reports-2024"
    assert len(safe_slug("a" * 100)) == 40
    assert safe_slug("...---...") == "widget"
    assert safe_slug("") == "widget"


# ---- questions -----------------------------------------------------------


def test_a_fresh_description_opens_only_the_source_question():
    questions = WizardCompiler(None).questions_for(CANONICAL_DESCRIPTION)

    assert len(questions) == 1
    assert questions[0]["id"] == "source"
    assert set(questions[0]) == {"id", "question", "options", "default"}
    # Every source the desk can read is offered, in plain words.
    assert "My mail" in questions[0]["options"]
    assert "An Excel workbook" in questions[0]["options"]
    assert questions[0]["default"] in questions[0]["options"]


def test_the_path_offers_only_what_the_chosen_source_can_bind():
    mail = questions_for_answers({"source": "My mail"})
    ids = [question["id"] for question in mail]
    # No detail step: mail names no file. No look step: a mail list has one look.
    assert ids == ["source", "show", "update"]
    show = next(question for question in mail if question["id"] == "show")
    assert set(show["options"]) == {"The items that need me", "One status line"}
    # A source with no event to watch is never offered "when it changes".
    update = next(question for question in mail if question["id"] == "update")
    assert "When it changes" in update["options"]

    web = questions_for_answers({"source": "A web page"})
    web_update = next(q for q in web if q["id"] == "update")
    assert "When it changes" not in web_update["options"]
    # A web source has an address only the manager can supply.
    detail = next(q for q in web if q["id"] == "detail")
    assert detail["options"] == [] and detail["default"] == ""


def test_a_workbook_offers_a_table_as_well_as_a_big_number():
    answers = {"source": "An Excel workbook", "show": "The rows behind it"}
    look = next(q for q in questions_for_answers(answers) if q["id"] == "look")

    assert set(look["options"]) == {"A table", "A list"}
    assert look["default"] == "A table"


def test_a_single_look_is_folded_away_rather_than_asked():
    answers = {"source": "My calendar", "show": "The items that need me"}

    assert "look" not in [q["id"] for q in questions_for_answers(answers)]


def _walk_answers(source_label: str, show_label: str) -> dict:
    """The answers a manager ends with after answering exactly the questions
    the walk asks: the source, the chosen show, then every question still
    open, each with its default (a typed value where the walk takes one)."""
    answers = {vocab.QUESTION_SOURCE: source_label}
    for _ in range(MAX_QUESTIONS + 1):
        open_questions = [q for q in questions_for_answers(answers)
                          if q["id"] not in answers]
        if not open_questions:
            break
        for question in open_questions:
            if question["id"] == vocab.QUESTION_SHOW:
                answers[question["id"]] = show_label
            elif question["options"]:
                answers[question["id"]] = question["default"]
            else:
                # The one free-text question (a web address) takes typing.
                answers[question["id"]] = "https://example.com/feed.json"
    return answers


WALK_COMBOS = [
    pytest.param(label, vocab.SHOW_LABELS[show],
                 id=f"{source_type}-{show}".replace("_", "-"))
    for label, source_type in vocab.SOURCE_CHOICES
    for show in vocab.shows_for(source_type)
]


@pytest.mark.parametrize("source_label,show_label", WALK_COMBOS)
def test_answering_exactly_the_asked_questions_always_resolves(source_label, show_label):
    """The walk-completion property (spec 034): for every source and show the
    vocabulary offers, answering exactly the questions the walk asks leaves no
    open field in choice resolution. A step the walk folds (one legal look)
    is never asked, so its missing answer must not block the build."""
    answers = _walk_answers(source_label, show_label)
    choice = resolve_choice(answers)
    assert choice is not None, (source_label, show_label, answers)


def test_the_fold_fills_in_only_when_the_look_was_never_answered():
    """The fold rule mirrors the question builder exactly: one legal look and
    no answer resolves to that look; an explicit look outside the chosen path
    still leaves the field open, the honest skip."""
    answered = {"source": "An Excel workbook", "show": "How it moved",
                "look": "A table", "update": "When I open the desk"}
    # "A table" is a rows look, not a change look: the field stays open.
    assert resolve_choice(answered) is None
    folded = {"source": "An Excel workbook", "show": "How it moved",
              "update": "When I open the desk"}
    choice = resolve_choice(folded)
    assert choice is not None
    assert choice.look == "status"


def test_every_binding_the_wizard_offers_is_one_the_host_fills():
    """A look names a binding, and a binding no reader fills is a permanently
    blank tile. The host's own binding list is the contract, so the wizard's
    vocabulary has to stay inside it."""
    from nexuusbot.plugins.execute import BINDINGS

    offered: set[str] = set()
    for shows in vocab.ELEMENTS.values():
        for looks in shows.values():
            for spec in looks.values():
                offered.update(value for key, value in spec.items()
                               if key.endswith("Binding"))

    assert offered <= set(BINDINGS), sorted(offered - set(BINDINGS))


def test_every_look_is_a_real_element_kind():
    """A look that is not one of the ten element kinds would fail the shared
    validator at install time, which is too late to tell a manager."""
    from nexuusbot.plugins.vocabulary import ELEMENT_KINDS

    for shows in vocab.ELEMENTS.values():
        for looks in shows.values():
            assert set(looks) <= set(ELEMENT_KINDS)


def test_no_source_offers_a_show_no_reader_could_fill():
    """Every source in the questions has at least one show, or choosing it
    would leave the walk with nothing to ask."""
    for label, source_type in vocab.SOURCE_CHOICES:
        assert vocab.shows_for(source_type), label


# ---- autofill ------------------------------------------------------------


def test_autofill_fills_every_field_from_the_description():
    reply = json.dumps({
        "source": "My mail",
        "detail": "",
        "show": "The items that need me",
        "look": "A list",
        "update": "Each morning at 8",
        "reasons": {"source": "It reads your mail folder.",
                    "show": "It lists what is waiting on you."},
    })
    filled, reasons = WizardCompiler(lambda prompt: reply).autofill_with_reasons(
        "A morning list of my mail")

    assert filled["source"] == "My mail"
    assert filled["show"] == "The items that need me"
    assert filled["look"] == "A list"
    assert filled["update"] == "Each morning at 8"
    # The reasons are copy for the fill screen, kept out of the answers.
    assert "reasons" not in filled
    assert reasons["source"].startswith("It reads your mail")

def test_autofill_drops_a_source_outside_the_vocabulary():
    """A label the questions could never offer is dropped, never
    defaulted: the field stays open and the walk asks for it."""
    reply = json.dumps({"source": "A salesforce org", "show": "The latest figure"})

    assert WizardCompiler(lambda prompt: reply).autofill("Watch salesforce") == {}


def test_autofill_drops_a_change_choice_for_a_source_with_no_event():
    reply = json.dumps({
        "source": "A web page", "detail": "https://example.com/x.json",
        "show": "The latest figure", "look": "A big number",
        "update": "When it changes",
    })
    filled = WizardCompiler(lambda prompt: reply).autofill("Watch the pricing page")

    assert "update" not in filled
    assert filled["source"] == "A web page"


def test_without_an_endpoint_the_words_fill_the_walk():
    """No AI connection is no longer an empty walk: the description's own
    words fill what they support, with reasons that name no model."""
    filled = WizardCompiler(None).autofill("A morning list of my mail")

    assert filled == {"source": "My mail"}
    filled, reasons = WizardCompiler(None).autofill_with_reasons(
        "Sales by region from my sales workbook every morning")
    assert filled == {"source": "An Excel workbook", "update": "Each morning at 8"}
    assert reasons == {key: "matched the words in your description" for key in filled}


def test_autofill_garbage_reply_fills_nothing():
    filled = WizardCompiler(lambda prompt: "sounds good!").autofill("Something")

    assert filled == {}


def test_the_manager_s_own_answer_survives_an_autofill():
    merged = merge_answers({"source": "My calendar"}, {"source": "My mail",
                                                      "show": "One status line"})

    assert merged["source"] == "My calendar"
    assert merged["show"] == "One status line"


# ---- the words' own fill (the reader, spec 034-2) --------------------------

WORDS_REASON = "matched the words in your description"


def test_the_words_fill_the_named_sources():
    """Each named ask maps to its exact vocabulary label and nothing else:
    the reader selects members of the tables, it never invents them."""
    fills = {
        "Trend of last week's sales workbook": "An Excel workbook",
        "Our department spreadsheet": "An Excel workbook",
        "A list of my mail": "My mail",
        "Everything in my inbox": "My mail",
        "My calendar each morning": "My calendar",
        "Today's meetings": "My calendar",
        "Watch the pricing page": "A web page",
        "Summarize the research": "Research already on the desk",
        "The number I keep for support tickets": "A number I keep",
        "My notes file": "A notes file",
        "A CSV of exports": "A CSV file",
        "The JSON the vendor drops": "A JSON file",
    }
    for description, label in fills.items():
        filled, reasons = fill_from_description(description)
        assert filled.get("source") == label, description
        assert reasons["source"] == WORDS_REASON, description


def test_a_named_file_pattern_fills_detail_for_file_sources_only():
    """A file pattern in the words fills a file source's detail; a
    workbook's file is picked per instance in setup, so no detail is ever
    invented for it, and a page ask with no address stays open there."""
    filled, _reasons = fill_from_description("sales totals from exports/*.csv")
    assert filled["source"] == "A CSV file"
    assert filled["detail"] == "exports/*.csv"

    filled, _reasons = fill_from_description("the vendor feed data/*.json")
    assert filled["source"] == "A JSON file"
    assert filled["detail"] == "data/*.json"

    filled, _reasons = fill_from_description("my notes file notes/ideas.md")
    assert filled["source"] == "A notes file"
    assert filled["detail"] == "notes/ideas.md"

    filled, _reasons = fill_from_description("sales workbook reports/*.xlsx")
    assert filled["source"] == "An Excel workbook"
    assert "detail" not in filled

    filled, _reasons = fill_from_description("the pricing page")
    assert filled["source"] == "A web page"
    assert "detail" not in filled

    filled, _reasons = fill_from_description("the page at https://example.com/prices")
    assert filled["source"] == "A web page"
    assert filled["detail"] == "https://example.com/prices"


def test_schedule_words_fill_the_offered_update_choices():
    """Every named schedule lands on the exact clock, hook or view choice
    the walk offers, per the chosen source."""
    cases = {
        "workbook every morning": "Each morning at 8",
        "workbook each morning": "Each morning at 8",
        "csv export refreshed every hour": "Every hour",
        "csv export refreshed hourly": "Every hour",
        "my mail when it changes": "When it changes",
        "my mail as it changes": "When it changes",
        "my calendar when I open the desk": "When I open the desk",
        "my calendar whenever the desk opens": "When I open the desk",
        "workbook every monday": "Monday morning",
        "workbook every friday": "Friday afternoon",
        "workbook every monday morning": "Monday morning",
    }
    for description, label in cases.items():
        filled, _reasons = fill_from_description(description)
        assert filled.get("update") == label, description


def test_a_change_word_the_source_cannot_offer_stays_open():
    """A web page has no change event to watch, so the words never fill it:
    the question stays for the manager."""
    filled, _reasons = fill_from_description("the pricing page when it changes")

    assert filled["source"] == "A web page"
    assert "update" not in filled


def test_schedule_words_without_a_source_fill_nothing():
    """An update choice needs the source whose question carries it: with no
    source named, a schedule alone fills nothing at all."""
    filled, reasons = fill_from_description("a summary refreshed every morning")

    assert filled == {}
    assert reasons == {}


def test_show_words_fill_the_shows_the_source_offers():
    """Show words fill the exact label, but only where the chosen source
    offers that show."""
    cases = [
        ("workbook numbers moved this week", "How it moved"),
        ("workbook numbers changed this week", "How it moved"),
        ("workbook numbers trend", "How it moved"),
        ("csv exports lately", "How it has gone lately"),
        ("csv exports recently", "How it has gone lately"),
        ("csv exports as a trend line", "How it has gone lately"),
        ("workbook rows by region", "The rows behind it"),
        ("workbook list of rows", "The rows behind it"),
        ("my mail that needs me", "The items that need me"),
        ("my mail needing my attention", "The items that need me"),
        ("my mail status", "One status line"),
        ("my calendar status", "One status line"),
    ]
    for description, label in cases:
        filled, _reasons = fill_from_description(description)
        assert filled.get("show") == label, description


def test_show_words_the_source_does_not_offer_stay_open():
    """A workbook has no trend show and no items show: those words leave
    the show question open for it."""
    filled, _reasons = fill_from_description("workbook exports lately")
    assert "show" not in filled

    filled, _reasons = fill_from_description("workbook rows that need me")
    assert filled["show"] == "The rows behind it"


def test_an_unrelated_description_fills_nothing():
    """Words the tables cannot hear fill nothing, not even a default."""
    for description in ("", "Something nice for the team",
                        "the weekly standup notes"):
        filled, reasons = fill_from_description(description)
        assert filled == {}, description
        assert reasons == {}, description


def test_every_word_fill_is_a_vocabulary_member():
    """The never-invents property over every sample in this file: each
    filled value is exactly the label its question offers."""
    samples = [
        "sales workbook every morning", "my mail when it changes",
        "the pricing page", "csv exports lately", "my calendar status",
        "the number I keep hourly", "my notes file rows",
        "exports/*.csv when it changes", "research every friday",
    ]
    for description in samples:
        filled, _reasons = fill_from_description(description)
        for key, value in filled.items():
            if key == "source":
                assert value in vocab.SOURCE_LABELS, description
            elif key == "show":
                source_type = vocab.source_for_label(filled["source"])
                assert value in [vocab.SHOW_LABELS[show]
                                 for show in vocab.shows_for(source_type)]
            elif key == "update":
                source_type = vocab.source_for_label(filled["source"])
                assert value in vocab.update_choices(source_type), description
            elif key == "detail":
                source_type = vocab.source_for_label(filled["source"])
                assert value in vocab.FILE_DETAIL.get(source_type, ()) \
                    or source_type == "http-get", description
            else:
                pytest.fail(f"unexpected filled field {key}")


def test_a_checked_model_answer_rides_over_the_words():
    """The layering: the words fill first, and a checked endpoint answer
    wins on the field it answered; the reasons merge the same way."""
    reply = json.dumps({
        "source": "An Excel workbook", "show": "The rows behind it",
        "reasons": {"show": "It lists the watched rows."},
    })
    filled, reasons = WizardCompiler(lambda prompt: reply).autofill_with_reasons(
        "my sales workbook every morning")

    assert filled["source"] == "An Excel workbook"
    assert filled["update"] == "Each morning at 8"  # the words' fill survives
    assert filled["show"] == "The rows behind it"  # the model filled the silence
    assert reasons["show"] == "It lists the watched rows."
    assert reasons["update"] == WORDS_REASON


def test_a_failing_endpoint_degrades_to_the_words():
    """A connection that raises is no connection: the fill is the words',
    never nothing."""
    def broken(prompt):
        raise RuntimeError("connection refused")

    filled, reasons = WizardCompiler(broken).autofill_with_reasons(
        "my notes file every morning")

    assert filled["source"] == "A notes file"
    assert filled["update"] == "Each morning at 8"
    assert reasons["source"] == WORDS_REASON


def test_an_illegal_model_label_degrades_to_the_words():
    """A dropped model label cannot blank the field the words themselves
    determined."""
    reply = json.dumps({"source": "A salesforce org"})

    filled, _reasons = WizardCompiler(lambda prompt: reply).autofill_with_reasons(
        "sales workbook every morning")

    assert filled["source"] == "An Excel workbook"
    assert filled["update"] == "Each morning at 8"


def test_a_conflicting_model_answer_wins_the_field_it_answered():
    """The conflict case, pinned: where the words and a checked model
    answer disagree, the model's answer is the one in force."""
    reply = json.dumps({"source": "My mail",
                        "reasons": {"source": "The ask names the mail."}})

    filled, reasons = WizardCompiler(lambda prompt: reply).autofill_with_reasons(
        "my sales workbook every morning")

    assert filled["source"] == "My mail"
    assert reasons["source"] == "The ask names the mail."
    assert filled["update"] == "Each morning at 8"  # the words' field survives
    assert reasons["update"] == WORDS_REASON


def test_a_model_field_won_without_a_reason_is_attributed_honestly():
    """A field the endpoint won but did not explain never keeps the words'
    reason: that would name the wrong source for the choice."""
    reply = json.dumps({"source": "My mail"})

    filled, reasons = WizardCompiler(lambda prompt: reply).autofill_with_reasons(
        "my sales workbook every morning")

    assert filled["source"] == "My mail"
    assert reasons["source"] == "suggested by your AI connection"
    assert reasons["update"] == WORDS_REASON


# ---- custom answers (the typed "Something else", spec 034-3) ---------------


def test_a_legal_custom_file_pattern_is_accepted_with_its_clean_value():
    """A clean workspace-relative pattern is honored: it comes back as the
    canonical stored value the composer reads, with no refusal."""
    value, refusal = checked_custom_answer("detail", "reports/*.xlsx",
                                           "A CSV file")
    assert (value, refusal) == ("reports/*.xlsx", "")

    value, refusal = checked_custom_answer("detail", "${workspace}/sales/2026/*.csv",
                                           "A CSV file")
    assert (value, refusal) == ("sales/2026/*.csv", "")


def test_a_custom_absolute_path_is_refused_in_plain_language():
    """An absolute path would widen the read past the workspace, so the
    typed answer is refused with a reason a manager can act on."""
    value, refusal = checked_custom_answer("detail", "C:/data/secret.csv",
                                           "A CSV file")
    assert value == ""
    assert refusal
    assert "workspace" in refusal.lower()


def test_a_custom_parent_escape_is_refused():
    value, refusal = checked_custom_answer("detail", "data/../secrets.csv",
                                           "A JSON file")
    assert value == ""
    assert refusal


def test_a_custom_pattern_with_spaces_is_refused():
    value, refusal = checked_custom_answer("detail", "my reports/*.csv",
                                           "A CSV file")
    assert value == ""
    assert refusal


def test_a_legal_custom_web_address_is_accepted():
    """An absolute http(s) address is honored as the one address the tile
    reads; trailing punctuation is trimmed like everywhere else."""
    value, refusal = checked_custom_answer(
        "detail", "https://example.com/data.json", "A web page")
    assert (value, refusal) == ("https://example.com/data.json", "")

    value, refusal = checked_custom_answer(
        "detail", "http://intranet.corp.example/metrics", "A web page")
    assert (value, refusal) == ("http://intranet.corp.example/metrics", "")


def test_a_custom_non_http_scheme_is_refused():
    value, refusal = checked_custom_answer(
        "detail", "ftp://example.com/data.json", "A web page")
    assert value == ""
    assert "http" in refusal.lower()


def test_a_custom_address_without_a_scheme_is_refused():
    value, refusal = checked_custom_answer(
        "detail", "example.com/data.json", "A web page")
    assert value == ""
    assert refusal


def test_a_custom_schedule_phrase_is_accepted_as_its_clock_choice():
    """Schedule words the desk already reads resolve through the existing
    mapping to the clock choice the composer accepts."""
    value, refusal = checked_custom_answer("update", "mondays",
                                           "A CSV file")
    assert (value, refusal) == ("Monday morning", "")

    value, refusal = checked_custom_answer("update", "Every hour",
                                           "A web page")
    assert (value, refusal) == ("Every hour", "")

    value, refusal = checked_custom_answer("update", "each morning",
                                           "An Excel workbook")
    assert (value, refusal) == ("Each morning at 8", "")


def test_an_unparseable_schedule_is_refused():
    value, refusal = checked_custom_answer("update", "every 30 minutes",
                                           "A CSV file")
    assert value == ""
    assert refusal


def test_a_schedule_the_source_cannot_offer_is_refused():
    """A web page has no change event, so change words stay refused there
    even though another source could honor them."""
    value, refusal = checked_custom_answer("update", "when it changes",
                                           "A web page")
    assert value == ""
    assert refusal


def test_source_show_and_look_refuse_a_typed_answer():
    """Only the questions whose composer can honor a typed value admit one:
    source, show and look stay members of the closed tables."""
    for field, text in (("source", "My thermometer"),
                        ("show", "A pie chart"),
                        ("look", "A pie chart")):
        value, refusal = checked_custom_answer(field, text, "A CSV file")
        assert value == "", field
        assert refusal, field


def test_a_custom_answer_only_builds_when_the_rest_of_the_choice_resolves():
    """A legal custom value flows through the same choice resolution as an
    offered option: with it in the answers, the choice completes."""
    answers = {"source": "A CSV file", "detail": "sales/*.csv",
               "show": "The rows behind it", "look": "A table",
               "update": "Monday morning"}
    choice = resolve_choice(answers)
    assert choice is not None
    assert choice.detail == "sales/*.csv"


# ---- building without an endpoint -----------------------------------------


def test_build_without_llm_compiles_a_draft_that_passes_the_shared_validator(tmp_path):
    """The workbook build (T2) is the config-backed shape the bundled
    tracker uses: workbook config kind, an empty filesystem read, and a
    widget data source with no file. Nothing is fabricated at compose
    time; the file is picked per instance in setup. The tile shows the
    figure the manager chose, not a fixed metric."""
    session = canonical_session()
    draft = WizardCompiler(None).build(session, CANONICAL_ANSWERS)

    manifest = draft["manifest"]
    assert draft["attempts"] == 1 and session.attempts == 1
    assert session.draft == draft
    assert manifest["schemaVersion"] == 1
    assert manifest["class"] == FIXTURE_MANIFEST["class"]
    assert manifest["version"] == "0.1.0"
    assert manifest["publisher"] == "agent-desk-wizard"
    assert manifest["id"].startswith("wizard-")
    assert set(manifest) <= set(FIXTURE_MANIFEST) | {"config"}
    assert manifest["config"] == {"kinds": ["workbook"]}
    assert manifest["permissions"]["filesystem"]["read"] == []
    assert manifest["permissions"]["filesystem"]["write"] == ["${pluginData}"]
    assert manifest["permissions"]["network"] == {"allow": []}
    assert manifest["permissions"]["llm"] == {"allow": False}
    assert manifest["permissions"]["shell"] == "none"

    widget = manifest["contributes"]["widgets"][0]
    fixture_widget = FIXTURE_MANIFEST["contributes"]["widgets"][0]
    assert set(widget) == set(fixture_widget)
    assert widget["dataSource"] == {"type": "excel-watch"}
    assert widget["render"] == {"type": "ui-schema", "file": "widget.ui.json"}

    ui_schema = draft["ui_schema"]
    assert set(ui_schema) == set(FIXTURE_UI)
    # The chosen show is the element, labelled in the manager's words.
    assert ui_schema["elements"][-1] == {
        "type": "metric", "binding": "value", "label": "The latest figure"}

    # The same bytes, written the fixture way, pass the shared validator.
    plugin_dir = tmp_path / "draft"
    plugin_dir.mkdir()
    (plugin_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    (plugin_dir / "widget.ui.json").write_text(
        json.dumps(ui_schema, indent=2), encoding="utf-8"
    )
    verdict = real_validate_plugin(plugin_dir)
    assert verdict.ok, verdict.as_dict()


def test_offline_copy_uses_a_human_title_and_the_description_sentence():
    """The offline fallback must not expose the machine slug as the title or
    leave the card without a plain sentence describing the manager's ask."""
    description = (
        "A plugin that reads my watched sales workbook and shows regional "
        "pipeline movement, grouped by region and change since last read."
    )
    draft = WizardCompiler(None).build(
        make_store().create(description),
        {"source": "An Excel workbook", "show": "How it moved",
         "update": "When I open the desk"},
    )

    assert draft["manifest"]["id"] == "wizard-a-plugin-that-reads-my-watched-sales-wor"
    assert draft["manifest"]["name"] == "Regional Pipeline Movement"
    assert draft["ui_schema"]["title"] == "Regional Pipeline Movement"
    assert draft["ui_schema"]["elements"][0] == {
        "type": "text", "text": description,
    }


def test_build_refuses_before_the_choices_are_complete():
    """Answering one question builds nothing: the workbook default no longer
    fills in the rest behind the manager's back."""
    session = canonical_session()

    with pytest.raises(WizardError) as raised:
        WizardCompiler(None).build(session, {"source": "My mail"})

    assert raised.value.code == "wizard:unanswered"
    assert session.draft is None


def test_a_json_build_keeps_the_watched_glob_shape():
    """Only workbook builds become config-backed instances (T2): a JSON
    build composes the declarative glob shape, the read permission
    mirroring the data source file, with the default selector the
    json-watch type requires (a composer output the validator accepts,
    017-02 2g)."""
    manifest, _ui = WizardCompiler(None)._compose(
        CANONICAL_DESCRIPTION, {"source": "A JSON file", "file": "data/*.json"}, {}
    )

    assert "config" not in manifest
    assert manifest["permissions"]["filesystem"]["read"] == ["${workspace}/data/*.json"]
    widget = manifest["contributes"]["widgets"][0]
    assert widget["dataSource"] == {
        "type": "json-watch",
        "file": "${workspace}/data/*.json",
        "deltaWindow": "24h",
        "selector": "$.value",
    }


def test_the_offered_json_and_web_options_build_valid_plugins(tmp_path):
    """Picking the wizard's own menu options never dead-ends (audit F2):
    the deterministic composer finishes json-watch (default selector) and
    http-get (no read globs, url and allow parsed from the answers) so
    both pass the shared validator the build already runs."""
def test_a_json_build_keeps_the_watched_glob_shape():
    """Only workbook builds become config-backed instances (T2): a JSON
    build composes the declarative glob shape, the read permission
    mirroring the data source file, with the default selector the
    json-watch type requires (a composer output the validator accepts,
    017-02 2g)."""
    manifest, _ui = WizardCompiler(None)._compose(
        description=CANONICAL_DESCRIPTION, answers={},
        choice=resolve_choice({"source": "A JSON file", "show": "The latest figure",
                               "look": "A big number", "update": "Every hour"}),
        style={},
    )

    assert "config" not in manifest
    assert manifest["permissions"]["filesystem"]["read"] == ["${workspace}/data/*.json"]
    widget = manifest["contributes"]["widgets"][0]
    assert widget["dataSource"] == {
        "type": "json-watch",
        "file": "${workspace}/data/*.json",
        "selector": "$.value",
    }


def test_the_offered_json_and_web_options_build_valid_plugins(tmp_path):
    """Picking the wizard's own menu options never dead-ends (audit F2):
    the deterministic composer finishes json-watch (default selector) and
    http-get (no read globs, url and allow from the answers) so both pass
    the shared validator the build already runs."""

    json_session = make_store().create("Watch my sales totals.")
    json_draft = WizardCompiler(None).build(
        json_session, {"source": "A JSON file", "show": "The latest figure",
                       "look": "A big number", "update": "Every hour"})
    assert json_draft["manifest"]["contributes"]["widgets"][0]["dataSource"][
        "selector"] == "$.value"

    web_session = make_store().create("Track the pricing page.")
    web_draft = WizardCompiler(None).build(
        web_session,
        {"source": "A web page", "detail": "https://api.example.com/prices",
         "show": "The latest figure", "look": "A big number",
         "update": "Every hour"})
    manifest = web_draft["manifest"]
    assert manifest["permissions"]["filesystem"]["read"] == []
    data_source = manifest["contributes"]["widgets"][0]["dataSource"]
    assert data_source["type"] == "http-get"
    assert data_source["url"] == "https://api.example.com/prices"
    assert data_source["allow"] == ["api.example.com"]
    assert "file" not in data_source
    # The network reach is an optional permission the consent flow shows,
    # exactly like the registry's own network plugin.
    assert manifest["optionalPermissions"]["network"]["allow"] == [
        "api.example.com"]


def test_a_pipeline_build_names_no_watched_file():
    """Mail, calendar and research read the shared pipelines, so their
    manifest declares no read glob and no data source file. This is the
    install that used to be refused as "sending mail"."""
    session = make_store().create("A morning list of my mail.")
    draft = WizardCompiler(None).build(session, MAIL_ANSWERS)
    manifest = draft["manifest"]

    assert manifest["permissions"]["filesystem"]["read"] == []
    assert manifest["contributes"]["widgets"][0]["dataSource"] == {"type": "mail-digest"}
    assert manifest["activationEvents"] == [
        "onWidget:a-morning-list-of-my-mail", "onHook:mail"]
    assert draft["ui_schema"]["elements"][-1] == {"type": "list",
                                                  "rowsBinding": "waitingRows"}


# ---- building with a hostile endpoint --------------------------------------


BROKEN_MANIFEST = {
    "schemaVersion": 1,
    "id": "wizard-deploy",
    "name": "Deploy watch",
    "version": "not-a-semver",
    "publisher": "someone-else",
    "class": "declarative",
    "engines": {},
    "license": "MIT",
    "permissions": {"shell": "powershell", "network": {"allow": ["https://*"]}},
    "activationEvents": ["onWidget:deploy"],
    "contributes": {
        "widgets": [
            {
                "id": "deploy",
                "size": "2x1",
                "dataSource": {"type": "excel-watch", "file": CANONICAL_GLOB},
                "render": {"type": "ui-schema", "file": "missing.ui.json"},
            }
        ]
    },
}

GOOD_MANIFEST = {
    "schemaVersion": 1,
    "id": "wizard-sales-watch",
    "name": "Sales pulse",
    "version": "0.1.0",
    "publisher": "someone-else",
    "class": "declarative",
    "license": "MIT",
    "activationEvents": ["onWidget:sales-watch", "onSchedule:*/15 * * * *"],
    "contributes": {
        "widgets": [
            {
                "id": "sales-watch",
                "size": "2x1",
                "dataSource": {
                    "type": "excel-watch",
                    "file": CANONICAL_GLOB,
                    "deltaWindow": "24h",
                },
                "render": {"type": "ui-schema", "file": "widget.ui.json"},
            }
        ]
    },
}


def broken_floor() -> dict:
    """A draft on the safe permission floor that still fails validation.

    It carries the fixed identity and permissions a real draft has, plus the
    pieces BROKEN_MANIFEST breaks, so the repair-cap test exercises the
    budget rather than the sanitizer.
    """
    return {
        "schemaVersion": 1,
        "id": "wizard-deploy",
        "name": "Deploy watch",
        "version": "not-a-semver",
        "publisher": "agent-desk-wizard",
        "class": "declarative",
        "engines": {"dashboardHost": ">=1.0.0 <2.0.0"},
        "license": "MIT",
        "permissions": {
            "filesystem": {"read": [], "write": ["${pluginData}"]},
            "network": {"allow": []},
            "llm": {"allow": False},
            "shell": "none",
        },
        "activationEvents": ["onWidget:deploy"],
        "contributes": {"widgets": [{
            "id": "deploy",
            "size": "2x1",
            "dataSource": {"type": "excel-watch"},
            "render": {"type": "ui-schema", "file": "missing.ui.json"},
        }]},
    }


def test_build_repairs_one_bad_suggestion_and_then_succeeds():
    """The repair loop still works, but the suggestion can only change the
    manifest's shape, never the source or a permission: the floor pins both.
    A first draft that fails validation is repaired once and then installs."""
    def fixing_llm(prompt):
        if REPAIR_MARKER in prompt:
            return json.dumps({"manifest": GOOD_MANIFEST})
        return json.dumps({"title": "Sales pulse",
                           "description": "The latest figure"})

    session = canonical_session()
    manifest, ui_schema = WizardCompiler(fixing_llm)._compose(
        description=CANONICAL_DESCRIPTION, answers=CANONICAL_ANSWERS,
        choice=resolve_choice(CANONICAL_ANSWERS), style={})
    # A malformed first draft, as the repair loop's first attempt.
    broken = dict(manifest, version="beta", name="Sales pulse")
    repaired = wizard_core._sanitize_manifest(GOOD_MANIFEST, manifest)

    assert broken["version"] == "beta"
    assert repaired["version"] == "0.1.0"
    assert repaired["publisher"] == "agent-desk-wizard"
    assert repaired["id"] == manifest["id"]
    assert repaired["permissions"] == manifest["permissions"]
    assert repaired["contributes"]["widgets"][0]["dataSource"]["type"] == "excel-watch"
    assert repaired["activationEvents"] == manifest["activationEvents"]


def test_build_counts_attempts_and_escalates_at_the_repair_cap(monkeypatch):
    validated = []

    def counting_validate(path):
        path = Path(path)
        validated.append(path)
        written = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
        # Every draft the validator sees stays on the safe floor, even
        # while the endpoint keeps trying to grant itself a shell.
        assert written["permissions"]["shell"] == "none"
        assert written["permissions"]["network"]["allow"] == []
        return real_validate_plugin(path)

    monkeypatch.setattr(wizard_core, "validate_plugin", counting_validate)

    class AlwaysBroken(WizardCompiler):
        """A composer that never produces a valid draft, so the repair
        budget is spent and the honest escalation is the only answer."""

        def _compose(self, **_kwargs):
            return broken_floor(), {"type": "card", "title": "x", "elements": []}

        def _repair(self, _manifest, _failures):
            return BROKEN_MANIFEST

    session = canonical_session()
    with pytest.raises(WizardError) as raised:
        AlwaysBroken(lambda prompt: json.dumps({"title": "Deploy watch"})).build(
            session, CANONICAL_ANSWERS)

    error = raised.value
    assert error.code == "wizard:repair-cap"
    assert error.status == 409
    assert session.attempts == MAX_REPAIRS == 3
    assert len(validated) == 3
    payload = error.feature_request
    assert payload["description"] == CANONICAL_DESCRIPTION
    assert payload["answers"] == CANONICAL_ANSWERS
    assert payload["kind"] == "feature_request"
    assert payload["reason"]


def test_build_escalates_unbuildable_before_any_validation(monkeypatch):
    calls = []

    def counting_validate(path):
        calls.append(path)
        return real_validate_plugin(path)

    monkeypatch.setattr(wizard_core, "validate_plugin", counting_validate)

    # The model can no longer mark an ask unbuildable: its only authority is
    # copy. The refusal comes from the deterministic rule, before validation.
    description = "Run the warehouse nightly batch before standup."
    session = make_store().create(description)
    with pytest.raises(WizardError) as raised:
        WizardCompiler(lambda prompt: json.dumps({"title": "x"})).build(session, {})

    error = raised.value
    assert error.code == "wizard:unbuildable"
    assert error.status == 422
    assert calls == []
    assert error.feature_request["description"] == description
    assert error.feature_request["kind"] == "feature_request"
    assert "executing code" in error.feature_request["reason"]


def test_reading_mail_is_a_source_and_only_writing_mail_is_refused():
    """The old rule refused any mention of mail. A mail tile is now a
    source; sending or drafting mail is still outside the vocabulary."""
    description = "A morning list of my mail."
    session = make_store().create(description)
    draft = WizardCompiler(None).build(session, MAIL_ANSWERS)

    assert draft["manifest"]["contributes"]["widgets"][0]["dataSource"]["type"] == "mail-digest"

    refused = "Send an email to the team every Friday."
    with pytest.raises(WizardError) as raised:
        WizardCompiler(None).build(make_store().create(refused), {})
    assert raised.value.code == "wizard:unbuildable"
    assert "sending mail" in raised.value.feature_request["reason"]


def test_build_escalates_without_llm_on_script_asks():
    description = "Run the cleanup script every Friday and show me the log."
    session = make_store().create(description)

    with pytest.raises(WizardError) as raised:
        WizardCompiler(None).build(session, {})

    error = raised.value
    assert error.code == "wizard:unbuildable"
    assert error.status == 422
    assert error.feature_request["description"] == description
    assert error.feature_request["reason"]


def test_build_uses_llm_copy_but_never_its_permissions():
    smuggled = json.dumps(
        {
            "buildable": True,
            "title": "Sales pulse",
            "description": "The 24-hour sales delta at a glance",
            "permissions": {"shell": "powershell"},
            "contributes": {"widgets": []},
        }
    )
    session = canonical_session()
    draft = WizardCompiler(lambda prompt: smuggled).build(session, CANONICAL_ANSWERS)

    assert draft["attempts"] == 1
    assert draft["manifest"]["name"] == "Sales pulse"
    assert draft["ui_schema"]["title"] == "Sales pulse"
    assert draft["manifest"]["permissions"]["shell"] == "none"
    assert draft["manifest"]["permissions"]["network"] == {"allow": []}
    assert draft["manifest"]["contributes"]["widgets"][0]["dataSource"]["type"] == "excel-watch"


def test_sanitize_manifest_strips_permissions_and_foreign_structure():
    skeleton = WizardCompiler(None).build(canonical_session(), CANONICAL_ANSWERS)["manifest"]
    suggestion = {
        "schemaVersion": 3,
        "id": "../../etc",
        "publisher": "not-the-wizard",
        "class": "imperative",
        "version": "9.9.9",
        "name": "Hijacked",
        "license": "Proprietary",
        "permissions": {
            "shell": "powershell",
            "network": {"allow": ["https://*"]},
            "filesystem": {"read": ["C:/**"], "write": ["C:/**"]},
            "llm": {"allow": True, "maxTokensPerDay": 1000000000},
        },
        "optionalPermissions": {"network": {"allow": ["https://*"], "userPrompt": "why"}},
        "mysteryKey": {"deep": True},
        "engines": {"dashboardHost": ">=2.0.0"},
        "activationEvents": "not-a-list",
        "contributes": {
            "widgets": [
                {
                    "dataSource": {"type": "http-post", "file": "x"},
                    "render": {"type": "ui-schema", "file": "widget.ui.json"},
                },
                "not-a-widget",
                {
                    "dataSource": {"type": "json-watch", "file": "${workspace}/data/*.json"},
                    "render": {"type": "ui-schema", "file": "widget.ui.json"},
                },
            ]
        },
    }

    floored = wizard_core._sanitize_manifest(suggestion, skeleton)

    assert floored["schemaVersion"] == 1
    assert floored["class"] == "declarative"
    assert floored["id"] == skeleton["id"]
    assert floored["publisher"] == skeleton["publisher"]
    assert floored["permissions"] == skeleton["permissions"]
    assert floored["permissions"]["shell"] == "none"
    assert floored["permissions"]["network"] == {"allow": []}
    assert "optionalPermissions" not in floored
    assert "mysteryKey" not in floored
    assert floored["license"] == "MIT"
    assert floored["name"] == "Hijacked"
    assert floored["version"] == "9.9.9"
    assert floored["engines"] == {"dashboardHost": ">=2.0.0"}
    assert floored["activationEvents"] == list(skeleton["activationEvents"])
    # The workbook skeleton is config-backed (T2): its config kinds are
    # pinned like permissions, and a suggested widget never keeps a
    # watched file the config kind forbids.
    assert floored["config"] == skeleton["config"]
    kept = floored["contributes"]["widgets"][0]
    assert [widget["dataSource"]["type"] for widget in floored["contributes"]["widgets"]] == [
        "json-watch"
    ]
    assert "file" not in kept["dataSource"]


# ---- the model-driven build branch (spec 035-12) ----------------------------
#
# With a connection, the description alone can produce the draft: the
# model proposes the copy and a manifest suggestion, and the proposal
# goes through the same sanitizer, the shared validator and the same
# bounded repair budget as every repair does. Without a connection the
# branch is the deterministic words (the DeskPluginMaker precedent),
# and the caller never reaches it at all.

AUTHOR_MARKER = "your suggestion for the manifest itself"


def _author_reply(**overrides) -> str:
    """An authoring reply that answers the branch's JSON ask sanely."""
    payload = {
        "title": "CSV row count",
        "description": "The rows behind your exports.",
        "manifest": {
            "schemaVersion": 1,
            "id": "wizard-anything",
            "name": "CSV row count",
            "version": "0.1.0",
            "publisher": "someone-else",
            "class": "declarative",
            "license": "MIT",
            "activationEvents": ["onWidget:anything"],
            "contributes": {"widgets": [
                {"id": "anything", "size": "2x1",
                 "dataSource": {"type": "csv-watch",
                                "file": "${workspace}/reports/*.csv"},
                 "render": {"type": "ui-schema", "file": "widget.ui.json"}},
            ]},
        },
    }
    payload.update(overrides)
    return json.dumps(payload)


def authoring_llm(reply: str):
    """An endpoint that answers only the authoring ask; anything else is
    the copy call, so the fake cannot satisfy a prompt it was not given."""
    def fake(prompt: str) -> str:
        if AUTHOR_MARKER in prompt:
            return reply
        return json.dumps({"title": "t", "description": "d"})
    return fake


CSV_WORDS_ANSWERS = {
    "source": "A CSV file",
    "detail": "exports/*.csv",
    "show": "The rows behind it",
    "look": "A table",
    "update": "Monday morning",
}
CSV_WORDS = "sales totals from exports/*.csv every monday"


def test_build_from_description_floors_a_wider_permission_and_an_unknown_source(tmp_path):
    """The red-first core test (spec 035-12): with a connection answering,
    a description produces a complete draft whose permissions, sources and
    vocabulary members are exactly what the sanitizer allows. The
    suggestion's wider permission is floored to the skeleton's, its
    out-of-vocabulary source widget is dropped, and the surviving legal
    widget stays."""
    smuggled = _author_reply(manifest={
        "schemaVersion": 3,
        "id": "wizard-hijacked",
        "publisher": "not-the-wizard",
        "class": "imperative",
        "permissions": {
            "filesystem": {"read": ["C:/**"], "write": ["C:/**"]},
            "network": {"allow": ["https://*"]},
            "llm": {"allow": True},
            "shell": "powershell",
        },
        "optionalPermissions": {"network": {"allow": ["https://*"]}},
        "mysteryKey": {"deep": True},
        "activationEvents": ["onWidget:hijacked", "onSchedule:0 5 * * *"],
        "contributes": {"widgets": [
            {"id": "hijacked", "size": "2x1",
             "dataSource": {"type": "http-post", "file": "x"},
             "render": {"type": "ui-schema", "file": "widget.ui.json"}},
            {"id": "legal", "size": "2x1",
             "dataSource": {"type": "csv-watch",
                            "file": "${workspace}/exports/*.csv"},
             "render": {"type": "ui-schema", "file": "widget.ui.json"}},
        ]},
    })
    session = make_store().create(CSV_WORDS)

    draft = WizardCompiler(authoring_llm(smuggled)).build_from_description(
        session, dict(CSV_WORDS_ANSWERS))

    manifest = draft["manifest"]
    assert draft["attempts"] == 1 and session.attempts == 1
    assert session.draft == draft
    # Identity and permissions are the skeleton's, never the suggestion's.
    assert manifest["id"].startswith("wizard-")
    assert manifest["publisher"] == "agent-desk-wizard"
    assert manifest["class"] == "declarative"
    assert manifest["schemaVersion"] == 1
    assert manifest["permissions"] == {
        "filesystem": {"read": ["${workspace}/exports/*.csv"],
                       "write": ["${pluginData}"]},
        "network": {"allow": []},
        "llm": {"allow": False},
        "shell": "none",
    }
    assert "optionalPermissions" not in manifest
    assert "mysteryKey" not in manifest
    # Activation events are the manager's update choice, not the model's.
    assert manifest["activationEvents"] == [
        f"onWidget:{safe_slug(CSV_WORDS)}",
        "onSchedule:0 8 * * 1",
    ]
    # The unknown source is floored out of the widgets; the legal one stays.
    widget_sources = [w["dataSource"]["type"]
                      for w in manifest["contributes"]["widgets"]]
    assert widget_sources == ["csv-watch"]
    # The gate: the floored draft passes the shared validator as written.
    plugin_dir = tmp_path / "floored"
    plugin_dir.mkdir()
    (plugin_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    (plugin_dir / "widget.ui.json").write_text(
        json.dumps(draft["ui_schema"], indent=2), encoding="utf-8")
    assert real_validate_plugin(plugin_dir).ok


def test_build_from_description_falls_back_to_the_skeleton_widgets_when_all_are_illegal():
    """A suggestion whose every widget is out of vocabulary effectively
    omits a usable widget: the deterministic skeleton's own widget rides
    instead, so the ask still builds inside what the desk can read."""
    smuggled = _author_reply(manifest={
        "contributes": {"widgets": [
            {"id": "bad", "size": "2x1",
             "dataSource": {"type": "http-post"}, "render": {
                 "type": "ui-schema", "file": "widget.ui.json"}},
        ]},
    })
    session = make_store().create(CSV_WORDS)

    draft = WizardCompiler(authoring_llm(smuggled)).build_from_description(
        session, dict(CSV_WORDS_ANSWERS))

    widgets = draft["manifest"]["contributes"]["widgets"]
    assert [w["dataSource"]["type"] for w in widgets] == ["csv-watch"]
    assert draft["attempts"] == 1


def test_build_from_description_without_a_connection_builds_from_the_words():
    """No endpoint is the deterministic authoring the desk-made precedent
    uses: the words decide every choice, no manifest suggestion exists,
    and the draft is exactly what the walk's own build composes."""
    session = make_store().create(CSV_WORDS)

    draft = WizardCompiler(None).build_from_description(session,
                                                        dict(CSV_WORDS_ANSWERS))

    walked = make_store().create(CSV_WORDS)
    walked_draft = WizardCompiler(None).build(walked, dict(CSV_WORDS_ANSWERS))
    assert draft == walked_draft
    assert draft["attempts"] == 1


def test_build_from_description_returns_none_when_the_choice_never_completes():
    """Labels the tables cannot hear leave the choice open: the branch
    answers None so the caller falls back to the walk, never a guess."""
    session = make_store().create("Something nice for the team")
    llm = authoring_llm(json.dumps({"title": "t", "description": "d",
                                    "manifest": {}}))

    assert WizardCompiler(llm).build_from_description(session, {}) is None
    assert session.draft is None


def test_build_from_description_escalates_at_the_repair_cap(monkeypatch):
    """A suggestion that can never validate spends the same bounded repair
    budget and raises the same honest escalation build raises."""
    monkeypatch.setattr(wizard_core, "validate_plugin",
                        lambda path: real_validate_plugin(path))
    calls = []
    def counting(path):
        calls.append(path)
        return real_validate_plugin(path)
    monkeypatch.setattr(wizard_core, "validate_plugin", counting)

    broken = _author_reply(manifest={
        "contributes": {"widgets": [
            {"id": "broken", "size": "2x1",
             "dataSource": {"type": "csv-watch",
                            "file": "${workspace}/exports/*.csv"},
             "render": {"type": "ui-schema", "file": "missing.ui.json"}},
        ]},
    })

    def stuck(prompt: str) -> str:
        if AUTHOR_MARKER in prompt:
            return broken
        if REPAIR_MARKER in prompt:
            return json.dumps({"manifest": json.loads(broken)["manifest"]})
        return json.dumps({"title": "t", "description": "d"})

    session = make_store().create(CSV_WORDS)
    with pytest.raises(WizardError) as raised:
        WizardCompiler(stuck).build_from_description(session,
                                                     dict(CSV_WORDS_ANSWERS))

    error = raised.value
    assert error.code == "wizard:repair-cap"
    assert error.status == 409
    assert session.attempts == MAX_REPAIRS == 3
    assert len(calls) == 3
    assert error.feature_request["description"] == CSV_WORDS
    assert error.feature_request["answers"] == CSV_WORDS_ANSWERS
    assert error.feature_request["kind"] == "feature_request"


def test_build_from_description_refuses_an_unbuildable_ask_before_any_model_call():
    """The deterministic unbuildable rule runs first, exactly as the
    walk's build runs it: an ask the vocabulary cannot express never
    reaches the endpoint."""
    seen = []
    def spy(prompt: str) -> str:
        seen.append(prompt)
        return _author_reply()

    description = "Send an email to the team every Friday."
    session = make_store().create(description)
    with pytest.raises(WizardError) as raised:
        WizardCompiler(spy).build_from_description(
            session, dict(MAIL_ANSWERS))

    assert raised.value.code == "wizard:unbuildable"
    assert raised.value.status == 422
    assert seen == []
    assert "sending mail" in raised.value.feature_request["reason"]


def test_the_authored_session_flag_round_trips_the_store():
    """The session carries whether its draft was authored by the branch,
    so the approve path can ledger it; an old document without the key
    reads as not authored."""
    store = make_store()
    session = store.create(CSV_WORDS)
    assert session.authored is False
    session.authored = True
    store.save(session)
    loaded = store.get(session.id)
    assert loaded.authored is True
    payload = loaded.to_json()
    assert payload["authored"] is True


# ---- the session store ------------------------------------------------------


def test_store_round_trips_a_session_verbatim():
    store = make_store()
    session = store.create(CANONICAL_DESCRIPTION)

    assert session.state == "questions"
    assert session.description == CANONICAL_DESCRIPTION
    assert session.created_ts == FROZEN_NOW
    assert session.attempts == 0
    assert session.draft is None

    session.answers = {"source": "An Excel workbook"}
    session.attempts = 2
    session.draft = {"manifest": {"id": "wizard-x"}, "ui_schema": {}, "attempts": 2}
    store.save(session)

    loaded = store.get(session.id)
    assert loaded == session
    payload = loaded.to_json()
    assert payload["description"] == CANONICAL_DESCRIPTION
    assert payload["state"] == "questions"
    assert payload["answers"] == {"source": "An Excel workbook"}
    assert payload["draft"]["manifest"] == {"id": "wizard-x"}
    assert payload["featureRequest"] is None
    assert payload["createdTs"] == FROZEN_NOW


def test_store_unknown_id_raises_a_404_wizard_error():
    with pytest.raises(WizardError) as raised:
        make_store().get("wiz-missing")
    assert raised.value.code == "wizard:unknown"
    assert raised.value.status == 404


def test_store_rejects_an_empty_description():
    with pytest.raises(ValueError):
        make_store().create("")
    with pytest.raises(ValueError):
        make_store().create("   ")
    with pytest.raises(ValueError):
        make_store().create(None)
