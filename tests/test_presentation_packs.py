"""Template packs: the shipped starter, the user directory, the picker, the leak check.

The seam is the agents page and the run route. A pack the loader does not
list cannot be chosen, and a denylisted fingerprint fails the scan.
"""

import hashlib
import io
import json
import shutil
import struct
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import urlencode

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
from nexuusbot.server.agents_view import pack_rows
from nexuusbot.presentations.thumbs import thumbnail_from_render, variant_thumb
from nexuusbot.presentations.tools import inspect_file, run_tool
from nexuusbot.registry.install import install_from_registry, rollback, tree_digest
from nexuusbot.registry.index import load_index
from nexuusbot.validator.core import validate_plugin

PACK = ROOT / "registry" / "plugins" / "presentation-starter"
TEMPLATES = ROOT / "registry" / "plugins" / "presentation-templates"
EVIDENCE = ROOT / "docs" / "evidence" / "2026-11-28-presentation-templates"
REGISTRY = ROOT / "registry"
SHIPPED_IDS = ["deck-kit", "executive", "minimal", "starter", "working"]
TEMPLATE_ORDER = ["starter", "executive", "working", "minimal", "deck-kit"]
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
    release = entry.release_for(entry.latest)
    assert release.sha256 == tree_digest(PACK)
    # 0.1.0 stays installable: the installer skips a version it already has.
    assert entry.release_for("0.1.0").sha256 == tree_digest(PACK / "0.1.0")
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
        "executive", "working", "minimal", "deck-kit",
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
    version = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))["version"]
    record = install_from_registry(
        REGISTRY, "presentation-starter", version=version, destination=tmp_path,
    )
    assert record["ok"] is True
    assert record["sha256"] == tree_digest(PACK)
    assert (tmp_path / f"presentation-starter-{version}" / "manifest.json").is_file()


