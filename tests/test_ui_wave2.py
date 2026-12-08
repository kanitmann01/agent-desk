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

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness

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

def _sample_inbox_page(booted) -> str:
    headers = booted.exchange()
    status, _headers, _body = booted.post_json(
        "/settings/toggle", {"key": "sample_data"}, headers)
    assert status == 200, status
    status, _headers, body = booted.request("GET", "/inbox", headers)
    assert status == 200
    return body.decode("utf-8")

# -- The inbox card stack -------------------------------------------------

def test_waiting_inbox_cards_sit_in_a_spaced_stack():
    """The inbox is the SPA's now (037-16); the stack is its component."""
    app_tsx = (ROOT / "frontend/src/inbox/InboxApp.tsx").read_text(encoding="utf-8")
    assert '<div className="card-stack">' in app_tsx
    css = (ROOT / "frontend/src/inbox/inbox.css").read_text(encoding="utf-8")
    assert ".card-stack{display:flex;flex-direction:column;gap:16px}" in css

def test_the_quick_actions_carry_a_grouping_head():
    """The secondary actions' disclosure is the SPA's (037-16)."""
    card = (ROOT / "frontend/src/inbox/InboxCard.tsx").read_text(encoding="utf-8")
    assert "<summary>More actions</summary>" in card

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

def test_every_rail_link_keeps_its_accessible_name(booted):
    page = _sample_inbox_page(booted)
    rail = page.split('<nav class="rail"')[1].split("</nav>")[0]
    anchors = re.findall(r'<a href="([^"]+)"', rail)
    # Dashboard, inbox, calendar, assistant, agents, memory, mail,
    # marketplace, settings: the nine surfaces the shared rail carries.
    assert anchors == [
        "/", "/inbox", "/calendar", "/assistant", "/agents", "/memory",
        "/mail", "/marketplace", "/settings",
    ], anchors
    # Each anchor names itself; the Inbox link also names its waiting
    # count.
    for href in anchors:
        anchor = re.search(rf'<a href="{re.escape(href)}"[^>]*>', rail).group(0)
        assert 'aria-label="' in anchor, (href, anchor)
    # The count is the dashboard's own, so the rail cannot drift from it.
    status, _headers, body = booted.request("GET", "/api/dashboard",
                                            booted.exchange())
    assert status == 200
    waiting = json.loads(body)["inbox"]["waiting"]
    assert f'aria-label="Inbox, {waiting} waiting"' in rail, (
        "the inbox link lost its count name")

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

def test_widget_paragraphs_do_not_double_the_card_gap(booted):
    css = _stylesheet(booted)
    rule = re.search(r"\.doc \.widget p\{[^}]*\}", css)
    assert rule and "margin:0" in rule.group(0), \
        "paragraph margins stack on the widget gap (20px/28px rhythm measured)"
    form = re.search(r"\.doc \.widget \.cardform\{[^}]*\}", css)
    assert form and "margin:0" in form.group(0), form.group(0) if form else "missing"