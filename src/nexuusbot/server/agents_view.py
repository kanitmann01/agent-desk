"""The agents page: the roster with its run forms, and the run history
with each run's receipt, rendered server-side.

Mapping only; every dynamic value is escaped here, and the model's own
words are printed as text and structure, never as markup. Every action
is a plain form POST that lands back on the page, so the surface works
without JavaScript like the rest of the desk.
"""

from __future__ import annotations

import html
from datetime import datetime

from nexuusbot.agents.registry import AgentKind, find_agent
from nexuusbot.agents.runner import STATUS_BUILDING, STATUS_DEGRADED, slides_text
from nexuusbot.presentations.artifact import LIVE_PHASES
from nexuusbot.server.pages import page_shell, status_line

USED_NOTHING = "used nothing"


def _brief_form(agent: AgentKind, brief: str = "") -> str:
    """One roster entry's run form: the agent's id rides in a hidden
    field, the brief in a textarea, both posted to the run route.

    The form names the run history as the region that will show the new
    run, and `brief` keeps the typed words after a refusal.
    """
    agent_id = _esc(agent.id)
    return (
        f'<article class="card" id="agent-{agent_id}">'
        f"<h3>{_esc(agent.name)}</h3>"
        f"<p>{_esc(agent.blurb)}</p>"
        '<form method="post" action="/agents/run" class="cardform" '
        'data-wait="#agents-history" data-wait-shape="list" '
        f'data-wait-label="Running {_esc(agent.name)}..." data-busy="Running...">'
        f'<input type="hidden" name="agent" value="{agent_id}">'
        f'<label class="empty" for="brief-{agent_id}">Brief</label>'
        f'<textarea id="brief-{agent_id}" name="brief" rows="2" required '
        f'placeholder="e.g. the Q3 business review">{_esc(brief)}</textarea>'
        f'<button class="btn btn-primary" type="submit">Run {_esc(agent.name)}</button>'
        "</form></article>"
    )


def _receipt_html(run: dict) -> str:
    """The run's receipt: the exact facts it used, or the plain words
    that it used nothing (so silence is never mistaken for a hidden
    read of the memory bank)."""
    facts = run.get("facts") or []
    if not facts:
        return f'<p class="empty">This run {USED_NOTHING} from memory.</p>'
    lines = "".join(
        f"<li>{_esc(row.get('text', ''))}</li>" for row in facts
    )
    return f"<p class='empty'>This run used these facts from memory:</p><ul>{lines}</ul>"


