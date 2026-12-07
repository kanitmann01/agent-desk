"""One dashboard state for both dashboard surfaces.

GET /api/dashboard and the server-rendered fallback page used to decide the
same settings, source and research state twice, and the two decisions had
drifted apart. This module performs every read once and exposes the result as
:class:`DashboardState`: :meth:`DashboardState.payload` is the JSON contract,
and the renderer maps the same fields onto widgets. A read this builder makes
is therefore never made again by either surface.

Keep the reads here, not in the surfaces. The builder is the one place where
"what does the dashboard currently know" is answered.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass
from urllib.parse import urlencode

import nexuusbot
from nexuusbot.assistant import audit as audit_store
from nexuusbot.calendar.watcher import STATE_EMPTY
from nexuusbot.layout import resolved_layout
from nexuusbot.ledger import ask_first_lines
from nexuusbot.plugins.cards import card_to_api
from nexuusbot.repetition.activity import ASK_KINDS
from nexuusbot.server import demo_data
from nexuusbot.server.outlook_view import outlook_status
from nexuusbot.server.core import (
    SOURCE_IDS,
    SRC_CALENDAR,
    SRC_EXCEL,
    SRC_RESEARCH,
    STATUS_CONNECTED,
    SourceStatus,
)

# The three steps between a fresh desk and the morning loop, in the order
# a person takes them: id, title, reason, the page a link opens, and the
# form a one-click button posts to (None when the step is only a link).
AI_SETTINGS = "/settings#ai"
WORKBOOK_PICK = "/sources/excel-watch/pick"
CALENDAR_WALKTHROUGH = "/walkthrough/calendar"
CALENDAR_CONNECT = "/sources/calendar-bridge/microsoft/connect"
SETUP_STEPS = (
    ("ai", "Add your AI key",
     "Nexuus Bot, your calendar breakdowns and memory all use it.",
     AI_SETTINGS, None),
    ("workbook", "Open your sales workbook",
     "Your pipeline figure and the moves come from it.",
     "/settings#tools", WORKBOOK_PICK),
    ("calendar", "Connect Outlook",
     "Today's commitment, your digest and mail come from it.",
     CALENDAR_CONNECT, None),
)


def setup_payload(ai_connected: bool, sample: bool, excel, calendar,
                  outlook: dict | None = None) -> dict:
    """The Get started strip's data: three steps, each done or not.

    A step is done only by something real. The labelled sample set keeps
    every tile alive while nothing is connected, so a workbook or calendar
    inside the sample folder leaves its step open: the desk must never look
    finished while it is still showing sample data.

    `sampleOffer` says whether the strip offers "Try it with sample data":
    true until a real workbook or calendar is connected. A saved AI is not
    a source, so a person who adds the key first keeps the offer.
    `outlook` is the connected-account status the calendar step's one
    Connect Outlook control renders (not set up, connect, synced, approval).
    """
    workbook = getattr(excel, "registered_path", None)
    workbook_done = bool(workbook) and not demo_data.under_sample_folder(workbook, None)
    status = calendar.status() if calendar is not None else {}
    calendar_path = status.get("path")
    calendar_done = (
        status.get("state") not in (None, STATE_EMPTY)
        and not (calendar_path and demo_data.under_sample_folder(calendar_path, None))
    )
    done = {"ai": bool(ai_connected), "workbook": workbook_done, "calendar": calendar_done}
    return {
        "steps": [
            {"id": step_id, "title": title, "reason": reason,
             "href": href, "action": action, "done": done[step_id]}
            for step_id, title, reason, href, action in SETUP_STEPS
        ],
        "sample": bool(sample),
        "sampleOffer": not (workbook_done or calendar_done),
        "outlook": outlook,
        # The gate's four classes in plain words, so the strip and Settings
        # read one server list instead of a hand-copied sentence.
        "askFirst": ask_first_lines(),
    }


@dataclass(frozen=True)
class SourceState:
    """One source's resolved dashboard state.

    `mode` is the dashboard vocabulary: "disabled" when the settings toggle is
    off, "unavailable"/"unconfigured" when nothing can be read yet, and "live"
    when a status is being served. `status` is the source's own status dict, or
    None when there is none to report.
    """

    mode: str
    status: dict | None

    @property
    def enabled(self) -> bool:
        """True when the source is turned on in settings."""
        return self.mode != "disabled"


@dataclass(frozen=True)
class ResearchState:
    """Research availability and the last answered question.

    `last_answered_ts` is a POSIX timestamp, or None when the audit log has no
    successful research call.
    """

    enabled: bool
    last_answered_ts: float | None


@dataclass(frozen=True)
class DashboardState:
    """Every decision both dashboard surfaces need, read once.

    `now` is the clock the renderer stamps widgets with; the payload ignores
    it. Plugin cards already carry their insight attachment, so a surface that
    renders them must not call `with_insight` again.
    """

    version: str
    sample: bool
    desk_network: bool
    flags: dict[str, bool]
    sales: SourceState
    commitments: SourceState
    research: ResearchState
    sources: tuple[SourceStatus, ...]
    sources_connected: int
    inbox_waiting: int
    learned_count: int
    skills: tuple[dict, ...]
    plugin_cards: tuple[dict, ...]
    layout_entries: tuple[dict, ...]
    custom_titles: dict[str, str]
    desk_check: dict
    agent_loop: dict
    digest: dict
    ledger_state: dict
    week: str
    recommendations: tuple[dict, ...]
    decks: tuple[dict, ...]
    update: dict
    setup: dict
    now: dt.datetime

    def payload(self) -> dict:
        """Return the GET /api/dashboard JSON body for this state.

        The key set is part of the API contract: version, sample,
        deskNetwork, flags, sources, sales, commitments, research, inbox,
        deskCheck, decks, skills, layout, plugins, week, recommendations,
        update and setup, each with the nested shape the SPA reads.
        """
        return {
            "version": self.version,
            "sample": self.sample,
            "deskNetwork": self.desk_network,
            "flags": dict(self.flags),
            "sources": {
                "connected": self.sources_connected,
                "total": len(SOURCE_IDS),
                "items": [
                    {"id": source.id, "status": source.status, "detail": source.detail}
                    for source in self.sources
                ],
            },
            "sales": {
                "enabled": self.sales.enabled,
                "mode": self.sales.mode,
                "status": self.sales.status,
            },
            "commitments": {
                "enabled": self.commitments.enabled,
                "mode": self.commitments.mode,
                "status": self.commitments.status,
            },
            "research": {
                "enabled": self.research.enabled,
                "lastAnsweredTs": self.research.last_answered_ts,
            },
            "inbox": {"waiting": self.inbox_waiting},
            "learned": {"interactions": self.learned_count},
            "deskCheck": dict(self.desk_check),
            "decks": [dict(row) for row in self.decks],
            "agentLoop": dict(self.agent_loop),
            "digest": dict(self.digest),
            "ledger": dict(self.ledger_state),
            "week": self.week,
            "recommendations": [dict(item) for item in self.recommendations],
            "update": dict(self.update),
            "skills": [
                {"id": skill["id"], "name": skill["name"], "description": skill["description"]}
                for skill in self.skills
            ],
            "layout": {
                "cards": [
                    {"key": entry["key"], "title": entry["title"]}
                    for entry in self.layout_entries
                    if not entry["hidden"]
                ]
            },
            "plugins": {
                "cards": [
                    card_to_api(card, self.custom_titles.get(card["id"]))
                    for card in self.plugin_cards
                ]
            },
            "setup": dict(self.setup),
        }


def recommendation_payload(card) -> dict:
    """Project one waiting recommendation card onto the dashboard's API shape.

    The quoted fact text stays on the card body, which the inbox route already
    serves; this payload names the card, the rule's own copy and the fact ids
    only, so no memory text leaks through the dashboard. A card with no page
    of its own (the notice) points at the inbox, where Accept and Dismiss are.

    A card that carries a draft is an ask the assistant can answer, so its
    button opens the composer already holding that text. The rule's own href
    still wins where it names a different page.

    The card contract rides along: ``artifact`` is the prepared text already
    made for this card (the loop's artifact, else the card's own draft),
    ``confidence`` is the loop's recorded belief and ``evidence`` the fact ids
    it cites. Each is absent honestly - None, None, [] - when the desk holds
    no such value; nothing is derived from the rank score or made up here.
    """
    meta = getattr(card, "meta", None) or {}
    recommendation = meta.get("recommendation") or {}
    due_ts = recommendation.get("dueTs")
    href = recommendation.get("href")
    draft = str(getattr(card, "draft", "") or "").strip()
    if not href and draft:
        href = "/assistant?" + urlencode({"question": draft})
    evidence = _evidence_ids(recommendation)
    return {
        "cardId": card.id,
        "title": card.title,
        "why": card.origin,
        "whySource": recommendation.get("whySource") or "rule",
        "score": recommendation.get("score"),
        "due": dt.datetime.fromtimestamp(due_ts).date().isoformat() if due_ts else None,
        "href": href or "/inbox",
        "actionLabel": card.action_label,
        "sample": bool(recommendation.get("sample")),
        "cites": evidence,
        "artifact": _artifact(card, recommendation),
        "confidence": _confidence(recommendation),
        "evidence": evidence,
    }


def _artifact(card, recommendation: dict) -> str | None:
    """The prepared artifact already made for this card, or None.

    The loop's generated artifact wins; the card's own editable draft is the
    artifact a card already holds. Blank text is absence, not an empty frame.
    """
    for value in (recommendation.get("artifact"), getattr(card, "draft", "")):
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _confidence(recommendation: dict) -> float | None:
    """The confidence the loop recorded, or None when it recorded none.

    A rank score is an ordering, not a belief, so it is never reused here. A
    value that is not a finite number from 0 to 1 is not a confidence.
    """
    value = recommendation.get("confidence")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or not 0 <= number <= 1:
        return None
    return number


def _evidence_ids(recommendation: dict) -> list[int]:
    """The fact ids a card cites: the only evidence the desk holds.

    Non-integer ids are dropped rather than coerced, so evidence never claims
    a citation the card does not have.
    """
    return [
        fact_id for fact_id in recommendation.get("cites") or ()
        if isinstance(fact_id, int) and not isinstance(fact_id, bool)
    ]


# How often the person must have refreshed one source this week before its
# card's why line says so: three is the smallest count the sentence reads
# as a pattern rather than a single errand.
REFRESH_NOTE_THRESHOLD = 3
REFRESH_WINDOW_SECONDS = 7 * 24 * 60 * 60


def refresh_note(activity, subject: str, now_ts: float) -> str:
    """The sentence a source card's why line adds after repeated refreshes.

    The count is exact and limited to the last seven days, so a card says
    what the person did this week rather than what they once did. A missing
    or unreadable log reads as no note: an explanation never breaks the
    dashboard.
    """
    if activity is None:
        return ""
    # The window ends at the caller's now: that is the instant this
    # payload speaks for. The log's own clock stamps its rows; reading
    # rows written after now would tell a card about the future.
    until = float(now_ts)
    try:
        count = activity.count_since(
            "plugin.refresh", subject, until - REFRESH_WINDOW_SECONDS, until)
    except Exception:  # noqa: BLE001 - a note never breaks the dashboard
        return ""
    if count < REFRESH_NOTE_THRESHOLD:
        return ""
    return f"You refreshed this {count} times this week."


def with_refresh_note(status, activity, subject: str, now_ts: float):
    """The same source status with the refresh count on its why line.

    Only a status that already carries a cause gains the sentence: a source
    that cannot be read has a why line to explain, while a fresh card has
    nothing to justify. The status is copied, never mutated, because the
    watch's own dict may be read again.
    """
    if not isinstance(status, dict) or not str(status.get("cause") or "").strip():
        return status
    note = refresh_note(activity, subject, now_ts)
    if not note:
        return status
    enriched = dict(status)
    cause = str(status["cause"]).rstrip()
    if not cause.endswith("."):
        cause += "."
    enriched["cause"] = f"{cause} {note}"
    return enriched


# A plugin with no widget has no card to show. Its install still lists on
# the marketplace Installed page; only the home screen drops the empty card.
# Both the old operator text and the reader sentence are matched, so a card
# recorded before the wording changed cannot slip through.
NO_WIDGET_CAUSES = (
    "plugin contributes no widget",
    "This plugin adds no card to your dashboard.",
)

def deck_rows(runs: list[dict]) -> list[dict]:
    """Project the recent runs that wrote a deck onto the decks shape.

    A row is a presentation run whose artifact carries a file, or one still
    running (a skeleton with no file yet); a degraded run has no deck to
    open, and a run for another agent was never a deck.
    The projection is small on purpose: id, title (the deck's own title,
    else the brief that asked for it), template, variant, status, file and
    createdAt. It is the one shape both the dashboard payload and the
    marketplace decks read serve, so the two surfaces cannot drift.
    """
    rows = []
    for run in runs:
        if run.get("agentId") != "presentation":
            continue
        artifact = run.get("artifact") if isinstance(run.get("artifact"), dict) else {}
        if run.get("status") != "running" and not artifact.get("file"):
            continue
        rows.append({
            "id": run["id"],
            "title": artifact.get("title") or run.get("brief") or "",
            "template": artifact.get("templateId") or "",
            "variant": artifact.get("variant") or "",
            "status": run.get("status") or "",
            "file": artifact.get("file") or "",
            "createdAt": run.get("createdTs"),
        })
    return rows


# The week line's window: the seven days ending at the dashboard read.
WEEK_SECONDS = 7 * 24 * 60 * 60
# Only the newest runs are scanned for decks; a desk with more than this
# many presentation runs in a week would need a window query.
WEEK_RUN_LIMIT = 200


def _plural(count: int, one: str, many: str) -> str:
    """The noun that agrees with the count."""
    return one if count == 1 else many


def week_line(*, audit_conn, activity, agents, now_ts: float) -> str:
    """The last seven days of desk work as one paste-ready sentence.

    The counts come from the stores that already record each event: card
    decisions and workbook reads from the audit trail, questions from the
    activity log, decks from the agents runs, and undos from the audit row
    the undo route writes. Only what happened is named; a week with no
    rows says so instead of inventing zeros. The window is [now - 7 days,
    now): the first instant counts, the read itself does not.
    """
    since = float(now_ts) - WEEK_SECONDS
    until = float(now_ts)
    counts = {"accepted": 0, "dismissed": 0, "decks": 0,
              "reads": 0, "asks": 0, "undos": 0}

    if audit_conn is not None:
        row = audit_conn.execute(
            "SELECT"
            " COALESCE(SUM(CASE WHEN action = 'inbox.approved' THEN 1 ELSE 0 END), 0),"
            " COALESCE(SUM(CASE WHEN action = 'inbox.denied' THEN 1 ELSE 0 END), 0),"
            " COALESCE(SUM(CASE WHEN action = 'excel.poll' AND status = 'ok'"
            " THEN 1 ELSE 0 END), 0),"
            " COALESCE(SUM(CASE WHEN action = 'ledger.undo' THEN 1 ELSE 0 END), 0)"
            " FROM audit WHERE ts >= ? AND ts < ?",
            (since, until),
        ).fetchone()
        if row is not None:
            counts["accepted"], counts["dismissed"], counts["reads"], counts["undos"] = (
                int(value or 0) for value in row
            )

    if activity is not None:
        marks = ", ".join("?" for _ in ASK_KINDS)
        row = activity.conn.execute(
            f"SELECT COUNT(*) FROM activity WHERE kind IN ({marks})"
            " AND ts >= ? AND ts < ?",
            (*ASK_KINDS, since, until),
        ).fetchone()
        counts["asks"] = int(row[0]) if row else 0

    if agents is not None:
        for run in deck_rows(agents.recent(limit=WEEK_RUN_LIMIT)):
            created = run.get("createdAt")
            if (run.get("file") and isinstance(created, (int, float))
                    and since <= created < until):
                counts["decks"] += 1

    parts = []
    if counts["accepted"]:
        number = counts["accepted"]
        parts.append(f"{number} {_plural(number, 'card', 'cards')} accepted")
    if counts["dismissed"]:
        number = counts["dismissed"]
        parts.append(f"{number} {_plural(number, 'card', 'cards')} dismissed")
    if counts["decks"]:
        number = counts["decks"]
        parts.append(f"{number} {_plural(number, 'deck', 'decks')} built")
    if counts["reads"]:
        number = counts["reads"]
        parts.append(f"{number} workbook {_plural(number, 'read', 'reads')}")
    if counts["asks"]:
        number = counts["asks"]
        parts.append(f"{number} {_plural(number, 'question', 'questions')}")
    if counts["undos"]:
        number = counts["undos"]
        parts.append(f"{number} {_plural(number, 'undo', 'undos')}")
    if not parts:
        return "Nothing happened this week."
    if len(parts) == 1:
        body = parts[0]
    elif len(parts) == 2:
        body = f"{parts[0]} and {parts[1]}"
    else:
        body = ", ".join(parts[:-1]) + ", and " + parts[-1]
    return f"This week: {body}."


def dashboard_plugin_cards(cards: list[dict]) -> list[dict]:
    """The plugin cards the dashboard shows.

    A card that says the plugin contributes no widget is dropped: there is
    nothing to draw, and the install stays listed on the marketplace
    Installed page. A card whose source cannot run here is kept: the host
    cards show it as a source row with its honest cause, so an installed
    plugin is never silently invisible. A setup card is a real next step,
    so it stays.
    """
    return [
        card for card in cards
        if card.get("state") != "contributes no widget"
        and card.get("cause") not in NO_WIDGET_CAUSES
    ]


def build_dashboard_state(server, now: dt.datetime | None = None) -> DashboardState:
    """Read the dashboard's sources, plugins and layout exactly once.

    `now` stamps the rendered surfaces; None means the current local clock.
    Every collaborator is optional: a missing settings store treats every
    toggle as on, a missing source reports its honest unavailable state, and a
    missing store contributes an empty list. Plugin cards are returned with
    their insight attachment already applied.
    """
    # Imported here because app.py imports this module; the reverse import at
    # call time keeps the dependency acyclic.
    from nexuusbot.server.app import enabled_plugin_ids, live_sources, with_insight

    # The same fact the marketplace reports: the live runner decides,
    # never a constant, because production builds it without a transport.
    plugin_runtime = getattr(server, "plugins", None)
    plugin_runner = getattr(plugin_runtime, "runner", None)
    desk_network = bool(getattr(plugin_runner, "has_network", False))

    settings = server.settings

    def allowed(key: str) -> bool:
        """Return the settings toggle value, treating a missing store as on."""
        return settings is None or bool(settings.get(key))

    instant = now if now is not None else dt.datetime.now()
    now_ts = instant.timestamp()
    activity = getattr(server, "activity_log", None)
    excel_enabled = allowed("excel_enabled")
    calendar_enabled = allowed("calendar_enabled")
    research_enabled = allowed("endpoint_enabled")

    excel = server.excel
    sales_status = excel.status() if excel is not None else None
    # The source card's why line names the person's own refreshes when a
    # source has failed often enough to be worth explaining.
    sales_status = with_refresh_note(sales_status, activity, SRC_EXCEL, now_ts)
    if not excel_enabled:
        sales = SourceState("disabled", sales_status)
    elif sales_status is not None and sales_status.get("configured"):
        sales = SourceState("live", sales_status)
    else:
        sales = SourceState("unconfigured", sales_status)

    calendar = server.calendar
    if not calendar_enabled:
        commitments = SourceState("disabled", None)
    elif calendar is None:
        commitments = SourceState("unavailable", None)
    else:
        commitments = SourceState(
            "live",
            with_refresh_note(calendar.status(), activity, SRC_CALENDAR, now_ts),
        )

    audit_conn = server.audit_conn
    last_answered_ts = (
        audit_store.last_ok_ts(audit_conn, "llm.research") if audit_conn is not None else None
    )

    skills = server.skills.active() if server.skills is not None else []
    plugin_cards = (
        dashboard_plugin_cards(server.plugins.widget_cards())
        if server.plugins is not None else []
    )
    with_insight(server, plugin_cards)

    sources = live_sources(server)
    # The AI is connected when the dashboard's own source table says so:
    # the same truth the Desk health tile prints, read once.
    sample = bool(settings.get("sample_data")) if settings is not None else False
    setup = setup_payload(
        ai_connected=any(source.id == SRC_RESEARCH and source.status == STATUS_CONNECTED
                         for source in sources),
        sample=sample, excel=excel, calendar=calendar,
        outlook=outlook_status(server) if getattr(server, "microsoft", None) is not None else None)
    layout_entries = resolved_layout(server.layout, enabled_plugin_ids(server))
    custom_titles = {entry["key"]: entry["title"] for entry in layout_entries if entry["title"]}
    inbox_waiting = len(server.inbox.waiting()) if server.inbox is not None else 0
    learned_count = activity.count() if activity is not None else 0

    # The desk check is one more read of the same collaborators. A crashing
    # check is a fatal finding, not a dashboard error, so the whole run is
    # inside a try as a last resort: the dashboard always renders.
    try:
        from nexuusbot.deskcheck import summary
        from nexuusbot.server.app import desk_check_result

        desk_check = summary(desk_check_result(server))
    except Exception:  # noqa: BLE001 - a check never breaks the dashboard
        desk_check = {"attention": 0, "top": None}

    # The agent loop's summary is one more read of the same shape: when it
    # last ran a pass, when the next one is due, whether it is on, and
    # whether a pass is running right now (the face's background-pass
    # activity reads that flag; ticket 035-16). A loop that cannot answer
    # must not break the dashboard either.
    try:
        loop = getattr(server, "agent_loop", None)
        full = loop.status() if loop is not None else {}
        agent_loop = {
            "lastRunTs": full.get("lastRunTs"),
            "nextRunTs": full.get("nextRunTs"),
            "enabled": bool(full.get("enabled", False)),
            "running": bool(full.get("running", False)),
            "currentStep": full.get("currentStep"),
            "lastOk": full.get("lastOk"),
        }
    except Exception:  # noqa: BLE001 - the loop never breaks the dashboard
        agent_loop = {"lastRunTs": None, "nextRunTs": None, "enabled": False,
                      "running": False, "currentStep": None, "lastOk": None}

    # The pass digest's freshness (ticket 035-16): when the digest step
    # last wrote its daily summary, so a tile can prefer it over the
    # calendar-only view. A desk with no digest yet answers the honest
    # absence, and a broken store never breaks the dashboard.
    digest = {"ts": None, "day": None}
    try:
        digests = getattr(server, "digests", None)
        latest_digest = digests.latest() if digests is not None else None
        if latest_digest is not None:
            digest = {"ts": latest_digest["ts"], "day": latest_digest["day"]}
    except Exception:  # noqa: BLE001 - the digest never breaks the dashboard
        digest = {"ts": None, "day": None}

    # The ledger's change count (ticket 035-16): how many recorded desk
    # changes the What changed card and its count line describe, with the
    # newest entry's time so a surface can say "since your last look".
    ledger_state = {"count": 0, "latestTs": None}
    try:
        ledger_store = getattr(server, "ledger", None)
        ledger_entries = (ledger_store.entries(limit=200)
                          if ledger_store is not None else [])
        if ledger_entries:
            ledger_state = {"count": len(ledger_entries),
                            "latestTs": ledger_entries[0].ts}
    except Exception:  # noqa: BLE001 - the ledger never breaks the dashboard
        ledger_state = {"count": 0, "latestTs": None}

    # Recommendations are an enrichment of the same payload: a desk without a
    # builder (or a broken one) still renders every other decision.
    recommender = getattr(server, "recommender", None)
    recommendations: tuple[dict, ...] = ()
    if recommender is not None:
        try:
            recommendations = tuple(
                recommendation_payload(card) for card in recommender.waiting()
            )
        except Exception:  # noqa: BLE001 - a card never breaks the dashboard
            recommendations = ()

    # The decks are one read of the run store the /agents page already
    # keeps: the recent presentation runs that wrote a file. A desk
    # without the store (or a broken one) has no decks, and says so.
    agents = getattr(server, "agents", None)
    try:
        decks = tuple(deck_rows(agents.recent() if agents is not None else []))
    except Exception:  # noqa: BLE001 - a broken run store never breaks the dashboard
        decks = ()

    # The week line: one paste-ready sentence over the last seven days,
    # counted from the stores that already record what happened. A read
    # that fails says so rather than inventing activity.
    try:
        week = week_line(audit_conn=audit_conn, activity=activity,
                         agents=agents, now_ts=now_ts)
    except Exception:  # noqa: BLE001 - the week never breaks the dashboard
        week = "The week line could not be read."

    try:
        from nexuusbot.server.app import update_payload

        update_state = update_payload(server)
    except Exception:  # noqa: BLE001 - updates never break the dashboard
        update_state = {"banner": None, "available": None, "autoUpdate": False,
                        "channelSet": False, "lastResult": "none"}

    return DashboardState(
        version=nexuusbot.__version__,
        sample=sample,
        desk_network=desk_network,
        flags={
            "excelEnabled": excel_enabled,
            "calendarEnabled": calendar_enabled,
            "endpointEnabled": research_enabled,
        },
        sales=sales,
        commitments=commitments,
        research=ResearchState(research_enabled, last_answered_ts),
        sources=tuple(sources),
        sources_connected=sum(1 for source in sources if source.status == STATUS_CONNECTED),
        inbox_waiting=inbox_waiting,
        learned_count=learned_count,
        skills=tuple(skills),
        plugin_cards=tuple(plugin_cards),
        layout_entries=tuple(layout_entries),
        custom_titles=custom_titles,
        desk_check=desk_check,
        agent_loop=agent_loop,
        digest=digest,
        ledger_state=ledger_state,
        week=week,
        recommendations=recommendations,
        decks=decks,
        update=update_state,
        setup=setup,
        now=instant,
    )
