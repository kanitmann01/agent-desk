"""The deck file: a shell plus an outline comes back as a .pptx someone can open.

The seam is the package itself (slide text, notes, relationships) and the
download route. A title-only shell is a synthetic fixture with no brand strings.
"""

import io
import json
import re
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.presentations.ooxml import build_shell, pack_zip, read_parts
from nexuusbot.presentations.writer import (
    content_point_size, outline_for, package_problems, slide_texts, write_deck,
)

PACK = ROOT / "registry" / "plugins" / "presentation-starter"
RECIPE = json.loads((PACK / "recipes" / "briefing.json").read_text(encoding="utf-8"))
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def _scripted_llm():
    """Plan and fill replies so the download test does not need a network."""
    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({
            "title": "From the mock",
            "bullets": ["Prepared from the desk."],
            "citations": [],
        })
    return llm


def test_the_notes_master_id_is_in_the_schema_range():
    """The notes master id is at least 2147483648, or PowerPoint refuses the deck.

    ECMA-376 gives notesMasterId the ST_SlideMasterId range, whose floor is
    2147483648. LibreOffice opens a deck under the floor; PowerPoint calls
    the whole package corrupt (0x80070570), which is how the 031-2 render
    proof failed on this machine before the writer was fixed.
    """
    import re

    shell = (PACK / "shells" / "starter-dark.pptx").read_bytes()
    blob = write_deck(shell, RECIPE, outline_for("the Q3 review", RECIPE))
    presentation = read_parts(blob)["ppt/presentation.xml"].decode("utf-8")
    match = re.search(r'<p:notesMasterId id="(\d+)"', presentation)
    assert match is not None, "a deck with notes must declare a notes master"
    assert int(match.group(1)) >= 2147483648


def test_the_notes_master_gets_its_own_theme_part():
    """The notes master's theme is not the slide master's theme.

    PowerPoint keys theme parts to masters one to one. A notes master whose
    theme relationship points at the slide master's theme makes PowerPoint
    reject the whole package as corrupt (0x80070570); LibreOffice opens it,
    which is why only the PowerPoint leg of the 031-2 render proof failed.
    """
    import re

    shell = (PACK / "shells" / "starter-dark.pptx").read_bytes()
    blob = write_deck(shell, RECIPE, outline_for("the Q3 review", RECIPE))
    parts = read_parts(blob)

    def theme_target(rels_name):
        rels = parts[rels_name].decode("utf-8")
        match = re.search(r'Type="[^"]*/theme" Target="([^"]+)"', rels)
        assert match is not None, f"{rels_name} must link a theme"
        return match.group(1)

    master_theme = theme_target("ppt/slideMasters/_rels/slideMaster1.xml.rels")
    notes_theme = theme_target("ppt/notesMasters/_rels/notesMaster1.xml.rels")
    assert notes_theme != master_theme
    theme_part = "ppt/theme/" + notes_theme.split("/")[-1]
    assert theme_part in parts
    assert 'PartName="/ppt/theme/' in parts["[Content_Types].xml"].decode("utf-8")


def test_a_starter_deck_reopens_with_the_recipe_order_and_notes():
    shell = (PACK / "shells" / "starter-dark.pptx").read_bytes()
    before = read_parts(shell)
    blob = write_deck(shell, RECIPE, outline_for("the Q3 review", RECIPE))
    assert package_problems(blob) == []
    rows = slide_texts(blob)
    assert rows[0]["texts"] == ["the Q3 review"]
    assert rows[1]["texts"] == ["Context"]
    assert "Prepared from the desk." in rows[2]["texts"]
    assert rows[2]["notes"] == "Sources: none supplied for this preview."
    assert rows[-1]["texts"] == ["Thank you"]
    assert all("Title goes here" not in " ".join(row["texts"]) for row in rows)
    after = read_parts(blob)
    for name, data in before.items():
        if "slideLayout" in name or "slideMaster" in name:
            assert after[name] == data


def test_starter_dark_placeholder_runs_keep_the_layout_ink():
    shell = (PACK / "shells" / "starter-dark.pptx").read_bytes()
    blob = write_deck(shell, RECIPE, outline_for("the Q3 review", RECIPE))
    slide = read_parts(blob)["ppt/slides/slide3.xml"].decode("utf-8")
    title, body = slide.split('name="Body"', 1)
    for region in (title, body):
        assert '<a:solidFill><a:srgbClr val="F4F4F2"/></a:solidFill>' in region