def _presentation_card(packs, endpoint_ready: bool, sentence: str,
                       research_ready: bool = False, research_sentence: str = "",
                       brief: str = "", ideas: str = "",
                       template: str = "", recipe: str = "",
                       variant: str = "") -> str:
    """The template picker under the topic box.

    A plain form: one radio per pack, dark or light, and that pack's own
    recipes. When the endpoint is off or unconfigured the controls are
    disabled and the page shows the same sentence the rest of the desk
    uses. `brief` keeps the typed topic after a refusal, `ideas` the
    typed direction. `template`, `recipe` and `variant` preselect the
    last run's pick, so a second run does not retype the form.
    """
    rows = pack_rows(packs)
    if not rows:
        return ""
    disabled = "" if endpoint_ready else " disabled"
    tiles = []
    variants: list[str] = []
    known_templates = {row["id"] for row in rows}
    chosen_template = template if template in known_templates else ""
    for row in rows:
        pack_id = row["id"]
        pack_name = row["name"]
        if chosen_template:
            checked = " checked" if pack_id == chosen_template else ""
        else:
            checked = " checked" if not tiles else ""
        thumbs = ""
        for variant_name in row["variants"]:
            if variant_name not in variants:
                variants.append(variant_name)
            src = f"/agents/templates/{_esc(pack_id)}/{variant_name}.png"
            thumbs += (
                f'<img src="{src}" alt="{_esc(pack_name)}, {variant_name}" '
                'width="320" height="180">'
            )
        recipe_ids = row["recipes"]
        selected_recipe = (recipe if pack_id == chosen_template and recipe in recipe_ids
                           else "")
        options = "".join(
            f'<option value="{_esc(recipe_id)}"'
            f'{" selected" if recipe_id == selected_recipe or (not selected_recipe and index == 0) else ""}>'
            f"{_esc(row['recipeLabels'].get(recipe_id, recipe_id))}</option>"
            for index, recipe_id in enumerate(recipe_ids)
        )
        tiles.append(
            f'<label class="template-tile">'
            f'<input type="radio" name="template" value="{_esc(pack_id)}" '
            f'aria-label="{_esc(pack_name)}"{checked}{disabled}>'
            f'<span class="thumbs">{thumbs}</span>'
            f"<b>{_esc(pack_name)}</b>"
            f'<select name="recipe-{_esc(pack_id)}" '
            f'aria-label="Slide outline for {_esc(pack_name)}">{options}</select>'
            f"</label>"
        )
    chosen_variant = variant if variant in variants else (variants[0] if variants else "")
    variant_rows = "".join(
        f'<label><input type="radio" name="variant" value="{variant_name}"'
        f'{" checked" if variant_name == chosen_variant else ""}{disabled}> '
        f"{variant_name.title()}</label>"
        for variant_name in variants
    )
    note = f'<p class="empty">{_esc(sentence)}</p>' if sentence else ""
    if research_ready:
        research_html = (
            '<label><input type="checkbox" name="use_research" value="1"> Web research</label>'
        )
    else:
        research_html = (
            f'<p class="empty">{_esc(research_sentence)}</p>'
            '<label><input type="checkbox" name="use_research" value="1" disabled> Web research</label>'
        )
    return (
        '<article class="card" id="agent-presentation">'
        "<h3>Presentation</h3>"
        "<p>A deck from a template you pick. The topic is one short brief.</p>"
        f"{note}"
        '<form method="post" action="/agents/run" class="cardform presentation-form" '
        'data-wait="#agents-history" data-wait-shape="card" '
        'data-wait-label="Building your deck. This takes about a minute." '
        'data-busy="Building...">'
        '<input type="hidden" name="agent" value="presentation">'
        '<label class="empty" for="brief-presentation">Topic</label>'
        f'<textarea id="brief-presentation" name="brief" rows="2" required{disabled} '
        f'placeholder="e.g. the Q3 business review">{_esc(brief)}</textarea>'
        f'<button class="btn btn-primary" type="submit"{disabled}>Run Presentation</button>'
        f'<fieldset class="template-tiles"{disabled}><legend class="empty">Template</legend>'
        f'{"".join(tiles)}</fieldset>'
        f'<fieldset class="variant-row"{disabled}><legend class="empty">Variant</legend>'
        f"{variant_rows}</fieldset>"
        '<fieldset class="source-row"><legend class="empty">Use</legend>'
        '<input type="hidden" name="sources_form" value="1">'
        f'<label><input type="checkbox" name="use_memory" value="1" checked{disabled}> Memory</label>'
        f'<label><input type="checkbox" name="use_workbook" value="1" checked{disabled}> Workbook tracker</label>'
        f'<label><input type="checkbox" name="use_watch" value="1" checked{disabled}> Page watch</label>'
        '</fieldset>'
        f"{research_html}"
        '<details class="deck-tools">'
        "<summary>Give the agent more direction (optional)</summary>"
        '<label class="empty" for="ideas-presentation">Ideas</label>'
        f'<textarea id="ideas-presentation" name="ideas" rows="4"{disabled} '
        'placeholder="e.g. keep it to five slides, end with the hiring ask, '
        f'audience is the board">{_esc(ideas)}</textarea>'
        "</details>"
        "</form>"
        '<details class="deck-tools"><summary>Deck tools (for agents and scripts)</summary>'
        '<p class="empty">These run without a model endpoint. Create, inspect and render '
        "return a file and a download address; outline returns text.</p>"
        "<ul>"
        "<li><code>presentation_outline</code> turns a one-line brief into slide text.</li>"
        "<li><code>presentation_create</code> writes a valid .pptx from that outline.</li>"
        "<li><code>presentation_inspect</code> reads a deck back as text and package checks.</li>"
        "<li><code>presentation_render</code> makes a PDF and slide images when PowerPoint "
        "or LibreOffice is installed.</li>"
        "</ul>"
        '<p class="empty">HTTP: <code>POST /api/presentation/tools</code> with '
        '<code>{"tool": "presentation_create", "brief": "the Q3 review"}</code>. '
        "Live schemas at <code>GET /api/presentation/tools</code>.</p>"
        '<p class="empty">CLI: <code>python -m nexuusbot.presentations.cli create '
        '--brief "the Q3 review" --out deck.pptx</code></p>'
        "</details></article>"
    )


