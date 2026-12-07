"""Plan, gather, fill: the deck comes from the mock, numbers stay sourced.

The seam is the run route. A slow call degrades that run. Worksheet brief
still uses the 30 second cap.
"""

import json
import posixpath
import re
import sqlite3
import sys
import tempfile
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests" / "browser"),
           str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
import pytest
from excel_fixtures import make_xlsx
from nexuusbot.assistant import audit as audit_store
from nexuusbot.excel.watcher import ExcelWatch
from nexuusbot.llm import REQUEST_TIMEOUT_S, LlmUnavailable, chat_client
from nexuusbot.presentations.packs import TemplatePack, load_packs
from nexuusbot.presentations.pipeline import (
    FILL_MAX_ATTEMPTS,
    _fill_one,
    call_model,
    fill_prompt,
    gather,
    guard_numbers,
    outline_from_fill,
    outline_from_plan,
    parse_plan,
    plan_outline,
    plan_prompt,
    run_fill,
)
from nexuusbot.presentations.tools import run_tool
from nexuusbot.presentations.writer import package_problems, read_parts, slide_texts
from mock_endpoint import MockEndpointHandler, reply_for

RECIPES = {
    "briefing": ["context", "findings", "next"],
    "qbr": ["snapshot", "performance", "wins", "risks", "asks"],
    "competitor-brief": ["landscape", "profile", "gaps", "implications", "moves"],
}

# A model reply recorded from the audit run: the plan asked for a table and
# the model answered in its own shape, with bullets and metrics and no table.
BAD_TABLE_REPLY = json.dumps({
    "role": "table",
    "title": "The quarter in one table",
    "bullets": ["The model returned 999 instead of a table."],
    "metrics": [{"label": "Revenue", "value": 1234.5}],
    "citations": [1],
})


@pytest.fixture(autouse=True)
def _no_renderer_for_form_tests(monkeypatch):
    original = server_harness.Booted.__init__

    def booted(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)

    monkeypatch.setattr(server_harness.Booted, "__init__", booted)


def _mock_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockEndpointHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _template_pack(root: Path, template: str, recipes: list[dict]) -> TemplatePack:
    from nexuusbot.presentations.ooxml import (
        build_executive_shell, build_minimal_shell, build_working_shell,
        executive_recipe, minimal_recipe, working_recipe,
    )

    builders = {"executive": (build_executive_shell, executive_recipe),
                "minimal": (build_minimal_shell, minimal_recipe),
                "working": (build_working_shell, working_recipe)}
    build, _recipe = builders[template]
    root.mkdir(parents=True, exist_ok=True)
    (root / "shells").mkdir(exist_ok=True)
    (root / "recipes").mkdir(exist_ok=True)
    (root / "shells" / "dark.pptx").write_bytes(build(variant="dark"))
    paths = []
    for recipe in recipes:
        path = f"recipes/{recipe['id']}.json"
        (root / path).write_text(json.dumps(recipe), encoding="utf-8")
        paths.append(path)
    (root / "manifest.json").write_text(json.dumps({
        "id": f"presentation-{template}", "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": template, "name": template.title(),
                "variants": {"dark": "shells/dark.pptx"}, "recipes": paths,
            }],
            "tools": [{"name": "presentation_outline"}, {"name": "presentation_create"},
                      {"name": "presentation_inspect"}],
        },
    }), encoding="utf-8")
    return TemplatePack(
        id=template, name=template.title(), version="0.1.0", digest="", root=root,
        variants={"dark": "shells/dark.pptx"}, recipes=paths, thumbs={}, source="test",
    )


def _written_roles(blob: bytes, recipe: dict) -> list[str]:
    parts = read_parts(blob)
    by_layout = {row["layout"]: row["role"] for row in recipe["slides"]}
    roles = []
    for index in range(1, len(slide_texts(blob)) + 1):
        rels = parts[f"ppt/slides/_rels/slide{index}.xml.rels"].decode("utf-8")
        target = re.search(r'Type="[^"]*/slideLayout" Target="([^"]+)"', rels).group(1)
        layout_part = posixpath.normpath(posixpath.join("ppt/slides", target))
        layout = re.search(r'<p:cSld name="([^"]+)"', parts[layout_part].decode("utf-8")).group(1)
        roles.append(by_layout[layout])
    return roles


def _run(booted, auth, recipe):
    booted.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)
    return booted.post_json(
        "/agents/run",
        {"agent": "presentation", "brief": "the Q3 review",
         "template": "starter", "variant": "dark", "recipe": recipe,
         "use_memory": "1"},
        auth,
    )


def test_plan_and_fill_prompts_carry_the_role_caps_and_writing_rules():
    recipe = {
        "id": "briefing",
        "sections": [{"id": "context", "title": "Context"}],
        "slides": [{"role": "content", "repeat": "2-4 per section"}],
    }
    prompts = [
        plan_prompt("the Q3 review", recipe),
        fill_prompt({"title": "Context", "role": "bullets"}, [], "the Q3 review"),
    ]
    roles = (
        "title", "agenda", "section", "bullets", "columns", "comparison",
        "table", "metrics", "bignum", "bars", "timeline", "matrix", "pillars",
        "steps", "quote", "closing",
    )
    for prompt in prompts:
        for role in roles:
            assert role in prompt
        for cap in ("three to eight", "two to five", "two or three", "three to five",
                    "three to six", "two to four", "three to eight", "three to six",
                    "three or four"):
            assert cap in prompt
        assert "one idea per slide" in prompt
        assert "title" in prompt and "conclusion" in prompt
        assert "number" in prompt and "source" in prompt


@pytest.mark.parametrize("template", ["executive", "working", "minimal"])
@pytest.mark.parametrize("recipe_id", list(RECIPES))
def test_the_model_free_outline_covers_every_role_in_the_recipe(tmp_path, template, recipe_id):
    from nexuusbot.presentations.ooxml import executive_recipe, minimal_recipe, working_recipe

    base = json.loads((ROOT / "registry/plugins/presentation-starter/recipes"
                       / f"{recipe_id}.json").read_text(encoding="utf-8"))
    factories = {"executive": executive_recipe, "working": working_recipe,
                 "minimal": minimal_recipe}
    recipe = factories[template]("dark")
    repeat = next(row["repeat"] for row in base["slides"] if row["role"] == "content")
    for row in recipe["slides"]:
        if row["role"] == "bullets":
            row["repeat"] = repeat
    recipe.update(id=recipe_id, name=base["name"], sections=base["sections"])
    pack = _template_pack(tmp_path / template, template, [recipe])
    result = run_tool("presentation_outline", {
        "brief": "a neutral sample", "template": template, "recipe": recipe_id,
    }, tmp_path, packs=[pack])
    slides = result["outline"]["slides"]
    expected = [row["role"] for row in recipe["slides"]]
    assert [slide["role"] for slide in slides] == expected
    for slide in slides:
        if slide["role"] not in ("title", "section", "closing"):
            assert slide["notes"].startswith("Sources:")
    created = run_tool("presentation_create", {
        "outline": result["outline"], "template": template, "recipe": recipe["id"],
        "variant": "dark",
    }, tmp_path, packs=[pack])
    seen = run_tool("presentation_inspect", {"file": created["file"]}, tmp_path, packs=[pack])
    assert seen["problems"] == []
    assert len(seen["slides"]) == len(expected)


def test_the_mock_returns_a_deterministic_role_shaped_fill_for_every_role():
    recipe = {"id": "briefing", "sections": [{"id": "context", "title": "Context"}],
              "slides": [{"role": "bullets", "repeat": "2-4 per section"}]}
    plan = plan_prompt("the Q3 review", recipe)
    assert reply_for(plan) == reply_for(plan)
    roles = {
        "title": "subtitle", "agenda": "bullets", "section": "title",
        "bullets": "bullets", "columns": "columns", "comparison": "comparison",
        "table": "table", "metrics": "metrics", "bignum": "bignum",
        "bars": "bars", "timeline": "timeline", "matrix": "matrix",
        "pillars": "pillars", "steps": "steps", "quote": "quote", "closing": "asks",
        "content": "bullets",
    }
    for role, body in roles.items():
        prompt = fill_prompt({"role": role, "title": "A conclusion", "section": "Context"},
                             [{"id": 1, "kind": "memory", "label": "Memory", "at": "",
                               "text": "Revenue was 1,234.5."}], "the Q3 review")
        first = reply_for(prompt)
        assert first == reply_for(prompt)
        answer = json.loads(first)
        assert answer["role"] == role
        assert body in answer
        if role == "bars":
            for item in answer["bars"]["values"]:
                float(item["value"])


def test_the_story_planner_turns_a_pack_into_one_claim_per_slide():
    """The planner is pure: a pack gives a stable outline whose every
    slide carries exactly one claim, in pack order."""
    recipe = {
        "id": "briefing",
        "sections": [{"id": "context", "title": "Context"},
                     {"id": "next", "title": "Next"}],
        "slides": [{"role": "title"}, {"role": "bullets", "repeat": "1-3 per section"},
                   {"role": "metrics"}, {"role": "closing"}],
    }
    pack = {
        "title": "the Q3 review",
        "claims": {
            "context": ["Revenue is below plan",
                        {"claim": "The gap widened", "role": "metrics"}],
            "next": ["Agree the price change"],
        },
    }
    outline = plan_outline(recipe, pack)
    assert outline == plan_outline(recipe, pack)
    assert outline["title"] == "the Q3 review"
    assert [section["id"] for section in outline["sections"]] == ["context", "next"]
    slides = [slide for section in outline["sections"] for slide in section["slides"]]
    assert [slide["index"] for slide in slides] == [1, 2, 3]
    assert [slide["claim"] for slide in slides] == [
        "Revenue is below plan", "The gap widened", "Agree the price change"]
    assert [slide["role"] for slide in slides] == ["bullets", "metrics", "bullets"]
    for slide in slides:
        assert isinstance(slide["claim"], str) and slide["claim"]
        assert "\n" not in slide["claim"]


def test_the_story_planner_is_honest_with_an_empty_pack():
    """No data is not invented data: each section keeps one slide whose
    claim says the claim is still missing."""
    recipe = {"id": "briefing", "sections": [{"id": "context", "title": "Context"}],
              "slides": [{"role": "bullets", "repeat": "1-4 per section"}]}
    outline = plan_outline(recipe, {})
    slides = outline["sections"][0]["slides"]
    assert len(slides) == 1
    assert slides[0]["claim"] == "No claim yet for Context: the data pack is empty."
    assert not any(char.isdigit() for char in slides[0]["claim"])