def _theme_slots(parts: dict) -> tuple[dict, dict]:
    theme = parts["ppt/theme/theme1.xml"].decode("utf-8")
    slots = {
        name: value.upper()
        for name, value in re.findall(
            r'<a:(\w+)><a:srgbClr val="([0-9A-Fa-f]{6})"/>', theme)
    }
    master = parts["ppt/slideMasters/slideMaster1.xml"].decode("utf-8")
    clr_map = dict(re.findall(
        r'(\w+)="(\w+)"', re.search(r"<p:clrMap\b([^/]*)/>", master).group(1)))
    return slots, clr_map


def _resolved_ink(run: str, slots: dict, clr_map: dict) -> str:
    """A run's colour: its own srgb, else its scheme colour, else theme tx1."""
    solid = re.search(r'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', run)
    if solid:
        return solid.group(1).upper()
    scheme = re.search(r'<a:schemeClr val="([^"]+)"/>', run)
    key = scheme.group(1) if scheme else "tx1"
    return slots[clr_map.get(key, key)]


def _layout_bg(xml: str) -> str:
    block = re.search(r"<p:bg>.*?</p:bg>", xml, re.S).group(0)
    return re.search(r'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', block).group(1).upper()


def test_a_starter_dark_deck_keeps_text_off_the_background():
    """Body and title runs, and the theme text they fall back to, clear the bg.

    Dark layouts paint 1C1C1F. A run with no colour of its own uses theme
    tx1, which the colour map sends to dk1. That slot has to be the light
    ink, or a text box and an uncoloured table cell disappear.
    """
    blob = write_deck(
        build_shell(variant="dark", body_placeholder=True),
        RECIPE, outline_for("the Q3 review", RECIPE))
    parts = read_parts(blob)
    slots, clr_map = _theme_slots(parts)
    fallback = slots[clr_map["tx1"]]
    layouts = {
        name: data.decode("utf-8")
        for name, data in parts.items()
        if name.startswith("ppt/slideLayouts/slideLayout") and name.endswith(".xml")
    }
    checked = 0
    for name, xml in layouts.items():
        bg = _layout_bg(xml)
        assert fallback != bg, name
        for shape in re.findall(r"<p:sp>.*?</p:sp>", xml, re.S):
            if 'name="Title"' not in shape and 'name="Body"' not in shape:
                continue
            for run in re.findall(r"<a:r>.*?</a:r>", shape, re.S):
                text = re.search(r"<a:t>([^<]*)</a:t>", run)
                if not text or not text.group(1).strip():
                    continue
                checked += 1
                assert _resolved_ink(run, slots, clr_map) != bg, name
    for name, data in parts.items():
        if not (name.startswith("ppt/slides/slide") and name.endswith(".xml")):
            continue
        rels_name = name.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
        target = re.search(r'Target="([^"]+)"', parts[rels_name].decode("utf-8")).group(1)
        bg = _layout_bg(layouts["ppt/" + target.removeprefix("../")])
        for shape in re.findall(r"<p:sp>.*?</p:sp>", data.decode("utf-8"), re.S):
            if 'name="Title"' not in shape and 'name="Body"' not in shape:
                continue
            for run in re.findall(r"<a:r>.*?</a:r>", shape, re.S):
                text = re.search(r"<a:t>([^<]*)</a:t>", run)
                if not text or not text.group(1).strip():
                    continue
                checked += 1
                assert _resolved_ink(run, slots, clr_map) != bg, name
    assert checked > 0


def test_placeholder_text_ink_ignores_the_shape_fill():
    parts = read_parts(build_shell(variant="dark"))
    layout = parts["ppt/slideLayouts/slideLayout3.xml"].decode("utf-8")
    layout = re.sub(
        r'(<p:cNvPr id="2" name="Title"/>.*?<p:spPr><a:xfrm>.*?</a:xfrm>)',
        r'\1<a:solidFill><a:srgbClr val="123456"/></a:solidFill>',
        layout,
        count=1,
        flags=re.S,
    )
    parts["ppt/slideLayouts/slideLayout3.xml"] = layout.encode("utf-8")
    blob = write_deck(pack_zip(parts), RECIPE, outline_for("the Q3 review", RECIPE))
    slide = read_parts(blob)["ppt/slides/slide3.xml"].decode("utf-8")
    title, body = slide.split('name="Body"', 1)
    assert '<a:solidFill><a:srgbClr val="F4F4F2"/></a:solidFill>' in title
    assert 'val="123456"' not in title
    assert '<a:solidFill><a:srgbClr val="F4F4F2"/></a:solidFill>' in body


