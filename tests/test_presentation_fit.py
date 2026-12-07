"""Text has to fit the box: one shorten, then a continuation slide.

The point size stays 14. Shorten uses the presentation timeout.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.presentations.fit import _clamp_title, fit_outline, slot_budget
from nexuusbot.presentations.ooxml import build_shell, pack_zip, read_parts
from nexuusbot.presentations.writer import content_point_size, slide_texts

RECIPE = json.loads(
    (ROOT / "registry/plugins/presentation-starter/recipes/briefing.json").read_text(encoding="utf-8")
)


def test_a_bullet_that_wraps_stays_one_bullet_and_continuations_loop():
    def shorten(text, limit, timeout):
        return text

    wide = "word " * 40
    outline = {
        "title": "Q3",
        "slides": [{"role": "content", "title": "Context", "bullets": [wide.strip()], "citations": []}],
    }
    fitted, notes = fit_outline(outline, RECIPE, shorten, 30, [])
    content = [slide for slide in fitted["slides"] if slide["role"] == "content"]
    assert len(content) == 1
    assert content[0]["bullets"] == [wide.strip()]
    assert notes == []
    many = ["word"] * 50
    outline["slides"][0]["bullets"] = many
    fitted, notes = fit_outline(outline, RECIPE, shorten, 30, [])
    content = [slide for slide in fitted["slides"] if slide["role"] == "content"]
    assert len(content) >= 3
    assert any(item.endswith("(cont.)") for item in notes)
    assert sum(_bullet_ok(slide["bullets"]) for slide in content) == len(content)


def _bullet_ok(bullets: list[str]) -> bool:
    """True when this slide's bullets use no more lines than the box."""
    from nexuusbot.presentations.fit import _bullet_lines, slot_budget
    budget = slot_budget([0.9, 1.7, 11.5, 4.6], 14)
    used = sum(_bullet_lines(bullet, budget["charsPerLine"]) for bullet in bullets)
    return used <= budget["lines"]


def test_a_shortened_reply_is_digit_guarded():
    def shorten(text, limit, timeout):
        return "revenue is 999"

    sources = [{"id": 1, "text": "220 in Q3 2026", "kind": "memory"}]
    outline = {
        "title": "Q3",
        "slides": [{
            "role": "content", "title": "Context",
            "bullets": ["word " * 800], "citations": [1],
        }],
    }
    fitted, _notes = fit_outline(outline, RECIPE, shorten, 30, sources)
    text = " ".join(
        " ".join(slide["bullets"]) for slide in fitted["slides"] if slide["role"] == "content"
    )
    assert "999" not in text
    assert "[data needed]" in text


def test_a_larger_layout_size_tightens_the_budget():
    seen = []

    def shorten(text, limit, timeout):
        seen.append(limit)
        return text

    outline = {
        "title": "Q3",
        "slides": [{"role": "content", "title": "Context", "bullets": ["word " * 800], "citations": []}],
    }
    fit_outline(outline, RECIPE, shorten, 30, [], min_pt=18)
    wide = slot_budget([0.9, 1.7, 11.5, 4.6], 14)
    tight = slot_budget([0.9, 1.7, 11.5, 4.6], 18)
    assert seen == [tight["charsPerLine"] * tight["lines"]]
    assert tight["charsPerLine"] < wide["charsPerLine"]


def test_the_budget_uses_the_size_resolved_from_the_master():
    parts = read_parts(build_shell())
    for name in list(parts):
        if name.startswith("ppt/slideLayouts/") and name.endswith(".xml"):
            parts[name] = re.sub(br'\s*sz="\d+"', b"", parts[name])
    master = parts["ppt/slideMasters/slideMaster1.xml"].decode("utf-8")
    styles = (
        "<p:txStyles>"
        '<p:titleStyle><a:lvl1pPr><a:defRPr sz="4400"/></a:lvl1pPr></p:titleStyle>'
        '<p:bodyStyle><a:lvl1pPr><a:defRPr sz="3200"/></a:lvl1pPr></p:bodyStyle>'
        '<p:otherStyle><a:lvl1pPr><a:defRPr sz="1800"/></a:lvl1pPr></p:otherStyle>'
        "</p:txStyles>"
    )
    parts["ppt/slideMasters/slideMaster1.xml"] = master.replace(
        "</p:sldMaster>", styles + "</p:sldMaster>",
    ).encode("utf-8")
    shell = pack_zip(parts)
    assert content_point_size(shell, RECIPE) == 32
    seen = []

    def shorten(text, limit, timeout):
        seen.append(limit)
        return text

    fit_outline(
        {"title": "Q3", "slides": [{
            "role": "content", "title": "Context", "bullets": ["word " * 800], "citations": [],
        }]},
        RECIPE, shorten, 30, [], min_pt=content_point_size(shell, RECIPE),
    )
    tight = slot_budget([0.9, 1.7, 11.5, 4.6], 32)
    assert seen == [tight["charsPerLine"] * tight["lines"]]
    assert tight["charsPerLine"] < slot_budget([0.9, 1.7, 11.5, 4.6], 14)["charsPerLine"]