def _artifact_html(run: dict) -> str:
    """The artifact as text. Nothing the model returned is markup.

    A current outline is its text. An old slides row, from before the
    outline-only agent was removed, is the same: plain lines in a pre,
    never a list the page builds from the model's structure.
    """
    artifact = run.get("artifact")
    if not artifact:
        return ""
    run_id = _esc(str(run["id"]))
    if artifact.get("kind") == "slides":
        text = slides_text(artifact)
    elif artifact.get("kind") == "presentation":
        text = (
            f"Template {artifact.get('templateId', '')} "
            f"({artifact.get('variant', '')}), "
            f"outline {artifact.get('recipe', '')}."
        )
        if artifact.get("phase") in LIVE_PHASES:
            return _phase_html(artifact, run)
        if artifact.get("phase") == "awaiting-review":
            rows = []
            for source in artifact.get("webSources") or []:
                rows.append(
                    "<label><input type='checkbox' name='keep' "
                    f"value='{_esc(source.get('id'))}' checked> "
                    f"{_esc(source.get('title') or '')} "
                    f"{_esc(source.get('url') or '')} "
                    f"{_esc(source.get('snippet') or '')}</label>"
                )
            form = (
                f'<form method="post" action="/agents/runs/{run_id}/sources" class="cardform" '
                'data-wait="#agents-history" data-wait-shape="card" '
                'data-wait-label="Building your deck. This takes about a minute." '
                'data-busy="Building...">'
                + "".join(rows)
                + '<button class="btn btn-primary" type="submit">Build the deck</button></form>'
                f'<form method="post" action="/agents/runs/{run_id}/sources" class="cardform" '
                'data-wait="#agents-history" data-wait-shape="card" '
                'data-wait-label="Building your deck from the desk\'s own sources." '
                'data-busy="Building...">'
                '<input type="hidden" name="continue" value="desk">'
                '<button class="btn" type="submit">Continue with desk sources only</button></form>'
                f'<form method="post" action="/agents/runs/{run_id}/sources" class="cardform" '
                'data-wait="#agents-history" data-wait-shape="panel" '
                'data-wait-label="Cancelling this run..." data-busy="Cancelling...">'
                '<input type="hidden" name="continue" value="cancel">'
                '<button class="btn btn-danger" type="submit">Cancel</button></form>'
            )
            return f"<pre>{_esc(text)}</pre>" + form
        if artifact.get("phase") == "research-failed":
            return (
                f"<pre>{_esc(text)}</pre>"
                f'<form method="post" action="/agents/runs/{run_id}/sources" class="cardform" '
                'data-wait="#agents-history" data-wait-shape="card" '
                'data-wait-label="Building your deck from the desk\'s own sources." '
                'data-busy="Building...">'
                '<input type="hidden" name="continue" value="desk">'
                '<button class="btn" type="submit">Continue with desk sources only</button></form>'
            )
        if not artifact.get("file") and artifact.get("failures"):
            return (
                f"<pre>{_esc(text)}</pre>"
                + _failures_html(run_id, artifact["failures"])
            )
        if artifact.get("file"):
            text_html = f"<pre>{_esc(text)}</pre>"
            href = f"/agents/runs/{run_id}/download"
            extra = _sources_html(artifact)
            if artifact.get("fit"):
                items = "".join(f"<li>{_esc(item)}</li>" for item in artifact["fit"])
                extra += "<p class='empty'>Slides adjusted to fit:</p><ul>" + items + "</ul>"
            if artifact.get("failures"):
                extra += _failures_html(run_id, artifact["failures"])
            extra += _looks_html(run_id, artifact)
            if artifact.get("previewNote"):
                extra += f"<p class='empty'>{_esc(artifact['previewNote'])}</p>"
            if artifact.get("pdf"):
                extra += f'<p><a href="/agents/runs/{run_id}/download?part=pdf">Download PDF</a></p>'
            for image in artifact.get("images") or []:
                name = str(image).rsplit("/", 1)[-1]
                extra += (
                    f'<p><img src="/agents/runs/{run_id}/download?part={_esc(name)}" '
                    f'alt="Slide preview" width="320"></p>'
                )
            return text_html + extra + f'<p><a href="{href}">Download .pptx</a></p>'
    else:
        text = str(artifact.get("text", ""))
    if not text:
        return ""
    return f"<pre>{_esc(text)}</pre>"