def _synthetic_template_registry(tmp_path, releases):
    """A local-release registry carrying one synthetic template pack.

    `releases` is (version, name, template id) per release. The pack reuses
    the shipped starter's shell and briefing recipe so the validator sees a
    complete pack, and the index pins each tree by its own digest.
    """
    registry = tmp_path / "synthetic-registry"
    pinned = []
    for version, name, template_id in releases:
        pack = registry / "plugins" / "deck-kit" / version
        (pack / "shells").mkdir(parents=True)
        (pack / "recipes").mkdir(parents=True)
        (pack / "shells" / "deck-dark.pptx").write_bytes(
            (PACK / "shells" / "starter-dark.pptx").read_bytes())
        (pack / "recipes" / "briefing.json").write_bytes(
            (PACK / "recipes" / "briefing.json").read_bytes())
        manifest = {
            "schemaVersion": 1,
            "id": "deck-kit",
            "name": "Deck kit",
            "version": version,
            "publisher": "acme-tools",
            "class": "declarative",
            "engines": {"dashboardHost": ">=0.1.0 <2.0.0"},
            "license": "MIT",
            "permissions": {
                "filesystem": {"read": [], "write": []},
                "network": {"allow": []},
                "llm": {"allow": False},
                "shell": "none",
            },
            "activationEvents": ["onCommand:presentation"],
            "contributes": {"presentationTemplates": [{
                "id": template_id,
                "name": name,
                "variants": {"dark": "shells/deck-dark.pptx"},
                "recipes": ["recipes/briefing.json"],
            }]},
        }
        (pack / "manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8")
        pinned.append({"version": version, "sha256": tree_digest(pack),
                       "source": "local", "yanked": False})
    index = {
        "schemaVersion": 1,
        "plugins": [{
            "id": "deck-kit", "publisher": "acme-tools",
            "latest": pinned[-1]["version"], "risk": "low",
            "class": "declarative", "releases": pinned,
        }],
    }
    (registry / "index.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return registry


def test_an_installed_template_pack_reaches_the_loader_and_the_picker(
        tmp_path, monkeypatch):
    """The marketplace install directory is a discovery source.

    install_from_registry writes data/plugins/<plugin>-<version>/; the
    loader and the /agents picker must both see the template it carries,
    and an installed plugin without templates must stay out of the picker.
    """
    registry = _synthetic_template_registry(
        tmp_path, [("0.1.0", "Deck kit", "deck-kit")])
    data = tmp_path / "data"
    install_from_registry(registry, "deck-kit", version="0.1.0",
                          destination=data / "plugins")
    install_from_registry(REGISTRY, "competitor-watch", version="0.1.0",
                          destination=data / "plugins")
    installed_root = data / "plugins" / "deck-kit-0.1.0"
    assert (installed_root / "manifest.json").is_file()

    packs = load_packs(REGISTRY, tmp_path / "user", plugins_dir=data / "plugins")
    ids = {pack.id for pack in packs}
    assert "deck-kit" in ids
    assert "competitor-watch" not in ids
    installed = next(pack for pack in packs if pack.id == "deck-kit")
    assert installed.source == "installed"
    assert installed.root == installed_root

    monkeypatch.setenv("AGENTDESK_DATA", str(data))
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        status, _headers, body = booted.request(
            "GET", "/agents", {**auth, "Accept": "application/json"})
        rows = {row["id"]: row for row in json.loads(body)["packs"]}
        assert status == 200
        assert rows["deck-kit"]["name"] == "Deck kit"
        assert "competitor-watch" not in rows
    finally:
        booted.close()


def test_installed_wins_a_shipped_id_and_the_user_dir_wins_the_installed(tmp_path):
    """Precedence: shipped < installed < AGENTDESK_TEMPLATES."""
    registry = _synthetic_template_registry(
        tmp_path, [("0.1.0", "Marketplace minimal", "minimal")])
    data = tmp_path / "data"
    install_from_registry(registry, "deck-kit", version="0.1.0",
                          destination=data / "plugins")
    user_dir = tmp_path / "user"
    user_pack = user_dir / "minimal"
    shutil.copytree(data / "plugins" / "deck-kit-0.1.0", user_pack)
    manifest = json.loads(
        (user_pack / "manifest.json").read_text(encoding="utf-8"))
    manifest["contributes"]["presentationTemplates"][0]["name"] = "Desk minimal"
    (user_pack / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")

    packs = load_packs(REGISTRY, user_dir, plugins_dir=data / "plugins")
    minimal = next(pack for pack in packs if pack.id == "minimal")
    assert minimal.name == "Desk minimal"
    assert minimal.source == "installed"
    assert minimal.root == user_pack

    packs = load_packs(REGISTRY, tmp_path / "empty-user",
                       plugins_dir=data / "plugins")
    minimal = next(pack for pack in packs if pack.id == "minimal")
    assert minimal.name == "Marketplace minimal"
    assert minimal.source == "installed"
    assert minimal.root == data / "plugins" / "deck-kit-0.1.0"


def test_the_lockfile_pointer_decides_which_installed_version_is_live(tmp_path):
    """An update leaves both versions on disk; the lock names the live one."""
    registry = _synthetic_template_registry(
        tmp_path,
        [("0.1.0", "Deck kit one", "deck-kit"),
         ("0.2.0", "Deck kit two", "deck-kit")],
    )
    data = tmp_path / "data"
    destination = data / "plugins"
    install_from_registry(registry, "deck-kit", version="0.1.0",
                          destination=destination)
    install_from_registry(registry, "deck-kit", version="0.2.0",
                          destination=destination)
    assert (destination / "deck-kit-0.1.0").is_dir()
    assert (destination / "deck-kit-0.2.0").is_dir()

    def live():
        packs = load_packs(REGISTRY, tmp_path / "user", plugins_dir=destination)
        return next(pack for pack in packs if pack.id == "deck-kit")

    assert live().version == "0.2.0"
    assert live().name == "Deck kit two"

    rollback(destination, "deck-kit", to_version="0.1.0")
    assert live().version == "0.1.0"
    assert live().name == "Deck kit one"
    assert live().root == destination / "deck-kit-0.1.0"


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


def test_the_loader_lists_the_four_templates_beside_the_starter(tmp_path):
    shipped = load_packs(REGISTRY, tmp_path)
    assert [pack.id for pack in shipped] == SHIPPED_IDS
    assert {pack.id: pack.name for pack in shipped} == {
        "starter": "Starter", "executive": "Executive review",
        "working": "Working session", "minimal": "Minimal",
        "deck-kit": "Deck Kit",
    }
    assert all(pack.source == "shipped" for pack in shipped)
    override = tmp_path / "local-starter"
    override.mkdir()
    manifest = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))
    manifest["contributes"]["presentationTemplates"][0]["name"] = "Desk local"
    (override / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    packs = load_packs(REGISTRY, tmp_path)
    assert [pack.id for pack in packs] == SHIPPED_IDS
    assert next(pack for pack in packs if pack.id == "starter").name == "Desk local"
    assert next(pack for pack in packs if pack.id == "starter").source == "installed"


def _lockfile(parent: Path, document) -> Path:
    plugins = parent / "plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    lock = plugins / "lockfile.json"
    lock.write_text(json.dumps(document), encoding="utf-8")
    return lock


def test_a_lockfile_that_disables_the_pack_plugin_removes_the_pack(tmp_path):
    """The marketplace switch means off. The lockfile names the plugin
    manifest id (`presentation-starter`), not the template id, and a pack
    whose plugin is disabled reaches no consumer, because every one of
    them loads through `load_packs`."""
    lock = _lockfile(tmp_path, {
        "plugins": {"presentation-starter": {"state": "disabled"}}, "graveyard": {},
    })
    assert [pack.id for pack in load_packs(REGISTRY, tmp_path, lockfile=lock)] == [
        "deck-kit", "executive", "minimal", "working",
    ]
    enabled = _lockfile(tmp_path / "enabled", {
        "plugins": {"presentation-starter": {"state": "enabled"}}, "graveyard": {},
    })
    assert [pack.id for pack in load_packs(REGISTRY, tmp_path, lockfile=enabled)] == SHIPPED_IDS


def test_an_absent_or_malformed_lockfile_disables_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    assert [pack.id for pack in load_packs(REGISTRY, tmp_path)] == SHIPPED_IDS
    broken = tmp_path / "plugins" / "lockfile.json"
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text("{not json", encoding="utf-8")
    assert [pack.id for pack in load_packs(REGISTRY, tmp_path, lockfile=broken)] == SHIPPED_IDS
    junk = _lockfile(tmp_path / "junk", {
        "plugins": {"presentation-starter": "disabled"}, "graveyard": {},
    })
    assert [pack.id for pack in load_packs(REGISTRY, tmp_path, lockfile=junk)] == SHIPPED_IDS


def test_a_disabled_installed_pack_is_filtered_by_its_plugin_id(tmp_path):
    """The filter reads each manifest's plugin id in the one shared walker,
    so an installed pack is filtered exactly like a shipped one."""
    override = tmp_path / "local-starter"
    override.mkdir()
    manifest = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))
    manifest["id"] = "local-starter-plugin"
    manifest["contributes"]["presentationTemplates"][0]["name"] = "Desk local"
    (override / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    lock = _lockfile(tmp_path, {
        "plugins": {"local-starter-plugin": {"state": "disabled"}}, "graveyard": {},
    })
    packs = load_packs(REGISTRY, tmp_path, lockfile=lock)
    assert [pack.id for pack in packs] == SHIPPED_IDS
    assert next(pack for pack in packs if pack.id == "starter").source == "shipped"


def test_the_filter_matches_the_manifest_plugin_id_not_the_template_id(tmp_path):
    """A lockfile entry keyed by the template id (`starter`) is not the
    plugin id, so it disables nothing."""
    lock = _lockfile(tmp_path, {"plugins": {"starter": {"state": "disabled"}}, "graveyard": {}})
    assert [pack.id for pack in load_packs(REGISTRY, tmp_path, lockfile=lock)] == SHIPPED_IDS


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
        status, _h, body = booted.request(
            "GET", "/agents", {**auth, "Accept": "application/json"})
        document = json.loads(body)
        assert status == 200
        starter = next(pack for pack in document["packs"] if pack["id"] == "starter")
        assert starter["name"] == "Starter"
        assert starter["variants"]
        assert "Generic briefing" in starter["recipeLabels"].values()
        assert "QBR" in starter["recipeLabels"].values()
        assert document["endpointReady"] is False
        assert document["endpointSentence"] == NO_ENDPOINT_CAUSE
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


def test_the_picker_lists_five_named_templates_with_two_thumbs_each():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        status, _headers, body = booted.request(
            "GET", "/agents", {**auth, "Accept": "application/json"})
        document = json.loads(body)
        assert status == 200
        rows = {row["id"]: row for row in document["packs"]}
        assert [row["id"] for row in document["packs"]] == TEMPLATE_ORDER
        names = ["Starter", "Executive review", "Working session", "Minimal",
                 "Deck Kit"]
        for template_id, name in zip(TEMPLATE_ORDER, names):
            row = rows[template_id]
            assert row["name"] == name
            assert row["thumbs"] == ["dark", "light"]
            for variant in ("dark", "light"):
                url = f"/agents/templates/{template_id}/{variant}.png"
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
        status, _h, body = booted.request(
            "GET", "/agents", {**auth, "Accept": "application/json"})
        assert json.loads(body)["endpointReady"] is True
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
        status, _h, body = booted.request(
            "GET", "/agents", {**auth, "Accept": "application/json"})
        document = json.loads(body)
        assert document["deck"] == {
            "topic": "the Q3 review", "ideas": "", "template": "starter",
            "recipe": "qbr", "variant": "light",
        }
        assert document["runs"][0]["artifact"]["file"].endswith("/deck.pptx")
    finally:
        booted.close()


def test_the_endpoint_switch_off_disables_the_tiles_with_the_pinned_sentence():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        booted.server.settings.set("endpoint_enabled", False)
        status, _h, body = booted.request(
            "GET", "/agents", {**auth, "Accept": "application/json"})
        document = json.loads(body)
        assert status == 200
        assert document["endpointReady"] is False
        assert "turned off in settings" in document["endpointSentence"]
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


def _offered_defaults(packs) -> dict:
    """The recipe and variants each template's picker offers, from the one
    document the SPA reads (the rendered picker is deleted, 037-16)."""
    rows = {row["id"]: row for row in pack_rows(packs)}
    assert set(rows) == {pack.id for pack in packs}
    offered = {}
    for pack in packs:
        row = rows[pack.id]
        ids = {path.rsplit("/", 1)[-1].removesuffix(".json") for path in pack.recipes}
        assert set(row["recipes"]) == ids, pack.id
        assert row["recipes"], pack.id
        assert set(row["variants"]) <= {"dark", "light"}, pack.id
        offered[pack.id] = (row["recipes"][0], row["variants"])
    return offered


def _picker_llm():
    """The scripted plan, plus an empty section list for role-only recipes."""
    base = _scripted_llm()

    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt and "Sections: []" in prompt:
            return json.dumps({"title": "The Q3 Review", "sections": []})
        return base(prompt, timeout)

    return llm


def _post_form(booted, auth, fields):
    data = urlencode(fields).encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(data)),
        **auth,
    }
    return booted.request("POST", "/agents/run", headers, data)