def test_the_budget_matches_the_recipe_region_at_14_pt():
    region = [0.9, 1.7, 11.5, 4.6]
    budget = slot_budget(region, 14)
    # 11.5in * 72 / (14 * 0.5) * 1.10, and the height the same way.
    assert budget["charsPerLine"] == 130
    assert budget["lines"] == 21
    assert budget["minPt"] == 14


def test_a_long_reply_is_shortened_once_then_split():
    calls = []

    def shorten(text, limit, timeout):
        calls.append((limit, timeout))
        return text  # still too long, so the slide splits

    outline = {
        "title": "Q3",
        "slides": [
            {"role": "title", "title": "Q3"},
            {"role": "content", "title": "Context", "bullets": ["word " * 800], "notes": "Sources: none."},
            {"role": "closing"},
        ],
    }
    fitted, notes = fit_outline(outline, RECIPE, shorten, 30)
    content = [slide for slide in fitted["slides"] if slide["role"] == "content"]
    assert len(calls) == 1
    assert calls[0][1] == 30
    assert len(content) == 2
    assert content[1]["title"].endswith("(cont.)")
    assert "Context (shortened)" in notes
    assert "Context (cont.)" in notes


def test_a_long_title_is_clamped_to_the_recipe_limit_and_named():
    """A 150-character title ends at a word inside the recipe's limit, and
    the fit note names that slide."""
    long_title = ("A title that needs clamping " * 5) + "1234567890"
    assert len(long_title) == 150
    outline = {
        "title": "Q3",
        "slides": [
            {"role": "content", "title": long_title, "bullets": ["One point."]},
            {"role": "content", "title": "A title that fits", "bullets": ["One point."]},
        ],
    }
    fitted, notes = fit_outline(outline, RECIPE, lambda text, limit, timeout: text, 30, [])
    clamped = fitted["slides"][0]["title"]
    assert len(clamped) <= 60
    # The cut lands between words: the title never ends on half a word.
    assert long_title[len(clamped)] == " "
    assert fitted["slides"][1]["title"] == "A title that fits"
    assert notes == [
        f"{clamped} (content): the title was 150 characters; "
        "cut to this slide's 60-character limit."
    ]


def test_the_title_clamp_never_ends_on_half_a_figure():
    """A figure the limit cuts through is dropped whole, not printed as a
    shorter number that means something else."""
    recipe = {"slides": [
        {"role": "content", "slots": {"title": {"maxChars": 12}}},
    ]}
    slide, note = _clamp_title(
        {"role": "content", "title": "Revenue-1234567890"}, recipe)
    assert slide["title"] == "Revenue"
    assert "Revenue" in note


def test_steps_over_the_cap_drop_their_last_step_and_the_notes_say_so():
    """An exhibit over its cap drops its last item; the fit notes say so.

    The spec's cap for `steps` is six; a seventh step is dropped, the
    first six keep their order, and the note names the slide and the drop.
    """
    outline = {
        "title": "The rollout",
        "slides": [{"role": "steps", "title": "The rollout in six moves",
                    "steps": ["Draft", "Review", "Sign", "Pilot", "Roll", "Retire", "Extra"]}],
    }
    fitted, notes = fit_outline(outline, RECIPE, lambda text, limit, timeout: text, 30, [])
    steps_slide = fitted["slides"][0]
    assert steps_slide["steps"] == ["Draft", "Review", "Sign", "Pilot", "Roll", "Retire"]
    assert notes == [
        "The rollout in six moves: 7 steps is over the cap of 6; the last 1 were dropped."
    ]


