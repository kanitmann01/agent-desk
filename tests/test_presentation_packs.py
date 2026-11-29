"""Template packs: the shipped starter, the user directory, the picker, the leak check.

The seam is the agents page and the run route. A pack the loader does not
list cannot be chosen, and a denylisted fingerprint fails the scan.
"""

import hashlib
import io
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.llm import NO_ENDPOINT_CAUSE
from nexuusbot.presentations import leak
from nexuusbot.presentations.leak import load_hashes, scan
from nexuusbot.presentations.ooxml import (
    SAMPLE_TEXT, build_executive_shell, build_minimal_shell, build_shell,
    build_working_shell, executive_recipe, minimal_recipe, pack_zip, read_parts,
    working_recipe,
)
from nexuusbot.presentations.packs import load_packs
from nexuusbot.presentations.thumbs import thumbnail_from_render, variant_thumb
from nexuusbot.presentations.tools import inspect_file, run_tool
from nexuusbot.registry.install import install_from_registry, tree_digest
from nexuusbot.registry.index import load_index
from nexuusbot.validator.core import validate_plugin

PACK = ROOT / "registry" / "plugins" / "presentation-starter"
TEMPLATES = ROOT / "registry" / "plugins" / "presentation-templates"
EVIDENCE = ROOT / "docs" / "evidence" / "2026-11-28-presentation-templates"
REGISTRY = ROOT / "registry"
TEMPLATE_ORDER = ["starter", "executive", "working", "minimal"]
TEMPLATE_SOURCES = {
    "executive": (EVIDENCE / "031-3-executive" / "thumbs",
                  build_executive_shell, executive_recipe),
    "working": (EVIDENCE / "working-session" / "thumbs",
                build_working_shell, working_recipe),
    "minimal": (EVIDENCE / "031-5-minimal" / "thumbs",
                build_minimal_shell, minimal_recipe),
}


def _scripted_llm():
    """A plan and a fill the writer can turn into a deck, with no network."""
    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            if '"id": "snapshot"' in prompt or "Period snapshot" in prompt:
                return json.dumps({"sections": [
                    {"id": "snapshot", "title": "Period snapshot"},
                    {"id": "performance", "title": "Performance vs plan"},
                    {"id": "wins", "title": "Wins"},
                    {"id": "risks", "title": "Risks"},
                    {"id": "asks", "title": "Priorities and asks"},
                ]})
            if "competitor-brief" in prompt:
                return json.dumps({"sections": [
                    {"id": "landscape", "title": "Landscape"},
                    {"id": "profile", "title": "Competitor profile"},
                    {"id": "gaps", "title": "Strengths and gaps"},
                    {"id": "implications", "title": "Implications"},
                    {"id": "moves", "title": "Recommended moves"},
                ]})
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({
            "title": "From the mock",
            "bullets": ["Prepared from the desk.", "One idea on the slide."],
            "citations": [],
        })
    return llm


def _same_parts(shipped: bytes, built: bytes) -> bool:
    """Whether two .pptx packages carry the same parts.

    Whole-file bytes are not the identity of a shell: the deflate stream
    inside the zip container depends on the zlib in use (zlib-ng on
    Python 3.14 deflates to different bytes than the stock encoder), so
    the comparison is the OOXML itself: same part names, same part bytes.
    """
    return read_parts(shipped) == read_parts(built)


def _ready(env):
    env.server.llm_endpoint = "http://127.0.0.1:9/v1"
    env.server.llm = _scripted_llm()


def test_the_shipped_starter_validates_and_pins_its_digest():
    verdict = validate_plugin(PACK)
    assert verdict.ok, verdict.failures
    index = load_index((REGISTRY / "index.json").read_text(encoding="utf-8"))
    entry = index.plugin("presentation-starter")
    release = entry.release_for("0.1.0")
    assert release.sha256 == tree_digest(PACK)
    assert release.source == "local"
    assert release.signature == ""
    excel = index.plugin("excel-report").release_for("0.1.0")
    assert excel.signature == release.signature


def test_the_shipped_template_pack_is_declarative_and_validates():
    manifest = json.loads((TEMPLATES / "manifest.json").read_text(encoding="utf-8"))
    starter = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["class"] == "declarative"
    assert manifest["license"] == "Apache-2.0"
    assert manifest["permissions"] == {
        "filesystem": {"read": [], "write": []},
        "network": {"allow": []},
        "llm": {"allow": False},
        "shell": "none",
    }
    assert [tool["name"] for tool in manifest["contributes"]["tools"]] == [
        tool["name"] for tool in starter["contributes"]["tools"]
    ]
    assert [item["id"] for item in manifest["contributes"]["presentationTemplates"]] == [
        "executive", "working", "minimal",
    ]
    verdict = validate_plugin(TEMPLATES)
    assert verdict.ok, verdict.failures


