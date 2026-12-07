"""The deck tools a plugin declares, run by the host and nothing else.

The seam is the tool layer: a catalog built from a template pack's
manifest, four operations with host-owned schemas, and one root folder
that every path stays inside. No plugin code executes.
"""

import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.presentations.tools import (
    ROLE_BODY_FIELDS,
    ROLE_REQUIRED_BODY,
    ROLES,
    ToolError,
    build_deck,
    clean_outline,
    inspect_file,
    render_file,
    resolve_in_root,
    run_tool,
    tool_catalog,
)


def _catalog():
    return {row["name"]: row for row in tool_catalog()}


def test_the_shipped_pack_declares_the_four_deck_tools():
    catalog = _catalog()
    assert list(catalog) == [
        "presentation_outline",
        "presentation_create",
        "presentation_inspect",
        "presentation_render",
    ]
    assert catalog["presentation_create"]["plugin"] == "presentation-starter"
    assert catalog["presentation_create"]["template"] == "starter"
    assert catalog["presentation_create"]["inputSchema"]["additionalProperties"] is False


def test_outline_returns_slides_from_a_brief(tmp_path):
    result = run_tool("presentation_outline", {"brief": "the Q3 business review"}, tmp_path)
    assert result["template"] == "starter"
    assert result["recipe"] == "briefing"
    assert result["outline"]["title"] == "the Q3 business review"
    assert len(result["outline"]["slides"]) >= 3


def test_create_writes_a_valid_deck_under_the_root(tmp_path):
    result = run_tool(
        "presentation_create",
        {"brief": "the Q3 business review", "render": False},
        tmp_path,
    )
    path = tmp_path / result["file"]
    assert path.is_file()
    assert result["file"].startswith("tool-")
    assert result["file"].endswith("/deck.pptx")
    assert result["slides"] >= 3
    assert result["bytes"] > 10_000
    assert zipfile.is_zipfile(path)

    seen = run_tool("presentation_inspect", {"file": result["file"]}, tmp_path)
    assert seen["ok"] is True
    assert seen["problems"] == []
    assert len(seen["slides"]) == result["slides"]


def test_create_uses_a_supplied_outline(tmp_path):
    outline = {
        "title": "A named deck",
        "slides": [
            {"role": "title", "title": "A named deck"},
            {"role": "content", "title": "One point", "bullets": ["Only this"]},
        ],
    }
    result = run_tool("presentation_create", {"outline": outline}, tmp_path)
    seen = run_tool("presentation_inspect", {"file": result["file"]}, tmp_path)
    flat = [text for slide in seen["slides"] for text in slide["texts"]]
    assert "A named deck" in flat
    assert "One point" in flat
    assert "Only this" in flat


def test_create_requires_a_brief_or_an_outline(tmp_path):
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create", {}, tmp_path)
    assert caught.value.status == 400


