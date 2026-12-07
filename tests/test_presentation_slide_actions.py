"""Regenerating one marked slide, and editing one slide's text.

The deck is the artifact: a regeneration fills only the marked slide and
every other slide keeps its part bytes, and an edit is stored in the fills
so a neighbouring regeneration reuses it instead of overwriting it.
"""

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nexuusbot.presentations.packs import load_packs
from nexuusbot.presentations.pipeline import (
    edit_slide_text,
    fill_slots,
    marked_indexes,
    outline_from_plan,
    run_fill,
    slide_fill,
)
from nexuusbot.presentations.writer import (
    package_problems,
    read_parts,
    slide_texts,
)


def _runner(_argv, _timeout):
    """No renderer in this test: the deck file is the proof."""
    return SimpleNamespace(returncode=1)


TABLE = {
    "role": "table", "title": "The quarter in one table",
    "table": {"header": ["Measure", "Reading"],
              "rows": [["Revenue", "1234.5"], ["Target", "1500"], ["Gap", "265.5"]]},
    "citations": [],
}


def _bullets(title: str, points: list[str]) -> dict:
    return {"role": "bullets", "title": title, "bullets": points, "citations": []}


def _planned() -> list[dict]:
    return [
        {"id": "snapshot", "title": "Snapshot", "slides": [
            {"role": "table", "title": "The quarter in one table"}]},
        {"id": "findings", "title": "Findings", "slides": [
            {"role": "bullets", "title": "One move this week"}]},
        {"id": "next", "title": "Next", "slides": [
            {"role": "bullets", "title": "Next steps"}]},
    ]


def _deck(root: Path):
    templates = root / "templates"
    templates.mkdir()
    pack = next(item for item in load_packs(
        registry_root=ROOT / "registry", user_dir=templates) if item.id == "executive")
    return pack, pack.recipe("executive-dark")


def _llm(state: dict):
    def answer(prompt: str, timeout: float = 30) -> str:
        role = next(line.split("Role: ", 1)[1].strip()
                    for line in prompt.splitlines() if line.startswith("Role: "))
        if role == "table":
            if not state.get("table_ok"):
                # A recorded wrong shape: a table role answered with bullets.
                return json.dumps({"role": "table", "title": "The quarter in one table",
                                   "bullets": ["wrong shape"], "citations": []})
            return json.dumps(TABLE)
        if role == "bullets":
            number = state.get("bullets", 0)
            state["bullets"] = number + 1
            return json.dumps(_bullets(
                "One move this week" if number == 0 else "Next steps",
                ["Agree the price change", "Re-bid freight"]))
        raise AssertionError(f"unexpected role {role}")
    return answer


def _slide_parts(parts: dict) -> dict[str, bytes]:
    """Every written slide and notes part, the parts a redo must not touch."""
    return {name: data for name, data in parts.items()
            if (name.startswith("ppt/slides/slide")
                or name.startswith("ppt/notesSlides/notesSlide"))
            and name.endswith(".xml")}


def test_regenerating_one_marked_slide_keeps_every_other_slide_byte_identical():
    state = {"table_ok": False}
    with tempfile.TemporaryDirectory(prefix="agentdesk-marked-") as folder:
        root = Path(folder)
        pack, recipe = _deck(root)
        planned = _planned()
        outline = outline_from_plan(planned, recipe, "Q3 Review")
        decks = root / "decks"
        first, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            _llm(state), 30, decks, runner=_runner, outline=outline,
        )
        assert cause == ""
        assert [row["index"] for row in first["failures"]] == [1]
        before = read_parts((decks / first["folder"] / "deck.pptx").read_bytes())

        state["table_ok"] = True
        second, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            _llm(state), 30, decks, runner=_runner,
            previous=first["fills"], redo={1}, folder_name=first["folder"],
            outline=outline,
        )
        assert cause == "" and second["failures"] == []
        blob = (decks / second["folder"] / "deck.pptx").read_bytes()
        after = read_parts(blob)

        # Every slide and notes part the delivered deck already had is the
        # same part, byte for byte; only the added slide and its notes are new.
        for name, data in _slide_parts(before).items():
            assert after.get(name) == data, name
        assert len([name for name in after if name.startswith("ppt/slides/slide")]) == (
            len([name for name in before if name.startswith("ppt/slides/slide")]) + 1)
        assert package_problems(blob) == []
        texts = [" ".join(row["texts"]) for row in slide_texts(blob)]
        table_at = next(
            at for at, text in enumerate(texts) if "The quarter in one table" in text)
        # The spliced slide lands exactly where the filled slide sat: after its
        # section header and before the next section (the hole is not first).
        assert texts[table_at - 1] == "Snapshot"
        assert texts[table_at + 1] == "Findings"