def test_the_shipped_template_assets_match_the_builder_and_committed_renders(tmp_path):
    for template_id, (thumb_dir, builder, recipe_for) in TEMPLATE_SOURCES.items():
        pack = next(item for item in load_packs(REGISTRY, tmp_path)
                    if item.id == template_id)
        for variant in ("dark", "light"):
            shell = pack.shell_path(variant)
            assert shell is not None
            assert read_parts(shell.read_bytes()) == read_parts(builder(variant=variant))
            recipe = json.loads((pack.root / f"recipes/{template_id}-{variant}.json").read_text(
                encoding="utf-8"))
            expected = recipe_for(variant)
            expected["id"] = f"{template_id}-{variant}"
            assert recipe == expected
            thumb = pack.thumb_path(variant)
            assert thumb is not None
            source_name = f"working-{variant}.png" if template_id == "working" else f"{variant}.png"
            assert thumb.read_bytes() == (thumb_dir / source_name).read_bytes()
            width, height = struct.unpack(">II", thumb.read_bytes()[16:24])
            assert (width, height) == (320, 180)


def test_each_shipped_template_builds_in_both_variants(tmp_path):
    packs = load_packs(REGISTRY, tmp_path)
    extras = {
        "executive": {"role": "metrics", "title": "The result",
                      "metrics": [{"label": "Revenue", "value": "on plan", "unit": ""},
                                  {"label": "Margin", "value": "healthy", "unit": ""}]},
        "working": {"role": "steps", "title": "The path",
                    "steps": ["Draft", "Review", "Ship"]},
        "minimal": {"role": "quote", "title": "The principle",
                    "quote": {"quote": "Make the next step clear.",
                              "attribution": "The desk"}},
    }
    for template_id in ("executive", "working", "minimal"):
        for variant in ("dark", "light"):
            result = run_tool(
                "presentation_create",
                {"outline": {"title": "A shipped template",
                             "slides": [{"role": "title", "title": "A shipped template"},
                                        extras[template_id]]},
                 "template": template_id, "recipe": f"{template_id}-{variant}",
                 "variant": variant},
                tmp_path, packs=packs,
            )
            seen = inspect_file(tmp_path / result["file"])
            assert seen["ok"], (template_id, variant, seen["problems"])
            assert extras[template_id]["title"] in [
                text for slide in seen["slides"] for text in slide["texts"]
            ]


def test_installing_the_starter_uses_the_registry_pin(tmp_path):
    record = install_from_registry(
        REGISTRY, "presentation-starter", version="0.1.0", destination=tmp_path,
    )
    assert record["ok"] is True
    assert record["sha256"] == tree_digest(PACK)
    assert (tmp_path / "presentation-starter-0.1.0" / "manifest.json").is_file()


def test_the_shipped_shells_are_the_neutral_builder():
    dark = (PACK / "shells" / "starter-dark.pptx").read_bytes()
    light = (PACK / "shells" / "starter-light.pptx").read_bytes()
    assert _same_parts(dark, build_shell(variant="dark", body_placeholder=True))
    assert _same_parts(light, build_shell(variant="light", body_placeholder=True))
    parts = read_parts(dark)
    joined = b"\n".join(parts.values())
    assert b"Title Slide" in joined and b"Content" in joined
    assert SAMPLE_TEXT.encode() in parts["ppt/slides/slide1.xml"]
    assert b"Thank you" in parts["ppt/slideLayouts/slideLayout4.xml"]


def test_the_starter_thumbnails_are_fresh_renders_not_drawn_stand_ins():
    renders = EVIDENCE / "starter-thumbnails" / "renders"
    for variant in ("dark", "light"):
        thumb = (PACK / "thumbs" / f"{variant}.png").read_bytes()
        assert thumb != variant_thumb(variant), variant
        render = (renders / f"{variant}.png").read_bytes()
        source_width, source_height = struct.unpack(">II", render[16:24])
        assert (source_width, source_height) == (2000, 1125), variant
        assert thumb == thumbnail_from_render(render), variant
        width, height = struct.unpack(">II", thumb[16:24])
        assert (width, height) == (320, 180), variant


