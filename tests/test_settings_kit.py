"""The settings kit: the markup vocabulary every sub-tab shares (035-8).

The Settings page and its Activity sub-tab used to hand-write the same
card, bar, table and link-group markup. Pinned here at the kit's own
seam (no server boot): what each helper emits, that the bar marks the
active entry for a no-script reader, and that the settings stylesheet
already styles every class the kit names. The toggle row lives here too,
with its labels and its hints (035-9): one sentence per accepted key,
hovered as the native title, named for a reader by the label's
aria-label, and completeness-pinned against the endpoint's own
acceptance list.
"""

import inspect
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.server import app as server_app
from nexuusbot.server.pages import STYLES
from nexuusbot.settings import CHOICES, TOGGLES
from nexuusbot.server.settings_kit import (
    HINTS,
    SETTINGS_SECTIONS,
    TOGGLE_LABELS,
    settings_bar,
    settings_card,
    settings_links,
    settings_table,
    toggle_row,
)


def test_the_card_is_the_settings_scaffolding_with_its_stamp():
    card = settings_card("record", "Record", "12 ACTIONS", "<p>body</p>")
    assert card.startswith("<section class='card settings-card' id='record'>")
    assert ("<div class='w-head'><h2>Record</h2>"
            "<span class='stamp'>12 ACTIONS</span></div>") in card
    assert card.endswith("<p>body</p>\n</section>")


def test_a_card_without_a_stamp_carries_no_stamp_span():
    card = settings_card("jobs", "What uses your AI", "", "<p>body</p>")
    assert "<span class='stamp'>" not in card
    assert "<div class='w-head'><h2>What uses your AI</h2></div>" in card


def test_the_bar_marks_only_the_active_entry_and_works_without_script():
    bar = settings_bar("/settings/activity")
    assert "data-settings-bar" in bar
    marked = re.findall(r"<a href='([^']+)' aria-current='page'>([^<]+)</a>", bar)
    assert marked == [("/settings/activity", "Activity")]
    assert bar.count("aria-current") == 1
    # Hashes exist only on /settings. From the Activity page they have to
    # name that document, or the other tabs never leave this one.
    assert re.findall(r"<a href='([^']+)'>", bar) == [
        "/settings#ai", "/settings#tools", "/settings#memory",
        "/settings#preferences", "/settings#advanced", "/settings#diagnostics"]
    assert [href for _key, _title, href in SETTINGS_SECTIONS] == [
        "#ai", "#tools", "#memory", "#preferences", "/settings/activity", "#advanced",
        "#diagnostics"]


def test_the_settings_page_bar_names_no_current_entry():
    # The main page shows every section; its script owns aria-current.
    # The markup the sections test pins must stay byte-shaped the same.
    bar = settings_bar()
    assert "aria-current" not in bar
    assert re.findall(r"<a href='([^']+)'>([^<]+)</a>", bar) == [
        ("#ai", "Your AI"), ("#tools", "Your tools"), ("#memory", "Memory"),
        ("#preferences", "Preferences"), ("/settings/activity", "Activity"),
        ("#advanced", "Advanced"), ("#diagnostics", "Diagnostics")]


def test_the_table_is_the_shared_scroller_wrapper():
    table = settings_table(("When", "Kind"), "<tr><td>x</td></tr>")
    assert table == (
        "<div class='table-scroll'><table class='rows'>"
        "<thead><tr><th scope='col'>When</th><th scope='col'>Kind</th></tr></thead>"
        "<tbody><tr><td>x</td></tr></tbody></table></div>")


def test_the_link_group_is_one_div():
    assert settings_links("<a href='/memory'>Memory</a>") == (
        "<div class='settings-links'><a href='/memory'>Memory</a></div>")


def test_the_toggle_row_posts_the_key_and_returns_to_its_section():
    row = toggle_row("mail_enabled", False, section="tools")
    assert row == (
        "<div class='setting-row'>"
        "<span title='Builds the mail digest from the headers of your exported"
        " mail files.' aria-label='Mail digest (headers only). Builds the mail"
        " digest from the headers of your exported mail files.'>"
        "Mail digest (headers only)"
        "<svg class='setting-hint' aria-hidden='true' focusable='false' "
        "viewBox='0 0 24 24' fill='none' stroke='currentColor' "
        "stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
        "<circle cx='12' cy='12' r='9'/>"
        "<path d='M12 10.5v6'/><path d='M12 7.5h.01'/></svg></span>"
        "<form method='post' action='/settings/toggle' class='setting-form'>"
        "<input type='hidden' name='key' value='mail_enabled'>"
        "<input type='hidden' name='return_to' value='/settings#tools'>"
        "<span class='setting-state' aria-hidden='true'>State</span>"
        "<button class='btn btn-secondary' type='submit' data-setting='mail_enabled'"
        " aria-pressed='false' aria-label='Mail digest (headers only): Off'>Off</button>"
        "</form></div>")
    # A named label wins over the registry's own.
    assert "Act on its own" in toggle_row("autonomy", True, label="Act on its own")