def test_pillars_over_the_cap_drop_their_last_pillar_and_the_notes_say_so():
    """The same rule for `pillars`: the spec's cap is four."""
    pillars = [
        {"heading": f"Pillar {index}", "bullets": ["one", "two", "three"]}
        for index in range(1, 6)
    ]
    outline = {
        "title": "The strategy",
        "slides": [{"role": "pillars", "title": "Four pillars carry the plan",
                    "pillars": pillars}],
    }
    fitted, notes = fit_outline(outline, RECIPE, lambda text, limit, timeout: text, 30, [])
    pillars_slide = fitted["slides"][0]
    assert [item["heading"] for item in pillars_slide["pillars"]] == [
        "Pillar 1", "Pillar 2", "Pillar 3", "Pillar 4"]
    assert notes == [
        "Four pillars carry the plan: 5 pillars is over the cap of 4; the last 1 were dropped."
    ]


def test_a_steps_slide_inside_the_cap_passes_through_untouched():
    """Six steps and four pillars fit; no drop, no note."""
    outline = {
        "title": "The plan",
        "slides": [
            {"role": "steps", "title": "Six moves", "steps": ["a", "b", "c", "d", "e", "f"]},
            {"role": "pillars", "title": "Four pillars",
             "pillars": [{"heading": f"P{n}", "bullets": ["one", "two"]} for n in range(1, 5)]},
        ],
    }
    fitted, notes = fit_outline(outline, RECIPE, lambda text, limit, timeout: text, 30, [])
    assert notes == []
    assert len(fitted["slides"][0]["steps"]) == 6
    assert len(fitted["slides"][1]["pillars"]) == 4


def test_the_run_page_lists_a_continuation_and_the_type_stays_14_pt():
    def llm(prompt, timeout=30):
        if "Shorten this" in prompt:
            return "word " * 800
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({
            "title": "Context",
            "bullets": ["word " * 800],
            "citations": [],
        })

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    try:
        auth = booted.exchange()
        body = json.loads(booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing"},
            auth,
        )[2])
        assert body["status"] == "ok", body
        assert any(item.endswith("(cont.)") for item in body["artifact"]["fit"])
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert "Slides adjusted to fit" in page
        blob = booted.request("GET", f"/agents/runs/{body['id']}/download", auth)[2]
        titles = [row["texts"][0] for row in slide_texts(blob) if row["texts"]]
        assert any(title.endswith("(cont.)") for title in titles)
        xml = b"\n".join(read_parts(blob).values())
        assert b'sz="1400"' in xml
    finally:
        booted.close()


# ---------------------------------------------------------------------------
# Fit for the roles the Executive review template adds (ticket 031-3).


def _executive_recipe():
    from nexuusbot.presentations.ooxml import executive_recipe

    return executive_recipe("dark")


def test_a_table_one_row_too_long_continues_with_the_same_header():
    """Eight rows: six stay, the last two move to a continuation with the header."""
    outline = {
        "title": "Q3",
        "slides": [{
            "role": "table", "title": "The quarter against its targets",
            "table": {
                "header": ["Measure", "This quarter"],
                "rows": [[f"Row {index}", str(index)] for index in range(1, 9)],
            },
        }],
    }
    fitted, notes = fit_outline(outline, _executive_recipe(), lambda t, l, s: t, 30, [])
    tables = [slide for slide in fitted["slides"] if slide.get("role") == "table"]
    assert len(tables) == 2
    assert len(tables[0]["table"]["rows"]) == 6
    assert tables[0]["title"] == "The quarter against its targets"
    assert len(tables[1]["table"]["rows"]) == 2
    assert tables[1]["table"]["header"] == tables[0]["table"]["header"]
    assert tables[1]["title"].endswith("(cont.)")
    assert notes == [
        "The quarter against its targets: 8 rows is over the cap of 6; "
        "the last 2 rows moved to a continuation slide."
    ]


def test_a_text_role_shortens_once_then_continues():
    """An agenda that does not fit is shortened once, then continued."""
    calls = []

    def shorten(text, limit, timeout):
        calls.append((limit, timeout))
        return text  # still too long, so the agenda continues

    outline = {
        "title": "Q3",
        "slides": [{
            "role": "agenda", "title": "What the quarter covers",
            "bullets": [f"Agenda item {index} with a line of prose" for index in range(1, 25)],
        }],
    }
    fitted, notes = fit_outline(outline, _executive_recipe(), shorten, 30, [])
    agendas = [slide for slide in fitted["slides"] if slide.get("role") == "agenda"]
    assert len(agendas) >= 2
    assert agendas[1]["title"].endswith("(cont.)")
    assert sum(len(slide["bullets"]) for slide in agendas) == 24
    assert len(calls) == 1
    assert any("What the quarter covers (shortened)" in note for note in notes)
    assert any(note.startswith("What the quarter covers (cont.)") for note in notes)