def test_a_fill_for_an_index_outside_the_outline_is_refused_with_a_reason():
    """The filler answers the outline, never a slide the outline does not
    carry; an out-of-outline index costs no model call."""
    recipe = {"id": "form", "slides": [{"role": "table"}]}
    outline = plan_outline(
        {"sections": [{"id": "context", "title": "Context"}],
         "slides": [{"role": "table"}]},
        {"claims": {"context": ["The quarter in one table"]}},
    )
    calls = []

    def llm(prompt, timeout=30):
        calls.append(prompt)
        return GOOD_TABLE_REPLY

    slide, reason = _fill_one(
        {"index": 2, "role": "table", "title": "The quarter in one table"},
        [], "the Q3 review", recipe, llm, 30, outline=outline,
    )
    assert slide is None
    assert reason == "slide 2 is not in the outline"
    assert calls == []


def test_the_fill_prompt_names_the_outline_entry_it_fills():
    prompt = fill_prompt({"index": 2, "total": 5, "claim": "The gap widened",
                          "role": "metrics", "title": "The gap widened"},
                         [], "the Q3 review")
    assert "Outline: slide 2 of 5" in prompt
    assert "Claim: The gap widened" in prompt


def _notes_outline(claim: str) -> dict:
    """One content entry, so the notes can be read against a fixed body."""
    return {"title": "Q3 review", "sections": [{
        "id": "context", "title": "Context", "slides": [
            {"index": 1, "role": "content", "claim": claim},
        ],
    }]}


def _notes_deck(claim: str) -> dict:
    """The same filled body under an outline whose claim changes."""
    recipe = {"sections": [{"id": "context"}], "slides": [
        {"role": "title"}, {"role": "section"}, {"role": "content"}, {"role": "closing"},
    ]}
    planned = [{"id": "context", "title": "Context", "slides": [
        {"role": "content", "title": "Revenue is below plan", "section": "Context"},
    ]}]
    filled = [[{"role": "content", "title": "Revenue is below plan",
                "bullets": ["The gap widened from 4 to 9 million."], "citations": []}]]
    return outline_from_fill("review", recipe, planned, filled, [],
                             outline=_notes_outline(claim))


def test_notes_follow_the_outline_when_the_body_does_not_change():
    """Two outlines, one body: the speaker notes differ because the claim
    does, and the slide's visible text stays the same."""
    first = _notes_deck("The renewals carried the quarter")["slides"][2]
    second = _notes_deck("The gap widened on new business")["slides"][2]
    assert first["title"] == second["title"]
    assert first["bullets"] == second["bullets"]
    assert first["notes"] != second["notes"]
    assert "The renewals carried the quarter" in first["notes"]
    assert "The gap widened on new business" in second["notes"]


def test_notes_never_repeat_the_slide_body_verbatim():
    """A claim already on the slide is not copied into the notes, and no
    body line comes back as a notes line of its own."""
    for claim in ("Revenue is below plan", "The renewals carried the quarter"):
        slide = _notes_deck(claim)["slides"][2]
        assert slide["notes"]
        assert slide["notes"] != slide["title"]
        assert slide["title"] not in slide["notes"]
        for bullet in slide["bullets"]:
            assert bullet not in slide["notes"]
        for line in slide["notes"].splitlines():
            assert line != slide["title"]
            assert line not in slide["bullets"]


def test_the_story_planner_keeps_one_entry_per_planned_slide_and_unique_ids():
    """A dropped empty claim cannot shift a later index onto another claim,
    and two planned sections with the same id stay two sections."""
    recipe = {"id": "briefing", "slides": [{"role": "content"}]}
    planned = [
        {"id": "a", "title": "First", "slides": [
            {"role": "content", "title": "One"},
            {"role": "content", "title": ""},
            {"role": "content", "title": "Three"},
        ]},
        {"id": "a", "title": "Second"},
    ]
    outline = outline_from_plan(planned, recipe)
    assert [section["id"] for section in outline["sections"]] == ["a", "a-2"]
    entries = [slide for section in outline["sections"] for slide in section["slides"]]
    assert [entry["index"] for entry in entries] == [1, 2, 3, 4]
    assert [entry["claim"] for entry in entries] == ["One", "First", "Three", "Second"]


def test_a_redo_never_reuses_a_fill_for_an_index_outside_the_outline():
    """The outline guard runs before the kept-fill branch, so a redo can
    not resurrect a previous fill the outline does not carry."""
    def runner(_argv, _timeout):
        return SimpleNamespace(returncode=1)

    with tempfile.TemporaryDirectory(prefix="agentdesk-redo-outline-") as root:
        empty_user = Path(root) / "templates"
        empty_user.mkdir()
        deck_dir = Path(root) / "decks"
        pack = next(item for item in load_packs(registry_root=ROOT / "registry", user_dir=empty_user)
                    if item.id == "starter")
        recipe = pack.recipe("briefing")
        planned = [{"id": "context", "title": "Context", "slides": [
            {"role": "content", "title": "One"},
            {"role": "content", "title": "Two"},
        ]}]
        outline = {"title": "Q3 Review", "sections": [{
            "id": "context", "title": "Context", "slides": [
                {"index": 1, "role": "content", "claim": "One"},
            ],
        }]}
        previous = [[{"role": "content", "title": "kept one", "bullets": ["One"],
                     "citations": []},
                    {"role": "content", "title": "kept two", "bullets": ["Two"],
                     "citations": []}]]

        def llm(prompt, timeout=30):
            return json.dumps({"role": "content", "title": "One",
                               "bullets": ["One"], "citations": []})

        delivered, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review",
            "Q3 Review", llm, 30, deck_dir, runner=runner,
            previous=previous, redo={1}, outline=outline,
        )
        assert cause == ""
        assert isinstance(delivered["fills"][0][0], dict)
        assert delivered["fills"][0][1] is None
        assert delivered["failures"] == [{
            "index": 2, "role": "content", "title": "Two",
            "reason": "slide 2 is not in the outline",
        }]


def test_a_resumed_empty_section_fills_the_role_the_pause_stored():
    """A plan section with no slides is paused with the recipe's content
    role, and the resume fills that role instead of a bullets role the
    recipe does not carry."""
    fills = []

    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return json.dumps({"title": "Q3 Review", "sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings", "slides": [
                    {"role": "content", "title": "The gap is the decision"},
                    {"role": "content", "title": "Margin is the constraint"},
                ]},
                {"id": "next", "title": "What we do next"},
            ]})
        if "Shorten this" in prompt:
            return prompt.split("\n", 1)[1]
        fills.append(prompt)
        return json.dumps({"role": "content", "title": "Noted",
                           "bullets": ["No figure was supplied."], "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.research_fetch = lambda topic, sections: []
    try:
        auth = booted.exchange()
        body = json.loads(booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing",
             "use_research": "1", "use_memory": "0", "use_workbook": "0",
             "use_watch": "0"},
            auth,
        )[2])
        assert body["status"] == "awaiting-review"
        paused = {section["id"]: [slide["role"] for slide in section["slides"]]
                  for section in body["artifact"]["outline"]["sections"]}
        assert paused["context"] == ["content"]
        assert paused["next"] == ["content"]

        status, _headers, confirmed = booted.post_json(
            f"/agents/runs/{body['id']}/sources", {"keep": []}, auth)
        payload = json.loads(confirmed)
        assert status == 200 and payload["status"] == "ok"
        assert payload["artifact"]["failures"] == []
        assert sum("Role: content" in prompt for prompt in fills) == 4
        assert not any("Role: bullets" in prompt for prompt in fills)
    finally:
        booted.close()


def test_parse_plan_keeps_each_chosen_role_and_enforces_the_section_limit():
    recipe = {
        "id": "briefing",
        "sections": [{"id": "context", "title": "Context"}],
        "slides": [
            {"role": "title"}, {"role": "section"},
            {"role": "bullets", "repeat": "2-4 per section"},
            {"role": "closing"},
        ],
    }
    reply = json.dumps({
        "title": "The quarter needs a decision",
        "sections": [{"id": "context", "title": "Where things stand", "slides": [
            {"role": "metrics", "title": "The quarter is below plan"},
            {"role": "bars", "title": "The gap is widening"},
        ]}],
    })
    assert parse_plan(reply, recipe) is None  # metrics and bars are not in this recipe
    recipe["slides"].extend([{"role": "metrics"}, {"role": "bars"}])
    title, planned = parse_plan(reply, recipe)
    assert title == "The quarter needs a decision"
    assert planned[0]["slides"] == [
        {"role": "metrics", "title": "The quarter is below plan", "section": "Where things stand"},
        {"role": "bars", "title": "The gap is widening", "section": "Where things stand"},
    ]
    too_many = json.loads(reply)
    too_many["sections"][0]["slides"] = [
        {"role": "bullets", "title": f"Point {index}"} for index in range(5)
    ]
    assert parse_plan(json.dumps(too_many), recipe) is None


def test_each_recipe_downloads_a_deck_filled_from_the_mock():
    mock = _mock_server()
    try:
        port = mock.server_address[1]
        booted = server_harness.Booted(llm=chat_client(f"http://127.0.0.1:{port}/v1", "", "mock"))
        booted.server.llm_endpoint = f"http://127.0.0.1:{port}/v1"
        try:
            auth = booted.exchange()
            for recipe, _ids in RECIPES.items():
                status, _h, body = _run(booted, auth, recipe)
                payload = json.loads(body)
                assert status == 200, body
                assert payload["status"] == "ok", payload
                run_id = payload["id"]
                status, _h, blob = booted.request("GET", f"/agents/runs/{run_id}/download", auth)
                assert status == 200
                texts = " ".join(
                    " ".join(row["texts"]) for row in slide_texts(blob)
                )
                assert "Q3 Review" in texts
                assert texts.count("starts from the brief") >= len(_ids)
                assert texts.count("easier to retell") >= len(_ids)
        finally:
            booted.close()
    finally:
        mock.shutdown()


