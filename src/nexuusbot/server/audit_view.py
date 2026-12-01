"""The activity page under Settings: one trail for everything.

The old activity page showed inbox decisions only and sent every other
row to the CSV export. That split made the desk's own record invisible
from inside the app: model calls, file reads, plugin changes and settings
saves were happening but no screen showed them. This page shows the
audit store as one trail, newest first, plus the questions typed into
research and the assistant (which live in their own table). The CSV
export stays byte-identical; it is the same rows in the shape Security
reads.
"""

import html
from datetime import datetime
from urllib.parse import urlencode

from nexuusbot.server.activity_view import DECISIONS
from nexuusbot.server.pages import page_shell, status_line
from nexuusbot.server.settings_kit import (
    settings_bar,
    settings_card,
    settings_links,
    settings_table,
)
from nexuusbot.update.stage import describe_diff

# Every action prefix the audit vocabulary uses, and the plain word the
# trail calls it. Order is stable: the summary line follows it.
KINDS = (
    ("inbox.", "Decision"),
    ("demo.", "Decision"),
    ("ledger.", "Decision"),
    ("keys.", "Decision"),
    ("memory.", "Memory"),
    ("profile.", "Memory"),
    ("llm.", "Model call"),
    ("excel.", "File"),
    ("calendar.", "File"),
    ("mail.", "Mail"),
    ("plugin.", "Plugin"),
    ("registry.", "Registry"),
    ("settings.", "Settings"),
    ("peer.", "Peer"),
    ("deskcheck.", "Desk check"),
    ("agentloop.", "Agent"),
    ("recommend.", "Agent"),
    ("update.", "Update"),
    ("skill.", "Skills"),
)


def kind_for(action: str) -> str:
    """The trail's word for an action, from its family prefix."""
    for prefix, label in KINDS:
        if action.startswith(prefix):
            return label
    return "Other"


def word_for(action: str) -> str:
    """A decision's plain word, or the action code for everything else."""
    return DECISIONS.get(action, action)


# The phrases older builds put in an llm row's detail when no AI
# connection was saved. Those rows say the desk could not ask, not what
# it asked, so the default trail leaves them out with the registry reads.
NO_AI_PHRASES = (
    "no ai connection",
    "no ai key",
    "no ai is saved",
)


def is_quiet(entry: dict) -> bool:
    """Whether a row belongs to the background hum, not the day's work.

    The plugins page reads the registry on every visit, and a desk with no
    AI connection used to write one failed llm row per ask. Both flood the
    trail without telling the reader anything new.
    """
    action = str(entry.get("action", ""))
    if action == "registry.read":
        return True
    if not action.startswith("llm."):
        return False
    if str(entry.get("status", "ok")) == "ok":
        return False
    detail = str(entry.get("detail", "")).lower()
    return any(phrase in detail for phrase in NO_AI_PHRASES)


def search_text(entry: dict) -> str:
    """Everything one row says, as the one string search looks in."""
    action = str(entry.get("action", ""))
    return " ".join((
        when_text(float(entry.get("ts", 0))),
        kind_for(action),
        word_for(action),
        action,
        str(entry.get("target", "")),
        str(entry.get("detail", "")),
        str(entry.get("status", "")),
        str(entry.get("model", "")),
    ))


def quiet_note(quiet: list[dict]) -> str:
    """The hidden rows counted by their two kinds, in plain words."""
    reads = sum(1 for entry in quiet
                if str(entry.get("action", "")) == "registry.read")
    calls = len(quiet) - reads

    def count_word(count: int, singular: str, plural: str) -> str:
        """One count read as a number with its singular or plural word."""
        return f"{count} {singular if count == 1 else plural}"

    parts = []
    if reads:
        parts.append(count_word(reads, "registry read", "registry reads"))
    if calls:
        parts.append(count_word(
            calls, "old call with no AI connection",
            "old calls with no AI connection"))
    return " and ".join(parts)


def _address(kind: str | None = None, q: str = "", show: str = "") -> str:
    """One trail address, carrying the filters the reader chose."""
    params = {}
    if kind:
        params["kind"] = kind
    if q:
        params["q"] = q
    if show:
        params["show"] = show
    return "/settings/activity" + (f"?{urlencode(params)}" if params else "")


