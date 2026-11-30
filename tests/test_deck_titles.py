"""Deck titles: period labels pass the number guard, and titles stay short.

Pure function calls only: no LLM, no server.
"""
from nexuusbot.presentations.fit import fit_outline
from nexuusbot.presentations.pipeline import guard_numbers, outline_from_fill, plan_prompt

RECIPE = {"id": "briefing", "sections": [{"id": "context", "title": "Context"}],
          "slides": [{"role": "title"}, {"role": "section"}, {"role": "bullets"},
                     {"role": "closing"}]}


def _whole_words(title: str, original: str) -> None:
    """The title is the original cut at a word boundary, with an ellipsis at most."""
    core = title[:-1] if title.endswith("…") else title
    core = core.rstrip()
    assert original.startswith(core)
    rest = original[len(core):]
    assert rest == "" or rest[0] == " "


def test_period_labels_pass_the_number_guard():
    assert guard_numbers("Acme Q4 Pipeline Review", [], []) == "Acme Q4 Pipeline Review"
    assert guard_numbers("FY2026 plan", [], []) == "FY2026 plan"
    assert guard_numbers("H1 2027", [], []) == "H1 2027"
    assert guard_numbers("FY26 plan", [], []) == "FY26 plan"


def test_other_numbers_are_still_guarded():
    assert guard_numbers("Revenue up 37%", [], []) == "Revenue up [data needed]%"
    assert guard_numbers("Plan 2200", [], []) == "Plan [data needed]"


def test_planned_and_content_titles_are_capped_on_a_word():
    long_title = ("Pipeline coverage held steady across every regional team while " * 2).strip()
    planned = [{"id": "context", "title": "Context", "slides": [
        {"role": "bullets", "title": long_title, "section": "Context"},
    ]}]
    filled = [[{"role": "bullets", "bullets": ["Coverage held."], "citations": []}]]
    outline = outline_from_fill("review", RECIPE, planned, filled, [])
    titles = [slide["title"] for slide in outline["slides"] if slide.get("title")]
    assert titles
    for title in titles:
        assert len(title) <= 60, title
    _whole_words(outline["slides"][2]["title"], long_title)

    content_fill = [[{"role": "bullets", "title": long_title,
                      "bullets": ["Coverage held."], "citations": []}]]
    outline = outline_from_fill("review", RECIPE,
                                [{"id": "context", "title": "Context"}], content_fill, [])
    content = outline["slides"][2]
    assert len(content["title"]) <= 60, content["title"]
    _whole_words(content["title"], long_title)


def test_fit_outline_shortens_an_over_long_content_title():
    long_title = ("Pipeline coverage held steady across every regional team while " * 2).strip()
    outline = {"title": "Review", "slides": [
        {"role": "content", "title": long_title, "bullets": ["Coverage held."], "citations": []},
    ]}
    fitted, _notes = fit_outline(outline, RECIPE, lambda text, limit, timeout: text, 30, [])
    title = fitted["slides"][0]["title"]
    assert len(title) <= 60, title
    _whole_words(title, long_title)


def test_fit_outline_leaves_a_short_title_alone():
    outline = {"title": "Review", "slides": [
        {"role": "content", "title": "Pipeline held", "bullets": ["Coverage held."],
         "citations": []},
    ]}
    fitted, _notes = fit_outline(outline, RECIPE, lambda text, limit, timeout: text, 30, [])
    assert fitted["slides"][0]["title"] == "Pipeline held"


def test_plan_prompt_states_the_title_limit():
    assert "60 characters or fewer" in plan_prompt("the Q3 review", RECIPE)