def test_every_recipe_builds_through_the_form_path_on_each_new_template(tmp_path):
    from nexuusbot.presentations.ooxml import executive_recipe, minimal_recipe, working_recipe

    mock = _mock_server()
    try:
        port = mock.server_address[1]
        booted = server_harness.Booted(
            llm=chat_client(f"http://127.0.0.1:{port}/v1", "", "mock"),
            excel=_tracker_watch(tmp_path),
        )
        booted.server.llm_endpoint = f"http://127.0.0.1:{port}/v1"
        booted.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)
        try:
            auth = booted.exchange()
            booted.post_json("/memory/add", {"text": "Revenue was 1234.5."}, auth)
            factories = {"executive": executive_recipe, "working": working_recipe,
                         "minimal": minimal_recipe}
            for template, factory in factories.items():
                recipes = {}
                for recipe_id in RECIPES:
                    base = json.loads((ROOT / "registry/plugins/presentation-starter/recipes"
                                       / f"{recipe_id}.json").read_text(encoding="utf-8"))
                    rich = factory("dark")
                    repeat = next(row["repeat"] for row in base["slides"]
                                  if row["role"] == "content")
                    for row in rich["slides"]:
                        if row["role"] == "bullets":
                            row["repeat"] = repeat
                    recipes[recipe_id] = {**rich, "id": recipe_id, "name": base["name"],
                                          "sections": base["sections"]}
                _template_pack(Path(booted._templates_root.name) / template,
                               template, list(recipes.values()))
                for recipe_id, recipe in recipes.items():
                    brief = "the Q3 review"
                    status, _h, body = booted.post_json("/agents/run", {
                        "agent": "presentation", "brief": brief, "template": template,
                        "variant": "dark", "recipe": recipe_id,
                        "use_memory": "0", "use_workbook": "1", "use_watch": "0",
                    }, auth)
                    payload = json.loads(body)
                    assert status == 200 and payload["status"] == "ok", payload
                    blob = booted.request("GET", f"/agents/runs/{payload['id']}/download", auth)[2]
                    assert package_problems(blob) == []
                    _title, planned = parse_plan(reply_for(plan_prompt(brief, recipe)), recipe)
                    expected = ["title"]
                    for section in planned:
                        expected.append("section")
                        expected.extend(row["role"] for row in section["slides"])
                    expected.append("closing")
                    roles = _written_roles(blob, recipe)
                    assert roles == expected
                    rows = slide_texts(blob)
                    assert len(rows) == len(expected)
                    for role, row in zip(roles, rows):
                        if role not in ("title", "section", "closing"):
                            assert row["notes"].startswith("Sources:"), (template, recipe_id, role)
                            assert "Workbook tracker" in row["notes"], (template, recipe_id, role)
                    content_count = len(planned) * len(planned[0]["slides"])
                    assert 2 * len(planned) <= content_count <= 4 * len(planned)
                    print(json.dumps({"template": template, "recipe": recipe_id,
                                      "slides": len(rows), "roles": roles,
                                      "problems": package_problems(blob)}))
        finally:
            booted.close()
    finally:
        mock.shutdown()


def test_a_real_executive_run_with_facts_writes_sourced_content_slides():
    """The shipped Executive recipe must survive plan, fill, write and download."""
    fact = "Lumen Q4 dispute backlog is 128 cases and 12 SLA breaches."
    title = "Lumen Dispute Pipeline: Q4 Decision Review"
    mock = _mock_server()
    try:
        port = mock.server_address[1]
        booted = server_harness.Booted(
            llm=chat_client(f"http://127.0.0.1:{port}/v1", "", "mock"),
        )
        booted.server.llm_endpoint = f"http://127.0.0.1:{port}/v1"
        try:
            auth = booted.exchange()
            status, _h, _body = booted.post_json("/memory/add", {"text": fact}, auth)
            assert status == 201
            status, _h, body = booted.post_json(
                "/agents/run",
                {"agent": "presentation", "brief": title,
                 "template": "executive", "variant": "dark", "recipe": "executive-dark",
                 "use_memory": "1", "use_workbook": "0", "use_watch": "0"},
                auth,
            )
            payload = json.loads(body)
            assert status == 200 and payload["status"] == "ok", payload
            assert payload["facts"] == [{"id": 1, "text": fact}]
            assert payload["artifact"]["sources"] == [
                {"id": 1, "kind": "memory", "label": "Memory", "text": fact, "at": ""},
            ]
            status, _h, blob = booted.request(
                "GET", f"/agents/runs/{payload['id']}/download", auth,
            )
            assert status == 200
            assert package_problems(blob) == []
            recipe = json.loads((ROOT / "registry/plugins/presentation-templates/recipes"
                                 / "executive-dark.json").read_text(encoding="utf-8"))
            roles = _written_roles(blob, recipe)
            rows = slide_texts(blob)
            assert roles[0] == "title" and roles[-1] == "closing"
            assert rows[0]["texts"] == [title]
            content = [(role, row) for role, row in zip(roles, rows)
                       if role not in ("title", "section", "closing")]
            assert len(rows) >= 5
            assert len(content) >= 3
            for role, row in content:
                assert row["texts"][0].strip(), role
                assert any(text.strip() for text in row["texts"][1:]), role
                assert fact in row["notes"], (role, row["notes"])
        finally:
            booted.close()
    finally:
        mock.shutdown()


def test_an_empty_plan_with_no_facts_degrades_instead_of_writing_a_shell():
    """A zero-section answer is a failed plan, never an ok two-slide deck."""
    def empty_plan(prompt, timeout=30):
        return json.dumps({"title": "Lumen Dispute Pipeline: Q4 Decision Review", "sections": []})

    booted = server_harness.Booted(llm=empty_plan)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "Lumen dispute pipeline",
             "template": "executive", "variant": "dark", "recipe": "executive-dark",
             "use_memory": "0", "use_workbook": "0", "use_watch": "0"},
            auth,
        )
        payload = json.loads(body)
        assert status == 200
        assert payload["status"] == "degraded", payload
        assert "plan" in payload["cause"].lower(), payload
        assert payload["artifact"] is None
    finally:
        booted.close()


def test_an_unsourced_number_never_reaches_the_deck():
    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({
            "title": "Invented",
            "bullets": ["Revenue is 999."],
            "citations": [1],
        })

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    try:
        auth = booted.exchange()
        booted.post_json("/memory/add", {"text": "the review is about revenue"}, auth)
        status, _h, body = _run(booted, auth, "briefing")
        payload = json.loads(body)
        assert payload["status"] == "ok"
        blob = booted.request("GET", f"/agents/runs/{payload['id']}/download", auth)[2]
        text = " ".join(" ".join(row["texts"]) + " " + row["notes"] for row in slide_texts(blob))
        assert "999" not in text
        assert "[data needed]" in text
    finally:
        booted.close()


def test_disabled_sources_are_not_read_and_the_receipt_names_what_was():
    seen = []

    def llm(prompt, timeout=30):
        seen.append(prompt)
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({"title": "Noted", "bullets": ["No figure was supplied."], "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.page_watch = {"text": "the page changed", "at": "2026-11-20T12:00:00Z"}
    try:
        auth = booted.exchange()
        booted.post_json("/memory/add", {"text": "revenue is the topic"}, auth)
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "revenue review",
             "template": "starter", "variant": "dark", "recipe": "briefing",
             "use_memory": "0", "use_workbook": "0", "use_watch": "1"},
            auth,
        )
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        kinds = [row["kind"] for row in payload["artifact"]["sources"]]
        assert "memory" not in kinds
        assert "competitor-watch" in kinds
        assert any(row["at"] == "2026-11-20T12:00:00Z" for row in payload["artifact"]["sources"])
        fill = next(prompt for prompt in seen if "Presentation fill" in prompt)
        assert "revenue is the topic" not in fill
        assert "the page changed" in fill
        rows = [row for row in audit_store.entries(booted.server.audit_conn) if row["action"] == "agents.run"]
        assert f"template starter@{payload['artifact']['templateVersion']}" in rows[-1]["detail"]
        assert "recipe briefing" in rows[-1]["detail"]
        assert "competitor-watch" in rows[-1]["detail"]
    finally:
        booted.close()


def test_a_call_near_the_timeout_succeeds_and_past_it_degrades():
    """The timeout really reaches the client's socket cap (spec 018 #233
    removed the introspection and the thread-join fallback, so the client
    contract is the only clock): the client is handed the seconds and a
    client that honours them degrades the run exactly as a real socket
    timeout would."""

    def llm(prompt, timeout=30):
        time.sleep(0.2)
        if timeout < 0.15:
            raise LlmUnavailable(
                f"the endpoint did not answer within {timeout:g} seconds (timeout)")
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({"title": "Noted", "bullets": ["No figure was supplied."], "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.settings.set("presentation_timeout_s", "2")
    try:
        auth = booted.exchange()
        status, _h, body = _run(booted, auth, "briefing")
        assert json.loads(body)["status"] == "ok"
        booted.server.settings.set("presentation_timeout_s", "0.05")
        status, _h, body = _run(booted, auth, "briefing")
        payload = json.loads(body)
        assert payload["status"] == "degraded"
        assert "timeout" in payload["cause"]
        assert "0.05" in payload["cause"]
        assert payload["artifact"] is None
    finally:
        booted.close()


def test_every_client_the_desk_builds_takes_the_timeout_keyword():
    """The client contract behind the introspection's removal: the three
    factories every call-site can reach all accept the keyword (no
    TypeError, only the endpoint's own named refusal), so call_model
    never needs to guess again."""
    from nexuusbot.llm import env_chat, settings_chat

    for client in (chat_client("http://127.0.0.1:9/v1", "k", "m"),
                   settings_chat(None), env_chat()):
        with pytest.raises(LlmUnavailable):
            client("ping", timeout=0.25)


def test_call_model_hands_the_timeout_to_the_client_unchanged():
    """One call, one keyword: the seconds the run configured are the
    seconds the client sees on its socket cap."""
    from nexuusbot.presentations.pipeline import call_model

    seen = []

    def llm(prompt, timeout=30):
        seen.append(timeout)
        return "[]"

    assert call_model(llm, "hello", 45) == "[]"
    assert seen == [45]


def test_worksheet_brief_stays_on_the_thirty_second_cap():
    seen = []

    def llm(prompt, timeout=REQUEST_TIMEOUT_S):
        seen.append(timeout)
        return "A short briefing."

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "worksheet-brief", "brief": "brief me"},
            auth,
        )
        assert json.loads(body)["status"] == "ok"
        assert seen == [REQUEST_TIMEOUT_S]
        assert REQUEST_TIMEOUT_S == 30
    finally:
        booted.close()