def test_an_edited_slide_keeps_its_edit_after_a_neighbour_regenerates():
    state = {"table_ok": True}
    with tempfile.TemporaryDirectory(prefix="agentdesk-edit-") as folder:
        root = Path(folder)
        pack, recipe = _deck(root)
        planned = _planned()
        outline = outline_from_plan(planned, recipe, "Q3 Review")
        decks = root / "decks"
        first, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            _llm(state), 30, decks, runner=_runner, outline=outline,
        )
        assert cause == "" and first["failures"] == []

        edited = edit_slide_text(
            first["fills"], 2, title="Margin is the constraint",
            bullets=["Revenue held at 1234.5", "Cost grew faster than sales"])
        # Only the edited slot is a new object; every neighbour is reused.
        assert edited[0][0] is first["fills"][0][0]
        assert edited[1][0] is not first["fills"][1][0]
        assert edited[2][0] is first["fills"][2][0]
        assert slide_fill(edited, 2)["title"] == "Margin is the constraint"

        written, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            _llm(state), 30, decks, runner=_runner,
            previous=edited, redo=set(), folder_name=first["folder"],
            outline=outline,
        )
        assert cause == "" and written["failures"] == []
        texts = [" ".join(row["texts"]) for row in slide_texts(
            (decks / written["folder"] / "deck.pptx").read_bytes())]
        assert any("Margin is the constraint" in text for text in texts)

        # Regenerating a neighbour reuses the edited fill, so the edit stays.
        after, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            _llm(state), 30, decks, runner=_runner,
            previous=written["fills"], redo={1}, folder_name=first["folder"],
            outline=outline,
        )
        assert cause == ""
        assert slide_fill(after["fills"], 2) == slide_fill(written["fills"], 2)
        texts = [" ".join(row["texts"]) for row in slide_texts(
            (decks / after["folder"] / "deck.pptx").read_bytes())]
        assert any("Margin is the constraint" in text for text in texts)


def test_an_edit_does_not_ask_the_model_for_another_hole():
    state = {"table_ok": False}
    with tempfile.TemporaryDirectory(prefix="agentdesk-edit-hole-") as folder:
        root = Path(folder)
        pack, recipe = _deck(root)
        planned = _planned()
        outline = outline_from_plan(planned, recipe, "Q3 Review")
        decks = root / "decks"
        first, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            _llm(state), 30, decks, runner=_runner, outline=outline,
        )
        assert cause == "" and [row["index"] for row in first["failures"]] == [1]
        edited = edit_slide_text(
            first["fills"], 2, title="Margin is the constraint",
            bullets=["Revenue held"])

        def no_call(prompt: str, timeout: float = 30) -> str:
            raise AssertionError("an edit must not fill another slide")

        written, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            no_call, 30, decks, runner=_runner,
            previous=edited, redo=set(), folder_name=first["folder"],
            outline=outline,
        )
        assert cause == ""
        # The unnamed hole stays a hole, still marked, and no model was asked.
        assert slide_fill(written["fills"], 1) is None
        assert [row["index"] for row in written["failures"]] == [1]
        texts = [" ".join(row["texts"]) for row in slide_texts(
            (decks / written["folder"] / "deck.pptx").read_bytes())]
        assert any("Margin is the constraint" in text for text in texts)


def test_editing_refuses_a_slide_that_is_not_there():
    fills = [[{"role": "bullets", "title": "One", "bullets": ["a"]}, None]]
    assert fill_slots(fills) == [(1, 0, 0), (2, 0, 1)]
    assert slide_fill(fills, 2) is None
    for index in (2, 9):
        try:
            edit_slide_text(fills, index, title="Nope")
        except ValueError as exc:
            assert str(index) in str(exc)
        else:
            raise AssertionError(f"slide {index} should not be editable")
    assert marked_indexes([{"index": 1}, {"index": "3"}, {}, {"index": "x"}]) == {1, 3}