def test_an_exhibit_over_its_cap_drops_its_last_item():
    """Ten bar values: eight stay, the last two are dropped and the note says so."""
    outline = {
        "title": "Q3",
        "slides": [{
            "role": "bars", "title": "Revenue climbed all year",
            "bars": {"label": "Revenue by month",
                     "values": [{"label": f"M{index}", "value": index}
                                for index in range(1, 11)]},
        }],
    }
    fitted, notes = fit_outline(outline, _executive_recipe(), lambda t, l, s: t, 30, [])
    bars = [slide for slide in fitted["slides"] if slide.get("role") == "bars"]
    assert len(bars) == 1
    assert len(bars[0]["bars"]["values"]) == 8
    assert [item["label"] for item in bars[0]["bars"]["values"]] == [
        f"M{index}" for index in range(1, 9)
    ]
    assert notes == [
        "Revenue climbed all year: 10 values is over the cap of 8; "
        "the last 2 were dropped."
    ]


# --- Title fitting: a title is measured against its box, never the body. ---

LONGEST_TITLE = "Operational resilience across the three regional delivery hubs"


def test_the_longest_title_keeps_every_word_inside_a_standard_box():
    from nexuusbot.presentations.fit import TITLE_MAX_LINES, fit_title
    size, lines = fit_title(LONGEST_TITLE, 11.9, 1.1, max_pt=44)
    assert 14 <= size <= 44
    assert 1 <= len(lines) <= TITLE_MAX_LINES
    assert " ".join(lines).split() == LONGEST_TITLE.split()


def test_a_short_title_is_left_at_the_layout_size():
    from nexuusbot.presentations.fit import fit_title
    assert fit_title("Q3 review", 11.9, 1.1, max_pt=24) == (24, ("Q3 review",))


def test_the_smallest_supported_box_still_fits_a_title():
    from nexuusbot.presentations.fit import TITLE_MAX_LINES, TITLE_MIN_PT, fit_title
    size, lines = fit_title(LONGEST_TITLE, 4.0, 0.5, max_pt=24)
    assert size >= TITLE_MIN_PT
    assert 1 <= len(lines) <= TITLE_MAX_LINES
    assert " ".join(lines).split() == LONGEST_TITLE.split()
    # The lines it chose stay inside the box's height.
    assert len(lines) * size * 1.2 <= 0.5 * 72


def test_a_title_wraps_to_the_maximum_lines_before_it_can_reach_the_body():
    from nexuusbot.presentations.fit import TITLE_MAX_LINES, TITLE_MIN_PT, fit_title
    size, lines = fit_title(LONGEST_TITLE, 3.0, 1.1, max_pt=24)
    assert size == TITLE_MIN_PT
    assert len(lines) == TITLE_MAX_LINES
    assert " ".join(lines).split() == LONGEST_TITLE.split()
    assert len(lines) * TITLE_MIN_PT * 1.2 <= 1.1 * 72


def test_a_short_box_trades_wrapping_for_height_not_for_overlap():
    from nexuusbot.presentations.fit import TITLE_MIN_PT, fit_title
    # Only one line of the floor size fits this height, so the title stays
    # one line even though it is wider than the box: it cannot grow downward.
    size, lines = fit_title(LONGEST_TITLE, 3.0, 0.3, max_pt=24)
    assert size == TITLE_MIN_PT
    assert len(lines) == 1
    assert " ".join(lines).split() == LONGEST_TITLE.split()


def test_a_size_never_exceeds_what_the_box_height_holds():
    from nexuusbot.presentations.fit import fit_title
    # 0.5 in is 36 pt: a 44 pt line (52.8 pt) cannot be returned.
    size, lines = fit_title("Q3", 11.9, 0.5, max_pt=44)
    assert len(lines) * size * 1.2 <= 36
    assert size < 44


def test_a_box_shorter_than_one_floor_line_still_returns_the_floor():
    from nexuusbot.presentations.fit import TITLE_MIN_PT, fit_title
    # 0.1 in is 7.2 pt: no size fits, so the floor is the give-up, never more.
    assert fit_title("Q3", 11.9, 0.1, max_pt=44) == (TITLE_MIN_PT, ("Q3",))
    assert fit_title(LONGEST_TITLE, 11.9, 0.0, max_pt=44)[0] == TITLE_MIN_PT