def _guarded_outline(role: str, fill: dict, title: str = "") -> dict:
    recipe = {"sections": [{"id": "context"}], "slides": [
        {"role": "title"}, {"role": "section"}, {"role": role}, {"role": "closing"},
    ]}
    planned = [{"id": "context", "title": "Context", "slides": [
        {"role": role, "title": fill["title"], "section": "Context"},
    ]}]
    sources = [{"id": 1, "kind": "excel-report", "label": "Workbook tracker", "at": "",
                "text": "Revenue was 1234.5."}]
    return outline_from_fill("review", recipe, planned, [[fill]], sources, title=title)


def _guarded_role_fill(role: str, fill: dict) -> dict:
    return _guarded_outline(role, fill)["slides"][2]


def test_the_number_guard_covers_slide_titles():
    fill = {"role": "bullets", "title": "999 versus 1234.5",
            "bullets": ["The comparison is complete."], "citations": [1]}
    outline = _guarded_outline("bullets", fill, title="999 versus 1234.5")
    assert outline["title"] == "[data needed] versus 1234.5"
    assert outline["slides"][2]["title"] == "[data needed] versus 1234.5"


def test_the_number_guard_covers_bullets():
    slide = _guarded_role_fill("bullets", {
        "role": "bullets", "title": "The sourced figure wins",
        "bullets": ["The planted figure is 999.", "Revenue was 1234.5."], "citations": [1],
    })
    assert slide["bullets"] == ["The planted figure is [data needed].", "Revenue was 1234.5."]


def test_the_number_guard_covers_table_cells():
    slide = _guarded_role_fill("table", {
        "role": "table", "title": "The table keeps only sourced figures",
        "table": {"header": ["Measure", "Value"],
                  "rows": [["Planted", "999"], ["Revenue", "1234.5"], ["Risk", "Managed"]]},
        "citations": [1],
    })
    assert slide["table"]["rows"][0][1] == "[data needed]"
    assert slide["table"]["rows"][1][1] == "1234.5"


def test_the_number_guard_covers_key_figures():
    slide = _guarded_role_fill("metrics", {
        "role": "metrics", "title": "Only the workbook figure survives",
        "metrics": [{"label": "Planted", "value": "999"},
                    {"label": "Revenue", "value": "1234.5"}],
        "citations": [1],
    })
    assert slide["metrics"][0]["value"] == "[data needed]"
    assert slide["metrics"][1]["value"] == "1234.5"


def test_a_bar_value_marked_data_needed_still_writes():
    from nexuusbot.presentations.ooxml import build_executive_shell, executive_recipe
    from nexuusbot.presentations.writer import write_deck

    recipe = executive_recipe("dark")
    outline = {"title": "The gap is visible", "slides": [
        {"role": "title", "title": "The gap is visible"},
        {"role": "bars", "title": "The missing figure stays visible",
         "bars": {"label": "Revenue", "values": [
             {"label": "Earlier", "value": 1},
             {"label": "Current", "value": "[data needed]"},
             {"label": "Next", "value": 1},
         ]}},
        {"role": "closing"},
    ]}
    blob = write_deck(build_executive_shell(), recipe, outline)
    assert package_problems(blob) == []
    assert "[data needed]" in " ".join(" ".join(row["texts"]) for row in slide_texts(blob))


def test_the_number_guard_covers_bar_values():
    slide = _guarded_role_fill("bars", {
        "role": "bars", "title": "The bar exhibit keeps only sourced figures",
        "bars": {"label": "Revenue", "values": [
            {"label": "Planted", "value": 999},
            {"label": "Revenue", "value": 1234.5},
            {"label": "Repeat", "value": 1234.5},
        ]},
        "citations": [1],
    })
    assert slide["bars"]["values"][0]["value"] == "[data needed]"
    assert slide["bars"]["values"][1]["value"] == "1234.5"


def test_the_digit_guard_replaces_only_unsourced_numbers():
    sources = [{"id": 1, "text": "220 in Q3 2026", "kind": "memory", "label": "Memory", "at": ""}]
    assert guard_numbers("revenue is 220", sources, [1]) == "revenue is 220"
    assert guard_numbers("revenue is 999", sources, [1]) == "revenue is [data needed]"
    assert guard_numbers("revenue is 220", sources, []) == "revenue is [data needed]"
    for token in ("20", "202", "6", "0.2", "22.0"):
        assert guard_numbers(f"figure {token}", sources, [1]) == "figure [data needed]"
    assert guard_numbers("figure 22.0", [{"id": 1, "text": "about 22.0"}], [1]) == "figure 22.0"
    # The same number in either spelling passes: a source written `220.0`
    # admits deck text `220` and the reverse. `1,200` still passes.
    assert guard_numbers(
        "revenue is 220", [{"id": 1, "text": "Q3 revenue was 220.0"}], [1],
    ) == "revenue is 220"
    assert guard_numbers(
        "revenue is 220.0", [{"id": 1, "text": "revenue 220"}], [1],
    ) == "revenue is 220.0"
    assert guard_numbers(
        "revenue is 1,200", [{"id": 1, "text": "orders: 1,200"}], [1],
    ) == "revenue is 1,200"
    # Different numbers stay denied: the old 22.0-looks-like-220 read, the
    # prefix `22` against `220`, and the scale `220,000` against `220K`.
    assert guard_numbers(
        "revenue is 220", [{"id": 1, "text": "revenue 22.0"}], [1],
    ) == "revenue is [data needed]"
    assert guard_numbers(
        "revenue is 22", [{"id": 1, "text": "revenue 220"}], [1],
    ) == "revenue is [data needed]"
    assert guard_numbers(
        "revenue is 220,000", [{"id": 1, "text": "sales of 220K"}], [1],
    ) == "revenue is [data needed]"
    outline = outline_from_fill(
        "review",
        {"sections": [{"id": "context"}]},
        [{"id": "context", "title": "Up 20"}],
        [{"title": "Up 20", "bullets": ["220 held"], "citations": [1]}],
        sources,
    )
    assert outline["slides"][1]["title"] == "Up [data needed]"
    assert "220" in outline["slides"][2]["bullets"][0]


def test_a_fill_keeps_float_and_padded_citations_and_drops_junk():
    """Many models emit citation ids as floats. The slide keeps the source
    each id names: `1.0` cites source 1, a padded string cites too, junk
    drops without raising, and a bool is never a citation. A slide whose
    citation vanished used to lose every number on it to the guard."""
    from nexuusbot.presentations.pipeline import parse_fill

    slides = parse_fill(json.dumps({
        "title": "The quarter",
        "bullets": ["North revenue was 1234.5 against target 1500."],
        "citations": [1.0, " 1 ", "x", None, True, 2.4, 2],
    }))
    assert slides[0]["title"] == "The quarter"
    assert slides[0]["citations"] == [1, 1, 2, 2]


def test_the_section_header_guard_uses_the_union_of_its_rows_citations():
    """A figure in the planned section title survives when any slide of
    the section cites the source that carries it, not only the first."""
    sources = [{"id": 1, "text": "220 in Q3 2026", "kind": "memory", "label": "Memory", "at": ""}]
    outline = outline_from_fill(
        "review",
        {"sections": [{"id": "context"}]},
        [{"id": "context", "title": "Up 220"}],
        [[
            {"title": "First", "bullets": ["no figures here"], "citations": []},
            {"title": "Second", "bullets": ["220 held"], "citations": [1]},
        ]],
        sources,
    )
    assert outline["slides"][1]["title"] == "Up 220"
    assert "220" in outline["slides"][3]["bullets"][0]


def _executive_pack(tmp_path):
    """A one-recipe executive pack over the shipped shell."""
    from nexuusbot.presentations.ooxml import build_executive_shell, executive_recipe

    pack_dir = tmp_path / "executive"
    (pack_dir / "shells").mkdir(parents=True)
    (pack_dir / "recipes").mkdir()
    (pack_dir / "shells" / "dark.pptx").write_bytes(build_executive_shell())
    recipe = executive_recipe("dark")
    (pack_dir / "recipes" / "form.json").write_text(json.dumps(recipe), encoding="utf-8")
    pack = TemplatePack(
        id="executive", name="Executive review", version="0.1.0", digest="",
        root=pack_dir, variants={"dark": "shells/dark.pptx"},
        recipes=["recipes/form.json"], thumbs={}, source="test",
    )
    return pack, recipe


def test_a_recorded_bad_fill_names_the_slide_and_writes_no_placeholder(tmp_path):
    """A table reply in the wrong shape is refused twice, recorded as
    index, role and reason, and the deck is written without the slide and
    without the old placeholder sentence. The retry quotes the reason."""
    from nexuusbot.presentations.writer import package_problems

    pack, recipe = _executive_pack(tmp_path)
    planned = [
        {"id": "context", "title": "Context", "slides": [
            {"role": "table", "title": "The quarter in one table", "section": "Context"},
        ]},
        {"id": "findings", "title": "Findings", "slides": [
            {"role": "bullets", "title": "One move this week", "section": "Findings"},
        ]},
    ]
    sources = [{"id": 1, "kind": "memory", "label": "Memory", "at": "",
                "text": "Revenue was 1234.5."}]
    answers = []

    def bad_table(prompt, timeout=30):
        answers.append(prompt)
        if "Role: table" in prompt:
            return BAD_TABLE_REPLY
        return json.dumps({
            "role": "bullets", "title": "One move this week",
            "bullets": ["Agree the price change", "Re-bid freight"],
            "citations": [1],
        })

    delivered, cause = run_fill(
        pack, "dark", recipe, planned, sources, "the Q3 review", "Q3 Review",
        bad_table, 30, tmp_path / "decks",
        runner=lambda _argv, _timeout: SimpleNamespace(returncode=1),
    )
    assert cause == ""
    assert len(answers) == FILL_MAX_ATTEMPTS + 1
    assert all("Role: table" in prompt for prompt in answers[:-1])
    assert '"table": {"header"' in answers[0]
    assert all("role table needs a table body" in prompt for prompt in answers[1:-1])
    assert delivered["failures"] == [{
        "index": 1,
        "role": "table",
        "title": "The quarter in one table",
        "reason": ("role table needs a table body, a header row and three to "
                   "six rows of two to five cells."),
    }]
    assert delivered["fills"][0] == [None]
    assert delivered["fills"][1][0]["role"] == "bullets"
    blob = (tmp_path / "decks" / delivered["folder"] / "deck.pptx").read_bytes()
    assert package_problems(blob) == []
    rows = slide_texts(blob)
    texts = " ".join(" ".join(row["texts"]) for row in rows)
    assert "The model returned the wrong shape for this slide." not in texts
    assert "The model returned" not in texts
    assert "999" not in texts
    assert "The quarter in one table" not in texts
    assert "One move this week" in texts
    assert "Sources:" in " ".join(row["notes"] for row in rows)