def test_each_offered_recipe_runs_for_dark_and_light():
    """The picker's preselected recipe for a template is valid in both variants.

    Rendering the picker from the loaded packs and posting that default,
    as the form does, must not come back with the choose-a-template notice.
    """
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        booted.server.llm = _picker_llm()
        packs = load_packs()
        offered = _offered_defaults(packs)
        for template_id, (default, variants) in offered.items():
            assert default
            assert variants, template_id
            for variant in variants:
                fields = {
                    "agent": "presentation",
                    "brief": "the Q3 review",
                    "template": template_id,
                    "variant": variant,
                    "sources_form": "1",
                }
                fields.update({f"recipe-{tid}": recipe
                               for tid, (recipe, _variants) in offered.items()})
                status, headers, body = _post_form(booted, auth, fields)
                text = body.decode("utf-8", "replace")
                if status in (301, 302, 303, 307, 308):
                    status, _h, body = booted.request("GET", headers["Location"], auth)
                    text = body.decode("utf-8", "replace")
                assert "choose a template" not in text.lower(), (template_id, variant, text)
                # The form answers at once; the run finishes off the request.
                run_id = booted.server.agents.recent()[0]["id"]
                deadline = time.time() + 10
                run = booted.server.agents.get(run_id)
                while run is not None and run["status"] == "building" and time.time() < deadline:
                    time.sleep(0.02)
                    run = booted.server.agents.get(run_id)
                assert run["status"] == "ok", (template_id, variant, run)
                artifact = run["artifact"]
                assert artifact["templateId"] == template_id
                assert artifact["variant"] == variant
                other = "light" if variant == "dark" else "dark"
                assert not str(artifact["recipe"]).endswith(f"-{other}"), artifact
                status, _h, body = booted.post_json(
                    "/agents/run",
                    {"agent": "presentation", "brief": "the Q3 review",
                     "template": template_id, "variant": variant,
                     "recipe": default, "use_memory": "0",
                     "use_workbook": "0", "use_watch": "0"},
                    auth,
                )
                payload = json.loads(body)
                assert "choose a template" not in json.dumps(payload).lower()
                assert payload["status"] == "ok", (template_id, variant, payload)
                assert payload["artifact"]["templateId"] == template_id
                assert not str(payload["artifact"]["recipe"]).endswith(f"-{other}")
    finally:
        booted.close()