def trail_window(
    entries: list[dict],
    kind: str | None = None,
    q: str = "",
    show: str = "",
) -> tuple[list[dict], list[dict], list[dict], str | None, str]:
    """The rows one address shows, the rows its kind chips count, and the quiet ones.

    The default view leaves the quiet rows out. Asking for a kind, a search
    or show=all says the reader wants the whole trail, so the quiet rows
    join in before the kind and search narrow it. The base list (before
    the kind) is what the chips count, so a chip never promises rows the
    page would hide.
    """
    known = {label for _prefix, label in KINDS}
    if kind not in known:
        kind = None
    q = q.strip()
    quiet = [entry for entry in entries if is_quiet(entry)]
    include_quiet = show == "all" or bool(q) or kind is not None
    base = list(entries) if include_quiet else [
        entry for entry in entries if not is_quiet(entry)]
    if q:
        needle = q.lower()
        base = [entry for entry in base if needle in search_text(entry).lower()]
    shown = [entry for entry in base
             if kind is None or kind_for(entry.get("action", "")) == kind]
    return shown, base, quiet, kind, q


def when_text(ts: float) -> str:
    """A stored audit timestamp as local wall-clock time, to the second.

    The store keeps epoch seconds; the display is local because a reader compares the
    trail against their own clock.
    """
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def kind_counts(entries: list[dict]) -> str:
    """One honest sentence: how many rows of each kind are on the page."""
    counts: dict[str, int] = {}
    for entry in entries:
        label = kind_for(entry.get("action", ""))
        counts[label] = counts.get(label, 0) + 1
    parts: list[str] = []
    seen: set[str] = set()
    for _prefix, label in KINDS:
        if label in seen:
            continue
        seen.add(label)
        count = counts.get(label)
        if count:
            parts.append(f"{count} {label.lower()}")
    if not parts:
        return ""
    return ", ".join(parts)


def _rows(entries: list[dict]) -> str:
    """The trail table for one page of entries, in the order given.

    Every dynamic value is escaped and detail is cut at 200 characters. There is no
    empty state: the caller decides what to render when the list is empty.
    """
    body = []
    for entry in entries:
        action = str(entry.get("action", ""))
        word = word_for(action)
        detail = html.escape(str(entry.get("detail", ""))[:200])
        target = html.escape(str(entry.get("target", "")))
        code = (
            f" <span class='empty mono'>{html.escape(action)}</span>"
            if word != action else ""
        )
        what = detail
        if target and target != action:
            what = f"{what} <span class='empty mono'>{target}</span>" if what else (
                f"<span class='empty mono'>{target}</span>"
            )
        sent = str(entry.get("sent") or "")
        if sent:
            what += (
                "<details class='sent-reveal'>"
                "<summary>What was sent</summary>"
                f"<div class='sent-copy'>{html.escape(sent)}</div>"
                "</details>"
            )
        status = str(entry.get("status", "ok"))
        status_html = (
            "<span class='empty'>ok</span>" if status == "ok"
            else f"<b>{html.escape(status)}</b>"
        )
        body.append(
            "<tr><td class='mono nowrap'>"
            f"{when_text(float(entry.get('ts', 0)))}</td>"
            f"<td>{html.escape(kind_for(action))}</td>"
            f"<td><b>{html.escape(word)}</b>{code}</td>"
            f"<td>{what}</td><td>{status_html}</td></tr>"
        )
    return settings_table(
        ("When", "Kind", "Action", "What", "Status"), "".join(body),
        scroller=False)


def questions_table(questions: list[dict]) -> str:
    """The questions table, newest first, or a one-line empty state.

    The activity log returns its rows oldest first, so the list is reversed here. The
    empty state keeps the caller's section renderable before anything has been asked.
    """
    if not questions:
        return (
            "<p class='empty'>Nothing asked yet. Research and assistant "
            "questions land here, for you to see.</p>"
        )
    body = "".join(
        "<tr><td class='mono nowrap'>"
        f"{when_text(float(q.get('ts', 0)))}</td>"
        f"<td>{html.escape(str(q.get('kind', '')))}</td>"
        f"<td>{html.escape(str(q.get('text', ''))[:200])}</td></tr>"
        for q in reversed(questions)
    )
    return settings_table(("When", "Kind", "What you asked"), body,
                          scroller=False)


def kind_chips(entries: list[dict]) -> list[tuple[str, int]]:
    """(label, count) per family present, in the stable KINDS order."""
    counts: dict[str, int] = {}
    for entry in entries:
        label = kind_for(entry.get("action", ""))
        counts[label] = counts.get(label, 0) + 1
    chips = []
    seen: set[str] = set()
    for _prefix, label in KINDS:
        if label in seen:
            continue
        seen.add(label)
        if counts.get(label):
            chips.append((label, counts[label]))
    return chips


