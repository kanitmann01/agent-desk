"""Optional previews: a fake renderer, a timeout, and a skip when none is installed.

The seam is the run page and the audit line. The deck still downloads
when previews are unavailable.
"""

import json
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.presentations.ooxml import build_shell
from nexuusbot.presentations.render import _command, render_deck

PNG = b"\x89PNG\r\n\x1a\n"


def _ready(booted, runner):
    """Point the run at a scripted model and the given preview runner."""
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.llm = _scripted_llm()
    booted.server.presentation_runner = runner


def _scripted_llm():
    """Plan and fill replies so a preview test does not need a network."""
    def llm(prompt, timeout=30):
        if "Presentation plan" in prompt:
            return json.dumps({"sections": [
                {"id": "context", "title": "Context"},
                {"id": "findings", "title": "Findings"},
                {"id": "next", "title": "What we do next"},
            ]})
        return json.dumps({"title": "Noted", "bullets": ["No figure was supplied."], "citations": []})
    return llm


def _fake(argv, timeout):
    out = Path(argv[argv.index("--outdir") + 1])
    out.mkdir(parents=True, exist_ok=True)
    (out / "deck.pdf").write_bytes(b"%PDF-1.4")
    (out / "slide1.png").write_bytes(PNG)
    return SimpleNamespace(returncode=0, renderer="libreoffice")


def test_a_fake_renderer_shows_a_preview_and_names_itself():
    booted = server_harness.Booted()
    _ready(booted, _fake)
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing"},
            auth,
        )
        payload = json.loads(body)
        assert payload["status"] == "ok"
        assert payload["artifact"]["renderer"] == "libreoffice"
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert "Download PDF" in page
        assert "slide1.png" in page
        run_id = payload["id"]
        status, headers, png = booted.request(
            "GET", f"/agents/runs/{run_id}/download?part=slide1.png", auth
        )
        assert status == 200 and png.startswith(b"\x89PNG")
        rows = [row for row in audit_store.entries(booted.server.audit_conn)
                if row["action"] == "agents.run"]
        assert "renderer libreoffice" in rows[-1]["detail"]
    finally:
        booted.close()


def test_a_missing_renderer_keeps_the_deck_and_says_so():
    def fail(argv, timeout):
        return SimpleNamespace(returncode=1, renderer="none")

    booted = server_harness.Booted()
    _ready(booted, fail)
    try:
        auth = booted.exchange()
        payload = json.loads(booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing"},
            auth,
        )[2])
        assert payload["status"] == "ok"
        assert payload["artifact"]["renderer"] == "none"
        assert payload["artifact"]["file"].endswith("deck.pptx")
        page = booted.request("GET", "/agents", auth)[2].decode("utf-8")
        assert "Previews are unavailable." in page
        rows = [row for row in audit_store.entries(booted.server.audit_conn)
                if row["action"] == "agents.run"]
        assert "renderer none" in rows[-1]["detail"]
    finally:
        booted.close()


def test_a_hung_renderer_does_not_hold_the_call():
    def hang(argv, timeout):
        time.sleep(timeout + 5)
        return SimpleNamespace(returncode=0)

    shell = build_shell()
    folder = Path("/tmp/agentdesk-render-hang")
    folder.mkdir(exist_ok=True)
    pptx = folder / "deck.pptx"
    pptx.write_bytes(shell)
    started = time.time()
    result = render_deck(pptx, folder / "preview", runner=hang, timeout=0.2)
    assert time.time() - started < 2
    assert result["renderer"] == "none"
    assert result["note"] == "Previews are unavailable."


@pytest.mark.skipif(shutil.which("soffice") is None and shutil.which("libreoffice") is None,
                    reason="no LibreOffice installed")
def test_libreoffice_renders_a_real_deck(tmp_path):
    pptx = tmp_path / "deck.pptx"
    pptx.write_bytes(build_shell())
    result = render_deck(pptx, tmp_path / "preview")
    assert result["renderer"] == "libreoffice"
    assert (tmp_path / result["pdf"]).is_file()
    if shutil.which("pdftoppm"):
        assert result["images"]
        assert (tmp_path / result["images"][0]).is_file()
    assert not (tmp_path / "preview" / "lo-profile").exists()