def _sources_html(artifact: dict) -> str:
    """The receipt lines for a presentation: what was read, and when."""
    rows = artifact.get("sources") or []
    if not rows:
        return ""
    items = []
    for row in rows:
        when = f" ({_esc(row.get('at') or '')})" if row.get("at") else ""
        items.append(
            f"<li>{_esc(row.get('label', ''))}: {_esc(row.get('text', ''))}{when}</li>"
        )
    return "<p class='empty'>This run used these sources:</p><ul>" + "".join(items) + "</ul>"


def _phase_html(artifact: dict, run: dict) -> str:
    """The run's phase as the page's one wait line.

    The phase is read off the run's own record, so plan, fill and write
    each get their sentence as the record moves. After thirty seconds
    the line says the wait is longer than usual, the same honesty the
    client's placeholder carries.
    """
    phase = str(artifact.get("phase") or "")
    text = {
        "planning": "Planning the deck's slides.",
        "filling": "Filling the planned slides.",
        "writing": "Writing the deck.",
    }.get(phase, "Building the deck.")
    try:
        waited = datetime.now().timestamp() - float(run.get("createdTs") or 0)
    except (TypeError, ValueError):
        waited = 0
    if waited >= 30:
        text += " This is taking longer than usual; you may leave this page."
    return (
        f'<p class="wait-line" role="status" data-run-phase="{_esc(phase)}">'
        f"{_esc(text)}</p>"
    )


def _looks_html(run_id: str, artifact: dict) -> str:
    """The other shell looks the one fill was written into.

    The chosen look is already the card's own preview and download, so
    only the other looks are listed here: a pptx, its pdf and its slide
    images, each opened through the run's download route.
    """
    looks = [row for row in artifact.get("looks") or [] if isinstance(row, dict)]
    chosen = artifact.get("variant")
    rows = []
    for look in looks:
        if look.get("variant") == chosen:
            continue
        variant = str(look.get("variant") or "")
        label = variant.title() or "Other"
        file_name = str(look.get("file") or "").rsplit("/", 1)[-1]
        if not file_name:
            continue
        rows.append(
            f"<p class='empty'>Also in the {_esc(label.lower())} look:</p>"
            f'<p><a href="/agents/runs/{run_id}/download?part={_esc(file_name)}">'
            f"Download the {_esc(label)} .pptx</a></p>"
        )
        for image in look.get("images") or []:
            name = str(image).split("/", 1)[-1]
            rows.append(
                f'<p><img src="/agents/runs/{run_id}/download?part={_esc(name)}" '
                f'alt="{_esc(label)} slide preview" width="320"></p>'
            )
        pdf_name = str(look.get("pdf") or "").split("/", 1)[-1]
        if pdf_name:
            rows.append(
                f'<p><a href="/agents/runs/{run_id}/download?part={_esc(pdf_name)}">'
                f"Download the {_esc(label)} PDF</a></p>"
            )
    if not rows:
        return ""
    return "<p class='empty'>Both looks come from the same fill.</p>" + "".join(rows)


def _failures_html(run_id: str, failures: list) -> str:
    """The planned slides a run could not fill, each named with its role,
    title and reason, and one redo control that asks the model for those
    slides only."""
    entries = [row for row in failures if isinstance(row, dict)]
    if not entries:
        return ""
    rows = "".join(
        f"<li>Slide {_esc(row.get('index', ''))} ({_esc(row.get('role', ''))}), "
        f"{_esc(row.get('title', ''))}: {_esc(row.get('reason', ''))}</li>"
        for row in entries
    )
    count = len(entries)
    noun = "slide" if count == 1 else "slides"
    verb = "needs" if count == 1 else "need"
    label = "Redo the failed slide" if count == 1 else "Redo the failed slides"
    return (
        f"<p class='empty'>{count} {noun} {verb} a redo:</p><ul>{rows}</ul>"
        f'<form method="post" action="/agents/runs/{run_id}/redo" class="cardform" '
        'data-wait="#agents-history" data-wait-shape="card" '
        'data-wait-label="Redoing the failed slides." data-busy="Redoing...">'
        f'<button class="btn" type="submit">{label}</button></form>'
    )