def test_a_title_only_shell_is_filled_in_the_recipe_region():
    shell = build_shell(variant="light", body_placeholder=False)
    blob = write_deck(shell, RECIPE, outline_for("a competitor note", RECIPE))
    assert package_problems(blob) == []
    parts = read_parts(blob)
    content = parts["ppt/slides/slide3.xml"].decode("utf-8")
    assert 'name="Body"' in content
    assert 'type="body"' not in content
    assert 'x="822960"' in content and 'y="1554480"' in content
    joined = b"\n".join(parts.values()).decode("utf-8", "replace").lower()
    assert "title goes here" not in joined


def test_the_download_serves_only_the_run_file(tmp_path):
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
        booted.server.llm = _scripted_llm()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing"},
            auth,
        )
        payload = json.loads(body)
        assert status == 200 and payload["status"] == "ok"
        run_id = payload["id"]
        status, headers, blob = booted.request("GET", f"/agents/runs/{run_id}/download", auth)
        assert status == 200
        assert headers["Content-Type"] == PPTX
        assert 'attachment; filename="deck.pptx"' in headers["Content-Disposition"]
        assert package_problems(blob) == []
        assert slide_texts(blob)[0]["texts"] == ["The Q3 Review"]
        rows = [row for row in audit_store.entries(booted.server.audit_conn)
                if row["action"] == "agents.download"]
        assert len(rows) == 1
        assert rows[0]["target"] == "presentation"
        assert "the Q3 review" not in rows[0]["detail"]
        # A foreign path, and a run that never wrote a file, are both a 404.
        status, _h, _b = booted.request("GET", f"/agents/runs/{run_id}/../download", auth)
        assert status == 404
        status, _h, _b = booted.request("GET", "/agents/runs/999/download", auth)
        assert status == 404
        outside = Path(booted.server.presentation_dir) / "escape.pptx"
        outside.write_bytes(b"nope")
        stored = booted.server.agents.get(run_id)
        stored["artifact"]["file"] = "../escape.pptx"
        # The store row is what the route reads; rewrite it through the store's connection.
        booted.server.agents.conn.execute(
            "UPDATE agent_runs SET artifact = ? WHERE id = ?",
            (json.dumps(stored["artifact"]), run_id),
        )
        booted.server.agents.conn.commit()
        status, _h, _b = booted.request("GET", f"/agents/runs/{run_id}/download", auth)
        assert status == 404
    finally:
        booted.close()