def test_create_refuses_a_table_slide_whose_body_is_not_a_table(tmp_path):
    """A table role with a bullets body is a 422 that names the role and its shape."""
    outline = {
        "title": "A deck with a wrong shape",
        "slides": [
            {"role": "title", "title": "A deck with a wrong shape"},
            {"role": "table", "title": "The quarter", "bullets": ["not a table"]},
        ],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create", {"outline": outline}, tmp_path)
    assert caught.value.status == 422
    assert "role table" in caught.value.message
    assert "header" in caught.value.message


def test_create_refuses_a_table_slide_over_a_cap(tmp_path):
    """A seven-row table is a 422 that names the cap."""
    outline = {
        "title": "A deck with a long table",
        "slides": [
            {"role": "title", "title": "A deck with a long table"},
            {
                "role": "table",
                "title": "The quarter",
                "table": {
                    "header": ["Measure", "This quarter"],
                    "rows": [[f"Row {index}", "1"] for index in range(7)],
                },
            },
        ],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create", {"outline": outline}, tmp_path)
    assert caught.value.status == 422
    assert "6" in caught.value.message


def test_create_refuses_a_table_row_over_the_cell_cap(tmp_path):
    """A row with six cells is a 422 that names the cell cap."""
    outline = {
        "title": "A deck with a wide table",
        "slides": [
            {"role": "title", "title": "A deck with a wide table"},
            {
                "role": "table",
                "title": "The quarter",
                "table": {
                    "header": ["One", "Two", "Three"],
                    "rows": [
                        ["1", "2", "3"],
                        ["1", "2", "3"],
                        ["1", "2", "3", "4", "5", "6"],
                    ],
                },
            },
        ],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create", {"outline": outline}, tmp_path)
    assert caught.value.status == 422
    assert "row 3" in caught.value.message
    assert "5" in caught.value.message


def test_create_refuses_a_ragged_table_row(tmp_path):
    """A row wider than its header is a 422 that names the slide and the row.

    The writer's tblGrid is one column per header cell, so a ragged row
    would have nowhere to go.
    """
    outline = {
        "title": "A deck with a ragged table",
        "slides": [
            {"role": "title", "title": "A deck with a ragged table"},
            {
                "role": "table",
                "title": "The quarter",
                "table": {
                    "header": ["Measure", "This quarter"],
                    "rows": [
                        ["Revenue", "4.2M"],
                        ["Margin", "61%", "+3 pts"],
                        ["Churn", "1.8%"],
                    ],
                },
            },
        ],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create", {"outline": outline}, tmp_path)
    assert caught.value.status == 422
    assert "Slide 2" in caught.value.message
    assert "row 2" in caught.value.message
    assert "header has 2" in caught.value.message


def test_create_refuses_a_table_role_without_a_table_rule(tmp_path):
    """A template whose recipe carries no table rule is a named 422, not a guess.

    Without its rule a table has no colours or box to draw with, so the
    cells would inherit the layout's theme and can come out unreadable.
    """
    outline = {
        "title": "A table on the starter",
        "slides": [
            {"role": "title", "title": "A table on the starter"},
            {
                "role": "table",
                "title": "The quarter",
                "table": {
                    "header": ["Measure", "This quarter"],
                    "rows": [["Revenue", "4.2M"], ["Churn", "1.8%"], ["Runway", "19 months"]],
                },
            },
        ],
    }
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_create", {"outline": outline}, tmp_path)
    assert caught.value.status == 422
    assert "role table" in caught.value.message
    assert "table rule" in caught.value.message
    assert "'starter'" in caught.value.message


def test_an_unknown_tool_is_a_404(tmp_path):
    with pytest.raises(ToolError) as caught:
        run_tool("presentation.delete", {}, tmp_path)
    assert caught.value.status == 404


def test_a_tool_no_pack_declares_is_not_runnable(tmp_path):
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_outline", {"brief": "x"}, tmp_path, packs=[])
    assert caught.value.status == 404
    assert "declares" in caught.value.message


def test_an_unknown_field_is_refused(tmp_path):
    with pytest.raises(ToolError) as caught:
        run_tool("presentation_outline", {"brief": "x", "shell": "rm -rf"}, tmp_path)
    assert caught.value.status == 400
    assert "shell" in caught.value.message


def test_an_unknown_recipe_is_a_404(tmp_path):
    with pytest.raises(ToolError) as caught:
        run_tool(
            "presentation_outline",
            {"brief": "x", "recipe": "no-such-recipe"},
            tmp_path,
        )
    assert caught.value.status == 404


def test_resolve_in_root_refuses_traversal_and_absolute_paths(tmp_path):
    (tmp_path / "deck.pptx").write_bytes(b"x")
    for raw in ("../deck.pptx", "/etc/passwd", "C:/deck.pptx", "C:\\deck.pptx", ""):
        with pytest.raises(ToolError) as caught:
            resolve_in_root(tmp_path, raw)
        assert caught.value.status in (400, 404)
    assert resolve_in_root(tmp_path, "deck.pptx").name == "deck.pptx"


def test_resolve_in_root_can_allow_a_pdf_for_download(tmp_path):
    (tmp_path / "preview").mkdir()
    (tmp_path / "preview" / "deck.pdf").write_bytes(b"%PDF")
    found = resolve_in_root(tmp_path, "preview/deck.pdf", suffixes=(".pptx", ".pdf", ".png"))
    assert found.name == "deck.pdf"
    with pytest.raises(ToolError):
        resolve_in_root(tmp_path, "preview/deck.pdf")


def test_render_without_an_office_renderer_says_so(tmp_path):
    created = run_tool("presentation_create", {"brief": "the Q3 review"}, tmp_path)
    result = run_tool("presentation_render", {"file": created["file"]}, tmp_path)
    assert result["file"] == created["file"]
    assert result["renderer"] in ("none", "powerpoint", "libreoffice")
    if result["renderer"] == "none":
        assert result["pdf"] == ""
        assert result["images"] == []
        assert result["note"]


def test_inspect_says_what_is_wrong_with_a_broken_package(tmp_path):
    broken = tmp_path / "broken.pptx"
    with open(broken, "wb") as handle:
        with zipfile.ZipFile(handle, "w") as archive:
            archive.writestr("hello.txt", "not a deck")
    result = inspect_file(broken)
    assert result["ok"] is False
    assert result["problems"]


def test_build_deck_refuses_an_unknown_variant(tmp_path):
    pack = next(pack for pack in _packs())
    with pytest.raises(ToolError) as caught:
        build_deck(
            {"title": "x", "slides": [{"role": "title", "title": "x"}]},
            pack, "briefing", "neon", tmp_path,
        )
    assert caught.value.status == 400


# A value of the wrong type for each required body field: a mapping where
# the role wants a list, a list where it wants an object.
_WRONG_TYPE = {
    "bullets": {"not": "a list"},
    "columns": "not a list",
    "comparison": [],
    "table": [],
    "metrics": {},
    "bignum": [],
    "bars": [],
    "timeline": {},
    "matrix": [],
    "pillars": {},
    "steps": {},
    "quote": [],
}


def _example(role: str) -> dict:
    from nexuusbot.presentations.pipeline import _ROLE_EXAMPLES

    return json.loads(json.dumps(_ROLE_EXAMPLES[role]))


def test_the_role_schema_is_the_one_role_list():
    assert ROLES == set(ROLE_BODY_FIELDS)
    # Required is derived, not a second list: every role with a body except
    # the two furniture bodies. A role silently dropped here fails this.
    assert ROLE_REQUIRED_BODY == {
        role: fields[0]
        for role, fields in ROLE_BODY_FIELDS.items()
        if fields and role not in ("title", "closing")
    }


def test_an_empty_content_body_is_refused_with_a_reason():
    """A content slide with no bullets used to pass and become generic
    placeholder text; it is now a named refusal the repair can act on."""
    with pytest.raises(ToolError) as caught:
        clean_outline({"title": "Example", "slides": [
            {"role": "content", "title": "Nothing to say", "bullets": []},
        ]}, "Example")
    assert caught.value.status == 422
    assert "content" in caught.value.message
    assert "bullets" in caught.value.message


@pytest.mark.parametrize("role", sorted(ROLE_BODY_FIELDS))
def test_every_role_in_the_schema_has_a_valid_example(role):
    clean_outline({"title": "Example", "slides": [_example(role)]}, "Example")


@pytest.mark.parametrize("role, field", sorted(ROLE_REQUIRED_BODY.items()))
def test_the_role_schema_rejects_a_missing_body(role, field):
    example = _example(role)
    example.pop(field)
    with pytest.raises(ToolError) as caught:
        clean_outline({"title": "Example", "slides": [example]}, "Example")
    assert caught.value.status in (400, 422)
    assert role in caught.value.message


@pytest.mark.parametrize("role, field", sorted(ROLE_REQUIRED_BODY.items()))
def test_the_role_schema_rejects_a_wrong_body_type(role, field):
    example = _example(role)
    example[field] = _WRONG_TYPE[field]
    with pytest.raises(ToolError) as caught:
        clean_outline({"title": "Example", "slides": [example]}, "Example")
    assert caught.value.status in (400, 422)


def _packs():
    from nexuusbot.presentations.packs import load_packs

    return load_packs()