GOOD_TABLE_REPLY = json.dumps({
    "role": "table",
    "title": "The quarter in one table",
    "table": {"header": ["Measure", "Reading"],
             "rows": [["Revenue", "1234.5"], ["Target", "1500"], ["Gap", "265.5"]]},
    "citations": [1],
})


def test_a_recorded_bad_fill_is_repaired_by_the_next_ask():
    """The recorded wrong-shape reply is refused, the repair quotes the
    exact reason, and the repaired reply is the slide that gets written."""
    recipe = {"id": "form", "slides": [{"role": "table"}]}
    planned = {"role": "table", "title": "The quarter in one table",
               "section": "Context"}
    answers = [BAD_TABLE_REPLY, GOOD_TABLE_REPLY]
    prompts = []

    def llm(prompt, timeout=30):
        prompts.append(prompt)
        return answers[len(prompts) - 1]

    slide, reason = _fill_one(planned, [], "the Q3 review", recipe, llm, 30)
    assert reason == ""
    assert slide["role"] == "table"
    assert slide["table"]["header"] == ["Measure", "Reading"]
    assert len(prompts) == 2
    assert ("The last reply was refused: role table needs a table body"
            in prompts[1])


def test_the_fill_repair_loop_is_bounded_then_records_the_exact_reason():
    """A model that never answers in shape is asked exactly the bound's
    worth of times, every repair quotes the reason, and the last reason is
    the one the failure record carries."""
    recipe = {"id": "form", "slides": [{"role": "table"}]}
    planned = {"role": "table", "title": "The quarter in one table",
               "section": "Context"}
    prompts = []

    def llm(prompt, timeout=30):
        prompts.append(prompt)
        return BAD_TABLE_REPLY

    slide, reason = _fill_one(planned, [], "the Q3 review", recipe, llm, 30)
    assert slide is None
    assert len(prompts) == FILL_MAX_ATTEMPTS
    assert "role table needs a table body" in reason
    for prompt in prompts[1:]:
        assert f"The last reply was refused: {reason}." in prompt


def test_a_fill_may_repair_on_its_last_attempt():
    """The bound leaves room for more than one repair: two bad replies
    then a good one still deliver the slide."""
    recipe = {"id": "form", "slides": [{"role": "table"}]}
    planned = {"role": "table", "title": "The quarter in one table",
               "section": "Context"}
    answers = [BAD_TABLE_REPLY, BAD_TABLE_REPLY, GOOD_TABLE_REPLY]
    calls = []

    def llm(prompt, timeout=30):
        calls.append(prompt)
        return answers[len(calls) - 1]

    slide, reason = _fill_one(planned, [], "the Q3 review", recipe, llm, 30)
    assert reason == ""
    assert slide["table"]["rows"][0] == ["Revenue", "1234.5"]
    assert len(calls) == FILL_MAX_ATTEMPTS


def test_an_empty_content_fill_is_refused_not_turned_into_placeholder_text():
    """A content reply with no bullets is a validation failure with a
    reason, so it repairs or records; it never becomes generic deck text."""
    recipe = {"id": "form", "slides": [{"role": "content"}]}
    planned = {"role": "content", "title": "Context", "section": "Context"}

    def llm(prompt, timeout=30):
        return json.dumps({"role": "content", "title": "Context",
                           "bullets": [], "citations": []})

    slide, reason = _fill_one(planned, [], "the Q3 review", recipe, llm, 30)
    assert slide is None
    assert "content" in reason and "bullets" in reason


def test_the_role_catalogue_and_examples_match_the_tools_role_schema():
    """The role contract is stated in prose, in examples, in the pipeline's
    body fields and in tools.py. This fails when any of them drifts."""
    from nexuusbot.presentations.pipeline import (
        _BODY_FIELDS,
        _ROLE_CATALOGUE,
        _ROLE_EXAMPLES,
    )
    from nexuusbot.presentations.tools import BODY_FIELDS, ROLE_BODY_FIELDS, ROLES

    assert set(_ROLE_EXAMPLES) == ROLES
    for role, example in _ROLE_EXAMPLES.items():
        assert example["role"] == role
        carried = set(example) - {"role", "title", "citations", "notes"}
        assert carried <= set(ROLE_BODY_FIELDS[role]), role
    named = {part.split(":", 1)[0].strip() for part in
             _ROLE_CATALOGUE.split("Role catalogue (caps): ", 1)[1].split(";")}
    assert named == ROLES
    # bullets is the shared text body, normalized before the role fields.
    assert set(_BODY_FIELDS) == set(BODY_FIELDS) - {"bullets"}


@pytest.mark.parametrize("body", [
    {"header": ["Measure", "Reading"],
     "rows": [["Revenue", "1234.5"], ["Target", "1500"], ["Gap", "265.5"]]},
    {"table": {"header": ["Measure", "Reading"],
               "rows": [["Revenue", "1234.5"], ["Target", "1500"], ["Gap", "265.5"]]}},
])
def test_a_body_shaped_table_reply_is_accepted(body):
    """Models answer with the content under `body`; that reply is the
    same fill, and it passes the outline seam."""
    from nexuusbot.presentations.pipeline import parse_fill
    from nexuusbot.presentations.tools import clean_outline

    reply = json.dumps({
        "role": "table", "title": "The quarter in one table",
        "body": body, "citations": [1],
    })
    slides = parse_fill(reply)
    assert slides and slides[0]["role"] == "table"
    assert slides[0]["table"]["rows"] == [
        ["Revenue", "1234.5"], ["Target", "1500"], ["Gap", "265.5"]]
    clean_outline({"title": "Q3", "slides": slides}, "Q3")


@pytest.mark.parametrize("role", [
    "title", "agenda", "section", "bullets", "columns", "comparison", "table",
    "metrics", "bignum", "bars", "timeline", "matrix", "pillars", "steps",
    "quote", "closing", "content",
])
def test_the_fill_prompt_carries_a_concrete_example_for_the_planned_role(role):
    """One concrete JSON example per planned role, and the example is a
    valid fill for that role."""
    from nexuusbot.presentations.tools import clean_outline

    prompt = fill_prompt({"role": role, "title": "A conclusion", "section": "Context"},
                         [], "the Q3 review")
    marker = f"Example for {role}:"
    assert marker in prompt
    example = json.loads(prompt.split(marker, 1)[1].lstrip("\n").splitlines()[0])
    assert example["role"] == role
    assert role == "section" or len(example) >= 3
    clean_outline({"title": "Example", "slides": [example]}, "Example")