def test_a_hinted_row_uses_the_hidden_svg_icon_not_a_bare_i_text_node():
    row = toggle_row("agent_loop_minutes", 60, section="agent")
    assert ("<svg class='setting-hint' aria-hidden='true' focusable='false' "
            "viewBox='0 0 24 24' fill='none' stroke='currentColor' "
            "stroke-width='2'" in row)
    assert "<circle cx='12' cy='12' r='9'/>" in row
    assert "M12 10.5v6" in row
    assert "M12 7.5h.01" in row
    assert not re.search(r">\s*i\s*<", row)
    assert "<span class='setting-hint'" not in row


def test_a_binary_toggle_names_its_visible_state_to_assistive_technology():
    row = toggle_row("mail_enabled", True, section="tools")
    assert "aria-pressed='true'" in row
    assert "aria-label='Mail digest (headers only): On'" in row
    assert "<span class='setting-state' aria-hidden='true'>State</span>" in row
    assert ">On</button>" in row
    assert "method='post' action='/settings/toggle'" in row


def test_a_hinted_row_hovers_and_names_its_sentence_without_script():
    # The choice rows hint like the on/off ones: the cadence row is a
    # plain kit row whose button reads the current interval.
    row = toggle_row("agent_loop_minutes", 60, section="agent")
    assert "<span title='Sets how often the desk runs its own pass; off stops" \
           " the automatic checks.' aria-label='Check every. Sets how often" in row
    assert ("data-setting='agent_loop_minutes' aria-label='Check every: 1 hour'>"
            "1 hour</button>") in row
    assert "aria-pressed" not in row
    assert "value='/settings#agent'" in row


def test_a_row_can_suppress_or_replace_its_hint():
    plain = toggle_row("excel_enabled", True, hint="")
    assert "title=" not in plain
    assert "setting-hint" not in plain
    assert "<span>Sales workbook watching</span>" in plain
    assert ("title='Make up your own mind.'"
            in toggle_row("excel_enabled", True, hint="Make up your own mind."))


def _accepted_keys() -> set:
    """The keys the toggle endpoint accepts, read from its own list."""
    source = inspect.getsource(server_app.DashboardHandler._settings_toggle)
    start = source.index("key not in (")
    block = source[start:source.index("):", start)]
    return set(re.findall(r"['\"]([a-z_]+)['\"]", block))


def test_every_accepted_toggle_key_has_a_label_and_a_hint():
    accepted = _accepted_keys()
    assert accepted, "the acceptance list must be readable where it lives"
    assert set(HINTS) == accepted
    assert accepted <= set(TOGGLE_LABELS)
    # The registry and the endpoint stay the same set: a key on one side
    # and not the other is a toggle that renders unlabelled or a label
    # nothing accepts.
    assert accepted == set(TOGGLES) | set(CHOICES)


def test_hints_are_one_plain_sentence_and_avoid_the_banned_words():
    banned = {"capture", "auto-approve", "endpoint", "widget", "job", "binding",
              "bound", "hermes", "watch", "connector", "bridge", "retain",
              "extraction", "reflect", "observation", "data-source"}
    for key, hint in HINTS.items():
        assert hint.endswith("."), key
        assert hint.count(".") == 1, key
        words = set(re.findall(r"[a-z-]+", hint.lower()))
        assert not words & banned, (key, words & banned)


def test_the_stylesheet_already_styles_every_class_the_kit_names():
    for selector in (".doc .settings-card", ".settings-bar a[aria-current=\"page\"]",
                     ".table-scroll", ".settings-links", ".setting-row",
                     ".setting-hint", ".settings-stack"):
        assert selector in STYLES, selector


def test_the_hint_mark_is_a_quiet_nonselectable_icon():
    """The mark is aria-hidden and carries no title. While it is the hit
    target, hovering it does not show the label's native tooltip."""
    rule = STYLES.split(".setting-hint{", 1)[1].split("}", 1)[0].replace(" ", "")
    for declaration in (
        "display:inline-flex", "align-items:center", "margin-left:8px",
        "color:var(--ink-4)", "width:13px", "height:13px",
        "vertical-align:middle", "user-select:none", "cursor:help",
        "pointer-events:none",
    ):
        assert declaration in rule, declaration
    for property_name in ("border", "background", "padding", "font-size", "font-weight"):
        assert not re.search(rf"(?:^|;){property_name}(?:-|;|:)", rule), property_name


def test_settings_tabs_sidebar_rows_and_buttons_have_44px_targets():
    for selector in (".settings-bar a", ".app:has(.settings-stack) .rail a",
                     ".doc .settings-card .btn"):
        rule = STYLES.split(selector + "{", 1)[1].split("}", 1)[0]
        assert "min-height:44px" in rule, selector