def test_the_pdf_and_pptx_download_routes_return_attachment_files():
    """Both run links return their stored bytes with download headers."""
    def fake_renderer(argv, timeout):
        out = Path(argv[argv.index("--outdir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "deck.pdf").write_bytes(b"%PDF-1.4\n")
        (out / "slide1.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        return SimpleNamespace(returncode=0, renderer="test")

    booted = server_harness.Booted(llm=_scripted_llm())
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_runner = fake_renderer
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing"},
            auth,
        )
        payload = json.loads(body)
        assert status == 200 and payload["status"] == "ok", payload
        assert payload["artifact"]["pdf"]
        run_id = payload["id"]
        status, headers, pdf = booted.request(
            "GET", f"/agents/runs/{run_id}/download?part=pdf", auth,
        )
        assert status == 200
        assert headers["Content-Type"] == "application/pdf"
        assert headers["Content-Disposition"] == 'attachment; filename="deck.pdf"'
        assert pdf == b"%PDF-1.4\n"
        status, headers, deck = booted.request(
            "GET", f"/agents/runs/{run_id}/download", auth,
        )
        assert status == 200
        assert headers["Content-Type"] == PPTX
        assert headers["Content-Disposition"] == 'attachment; filename="deck.pptx"'
        assert package_problems(deck) == []
        status, _h, page = booted.request("GET", "/agents", auth)
        assert status == 200
        assert f"/agents/runs/{run_id}/download?part=pdf".encode() in page
    finally:
        booted.close()


def test_the_writer_refuses_a_deck_without_content_slides():
    """Title and closing alone are a failed presentation, not a successful file."""
    outline = {"title": "No material", "slides": [
        {"role": "title", "title": "No material"},
        {"role": "closing"},
    ]}
    with pytest.raises(ValueError, match="content slide"):
        write_deck(build_shell(), RECIPE, outline)


def test_the_writer_refuses_an_empty_content_body():
    """A heading with no body cannot stand in for sourced content."""
    outline = {"title": "No material", "slides": [
        {"role": "title", "title": "No material"},
        {"role": "content", "title": "Nothing to say", "bullets": []},
        {"role": "closing"},
    ]}
    with pytest.raises(ValueError, match="content slide"):
        write_deck(build_shell(), RECIPE, outline)


def test_a_dark_layout_keeps_its_art_footer_and_readable_text():
    shell = _dark_shell_with_art()
    before = read_parts(shell)
    outline = outline_for("a launch note \x0bwith a break", RECIPE)
    outline["slides"][0]["title"] = "Launch \x00note"
    blob = write_deck(shell, RECIPE, outline)
    assert package_problems(blob) == []
    after = read_parts(blob)
    for name, data in before.items():
        if "slideLayout" in name or "slideMaster" in name or name == "ppt/media/art.png":
            assert after[name] == data
    slide = after["ppt/slides/slide1.xml"].decode("utf-8")
    assert "Launch note" in slide
    assert "\x00" not in slide and "\x0b" not in slide
    assert "<p:bg>" not in slide
    assert "1C1C1F" not in slide
    assert "Arial" not in slide
    assert 'name="Art"' not in slide
    assert 'name="Footer"' not in slide
    assert "Page footer" in after["ppt/slideLayouts/slideLayout1.xml"].decode("utf-8")
    assert "SAMPLE NOTE LEAK" not in "\n".join(
        data.decode("utf-8", "replace") for data in after.values()
    )
    assert "ppt/media/sample-only.png" not in after
    assert "docProps/thumbnail.jpeg" not in after
    notes_rels = after["ppt/notesMasters/_rels/notesMaster1.xml.rels"].decode("utf-8")
    assert "relationships/theme" in notes_rels
    assert b"KEEPNOTESMASTER" in after["ppt/notesMasters/notesMaster1.xml"]


def test_an_unknown_layout_is_not_named_in_the_error():
    recipe = {"id": "briefing", "slides": [{"role": "title", "layout": "Missing Layout"}]}
    try:
        write_deck(build_shell(), recipe, {"title": "x", "slides": [{"role": "title", "title": "x"}]})
    except ValueError as exc:
        message = str(exc)
    else:
        raise AssertionError("expected ValueError")
    assert "Missing" not in message
    assert "no layout named" not in message


def test_package_problems_catches_duplicates_missing_types_and_skips_external_links():
    good = write_deck(build_shell(), RECIPE, outline_for("a note", RECIPE))
    parts = read_parts(good)
    rels = parts["ppt/_rels/presentation.xml.rels"].decode("utf-8")
    rels = rels.replace(
        "</Relationships>",
        '<Relationship Id="rIdExt" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
        'Target="https://example.com/deck" TargetMode="External"/></Relationships>',
    )
    parts["ppt/_rels/presentation.xml.rels"] = rels.encode("utf-8")
    assert package_problems(pack_zip(parts)) == []
    broken = dict(parts)
    broken["ppt/media/orphan.bin"] = b"not-typed"
    problems = package_problems(pack_zip(broken))
    assert any("no content type" in item for item in problems)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("ppt/slides/slide1.xml", b"<p/>")
        archive.writestr("ppt/slides/slide1.xml", b"<p/>")
    assert any("duplicate" in item for item in package_problems(buf.getvalue()))


def test_an_untyped_or_obj_placeholder_is_the_body_at_least_14_pt():
    for ph in ('<p:ph idx="1"/>', '<p:ph type="obj" idx="1"/>'):
        shell = _shell_with_body_tag(ph, "800")
        outline = outline_for("a note", RECIPE)
        outline["slides"][2]["bullets"] = ["Kept \ud800word"]
        blob = write_deck(shell, RECIPE, outline)
        assert package_problems(blob) == []
        slide = read_parts(blob)["ppt/slides/slide3.xml"].decode("utf-8")
        assert 'idx="1"' in slide
        assert 'type="body"' not in slide
        assert 'sz="1400"' in slide
        assert 'indent="-285750"' in slide
        assert "Kept word" in slide
        assert "\ud800" not in slide
        assert content_point_size(shell, RECIPE) == 14
    larger = _shell_with_body_tag('<p:ph idx="1"/>', "1800")
    assert content_point_size(larger, RECIPE) == 18
    written = read_parts(write_deck(larger, RECIPE, outline_for("a note", RECIPE)))
    body = written["ppt/slides/slide3.xml"].decode("utf-8")
    assert 'sz="1800"' not in body
    assert 'sz="1400"' not in body


def test_master_text_styles_set_the_title_and_body_size():
    shell = _office_style_shell()
    blob = write_deck(shell, RECIPE, outline_for("a note", RECIPE))
    assert package_problems(blob) == []
    parts = read_parts(blob)
    slide = parts["ppt/slides/slide3.xml"].decode("utf-8")
    title, body = slide.split('name="Body"', 1)
    assert "sz=" not in title
    assert "sz=" not in body
    assert content_point_size(shell, RECIPE) == 32
    from nexuusbot.presentations.writer import _resolved_pt, _find_layout, _placeholder
    layout = _find_layout(parts, "Content")
    # The written package still has the master styles. Resolve from the shell.
    shell_parts = read_parts(shell)
    layout = _find_layout(shell_parts, "Title Slide")
    title_ph = _placeholder(shell_parts[layout], "ctrTitle")
    assert _resolved_pt(shell_parts, layout, title_ph["ph"]) == 44


def _shell_with_body_tag(ph: str, hundredths: str) -> bytes:
    """The starter shell with the content body placeholder rewritten."""
    parts = read_parts(build_shell())
    layout = parts["ppt/slideLayouts/slideLayout3.xml"].decode("utf-8")
    layout = layout.replace('<p:ph type="body" idx="1"/>', ph)
    layout = layout.replace('sz="1400"', f'sz="{hundredths}"')
    parts["ppt/slideLayouts/slideLayout3.xml"] = layout.encode("utf-8")
    return pack_zip(parts)


def _office_style_shell() -> bytes:
    """A Title and Content shell whose sizes live only on the master.

    Layout placeholders declare no size. The master text styles say
    44 pt for titles and 32 pt for body text, which is what a default
    Office template does.
    """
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
    master = master.replace("</p:sldMaster>", styles + "</p:sldMaster>")
    parts["ppt/slideMasters/slideMaster1.xml"] = master.encode("utf-8")
    return pack_zip(parts)


def _dark_shell_with_art() -> bytes:
    """A dark layout with art and a footer. No brand names, no brand colours."""
    parts = read_parts(build_shell(variant="dark"))
    layout = parts["ppt/slideLayouts/slideLayout1.xml"].decode("utf-8")
    art = (
        '<p:sp><p:nvSpPr><p:cNvPr id="7" name="Art"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="100" cy="100"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:sp>'
        '<p:sp><p:nvSpPr><p:cNvPr id="8" name="Footer"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="100" cy="40"/></a:xfrm></p:spPr>'
        '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="en-US" dirty="0">'
        '<a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:rPr>'
        '<a:t>Page footer</a:t></a:r></a:p></p:txBody></p:sp>'
    )
    layout = layout.replace('val="1C1C1F"', 'val="111111"').replace("</p:spTree>", art + "</p:spTree>")
    parts["ppt/slideLayouts/slideLayout1.xml"] = layout.encode("utf-8")
    parts["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = (
        parts["ppt/slideLayouts/_rels/slideLayout1.xml.rels"].decode("utf-8").replace(
            "</Relationships>",
            '<Relationship Id="rIdArt" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            'Target="../media/art.png"/></Relationships>',
        )
    ).encode("utf-8")
    parts["ppt/media/art.png"] = b"\x89PNG-art"
    parts["ppt/media/sample-only.png"] = b"\x89PNG-sample"
    parts["ppt/slides/_rels/slide1.xml.rels"] = (
        parts["ppt/slides/_rels/slide1.xml.rels"].decode("utf-8").replace(
            "</Relationships>",
            '<Relationship Id="rIdSample" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            'Target="../media/sample-only.png"/>'
            '<Relationship Id="rIdNotes" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" '
            'Target="../notesSlides/notesSlide1.xml"/></Relationships>',
        )
    ).encode("utf-8")
    parts["ppt/notesSlides/notesSlide1.xml"] = b'<p:notes xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree><a xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:t>SAMPLE NOTE LEAK</a:t></a></p:spTree></p:cSld></p:notes>'
    parts["ppt/notesSlides/_rels/notesSlide1.xml.rels"] = (
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>'
    )
    parts["ppt/notesMasters/notesMaster1.xml"] = (
        b'<p:notesMaster xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        b"KEEPNOTESMASTER</p:notesMaster>"
    )
    parts["ppt/notesMasters/_rels/notesMaster1.xml.rels"] = (
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>'
    )
    parts["docProps/thumbnail.jpeg"] = b"\xff\xd8\xff-thumb"
    types = parts["[Content_Types].xml"].decode("utf-8")
    if 'Extension="png"' not in types:
        types = types.replace(
            "</Types>",
            '<Default Extension="png" ContentType="image/png"/>'
            '<Default Extension="jpeg" ContentType="image/jpeg"/></Types>',
        )
    parts["[Content_Types].xml"] = types.encode("utf-8")
    return pack_zip(parts)


# --- Title fitting: the written title shrinks or wraps inside its box. ---

LONGEST_TITLE = "Operational resilience across the three regional delivery hubs"


def _shell_with_a_narrow_title(width_inches: float) -> bytes:
    """The starter shell with its Content title placeholder narrowed."""
    parts = read_parts(build_shell())
    layout = parts["ppt/slideLayouts/slideLayout3.xml"].decode("utf-8")
    layout = layout.replace(
        '<a:ext cx="10881360" cy="1005840"/>',
        f'<a:ext cx="{int(width_inches * 914400)}" cy="1005840"/>',
        1,
    )
    parts["ppt/slideLayouts/slideLayout3.xml"] = layout.encode("utf-8")
    return pack_zip(parts)


def _title_shape(blob: bytes, index: int = 2) -> str:
    slide = read_parts(blob)[f"ppt/slides/slide{index}.xml"].decode("utf-8")
    return slide.split('name="Body"', 1)[0]


def test_a_long_title_shrinks_and_wraps_before_the_body():
    """A 3-inch title box: the 62-character title is two paragraphs at 14 pt.

    The body starts at y=1554480 EMU (1.7 in); two lines of 14 pt are
    33.6 pt (0.47 in) from the title's y=0.45 in, so the title ends well
    above the body.
    """
    blob = write_deck(_shell_with_a_narrow_title(3.0), RECIPE,
                      {"title": "Q3", "slides": [
                          {"role": "title", "title": "Q3"},
                          {"role": "content", "title": LONGEST_TITLE, "bullets": ["One point."]},
                          {"role": "closing"},
                      ]})
    assert package_problems(blob) == []
    title = _title_shape(blob)
    assert title.count("<a:p>") == 2
    assert 'sz="1400"' in title
    height_pt = 2 * 14 * 1.2
    body_top_pt = (1554480 - 411480) / 914400 * 72
    assert height_pt <= body_top_pt


def test_a_short_title_keeps_one_paragraph_and_the_layout_size():
    blob = write_deck(build_shell(), RECIPE, {"title": "Q3", "slides": [
        {"role": "title", "title": "Q3"},
        {"role": "content", "title": "Context", "bullets": ["One point."]},
        {"role": "closing"},
    ]})
    title = _title_shape(blob)
    assert title.count("<a:p>") == 1
    assert "sz=" not in title


def test_a_title_with_no_inherited_size_is_written_at_the_fitted_size():
    """No layout size to inherit: the fit's size is explicit, not a blind 14 pt."""
    from nexuusbot.presentations.writer import _title_run
    assert 'sz="2400"' in _title_run("Q3", 24, None, None)
    # When the fit kept the inherited size, the run still inherits it.
    assert "sz=" not in _title_run("Q3", 24, 24, None)