def _filter_bar(entries: list[dict], kind: str | None, q: str = "",
                show: str = "") -> str:
    """The kind filter: one link per family present, plus All.

    `entries` is the trail before the kind narrows it, so a chip counts
    what its link would show; the search and show-all ride along on every
    link.
    """
    links = []
    all_class = "btn btn-secondary" if kind else "btn"
    links.append(f"<a class='{all_class}' href='{_address(q=q, show=show)}'>"
                 f"All {len(entries)}</a>")
    for label, count in kind_chips(entries):
        active = "btn" if label == kind else "btn btn-secondary"
        links.append(
            f"<a class='{active}' href='{_address(kind=label, q=q, show=show)}'>"
            f"{html.escape(label)} {count}</a>"
        )
    return settings_links("".join(links))


def _search_form(kind: str | None, q: str, show: str = "") -> str:
    """The trail's search box: a plain GET, so it works with no script."""
    hidden = ""
    if kind:
        hidden += (f"<input type='hidden' name='kind' "
                   f"value='{html.escape(kind, quote=True)}'>")
    if show:
        hidden += (f"<input type='hidden' name='show' "
                   f"value='{html.escape(show, quote=True)}'>")
    value = f" value='{html.escape(q, quote=True)}'" if q else ""
    clear = (f"<a class='btn btn-secondary' href='{_address(kind=kind, show=show)}'>"
             "Clear</a>") if q else ""
    return (
        "<form class='settings-search' method='get' action='/settings/activity'"
        " role='search'>"
        f"{hidden}"
        f"<input type='search' name='q'{value} placeholder='Search the trail'"
        " aria-label='Search the trail'>"
        "<button class='btn btn-secondary' type='submit'>Search</button>"
        f"{clear}</form>"
    )


def _ledger_what(entry) -> str:
    """What a change did: its sentence, its subject, and an update's diff.

    A staged update carries the files it changes in its detail, so the row
    says what the new version contains instead of only that it arrived.
    """
    why = html.escape(entry.why)
    subject = (
        f"<br><span class='empty mono'>{html.escape(entry.subject)} · "
        f"{html.escape(entry.action)}</span>"
    )
    if entry.action != "update.applied":
        return why + subject
    diff = entry.detail.get("diff") if isinstance(entry.detail, dict) else None
    if not isinstance(diff, dict):
        return why + subject
    return (
        f"{why}{subject}<br><span class='empty'>"
        f"{html.escape(describe_diff(diff))}</span>"
    )


def undo_word(entry) -> str:
    """The row's one action word: Roll back only for an update."""
    return "Roll back" if entry.action == "update.applied" else "Undo"


def undone_word(entry) -> str:
    """The row's past form once its action has run."""
    return "Rolled back" if entry.action == "update.applied" else "Undone"


def can_undo(entry) -> bool:
    """Whether the page offers the row's action, not only the ledger.

    An update that captured no earlier program has nothing to return to,
    so it shows no Roll back even though the ledger can reverse its row.
    """
    if not entry.undoable:
        return False
    if entry.action != "update.applied":
        return True
    detail = entry.detail if isinstance(entry.detail, dict) else {}
    return detail.get("canRollBack") is not False