# -- the action over the wire: the one existing redo endpoint -----------------

import server_harness
from nexuusbot.presentations.artifact import deck_artifact


def _seeded_run(booted, pack, recipe, planned, outline, delivered):
    """Store one finished deck run, as the pipeline would have."""
    artifact = deck_artifact(
        pack, "dark", "executive-dark", phase="written",
        folder=delivered["folder"], rendered=delivered["rendered"],
        looks=delivered.get("looks") or [], sources=[],
        fit=delivered["fit"], failures=delivered["failures"],
        fills=delivered["fills"], plan=planned, outline=outline,
        timeout=30, title="Q3 Review",
    )
    run_id = booted.server.agents.record(
        "presentation", "the Q3 review", "ok", artifact=artifact)
    return run_id, artifact


def test_the_redo_endpoint_regenerates_one_named_marked_slide():
    state = {"table_ok": False}
    prompts: list[str] = []

    def llm(prompt: str, timeout: float = 30) -> str:
        prompts.append(prompt)
        return _llm(state)(prompt, timeout)

    booted = server_harness.Booted(llm=llm)
    try:
        auth = booted.exchange()
        root = Path(booted.server.presentation_dir)
        pack, recipe = _deck(root)
        planned = _planned()
        outline = outline_from_plan(planned, recipe, "Q3 Review")
        delivered, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            _llm(state), 30, root, runner=_runner, outline=outline,
            folder_name="marked-run",
        )
        assert cause == "" and [row["index"] for row in delivered["failures"]] == [1]
        run_id, _artifact = _seeded_run(
            booted, pack, recipe, planned, outline, delivered)

        # Only a marked slide can be regenerated by name.
        status, _headers, body = booted.post_json(
            f"/agents/runs/{run_id}/redo", {"index": 2}, auth)
        assert status == 400
        assert "not marked" in json.loads(body)["error"]

        state["table_ok"] = True
        prompts.clear()
        status, _headers, body = booted.post_json(
            f"/agents/runs/{run_id}/redo", {"index": 1}, auth)
        assert status == 200, body
        assert prompts and all("Role: table" in prompt for prompt in prompts)
        stored = booted.server.agents.get(run_id)["artifact"]
        assert stored["failures"] == []
    finally:
        booted.close()


def test_the_redo_endpoint_edits_one_slides_text_without_a_model_call():
    def llm(prompt: str, timeout: float = 30) -> str:
        raise AssertionError("an edit must not call the model")

    booted = server_harness.Booted(llm=llm)
    try:
        auth = booted.exchange()
        root = Path(booted.server.presentation_dir)
        pack, recipe = _deck(root)
        planned = _planned()
        outline = outline_from_plan(planned, recipe, "Q3 Review")
        # The deck itself is written with a working model first; only the
        # edit that follows must make no call.
        delivered, cause = run_fill(
            pack, "dark", recipe, planned, [], "the Q3 review", "Q3 Review",
            _llm({"table_ok": True}), 30, root, runner=_runner, outline=outline,
            folder_name="edited-run",
        )
        assert cause == "" and delivered["failures"] == []
        run_id, artifact = _seeded_run(
            booted, pack, recipe, planned, outline, delivered)
        before = read_parts(
            (root / delivered["folder"] / "deck.pptx").read_bytes())

        status, _headers, body = booted.post_json(
            f"/agents/runs/{run_id}/redo",
            {"index": 2, "title": "Margin is the constraint",
             "bullets": ["Revenue held"]}, auth)
        assert status == 200, body
        stored = booted.server.agents.get(run_id)["artifact"]
        assert slide_fill(stored["fills"], 2)["title"] == "Margin is the constraint"
        assert slide_fill(stored["fills"], 2)["bullets"] == ["Revenue held"]
        # Every other slide is still the delivered part, byte for byte.
        after = read_parts((root / delivered["folder"] / "deck.pptx").read_bytes())
        for name, data in _slide_parts(before).items():
            if name in _slide_parts(after) and "lide5" not in name:
                assert after[name] == data, name

        # A hole has no text to edit, and the refusal says so.
        status, _headers, body = booted.post_json(
            f"/agents/runs/{run_id}/redo", {"index": 99, "title": "Nope"}, auth)
        assert status == 400
        assert "no text to edit" in json.loads(body)["error"]
    finally:
        booted.close()