def _feedback_html(run: dict) -> str:
    """The run's "how did it land?" form, or the feedback once it landed.

    A plain form POST per run, so the page keeps the no-JavaScript
    promise; a recorded feedback renders with its own timestamp and the
    form steps aside, because the run carries one record, the latest.
    A run that delivered nothing (degraded, or no artifact) has nothing
    to rate, so it shows no form.
    """
    run_id = _esc(str(run["id"]))
    if run.get("feedback"):
        when = datetime.fromtimestamp(run["feedbackTs"]).strftime("%Y-%m-%d %H:%M")
        return (
            f'<p class="empty">Feedback ({when}): {_esc(run["feedback"])}</p>'
        )
    if run.get("status") in (STATUS_DEGRADED, STATUS_BUILDING) or not run.get("artifact"):
        return ""
    return (
        f'<form method="post" action="/agents/runs/{run_id}/feedback" class="cardform">'
        f'<label class="empty" for="feedback-{run_id}">How did it land?</label>'
        f'<textarea id="feedback-{run_id}" name="feedback" rows="2" required '
        f'placeholder="e.g. my manager liked it and wants it concise"></textarea>'
        f'<button class="btn" type="submit">Send feedback</button>'
        "</form>"
    )


def _run_html(run: dict) -> str:
    """One run row of the history: what was asked, what happened, what
    it used, what it produced, and how it landed. A run that did not
    finish keeps its cause and shows no artifact, because none existed."""
    agent = find_agent(run.get("agentId", ""))
    agent_name = agent.name if agent is not None else run.get("agentId", "")
    ran_at = datetime.fromtimestamp(run["createdTs"]).strftime("%Y-%m-%d %H:%M")
    if run["status"] == "running":
        # The worker is still building the deck: a skeleton, not a result.
        return (
            '<article class="card" data-run-state="running">'
            f"<h3>{_esc(agent_name)}</h3>"
            f'<p class="empty mono">{ran_at}, building</p>'
            f"<p>Brief: {_esc(run['brief'])}</p>"
            '<div class="wait-ph card" aria-busy="true">'
            '<p class="wait-line">Building your deck. This can take a minute or two.</p>'
            '<div class="wait-wire" aria-hidden="true">'
            '<span class="wait-row"></span><span class="wait-row"></span></div></div>'
            "</article>"
        )
    if run["status"] == STATUS_DEGRADED:
        state = f"did not finish: {_esc(run['cause'])}"
    elif run["status"] == STATUS_BUILDING:
        state = "building now"
    else:
        state = "ok"
    return (
        f'<article class="card">'
        f"<h3>{_esc(agent_name)}</h3>"
        f'<p class="empty mono">{ran_at}, {state}</p>'
        f"<p>Brief: {_esc(run['brief'])}</p>"
        f"{_receipt_html(run)}"
        f"{_artifact_html(run)}"
        f"{_feedback_html(run)}"
        "</article>"
    )


def _esc(value: str) -> str:
    """Escape one dynamic string for the page.

    The single seam every model-derived and user-derived value passes
    through before it reaches the document.
    """
    return html.escape(str(value), quote=True)


def run_is_live(run: dict) -> bool:
    """Whether one run is still in flight and the page should follow it.

    The one predicate for the history's poll marker and the document's
    `live` flag: a presentation build and a running worker row both count.
    """
    return run.get("status") in ("running", STATUS_BUILDING)


def deck_form_state(runs, typed_agent: str = "", typed_brief: str = "",
                    typed_ideas: str = "") -> dict:
    """The deck form's memory: topic, ideas, template, recipe, variant.

    The newest deck run supplies each value, and a refusal's typed words
    win over the stored ones, so a second run starts where the first
    ended. One derivation for the rendered page and the JSON document.
    """
    last = next((run for run in runs if run.get("agentId") == "presentation"), None)
    artifact = (last or {}).get("artifact")
    artifact = artifact if isinstance(artifact, dict) else {}
    topic = (typed_brief if typed_agent == "presentation" and typed_brief
             else str(artifact.get("topic") or "").strip())
    if not topic and last is not None:
        topic = str(last.get("brief") or "").split("\nDirection: ", 1)[0]
    ideas = (typed_ideas if typed_agent == "presentation" and typed_ideas
             else str(artifact.get("ideas") or "").strip())
    return {
        "topic": topic,
        "ideas": ideas,
        "template": str(artifact.get("templateId") or ""),
        "recipe": str(artifact.get("recipe") or ""),
        "variant": str(artifact.get("variant") or ""),
    }