def test_the_deck_page_names_a_failed_slide_and_its_redo_retries_it():
    """The page names the failed planned slide with a redo control; that
    control asks the model only for the failed slide and writes the deck
    again with no failure left."""
    state = {"table_ok": False, "fills": []}

    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return json.dumps({"title": "Q3 Review", "sections": [
                {"id": "context", "title": "Context", "slides": [
                    {"role": "table", "title": "The quarter in one table"}]},
                {"id": "findings", "title": "Findings", "slides": [
                    {"role": "metrics", "title": "The gap is the decision"}]},
                {"id": "next", "title": "What we do next", "slides": [
                    {"role": "bullets", "title": "One move this week"}]},
            ]})
        if "Shorten this" in prompt:
            return prompt.split("\n", 1)[1]
        state["fills"].append(prompt)
        if state.get("fail_all"):
            return BAD_TABLE_REPLY
        role = next(line.split("Role: ", 1)[1].strip()
                    for line in prompt.splitlines() if line.startswith("Role: "))
        if role == "table":
            if not state["table_ok"]:
                return BAD_TABLE_REPLY
            return json.dumps({
                "role": "table", "title": "The quarter in one table",
                "body": {"header": ["Measure", "Reading"],
                         "rows": [["Revenue", "1234.5"], ["Target", "1500"],
                                  ["Gap", "265.5"]]},
                "citations": [],
            })
        if role == "metrics":
            return json.dumps({
                "role": "metrics", "title": "The gap is the decision",
                "metrics": [{"label": "Revenue", "value": "1234.5"},
                            {"label": "Target", "value": "1500"}],
                "citations": [],
            })
        return json.dumps({"role": "bullets", "title": "One move this week",
                           "bullets": ["Agree the price change", "Re-bid freight"],
                           "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)
    try:
        auth = booted.exchange()
        status, _headers, body = booted.post_json("/agents/run", {
            "agent": "presentation", "brief": "the Q3 review",
            "template": "executive", "variant": "dark", "recipe": "executive-dark",
            "use_memory": "0", "use_workbook": "0", "use_watch": "0",
        }, auth)
        payload = json.loads(body)
        assert status == 200, body
        assert payload["status"] == "ok", payload
        run_id = payload["id"]
        assert payload["artifact"]["failures"] == [{
            "index": 1, "role": "table", "title": "The quarter in one table",
            "reason": ("role table needs a table body, a header row and three to "
                       "six rows of two to five cells."),
        }]
        deck = booted.request("GET", f"/agents/runs/{run_id}/download", auth)[2]
        texts = " ".join(" ".join(row["texts"]) for row in slide_texts(deck))
        assert "The model returned the wrong shape for this slide." not in texts
        assert "The model returned" not in texts
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert "1 slide needs a redo" in page
        assert "The quarter in one table" in page
        assert "role table needs a table body" in page
        assert f'action="/agents/runs/{run_id}/redo"' in page

        state["table_ok"] = True
        state["fills"].clear()
        status, headers, _body = booted.request(
            "POST", f"/agents/runs/{run_id}/redo",
            {**auth, "Content-Type": "application/x-www-form-urlencoded"}, b"")
        assert status == 303, _body
        assert headers["Location"].startswith("/agents")
        assert state["fills"] and all("Role: table" in prompt for prompt in state["fills"])

        run = booted.server.agents.get(run_id)
        assert run["artifact"]["failures"] == []
        assert run["artifact"]["file"].endswith("/deck.pptx")
        assert run["artifact"]["title"] == "Q3 Review"
        deck = booted.request("GET", f"/agents/runs/{run_id}/download", auth)[2]
        texts = " ".join(" ".join(row["texts"]) for row in slide_texts(deck))
        assert "The quarter in one table" in texts
        assert "Revenue" in texts
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert "needs a redo" not in page and "need a redo" not in page

        state["fail_all"] = True
        status, _headers, body = booted.post_json("/agents/run", {
            "agent": "presentation", "brief": "the Q3 review",
            "template": "executive", "variant": "dark", "recipe": "executive-dark",
            "use_memory": "0", "use_workbook": "0", "use_watch": "0",
        }, auth)
        failed = json.loads(body)
        assert status == 200, body
        assert failed["status"] == "degraded"
        assert [row["index"] for row in failed["artifact"]["failures"]] == [1, 2, 3]
        assert "file" not in failed["artifact"]
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert "3 slides need a redo" in page
        assert f'action="/agents/runs/{failed["id"]}/redo"' in page

        # A failed redo is a failed request for a fetch caller, not a 200
        # carrying an error it must read to notice.
        status, _headers, body = booted.post_json(
            f"/agents/runs/{failed['id']}/redo", {}, auth)
        assert status == 502, body
        assert "The redo failed" in json.loads(body)["error"]
    finally:
        booted.close()


def test_run_fill_answers_with_the_delivered_deck_or_a_cause():
    """The one fill entry under a fake llm, no server: a good run writes
    the deck and names its folder, a dead endpoint comes back as the
    degraded sentence, and a reply that never parses is a recorded failed
    slide with no content left, so no deck is written."""
    def runner(_argv, _timeout):
        """A renderer that never succeeds, so the test needs none installed."""
        return SimpleNamespace(returncode=1)

    with tempfile.TemporaryDirectory(prefix="agentdesk-runfill-") as root:
        empty_user = Path(root) / "templates"
        empty_user.mkdir()
        deck_dir = Path(root) / "decks"
        pack = next(item for item in load_packs(registry_root=ROOT / "registry", user_dir=empty_user)
                    if item.id == "starter")
        recipe = pack.recipe("briefing")
        planned = [{"id": "context", "title": "Context"}]

        def llm(prompt, timeout=30):
            return json.dumps({"title": "Filled", "bullets": ["Noted."], "citations": []})

        delivered, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review",
            "Q3 Review", llm, 30, deck_dir, runner=runner,
        )
        assert cause == ""
        assert delivered["rendered"]["renderer"] == "none"
        assert (deck_dir / delivered["folder"] / "deck.pptx").is_file()

        def dead(prompt, timeout=30):
            raise LlmUnavailable("the endpoint did not answer")

        delivered, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review",
            "Q3 Review", dead, 30, deck_dir, runner=runner,
        )
        assert delivered is None
        assert cause == "the endpoint did not answer"

        def malformed(prompt, timeout=30):
            return "not json"

        delivered, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review",
            "Q3 Review", malformed, 30, deck_dir, runner=runner,
        )
        assert cause == ""
        assert not delivered.get("folder")
        assert delivered["failures"] == [{
            "index": 1, "role": "content", "title": "Context",
            "reason": "the reply was not JSON with a slide object",
        }]


def test_a_real_type_error_is_not_tried_twice():
    calls = []

    def llm(prompt, timeout=30):
        calls.append(timeout)
        raise TypeError("bad prompt")

    try:
        call_model(llm, "hello", 5)
    except TypeError as exc:
        assert "bad prompt" in str(exc)
    else:
        raise AssertionError("expected TypeError")
    assert calls == [5]


def test_a_workbook_note_uses_the_file_name_and_keeps_line_breaks():
    sources = gather(
        [],
        {"configured": True, "path": "/Users/someone/Book.xlsx", "polledAt": "2026-11-20T00:00:00Z"},
        None,
        {"excel-report"},
    )
    assert "/Users/" not in sources[0]["text"]
    assert "Book.xlsx" in sources[0]["text"]
    outline = outline_from_fill(
        "review",
        {"sections": [{"id": "context"}]},
        [{"id": "context", "title": "Context"}],
        [{"title": "Context", "bullets": ["Noted"], "citations": [1]}],
        sources,
    )
    from nexuusbot.presentations.ooxml import build_shell
    from nexuusbot.presentations.writer import write_deck
    recipe = json.loads((ROOT / "registry/plugins/presentation-starter/recipes/briefing.json").read_text())
    # One section is enough for the notes part; the recipe still names the layouts.
    blob = write_deck(build_shell(), recipe, {
        "title": "review",
        "slides": [outline["slides"][2]],
    })
    notes = read_parts(blob)["ppt/notesSlides/notesSlide1.xml"].decode("utf-8")
    assert notes.count("<a:p>") >= 2
    assert "/Users/" not in notes


