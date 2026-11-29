"""The settings kit: the markup vocabulary every sub-tab shares (035-8).

The Settings page and its Activity sub-tab used to hand-write the same
card, bar, table and link-group markup. Pinned here at the kit's own
seam (no server boot): what each helper emits, that the bar marks the
active entry for a no-script reader, and that the settings stylesheet
already styles every class the kit names. The toggle row lives here too,
so the tooltip ticket has one home.
"""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.server.pages import STYLES
from nexuusbot.server.settings_kit import (
    SETTINGS_SECTIONS,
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
    assert [href for _key, _title, href in SETTINGS_SECTIONS] == [
        "#ai", "#tools", "#memory", "#preferences", "/settings/activity", "#advanced"]


def test_the_settings_page_bar_names_no_current_entry():
    # The main page shows every section; its script owns aria-current.
    # The markup the sections test pins must stay byte-shaped the same.
    bar = settings_bar()
    assert "aria-current" not in bar
    assert re.findall(r"<a href='([^']+)'>([^<]+)</a>", bar) == [
        ("#ai", "Your AI"), ("#tools", "Your tools"), ("#memory", "Memory"),
        ("#preferences", "Preferences"), ("/settings/activity", "Activity"),
        ("#advanced", "Advanced")]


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
        "<div class='setting-row'><span>Mail digest (headers only)</span>"
        "<form method='post' action='/settings/toggle' class='setting-form'>"
        "<input type='hidden' name='key' value='mail_enabled'>"
        "<input type='hidden' name='return_to' value='/settings#tools'>"
        "<button class='btn btn-secondary' type='submit' data-setting='mail_enabled'>Off</button>"
        "</form></div>")
    # A named label wins over the registry's own.
    assert "Act on its own" in toggle_row("autonomy", True, label="Act on its own")


def test_the_stylesheet_already_styles_every_class_the_kit_names():
    for selector in (".doc .settings-card", ".settings-bar a[aria-current=\"page\"]",
                     ".table-scroll", ".settings-links", ".setting-row",
                     ".settings-stack"):
        assert selector in STYLES, selector
