"""The UI polish wave 2 contract: the layout defects the 2026-11-13
screenshot audit measured, pinned so they cannot creep back.

The findings this file pins (each measured in the live browser first):

- inbox cards stacked with 0px between them (card 1 ended at y=600, card
  2 started at y=600);
- the inbox quick-action fields kept their natural widths (162/132/175px
  in a 652px row) with an unstyled native 17px select, and the three
  submit buttons sat on three different baselines (y=501/521/541);
- the wizard's description textarea rendered inline at 162px beside its
  own label text, overlapping it;
- the plugins registry list painted five solid-green Install primaries
  on one surface against the One Voice Rule;
- no breadcrumb existed anywhere, and the rail had no collapse.

These tests read the rendered HTML through the real HTTP seam and the
served stylesheet, the way a browser would.
"""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.server import pages

SHELL_PAGES = [
    ("/inbox", "Inbox"),
    ("/assistant", "Assistant"),
    ("/settings/activity", "Activity"),
    ("/memory", "Memory"),
    ("/mail", "Mail"),
    ("/capabilities", "Capabilities"),
    ("/settings", "Settings"),
    ("/walkthrough/calendar", "Connect Outlook"),
    ("/what-this-touches", "What this app touches"),
]


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


def _get(booted, path):
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", path, headers)
    assert status == 200, (status, path)
    return body.decode("utf-8")


def _stylesheet(booted) -> str:
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", "/static/app.css", headers)
    assert status == 200
    return body.decode("utf-8")


def _app_js(booted) -> str:
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", "/static/app.js", headers)
    assert status == 200
    return body.decode("utf-8")


def _sample_inbox_page(booted) -> str:
    headers = booted.exchange()
    status, _headers, _body = booted.post_json(
        "/settings/toggle", {"key": "sample_data"}, headers)
    assert status == 200, status
    status, _headers, body = booted.request("GET", "/inbox", headers)
    assert status == 200
    return body.decode("utf-8")


# -- The inbox card stack -------------------------------------------------

def test_waiting_inbox_cards_sit_in_a_spaced_stack(booted):
    page = _sample_inbox_page(booted)
    assert "<div class='card-stack'>" in page, "the waiting cards have no stack wrapper"
    stack = page.split("<div class='card-stack'>")[1].split("</div>\n")[0]
    assert "<article" in stack, "no card inside the stack wrapper"


def test_the_stylesheet_spaces_the_card_stack_at_a_grid_step(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.card-stack\{[^}]*\}", css)
    assert rule, "no .card-stack rule in the served stylesheet"
    assert "display:flex" in rule.group(0)
    assert "gap:16px" in rule.group(0), rule.group(0)


# -- The inbox quick-action grid ------------------------------------------

def test_the_stylesheet_lays_the_quick_actions_on_a_shared_grid(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.cardforms\{[^}]*\}", css)
    assert rule, "no .cardforms grid rule"
    assert "display:grid" in rule.group(0), rule.group(0)
    # Equal flexible columns on one shared grid, never the natural-width
    # row the audit measured.
    assert re.search(r"grid-template-columns:[^;}]*1fr", rule.group(0)), rule.group(0)


def test_the_quick_action_forms_stack_in_their_columns(booted):
    css = _stylesheet(booted)
    # Each form is a flex column inside its grid cell, so labels, controls
    # and buttons stack cleanly inside the collapsed More actions area.
    sub = re.search(r"\.cardforms \.cardform\{[^}]*\}", css)
    assert sub, "no .cardforms .cardform rule"
    assert "display:flex" in sub.group(0), sub.group(0)
    assert "flex-direction:column" in sub.group(0), sub.group(0)
    assert "gap:8px" in sub.group(0), sub.group(0)


def test_every_quick_action_control_is_styled_to_the_same_height(booted):
    css = _stylesheet(booted)
    # The select was left unstyled at a native 17px next to a 58px
    # textarea; the control rule must cover all three.
    rule = re.search(r"\.cardform input,\.cardform select,\.cardform textarea\{[^}]*\}", css)
    assert rule, f"the control rule must style input, select and textarea: {rule}"
    assert "min-height:36px" in rule.group(0), rule.group(0)
    width_rule = re.search(r"\.cardforms (input|select|textarea)[^{]*\{[^}]*\}", css)
    assert width_rule and "width:100%" in width_rule.group(0), \
        "the controls must fill their proportional columns"


def test_the_quick_action_buttons_fill_their_columns(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.cardforms \.btn\{[^}]*\}", css)
    assert rule, "no .cardforms .btn rule"
    assert "width:100%" in rule.group(0) and "justify-content:center" in rule.group(0)