def test_an_unticked_form_source_stays_off_and_the_watch_file_is_read():
    seen = []

    def llm(prompt, timeout=30):
        seen.append(prompt)
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({"title": "Noted", "bullets": ["No figure was supplied."], "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    root = Path(booted.server.plugins.data_dir) / "competitor-watch"
    root.mkdir(parents=True, exist_ok=True)
    (root / "http-state.json").write_text(json.dumps({
        "https://example.com/page": {
            "value": "the page changed",
            "checkedAt": "2026-11-20T12:00:00Z",
        },
    }), encoding="utf-8")
    try:
        auth = booted.exchange()
        booted.post_json("/memory/add", {"text": "revenue is the topic"}, auth)
        body = urllib.parse.urlencode({
            "agent": "presentation",
            "brief": "revenue review",
            "template": "starter",
            "variant": "dark",
            "recipe": "briefing",
            "sources_form": "1",
            "use_watch": "1",
        }).encode("utf-8")
        status, headers, _page = booted.request(
            "POST", "/agents/run",
            {**auth, "Content-Type": "application/x-www-form-urlencoded"},
            body,
        )
        assert status == 303
        run_id = booted.server.agents.recent()[0]["id"]
        artifact = _wait_for_run(booted, run_id)["artifact"]
        kinds = [row["kind"] for row in artifact["sources"]]
        assert kinds == ["competitor-watch"]
        fill = next(prompt for prompt in seen if "Presentation fill" in prompt)
        assert "revenue is the topic" not in fill
        assert "the page changed" in fill
        assert 'name="sources_form"' in booted.request("GET", "/agents", auth)[2].decode("utf-8")
    finally:
        booted.close()


def _planning_llm(seen):
    """A stub endpoint that records every prompt and answers a valid deck."""

    def llm(prompt, timeout=30):
        seen.append(prompt)
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({"title": "Noted", "bullets": ["No figure was supplied."], "citations": []})

    return llm


def test_typed_ideas_ride_the_plan_and_fill_prompts():
    seen = []
    booted = server_harness.Booted(llm=_planning_llm(seen))
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"

    def fake_renderer(argv, timeout):
        out = Path(argv[argv.index("--outdir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "deck.pdf").write_bytes(b"%PDF-1.4")
        (out / "slide1.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        return SimpleNamespace(returncode=0, renderer="libreoffice")

    booted.server.presentation_runner = fake_renderer
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing",
             "ideas": "  keep it to five slides, audience is the board  "},
            auth,
        )
        assert status == 200, body
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        direction = "Direction: keep it to five slides, audience is the board"
        plan = next(p for p in seen if "Presentation plan" in p)
        assert direction in plan
        assert "the Q3 review" in plan
        fill = next(p for p in seen if "Presentation fill" in p)
        assert direction in fill
    finally:
        booted.close()


def test_a_run_without_ideas_sends_the_prompt_text_from_before():
    seen = []
    booted = server_harness.Booted(llm=_planning_llm(seen))
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing"},
            auth,
        )
        assert status == 200, body
        assert json.loads(body)["status"] == "ok"
        recipe = json.loads(
            (ROOT / "registry/plugins/presentation-starter/recipes/briefing.json")
            .read_text(encoding="utf-8"))
        assert seen[0] == plan_prompt("the Q3 review", recipe)
        for prompt in seen:
            assert "Direction:" not in prompt
        fill = next(p for p in seen if "Presentation fill" in p)
        assert "Topic: the Q3 review\n" in fill
    finally:
        booted.close()


def test_a_presentation_timeout_outside_the_range_is_refused():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        for raw in ("4", "301", "soon"):
            status, _h, body = booted.post_json(
                "/settings/endpoint/save",
                {"presentationTimeout": raw},
                auth,
            )
            assert status == 400, body
            assert "5 to 300" in body.decode("utf-8")
        status, _h, body = booted.post_json(
            "/settings/endpoint/save",
            {"presentationTimeout": "45"},
            auth,
        )
        assert status == 200
        assert booted.server.settings.get("presentation_timeout_s") == "45"
    finally:
        booted.close()


def test_a_write_failure_does_not_blame_the_endpoint():
    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({"title": "Noted", "bullets": ["No figure was supplied."], "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    import nexuusbot.presentations.deliver as deliver

    def boom(*_args, **_kwargs):
        raise OSError("disk full")

    original = deliver.write_deck
    deliver.write_deck = boom
    try:
        auth = booted.exchange()
        status, _h, body = _run(booted, auth, "briefing")
        payload = json.loads(body)
        assert payload["status"] == "degraded"
        assert payload["cause"] == "The deck could not be written."
        assert "not answering" not in payload["cause"]
        assert "disk full" not in payload["cause"]
    finally:
        deliver.write_deck = original
        booted.close()


def test_the_fill_cause_reads_the_step_off_the_exception():
    from nexuusbot.llm import LlmUnavailable
    from nexuusbot.presentations.pipeline import fill_cause

    assert fill_cause(LlmUnavailable("the endpoint is not answering")) == \
        "the endpoint is not answering"
    assert fill_cause(ValueError("malformed plan")) == \
        "The presentation plan could not be read, so no deck was written."
    assert fill_cause(ValueError("malformed fill")) == \
        "The presentation could not be filled, so no deck was written."
    assert fill_cause(OSError("disk full")) == "The deck could not be written."


def test_a_missing_shell_variant_degrades_instead_of_raising(tmp_path):
    # run_fill sits under both callers' None guards, but its own contract
    # is "a written deck or a cause": a bad variant is a cause, never an
    # AttributeError past the ladder.
    from nexuusbot.presentations.pipeline import run_fill

    def llm(prompt, timeout=30):
        return json.dumps({"title": "Noted", "bullets": ["No figure."], "citations": []})

    pack = SimpleNamespace(shell_path=lambda variant: None)
    delivered, cause = run_fill(pack, "no-such-variant", {}, [], [], "brief",
                               "Title", llm, 30.0, tmp_path)
    assert delivered is None
    assert cause == "The deck could not be written."


# A quarterly tracker workbook: each row is a figure with its label, its
# period, and a target where there is one. The fixture bytes are a real
# .xlsx, so the watcher reads them the way it reads a real workbook.
TRACKER_ROWS = [
    ["Region", "Period", "Revenue", "Target"],
    ["North", "Q3 2026", 1234.5, 1500.0],
    ["South", "Q3 2026", 980.0, 1200.0],
]

NORTH_FACT = "North Q3 2026: Revenue 1234.5, against target 1500"
SOUTH_FACT = "South Q3 2026: Revenue 980, against target 1200"


def _tracker_watch(tmp_path) -> ExcelWatch:
    """A real watch registered on a fixture workbook, polled once."""
    workbook = tmp_path / "Q3-tracker.xlsx"
    workbook.write_bytes(make_xlsx(TRACKER_ROWS))
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False))
    watch.register(str(workbook))
    return watch


def test_a_fixture_workbook_reaches_the_model_as_labelled_figures(tmp_path):
    """The workbook tracker source carries the figures, not a row count:
    what the watcher returns (its rows and the time of its last good read)
    becomes labelled facts, each citable, in the text the model receives
    (spec 031 #337)."""
    sources = gather([], _tracker_watch(tmp_path).status(), None, {"excel-report"})
    assert [source["id"] for source in sources] == [1]
    source = sources[0]
    assert source["kind"] == "excel-report"
    assert "Q3-tracker.xlsx" in source["text"]
    for figure in (NORTH_FACT, SOUTH_FACT):
        assert figure in source["text"], source["text"]
    assert source["at"]
    prompt = fill_prompt({"title": "Snapshot"}, sources, "the Q3 review")
    assert "1. (excel-report) workbook Q3-tracker.xlsx" in prompt
    for figure in (NORTH_FACT, SOUTH_FACT):
        assert figure in prompt


def test_the_guard_keeps_tracker_figures_and_flags_a_planted_one(tmp_path):
    """The number guard lets a cited tracker figure through, and a figure
    planted in an outline cell that no source carries becomes data needed."""
    sources = gather([], _tracker_watch(tmp_path).status(), None, {"excel-report"})
    outline = outline_from_fill(
        "review",
        {"sections": [{"id": "snapshot"}]},
        [{"id": "snapshot", "title": "Snapshot"}],
        [{"title": "The quarter",
          "bullets": [f"North revenue was 1234.5 against target 1500.",
                      "South grew 999 units."],
          "citations": [1]}],
        sources,
    )
    bullets = outline["slides"][2]["bullets"]
    assert "1234.5" in bullets[0]
    assert "1500" in bullets[0]
    assert "[data needed]" in bullets[1]
    assert "999" not in bullets[1]


def test_the_form_path_keeps_a_quoted_workbook_figure(tmp_path):
    """A deck built through the form path keeps the tracker figure the
    model quotes even when the model writes its citation as a float
    (`[1.0]`); with the tracker box unticked the same figure has no
    source and becomes data needed."""
    def llm(prompt, timeout=30):
        if prompt.startswith("Shorten this"):
            return prompt.split("\n", 1)[1]
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({
            "title": "Quarter",
            "bullets": ["North revenue was 1234.5 against target 1500."],
            "citations": [1.0],
        })

    booted = server_harness.Booted(llm=llm, excel=_tracker_watch(tmp_path))
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    try:
        auth = booted.exchange()
        run = {"agent": "presentation", "brief": "the Q3 review",
               "template": "starter", "variant": "dark", "recipe": "briefing",
               "use_memory": "0", "use_workbook": "1", "use_watch": "0"}
        status, _h, body = booted.post_json("/agents/run", run, auth)
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        blob = booted.request("GET", f"/agents/runs/{payload['id']}/download", auth)[2]
        text = " ".join(" ".join(row["texts"]) for row in slide_texts(blob))
        assert "1234.5" in text
        assert "[data needed]" not in text
        run["use_workbook"] = "0"
        status, _h, body = booted.post_json("/agents/run", run, auth)
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        blob = booted.request("GET", f"/agents/runs/{payload['id']}/download", auth)[2]
        text = " ".join(" ".join(row["texts"]) for row in slide_texts(blob))
        assert "1234.5" not in text
        assert "[data needed]" in text
    finally:
        booted.close()


def test_a_percent_formatted_target_reaches_the_model_as_a_percentage(tmp_path):
    """A target Excel stores as 0.45 with a percent format, and a literal
    "45%" string, both reach the model as "45%": the reader keeps the
    format, the cell parser accepts the sign, and the fact keeps it
    (spec 031 #394)."""
    workbook = tmp_path / "percent-tracker.xlsx"
    workbook.write_bytes(make_xlsx([
        ["Region", "Period", "Revenue", "Target"],
        ["North", "Q3 2026", 1234.5, 0.45],
        ["South", "Q3 2026", 980.0, "45%"],
    ], formats={"D2": 9}))
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False))
    watch.register(str(workbook))

    text = gather([], watch.status(), None, {"excel-report"})[0]["text"]

    assert "North Q3 2026: Revenue 1234.5, against target 45%" in text, text
    assert "South Q3 2026: Revenue 980, against target 45%" in text, text


def test_a_date_styled_period_reaches_the_model_as_a_date(tmp_path):
    """A period Excel stores as its date serial (45292) with a date format
    reaches the model as 2024-01-01, not a serial number (spec 031 #394)."""
    workbook = tmp_path / "dated-tracker.xlsx"
    workbook.write_bytes(make_xlsx(
        [["Region", "Period", "Revenue"], ["North", 45292, 1234.5]],
        formats={"B2": 14},
    ))
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False))
    watch.register(str(workbook))

    text = gather([], watch.status(), None, {"excel-report"})[0]["text"]

    assert "North 2024-01-01: Revenue 1234.5" in text, text
    assert "45292" not in text


def test_receipt_timestamps_use_the_page_watch_utc_shape():
    """Both receipts carry UTC ISO ending in Z. The workbook read used to
    be naive local ISO, so the two timestamps mixed formats (spec 031
    #394)."""
    status = {
        "configured": True,
        "path": "book.xlsx",
        "grid": {"columns": [], "rows": []},
        "last_ok_ts": datetime(2026, 11, 20, 12, tzinfo=timezone.utc).timestamp(),
    }
    sources = gather(
        [], status,
        {"text": "the page changed", "at": "2026-11-20T12:00:00Z"},
        {"excel-report", "competitor-watch"},
    )

    at = {source["kind"]: source["at"] for source in sources}
    assert at["excel-report"] == "2026-11-20T12:00:00Z"
    assert at["competitor-watch"] == "2026-11-20T12:00:00Z"