def test_document_properties_carry_the_product_name():
    """The fields a reader sees in an exported deck's file properties."""
    blobs = {
        "built dark": build_shell(variant="dark", body_placeholder=True),
        "committed dark": (PACK / "shells" / "starter-dark.pptx").read_bytes(),
        "committed light": (PACK / "shells" / "starter-light.pptx").read_bytes(),
    }
    for label, blob in blobs.items():
        parts = read_parts(blob)
        core = parts["docProps/core.xml"].decode("utf-8")
        app = parts["docProps/app.xml"].decode("utf-8")
        assert "<dc:creator>Nexuus Bot</dc:creator>" in core, label
        assert "<cp:lastModifiedBy>Nexuus Bot</cp:lastModifiedBy>" in core, label
        assert "<Application>Nexuus Bot</Application>" in app, label


def test_the_parts_check_fails_a_tampered_part():
    dark = (PACK / "shells" / "starter-dark.pptx").read_bytes()
    parts = read_parts(dark)
    parts["ppt/slides/slide1.xml"] = parts["ppt/slides/slide1.xml"].replace(
        SAMPLE_TEXT.encode(), b"Tampered title")
    tampered = pack_zip(parts)
    assert tampered != dark
    assert not _same_parts(tampered, dark)


def test_the_loader_lists_the_three_templates_beside_the_starter(tmp_path):
    shipped = load_packs(REGISTRY, tmp_path)
    assert [pack.id for pack in shipped] == ["executive", "minimal", "starter", "working"]
    assert {pack.id: pack.name for pack in shipped} == {
        "starter": "Starter", "executive": "Executive review",
        "working": "Working session", "minimal": "Minimal",
    }
    assert all(pack.source == "shipped" for pack in shipped)
    override = tmp_path / "local-starter"
    override.mkdir()
    manifest = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))
    manifest["contributes"]["presentationTemplates"][0]["name"] = "Desk local"
    (override / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    packs = load_packs(REGISTRY, tmp_path)
    assert [pack.id for pack in packs] == ["executive", "minimal", "starter", "working"]
    assert next(pack for pack in packs if pack.id == "starter").name == "Desk local"
    assert next(pack for pack in packs if pack.id == "starter").source == "installed"


def test_the_leak_check_fails_a_denylisted_token_and_passes_the_starter():
    token = "denylistprobe"
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    empty = load_hashes(ROOT / "tools" / "brand_leak_hashes.txt")
    assert empty == set()
    assert scan([PACK], empty) == []
    assert scan([PACK / "guidance" / "SKILL.md"], {digest}) == []
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as folder:
        path = Path(folder) / "note.txt"
        path.write_text(f"see {token} here", encoding="utf-8")
        assert scan([path], {digest}) == [str(path)]
        media = Path(folder) / "mark.png"
        media.write_bytes(b"not-a-real-image")
        media_hash = hashlib.sha256(media.read_bytes()).hexdigest()
        assert scan([media], {media_hash}) == [str(media)]


def test_a_token_inside_a_pptx_fails_the_leak_check(tmp_path):
    token = "leakprobetoken"
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    inner_png = b"\x89PNG-inner"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("docProps/core.xml", f"<dc:title>{token}</dc:title>")
        archive.writestr("ppt/media/mark.png", inner_png)
    deck = tmp_path / "shell.pptx"
    deck.write_bytes(buf.getvalue())
    assert scan([deck], {digest}) == [str(deck)]
    assert scan([deck], {hashlib.sha256(inner_png).hexdigest()}) == [str(deck)]
    # The committed list stays empty. The hash above exists only in this test.
    assert load_hashes(ROOT / "tools" / "brand_leak_hashes.txt") == set()


def test_an_oversized_deck_part_is_refused_without_being_read(tmp_path, monkeypatch):
    monkeypatch.setattr(leak, "MAX_PART_BYTES", 32)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("ppt/slides/slide1.xml", b"<a:t>plain</a:t>" + b"x" * 64)
    deck = tmp_path / "big.pptx"
    deck.write_bytes(buf.getvalue())
    # The hash set is unrelated. The part is over the cap, so the scan refuses it.
    assert scan([deck], {"unrelated"}) == [str(deck)]


def test_a_thumb_or_shell_outside_the_pack_is_not_served(tmp_path):
    secret = tmp_path / "secret.png"
    secret.write_bytes(b"\x89PNG-secret")
    pack_dir = tmp_path / "templates" / "escape"
    pack_dir.mkdir(parents=True)
    (pack_dir / "manifest.json").write_text(json.dumps({
        "id": "escape",
        "version": "0.1.0",
        "contributes": {"presentationTemplates": [{
            "id": "escape",
            "name": "Escape",
            "variants": {"dark": str(secret), "light": "../secret.png"},
            "recipes": ["../secret.png"],
            "thumbs": {"dark": "../secret.png", "light": str(secret)},
        }]},
    }), encoding="utf-8")
    pack = load_packs(ROOT / "registry", tmp_path / "templates")
    escape = next(item for item in pack if item.id == "escape")
    assert escape.thumb_path("dark") is None
    assert escape.thumb_path("light") is None
    assert escape.shell_path("dark") is None
    assert escape.shell_path("light") is None
    assert escape.recipe("secret") is None


def test_the_picker_is_disabled_until_the_endpoint_is_configured():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        status, _h, body = booted.request("GET", "/agents", auth)
        page = body.decode("utf-8")
        assert status == 200
        assert "Starter" in page
        assert 'value="starter"' in page
        assert "Generic briefing" in page and "QBR" in page and "Competitor brief" in page
        assert 'name="variant"' in page
        assert "/agents/templates/starter/dark.png" in page
        assert NO_ENDPOINT_CAUSE in page
        assert "disabled" in page
        status, headers, png = booted.request("GET", "/agents/templates/starter/dark.png", auth)
        assert status == 200
        assert png.startswith(b"\x89PNG")
        assert headers["Content-Type"].startswith("image/png")
        status, _h, missing = booted.request(
            "GET", "/agents/templates/starter/../../etc/passwd", auth
        )
        assert status == 404
    finally:
        booted.close()


def test_the_picker_lists_four_named_tiles_with_two_thumbs_each():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        status, _headers, body = booted.request("GET", "/agents", auth)
        page = body.decode("utf-8")
        assert status == 200
        tiles = re.findall(r'<label class="template-tile">(.*?)</label>', page, re.S)
        assert len(tiles) == 4
        names = ["Starter", "Executive review", "Working session", "Minimal"]
        for template_id, name, tile in zip(TEMPLATE_ORDER, names, tiles):
            assert f'name="template" value="{template_id}"' in tile
            assert f'aria-label="{name}"' in tile
            assert tile.count("<img ") == 2
            for variant in ("dark", "light"):
                url = f"/agents/templates/{template_id}/{variant}.png"
                assert url in tile
                thumb_status, headers, png = booted.request("GET", url, auth)
                assert thumb_status == 200
                assert headers["Content-Type"].startswith("image/png")
                assert png.startswith(b"\x89PNG")
    finally:
        booted.close()


def test_a_configured_run_records_the_template_variant_and_recipe():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        status, _h, body = booted.request("GET", "/agents", auth)
        page = body.decode("utf-8")
        assert 'class="template-tiles">' in page
        assert 'class="template-tiles" disabled' not in page
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "light", "recipe": "qbr"},
            auth,
        )
        assert status == 200
        payload = json.loads(body)
        assert payload["status"] == "ok"
        artifact = payload["artifact"]
        assert artifact["templateId"] == "starter"
        assert artifact["variant"] == "light"
        assert artifact["recipe"] == "qbr"
        assert artifact["digest"] == tree_digest(PACK)
        assert artifact["phase"] == "written"
        assert artifact["file"].endswith("/deck.pptx")
        status, _h, page = booted.request("GET", "/agents", auth)
        assert b"recipe qbr" in page
        assert b"Download .pptx" in page
    finally:
        booted.close()


def test_the_endpoint_switch_off_disables_the_tiles_with_the_pinned_sentence():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        booted.server.settings.set("endpoint_enabled", False)
        status, _h, body = booted.request("GET", "/agents", auth)
        page = body.decode("utf-8")
        assert status == 200
        assert "turned off in settings" in page
        assert "disabled" in page
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing"},
            auth,
        )
        payload = json.loads(body)
        assert payload["status"] == "degraded"
        assert "turned off in settings" in payload["cause"]
        assert payload["artifact"] is None
    finally:
        booted.close()


def test_a_form_post_records_the_choice_without_javascript():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        raw = "agent=presentation&brief=the+Q3+review&template=starter&variant=dark&recipe=briefing"
        body = raw.encode("utf-8")
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Content-Length": str(len(body)),
            **auth,
        }
        status, headers_out, _b = booted.request("POST", "/agents/run", headers, body)
        assert status == 303
        assert headers_out["Location"].split("?", 1)[0] == "/agents"
        stored = booted.server.agents.recent()
        assert stored[0]["artifact"]["recipe"] == "briefing"
        assert stored[0]["artifact"]["templateId"] == "starter"
    finally:
        booted.close()