def test_the_consent_checkbox_keeps_its_system_size(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.cardforms input\[type=\"checkbox\"\]\{[^}]*\}", css)
    assert rule, "the consent checkbox has no size exemption rule"
    assert "width:18px" in rule.group(0) and "min-height:0" in rule.group(0), rule.group(0)


def test_the_quick_actions_carry_a_grouping_head(booted):
    page = _sample_inbox_page(booted)
    assert "More actions" in page, "the secondary actions have no disclosure head"


# -- The wizard's description field ---------------------------------------

def test_the_wizard_description_is_a_full_width_block(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.answer\{[^}]*\}", css)
    assert rule, "no .answer rule"
    assert "display:flex;flex-direction:column" in rule.group(0), rule.group(0)
    well = re.search(r"\.answer \.well-input\{[^}]*\}", css)
    assert well and "width:100%" in well.group(0), "the wizard textarea must fill its column"


def test_the_wizard_page_keeps_the_answer_form(booted):
    page = _get(booted, "/wizard")
    assert 'class="answer"' in page and 'well-input' in page, page[:400]


# -- The breadcrumb ---------------------------------------------------------

@pytest.mark.parametrize("path,title", SHELL_PAGES)
def test_every_shell_page_carries_a_breadcrumb_naming_the_page(booted, path, title):
    page = _get(booted, path)
    assert '<nav class="crumbs" aria-label="Breadcrumb">' in page, path
    crumbs = page.split('<nav class="crumbs" aria-label="Breadcrumb">')[1].split("</nav>")[0]
    assert '<a href="/">Nexuus Bot</a>' in crumbs, (path, crumbs[:200])
    assert f'<span aria-current="page">{title}</span>' in crumbs, (path, crumbs[:200])


def test_the_breadcrumb_reads_as_a_quiet_utility_line(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.crumbs\{[^}]*\}", css)
    assert rule, "no .crumbs rule in the served stylesheet"
    assert "font-size:12px" in rule.group(0), rule.group(0)


# -- The rail collapse --------------------------------------------------------

def test_the_rail_carries_a_collapse_control(booted):
    page = _get(booted, "/inbox")
    assert 'class="rail-toggle"' in page, page[:400]
    toggle = page.split('class="rail-toggle"')[1].split("</button>")[0]
    # The rail starts expanded, and the button expands the nav, so the
    # initial state is expanded: aria-expanded true.
    assert 'aria-expanded="true"' in toggle, toggle[:200]
    assert "aria-label" in toggle, toggle[:200]


def _assert_rail_names_its_waiting_count(page: str, rail: str) -> None:
    """The Inbox link's accessible name states the count the page renders.

    The sample desk grows cards with the calendar, so the count is read
    from the same render rather than pinned to today's set.
    """
    line = re.search(r"data-inbox-count[^>]*>(\d+) waiting", page)
    assert line, "the inbox page lost its waiting count line"
    count = int(line.group(1))
    anchor = re.search(r'<a href="/inbox"[^>]*>', rail).group(0)
    expected = f'aria-label="Inbox, {count} waiting"' if count else 'aria-label="Inbox"'
    assert expected in anchor, "the inbox link lost its count name"


def test_every_rail_link_keeps_its_accessible_name(booted):
    page = _sample_inbox_page(booted)
    rail = page.split('<nav class="rail"')[1].split("</nav>")[0]
    anchors = re.findall(r'<a href="([^"]+)"', rail)
    # Dashboard, inbox, assistant, memory, mail, marketplace, settings:
    # the daily surfaces. Activity and capabilities live under
    # Settings and no longer carry a rail entry.
    assert len(anchors) >= 7, anchors
    # Collapse hides the visible labels, so each anchor must name
    # itself; the Inbox link also names its waiting count.
    for href in anchors:
        anchor = re.search(rf'<a href="{re.escape(href)}"[^>]*>', rail).group(0)
        assert 'aria-label="' in anchor, (href, anchor)
    _assert_rail_names_its_waiting_count(page, rail)


@pytest.mark.parametrize("count", [0, 1, 6, 12])
def test_the_rail_name_check_holds_at_any_waiting_count(count):
    """The same check with a different waiting count still passes, so it
    is not pinned to the number the sample desk renders today."""
    page = f"<p data-inbox-count role='status'>{count} waiting cards</p>"
    _assert_rail_names_its_waiting_count(page, pages._rail("/inbox", count))


def test_the_collapse_state_persists_through_the_app_script(booted):
    js = _app_js(booted)
    assert "agentdesk.railCollapsed" in js, "the rail state has no persistence key"
    assert "rail-collapsed" in js, "the script never applies the collapsed class"
    # The button expands the nav: expanded rail announces expanded.
    assert "collapsed ? 'false' : 'true'" in js, js[-600:]


def test_the_stylesheet_collapses_the_rail_to_its_icons(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.app\.rail-collapsed\{[^}]*\}", css)
    assert rule, "no collapsed-rail rule"
    assert "grid-template-columns:68px 1fr" in rule.group(0), rule.group(0)
    # Collapsed, the entries show their stroke icons only: the text hides,
    # the count badge stays, and the icon stays inside the narrow column.
    hide = re.search(r"\.rail-collapsed \.rail a [^{]*\{[^}]*\}", css) \
        or re.search(r"\.rail-collapsed \.rail a\{[^}]*\}", css)
    assert hide, "no collapsed-entry rule"
    assert ".sh-rail-icon{display:none;width:16px;height:16px;flex:none}" in css
    assert ".rail-collapsed .rail .sh-rail-icon{display:block}" in css
    assert ".rail-toggle svg{transition:transform var(--dur) ease}" in css
    assert ".rail-collapsed .rail-toggle svg{transform:rotate(180deg)}" in css


def _media_block(css: str, query: str) -> str:
    """One balanced @media block, so the test reads exactly what ships."""
    marker = f"@media {query}{{"
    start = css.find(marker)
    if start == -1:
        return ""
    depth = 0
    for i in range(start + len(marker) - 1, len(css)):
        if css[i] == "{":
            depth += 1
        elif css[i] == "}":
            depth -= 1
            if depth == 0:
                return css[start:i + 1]
    return ""


def test_the_collapse_control_leaves_the_narrow_strip_alone(booted):
    css = _stylesheet(booted)
    narrow = _media_block(css, "(max-width:980px)")
    assert narrow, "no narrow-width media block"
    assert ".rail-toggle{display:none}" in narrow, narrow[:400]
    # The collapsed rules live in a wide-rail guard: a state set at a
    # wide width must not leak into the strip that has no toggle.
    wide = _media_block(css, "(min-width:981px)")
    assert wide, "no wide-rail guard block"
    assert ".app.rail-collapsed" in wide, "the collapsed rules are not scoped to the wide rail"
    assert ".rail-collapsed .rail .sh-rail-label{display:none}" in wide


# -- Contrast and the footer column ---------------------------------------

def test_the_footer_and_table_heads_read_in_ink3_not_faint(booted):
    css = _stylesheet(booted)
    foot = re.search(r"\.page-foot\{[^}]*\}", css)
    assert foot and "color:var(--ink-3)" in foot.group(0), foot.group(0) if foot else "missing"
    th = re.search(r"table\.rows th\{[^}]*\}", css)
    assert th and "color:var(--ink-3)" in th.group(0), th.group(0) if th else "missing"


def test_the_footer_lives_in_the_page_column(booted):
    page = _get(booted, "/inbox")
    # The footer follows the content inside the .doc column, so its
    # hairline matches the text column instead of spanning main.
    doc = page.split('<div class="doc">')[1]
    assert '<footer class="page-foot">' in doc, "the footer sits outside the content column"


# -- Plugin entry cards ----------------------------------------------------
# The plugins page rendered its entries as bare text: `article.card` had
# no rule in the served stylesheet at all (transparent background, no
# shadow). The registry origin line sat as loud mono over the list.

def test_entry_cards_get_real_chrome(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.doc \.card\{[^}]*\}", css)
    assert rule, "no .doc .card rule: the plugin entries render bare"
    assert "background:var(--surface)" in rule.group(0), rule.group(0)
    assert "box-shadow:var(--shadow-card)" in rule.group(0), rule.group(0)
    assert "border-radius:var(--r-card)" in rule.group(0), rule.group(0)


def test_entry_cards_read_as_one_rhythm_block(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.doc \.card\{[^}]*\}", css)
    assert rule and "display:flex;flex-direction:column;gap:12px" in rule.group(0), \
        rule.group(0) if rule else "missing"
    p = re.search(r"\.doc \.card p\{[^}]*\}", css)
    assert p and "margin:0" in p.group(0), "paragraph margins double the card gap"
    title = re.search(r"\.doc \.card h3\{[^}]*\}", css)
    assert title and "font-size:16px" in title.group(0), title.group(0) if title else "missing"


def test_the_registry_origin_line_reads_quiet(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.reg-origin\{[^}]*\}", css)
    assert rule, "no .reg-origin rule"
    assert "font-size:12px" in rule.group(0) and "color:var(--ink-3)" in rule.group(0)


def test_widget_paragraphs_do_not_double_the_card_gap(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.doc \.widget p\{[^}]*\}", css)
    assert rule and "margin:0" in rule.group(0), \
        "paragraph margins stack on the widget gap (20px/28px rhythm measured)"
    form = re.search(r"\.doc \.widget \.cardform\{[^}]*\}", css)
    assert form and "margin:0" in form.group(0), form.group(0) if form else "missing"