def test_powerpoint_paths_escape_quotes(tmp_path):
    pptx = tmp_path / "o'brien.pptx"
    argv = _command("powerpoint", pptx, tmp_path / "out")
    assert "o''brien.pptx" in argv[-1]
    assert "-env:UserInstallation=" in " ".join(_command("libreoffice", pptx, tmp_path / "out"))


def test_the_libreoffice_command_prefers_the_exe(monkeypatch):
    """Windows PATHEXT resolves soffice to the soffice.COM stub, which will
    not run headless; the command asks for soffice.exe first."""
    import shutil as shutil_module

    seen = []

    def fake_which(name):
        seen.append(name)
        return f"C:/lo/{name}"

    monkeypatch.setattr(shutil_module, "which", fake_which)
    pptx = Path("deck.pptx")
    argv = _command("libreoffice", pptx, Path("out"))
    assert seen[0] == "soffice.exe", seen
    assert argv[0] == "C:/lo/soffice.exe"


@pytest.mark.skipif(sys.platform != "win32" or shutil.which("soffice.exe") is None,
                    reason="no Windows LibreOffice")
def test_the_windows_libreoffice_command_uses_short_paths(tmp_path):
    """Every path handed to soffice is an 8.3 alias: the launcher fast-fails
    (0xC0000409) on long or spaced paths (031-3 evidence)."""
    deck = tmp_path / "deck.pptx"
    deck.write_bytes(b"placeholder bytes for the argv build")
    out = tmp_path / "a deeply nested output folder"
    out.mkdir()
    argv = _command("libreoffice", deck, out)
    assert argv[0].lower().endswith("soffice.exe")
    for arg in (argv[0], argv[-1], argv[-2]):
        assert " " not in arg, arg
    assert "-env:UserInstallation=" in argv[1]


def test_a_harness_boot_carries_the_inert_presentation_runner():
    """The harness default is the inert runner, never the real renderer.

    Without this default a boot's presentation step drives PowerPoint
    over COM on Windows, and under the parallel gate that contention
    showed up as socket timeouts and a preview PDF held during cleanup
    (#409). A test that wants previews assigns its own runner.
    """
    booted = server_harness.Booted()
    try:
        assert booted.server.presentation_runner is server_harness._inert_presentation_runner
    finally:
        booted.close()


def test_a_harness_boot_never_runs_the_real_renderer(monkeypatch):
    """A default boot asks no renderer and spawns nothing.

    `_powerpoint_available` answers True, as on the machine where the
    flake was seen, and the real runner records its argv. Had the boot
    fallen through to the default runner, the COM path would have been
    chosen and `_subprocess` reached; the harness runner answers instead.
    """
    import nexuusbot.presentations.render as render

    probes: list[str] = []
    real: list[list[str]] = []

    def office_registered():
        probes.append("powerpoint")
        return True

    def real_renderer(argv, timeout):
        real.append(argv)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(render, "_powerpoint_available", office_registered)
    monkeypatch.setattr(render, "_subprocess", real_renderer)

    booted = server_harness.Booted()
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.llm = _scripted_llm()
    try:
        auth = booted.exchange()
        payload = json.loads(booted.post_json(
            "/agents/run",
            {"agent": "presentation", "brief": "the Q3 review",
             "template": "starter", "variant": "dark", "recipe": "briefing"},
            auth,
        )[2])
        assert payload["status"] == "ok"
        assert payload["artifact"]["renderer"] == "none"
        assert probes == []
        assert real == []
    finally:
        booted.close()


@pytest.mark.skipif(sys.platform != "win32" or shutil.which("soffice.exe") is None,
                    reason="no Windows LibreOffice")
def test_libreoffice_renders_a_deck_from_a_deep_path(tmp_path, monkeypatch):
    """A deck deep under a long folder renders: the conversion stages through
    a short temp dir, and the PDF and images land in the caller's folder."""
    import subprocess as subprocess_module

    deep = tmp_path
    for name in ("a very long evidence tree segment with spaces",
                 "another long segment to push the path length up past what "
                 "the soffice launcher survives today on a volume without "
                 "eight dot three aliases"):
        deep = deep / name
    deep.mkdir(parents=True)
    deck = deep / "deck.pptx"
    deck.write_bytes(build_shell())
    result = render_deck(deck, deep / "preview", runner=subprocess_module.run)
    assert result["renderer"] == "libreoffice", result
    assert (deep / result["pdf"]).is_file()
    assert result["images"], result