# The picker's own order and recipe wording, kept beside the one
# derivation both the page and the JSON document read.
PACK_ORDER = {"starter": 0, "executive": 1, "working": 2, "minimal": 3,
              "deck-kit": 4}
RECIPE_LABELS = {
    "briefing": "Generic briefing",
    "qbr": "QBR",
    "competitor-brief": "Competitor brief",
}


def pack_rows(packs) -> list[dict]:
    """The picker's packs as plain rows, in the picker's order.

    One derivation for the rendered picker and the JSON document, so the
    page and the SPA cannot drift: a variant is offered when the picker
    would draw it (a preview image exists, or the pack declares one),
    `thumbs` names those with a real preview file, and each recipe is its
    id (never the file name) with the picker's label.
    """
    rows = []
    ordered = sorted(
        packs, key=lambda item: (PACK_ORDER.get(item.id, len(PACK_ORDER)), item.id))
    for pack in ordered:
        variants = [
            variant for variant in ("dark", "light")
            if pack.thumb_path(variant) is not None or variant in pack.thumbs
        ]
        recipes: list[str] = []
        for path in pack.recipes:
            recipe_id = path.rsplit("/", 1)[-1].removesuffix(".json")
            if recipe_id not in recipes:
                recipes.append(recipe_id)
        rows.append({
            "id": pack.id,
            "name": pack.name,
            "variants": variants,
            "thumbs": [
                variant for variant in variants
                if pack.thumb_path(variant) is not None
            ],
            "recipes": recipes,
            "recipeLabels": {
                recipe_id: RECIPE_LABELS.get(recipe_id, recipe_id)
                for recipe_id in recipes
            },
        })
    return rows


def render_agents_page(agents, runs, version: str, inbox_count: int = 0,
                       history_available: bool = True, packs=(),
                       endpoint_ready: bool = False, endpoint_sentence: str = "",
                       research_ready: bool = False, research_sentence: str = "",
                       notice: str = "", notice_kind: str = "status",
                       typed_agent: str = "", typed_brief: str = "",
                       typed_ideas: str = "") -> str:
    """The full agents document: the roster with a run form per agent,
    then the run history newest first with receipts and artifacts.

    `runs` carries the store's shaped rows; `history_available` False is
    the honest state of a store that could not open (the roster still
    renders, the history says why it is absent). `notice` is the outcome
    line a form post lands on, and `typed_agent`/`typed_brief` keep the
    typed words after a refusal; `typed_ideas` keeps the deck direction.
    The newest deck run supplies the form's topic and pick when nothing
    was just typed, so a second run does not retype them.
    """
    # The newest deck run is the form's memory: its typed topic and its
    # pick survive the run, so a second run starts where it did. A
    # refusal's typed words win over the stored topic.
    deck = deck_form_state(runs, typed_agent, typed_brief, typed_ideas)
    roster = _presentation_card(
        packs, endpoint_ready, endpoint_sentence, research_ready, research_sentence,
        brief=deck["topic"], ideas=deck["ideas"],
        template=deck["template"], recipe=deck["recipe"], variant=deck["variant"],
    )
    roster += "".join(
        _brief_form(agent, typed_brief if typed_agent == agent.id else "")
        for agent in agents
    )
    if not history_available:
        history = (
            '<p class="empty">The run history is not available right now: '
            "the runs store could not be opened. Nothing was lost.</p>"
        )
    elif runs:
        history = "".join(_run_html(run) for run in runs)
    else:
        history = "<p class='empty'>No runs yet. Give one of the agents above a brief.</p>"
    live = any(run_is_live(run) for run in runs)
    content = f"""<h1>Agents</h1>
{status_line(notice, notice_kind)}
<p>Task the desk with a brief. Each run recalls what the memory bank
knows about the topic, sends one prompt through your AI,
and prints its receipt: the exact facts it used, or that it used
nothing.</p>
<h2>The roster</h2>
{roster}
<h2>Run history</h2>
<div id="agents-history"{' data-run-live="1"' if live else ''}>{history}</div>"""
    return page_shell("Agents", "/agents", content, version, inbox_count=inbox_count)