def _wait_for_run(booted, run_id, timeout: float = 10.0) -> dict:
    """The run row once its off-request build has left the building phase."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = booted.server.agents.get(run_id)
        if run is not None and run["status"] != "building":
            return run
        time.sleep(0.02)
    raise AssertionError(f"run {run_id} stayed building past {timeout}s")


def test_the_ticked_workbook_form_path_reaches_the_deck(tmp_path):
    """The form-encoded path (sources_form=1, workbook box ticked) reads
    the tracker and keeps its figure: JSON and form converge on the same
    sources, and this pins the form branch (spec 031 #394). The form
    answers at once, so the row is followed to its finished phase."""
    seen = []

    def llm(prompt, timeout=30):
        seen.append(prompt)
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({
            "title": "Quarter",
            "bullets": [NORTH_FACT],
            "citations": [1],
        })

    booted = server_harness.Booted(llm=llm, excel=_tracker_watch(tmp_path))
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    try:
        auth = booted.exchange()
        body = urllib.parse.urlencode({
            "agent": "presentation", "brief": "the Q3 review",
            "template": "starter", "variant": "dark", "recipe": "briefing",
            "sources_form": "1", "use_workbook": "1",
        }).encode("utf-8")
        status, _h, _page = booted.request(
            "POST", "/agents/run",
            {**auth, "Content-Type": "application/x-www-form-urlencoded"},
            body,
        )
        assert status == 303
        run_id = booted.server.agents.recent()[0]["id"]
        artifact = _wait_for_run(booted, run_id)["artifact"]
        assert [source["kind"] for source in artifact["sources"]] == ["excel-report"]
        fill = next(prompt for prompt in seen if "Presentation fill" in prompt)
        assert NORTH_FACT in fill
    finally:
        booted.close()


def test_without_the_tracker_no_figure_reaches_the_deck(tmp_path):
    """With the tracker box unticked, or ticked with no workbook connected,
    no figure is supplied and the page keeps the words it uses today."""
    mock = _mock_server()
    try:
        port = mock.server_address[1]
        booted = server_harness.Booted(
            llm=chat_client(f"http://127.0.0.1:{port}/v1", "", "mock"),
            excel=_tracker_watch(tmp_path),
        )
        booted.server.llm_endpoint = f"http://127.0.0.1:{port}/v1"
        try:
            auth = booted.exchange()
            run = {"agent": "presentation", "brief": "the Q3 review",
                   "template": "starter", "variant": "dark", "recipe": "briefing",
                   "use_memory": "0", "use_workbook": "0", "use_watch": "0"}
            status, _h, body = booted.post_json("/agents/run", run, auth)
            payload = json.loads(body)
            assert payload["status"] == "ok", payload
            blob = booted.request("GET", f"/agents/runs/{payload['id']}/download", auth)[2]
            text = " ".join(" ".join(row["texts"]) for row in slide_texts(blob))
            assert "1234.5" not in text
            assert "starts from the brief" in text
            # Ticked, but no workbook connected: still no figure.
            booted.server.excel = ExcelWatch(
                sqlite3.connect(":memory:", check_same_thread=False))
            run["use_workbook"] = "1"
            status, _h, body = booted.post_json("/agents/run", run, auth)
            payload = json.loads(body)
            assert payload["status"] == "ok", payload
            blob = booted.request("GET", f"/agents/runs/{payload['id']}/download", auth)[2]
            text = " ".join(" ".join(row["texts"]) for row in slide_texts(blob))
            assert "1234.5" not in text
            assert "starts from the brief" in text
        finally:
            booted.close()
    finally:
        mock.shutdown()


# -- deck progress, both looks, the redo in place, the kept form ----------

STARTER_PLAN = json.dumps({"title": "Q3 Review", "sections": [
    {"id": "context", "title": "Context",
     "slides": [{"role": "content", "title": "Context"},
                {"role": "content", "title": "Context, continued"}]},
    {"id": "findings", "title": "Findings",
     "slides": [{"role": "content", "title": "Findings"},
                {"role": "content", "title": "Findings, continued"}]},
    {"id": "next", "title": "What we do next",
     "slides": [{"role": "content", "title": "What we do next"},
                {"role": "content", "title": "Next, continued"}]},
]})


def _deck_form(booted, auth, **overrides):
    """A browser-shaped deck post, urlencoded and with no JavaScript."""
    fields = {
        "agent": "presentation", "brief": "the Q3 review",
        "template": "starter", "variant": "dark", "recipe": "briefing",
        "sources_form": "1", "use_memory": "0", "use_workbook": "0",
        "use_watch": "0",
    }
    fields.update(overrides)
    body = urllib.parse.urlencode(fields).encode("utf-8")
    return booted.request(
        "POST", "/agents/run",
        {**auth, "Content-Type": "application/x-www-form-urlencoded"}, body,
    )


def test_the_deck_form_answers_before_the_fill_and_its_phase_advances():
    """The form returns while the fill is still blocked, and the run's
    record moves planning, filling and writing before it is written."""
    release = threading.Event()
    phases = []

    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return STARTER_PLAN
        release.wait(10)
        return json.dumps({"role": "content", "title": "Context",
                           "bullets": ["Agree the price change"], "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)
    # The form must answer while the fill is still blocked, so this run
    # needs the real daemon thread the harness otherwise stubs inline.
    from nexuusbot.server import app as app_module
    booted.server.presentation_run_runner = app_module._background_runner
    original_record = booted.server.agents.record
    original_update = booted.server.agents.update_outcome

    def record_spy(*args, **kwargs):
        artifact = kwargs.get("artifact")
        if isinstance(artifact, dict) and artifact.get("phase"):
            phases.append(artifact["phase"])
        return original_record(*args, **kwargs)

    def update_spy(run_id, status, artifact, cause=""):
        if isinstance(artifact, dict) and artifact.get("phase"):
            phases.append(artifact["phase"])
        return original_update(run_id, status, artifact, cause)

    booted.server.agents.record = record_spy
    booted.server.agents.update_outcome = update_spy
    try:
        auth = booted.exchange()
        started = time.time()
        status, _headers, _page = _deck_form(booted, auth)
        elapsed = time.time() - started
        assert status == 303, _page
        assert elapsed < 4, f"the form held the request for {elapsed:.1f}s"
        run = booted.server.agents.recent()[0]
        assert run["status"] == "building"
        assert run["artifact"]["phase"] in ("planning", "filling")
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert 'data-run-live="1"' in page
        assert 'class="wait-line"' in page
        assert 'data-run-phase="' in page

        release.set()
        done = _wait_for_run(booted, run["id"])
        assert done["status"] == "ok", done
        assert done["artifact"]["phase"] == "written"
        assert {"planning", "filling", "writing"} <= set(phases)
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert 'data-run-live="1"' not in page
    finally:
        release.set()
        booted.close()


def test_one_fill_renders_both_declared_looks():
    """The pack's two looks are written from one fill: the same slide
    text in both decks, one fill call per planned slide, no second ask."""
    calls = []

    def llm(prompt, timeout=30):
        calls.append(prompt)
        if "Presentation plan" in prompt:
            return STARTER_PLAN
        return json.dumps({"role": "content", "title": "Context",
                           "bullets": ["Agree the price change"], "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)
    try:
        auth = booted.exchange()
        status, _headers, body = booted.post_json("/agents/run", {
            "agent": "presentation", "brief": "the Q3 review",
            "template": "starter", "variant": "dark", "recipe": "briefing",
            "use_memory": "0", "use_workbook": "0", "use_watch": "0",
        }, auth)
        payload = json.loads(body)
        assert status == 200 and payload["status"] == "ok", payload
        artifact = payload["artifact"]
        looks = artifact["looks"]
        assert [row["variant"] for row in looks] == ["dark", "light"]
        texts = []
        for row in looks:
            path = Path(booted.server.presentation_dir) / row["file"]
            assert path.is_file(), row["file"]
            texts.append(slide_texts(path.read_bytes()))
        assert texts[0] == texts[1]
        assert sum(1 for prompt in calls if "Presentation fill" in prompt) == 6

        light = next(row for row in looks if row["variant"] == "light")
        light_name = light["file"].rsplit("/", 1)[-1]
        status, _headers, blob = booted.request(
            "GET", f"/agents/runs/{payload['id']}/download?part={light_name}", auth)
        assert status == 200
        assert slide_texts(blob) == texts[0]
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert f"part={light_name}" in page
        assert "Download the Light .pptx" in page
    finally:
        booted.close()


def test_a_redo_rewrites_the_deck_in_its_own_run_folder():
    """A failed slide's redo reuses the recorded fills, asks only for the
    failed planned slide, and writes over the run's own folder."""
    state = {"table_ok": False, "fills": []}

    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return json.dumps({"title": "Q3 Review", "sections": [
                {"id": "context", "title": "Context", "slides": [
                    {"role": "table", "title": "The quarter in one table"}]},
                {"id": "findings", "title": "Findings", "slides": [
                    {"role": "bullets", "title": "One move this week"}]},
                {"id": "next", "title": "What we do next", "slides": [
                    {"role": "bullets", "title": "Next"}]},
            ]})
        if "Shorten this" in prompt:
            return prompt.split("\n", 1)[1]
        state["fills"].append(prompt)
        role = next(line.split("Role: ", 1)[1].strip()
                    for line in prompt.splitlines() if line.startswith("Role: "))
        if role == "table":
            if not state["table_ok"]:
                return BAD_TABLE_REPLY
            return json.dumps({
                "role": "table", "title": "The quarter in one table",
                "table": {"header": ["Measure", "Reading"],
                          "rows": [["Revenue", "1234.5"], ["Target", "1500"],
                                   ["Gap", "265.5"]]},
                "citations": [],
            })
        return json.dumps({"role": "bullets", "title": "One move this week",
                           "bullets": ["Agree the price change", "Re-bid freight"],
                           "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)
    try:
        auth = booted.exchange()
        status, _headers, body = booted.post_json("/agents/run", {
            "agent": "presentation", "brief": "the Q3 review",
            "template": "executive", "variant": "dark", "recipe": "executive-dark",
            "use_memory": "0", "use_workbook": "0", "use_watch": "0",
        }, auth)
        payload = json.loads(body)
        assert status == 200 and payload["status"] == "ok", payload
        run_id = payload["id"]
        before = payload["artifact"]
        before_looks = {row["variant"]: row["file"] for row in before["looks"]}
        assert "deck-light.pptx" in before_looks["light"]
        folder_prefix = before["file"].rsplit("/", 1)[0]

        state["table_ok"] = True
        state["fills"].clear()
        status, headers, _body = booted.request(
            "POST", f"/agents/runs/{run_id}/redo",
            {**auth, "Content-Type": "application/x-www-form-urlencoded"}, b"")
        assert status == 303
        assert headers["Location"].startswith("/agents")
        assert state["fills"] and all("Role: table" in prompt for prompt in state["fills"])

        done = booted.server.agents.get(run_id)
        after = done["artifact"]
        assert after["file"] == before["file"]
        assert after["file"].rsplit("/", 1)[0] == folder_prefix
        assert {row["variant"]: row["file"] for row in after["looks"]} == before_looks
        root = Path(booted.server.presentation_dir) / folder_prefix
        assert (root / "deck.pptx").is_file()
        assert (root / "deck-light.pptx").is_file()
        assert after["failures"] == []
    finally:
        booted.close()


def test_the_topic_and_recipe_survive_the_run():
    """After the run, the form is prefilled with the typed topic and the
    chosen template, outline and variant, so a second run retypes none."""
    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return json.dumps({"title": "Q3 Review", "sections": [
                {"id": "snapshot", "title": "Snapshot",
                 "slides": [{"role": "content", "title": "Snapshot"},
                            {"role": "content", "title": "Snapshot, continued"}]},
                {"id": "performance", "title": "Performance",
                 "slides": [{"role": "content", "title": "Performance"},
                            {"role": "content", "title": "Performance, continued"}]},
                {"id": "wins", "title": "Wins",
                 "slides": [{"role": "content", "title": "Wins"},
                            {"role": "content", "title": "Wins, continued"}]},
                {"id": "risks", "title": "Risks",
                 "slides": [{"role": "content", "title": "Risks"},
                            {"role": "content", "title": "Risks, continued"}]},
                {"id": "asks", "title": "Asks",
                 "slides": [{"role": "content", "title": "Asks"},
                            {"role": "content", "title": "Asks, continued"}]},
            ]})
        return json.dumps({"role": "content", "title": "Snapshot",
                           "bullets": ["Agree the price change"], "citations": []})

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)
    try:
        auth = booted.exchange()
        status, _headers, _page = _deck_form(
            booted, auth, recipe="qbr", variant="light",
            brief="the Q3 review")
        assert status == 303
        run_id = booted.server.agents.recent()[0]["id"]
        assert _wait_for_run(booted, run_id)["status"] == "ok"

        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert ">the Q3 review</textarea>" in page
        assert '<option value="qbr" selected>' in page
        assert 'value="starter" aria-label="Starter" checked' in page
        assert 'name="variant" value="light" checked' in page
    finally:
        booted.close()