def test_a_recipe_from_another_template_names_that_mismatch():
    """Briefing on Executive is a different template, not a blank refusal."""
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "executive", "variant": "dark", "recipe": "briefing"},
            auth,
        )
        assert status == 400
        error = json.loads(body)["error"]
        assert "different template" in error.lower()
        assert "choose a template" not in error.lower()
        status, _h, page = _post_form(booted, auth, {
            "agent": "presentation", "brief": "the Q3 review",
            "template": "executive", "variant": "dark", "recipe": "briefing",
        })
        assert status == 200
        text = page.decode("utf-8", "replace")
        assert "different template" in text.lower()
        assert "choose a template" not in text.lower()
    finally:
        booted.close()


def test_a_mismatched_variant_recipe_cannot_keep_the_other_ink():
    """Dark plus the light executive recipe is refused or rewritten to dark."""
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        _ready(booted)
        booted.server.llm = _picker_llm()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "executive", "variant": "dark",
             "recipe": "executive-light", "use_memory": "0",
             "use_workbook": "0", "use_watch": "0"},
            auth,
        )
        if status == 400:
            error = json.loads(body)["error"].lower()
            assert "variant" in error
            assert "choose a template" not in error
            return
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        assert payload["artifact"]["recipe"] == "executive-dark"
        assert payload["artifact"]["variant"] == "dark"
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