def _ledger_section(ledger_entries: list) -> str:
    """The ledger section of the page, rendered as a stamped card.

    The rows come from the action ledger, newest first. An entry that can
    still be undone carries a POST form (so the page works without
    JavaScript); once undone, the row says when, taken from the undo entry
    when it is still in the page window. The stamp is the card's live
    state: how many changes can still be undone.
    """
    intro = (
        "<p>Every change the desk made on its own is listed here, newest "
        "first, with the state it replaced so Undo or Roll back can put it "
        "back.</p>"
    )
    if not ledger_entries:
        return settings_card(
            "changes", "Changes the desk made by itself", "0 CHANGES",
            intro + "\n<p class='empty'>The desk hasn't changed anything "
            "by itself yet.</p>")
    stamps = {entry.id: entry.ts for entry in ledger_entries}
    rows = []
    for entry in ledger_entries:
        cells = [
            f"<td class='mono'>{html.escape(when_text(entry.ts))}</td>",
            f"<td>{_ledger_what(entry)}</td>",
        ]
        is_update = entry.action == "update.applied"
        if can_undo(entry):
            label = undo_word(entry)
            cells.append(
                '<td><form method="post" action="/api/ledger/undo">'
                f'<input type="hidden" name="id" value="{html.escape(entry.id, quote=True)}">'
                '<input type="hidden" name="return_to" value="/settings/activity">'
                f'<button class="btn btn-secondary" type="submit">{label}</button>'
                "</form></td>"
            )
        elif entry.undone_by:
            when = stamps.get(entry.undone_by)
            verb = undone_word(entry)
            cells.append(
                f"<td>{verb}{(' ' + when_text(when)) if when is not None else ''}</td>"
            )
        elif is_update:
            cells.append("<td class='empty'>No earlier version</td>")
        else:
            cells.append("<td class='empty'>-</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    undoable = sum(1 for entry in ledger_entries if can_undo(entry))
    stamp = f"{undoable} UNDOABLE" if undoable else f"{len(ledger_entries)} CHANGES"
    return settings_card(
        "changes", "Changes the desk made by itself", stamp,
        intro + "\n" + settings_table(("When", "What changed", "Undo"),
                                      "".join(rows), scroller=False))


def render_audit_page(
    entries: list[dict],
    questions: list[dict],
    version: str,
    inbox_count: int = 0,
    kind: str | None = None,
    ledger_entries: list | None = None,
    notice: str = "",
    q: str = "",
    show: str = "",
) -> str:
    """The full trail document, newest first, as a Settings sub-tab.

    The page shares the settings vocabulary through the settings kit: the
    section bar with its own entry marked current (no script needed), its
    sections as stamped cards whose stamps read the store counts, and its
    notices through the shared status line, whose alert role and length
    cap the undo-failure redirect rides. Navigation lives in the shell's
    crumb and rail, so there is no back link here. The default view leaves
    the quiet rows out with a count and a way to show them; a kind filter
    or a search shows only the trail card, because the desk's changes and
    the questions belong to the whole trail.
    """
    shown, base, quiet, kind, q = trail_window(entries, kind, q, show)
    summary = kind_counts(shown)
    failed = sum(1 for e in shown if str(e.get("status", "ok")) != "ok")
    summary_line = f"{len(shown)} entries"
    if kind:
        summary_line = f"{len(shown)} {kind.lower()} entries"
    if q:
        summary_line += f" matching {q}"
    if summary:
        summary_line += f": {summary}"
    if failed:
        summary_line += f" · {failed} with a failure status"
    if shown:
        trail = _rows(shown)
    elif q:
        trail = (
            f"<p class='empty'>Nothing matches {html.escape(q)}. Try fewer "
            f"words, or <a href='{_address(kind=kind, show=show)}'>clear the "
            "search</a>.</p>"
        )
    elif kind:
        trail = f"<p class='empty'>Nothing of the {html.escape(kind)} kind yet.</p>"
    else:
        trail = (
            "<p class='empty'>Nothing recorded yet. Approve a card, read a "
            "workbook, install a plugin, change a setting or ask a question "
            "and it lands here, newest first.</p>"
        )
    hidden = len(quiet) if (quiet and not (show == "all" or q or kind)) else 0
    if hidden:
        quiet_line = (
            f"<p class='empty'>{hidden} quiet row"
            f"{'s' if hidden != 1 else ''} hidden: "
            f"{html.escape(quiet_note(quiet))}. "
            f"<a href='{_address(kind=kind, q=q, show='all')}'>Show them</a></p>"
        )
    elif quiet and show == "all" and not q and not kind:
        quiet_line = (
            "<p class='empty'>Showing the quiet rows too. "
            f"<a href='{_address()}'>Hide them</a></p>"
        )
    else:
        quiet_line = ""
    trail_card = settings_card(
        "trail", "The trail", f"{len(shown)} ENTRIES",
        _search_form(kind, q, show)
        + _filter_bar(base, kind, q, show)
        + f"\n<p class='empty'>{html.escape(summary_line)}</p>\n"
        + (f"{quiet_line}\n" if quiet_line else "")
        + trail)
    questions_card = "" if kind else settings_card(
        "questions", "Questions you asked", f"{len(questions)} ASKED",
        "<p>The asks that flowed through research and the assistant. No\n"
        "keystrokes, no screen, and this list is yours.</p>\n"
        f"{questions_table(questions)}")
    content = f"""<h1>Activity</h1>
{status_line(notice, "alert")}
{settings_bar("/settings/activity")}
<p>Everything the desk recorded, newest first: inbox decisions, model
calls, file reads, mail, plugin changes, settings saves and peer traffic,
plus the questions you typed. Registry reads and old rows with no AI
connection are hidden until you ask for them. This is the screen behind the
<a href="/audit/export.csv">CSV export</a> Security reads.</p>
<div class='settings-stack'>
{"" if kind else _ledger_section(ledger_entries or [])}
{trail_card}
{questions_card}
</div>"""
    return page_shell("Activity", "/settings", content, version, inbox_count=inbox_count)
