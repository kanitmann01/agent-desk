"""The settings kit: the markup vocabulary every Settings sub-tab shares.

The main Settings page and its Activity sub-tab used to hand-write the
same card, bar, table and link-group wrappers, so the sub-tab drifted
(the 035 complaint). This module is the one home for that markup: a
stamped card, the seven-entry section bar, the table scroller, the link
group, and the toggle row. The stylesheet in pages.py already styles
every class named here, so adopting the kit needs no new CSS.

Import direction: the kit imports from pages only, never from a view.
settings_view imports audit_view (an existing one-way cycle), so a view
importing the kit and the kit importing a view would close a loop.

The toggle row moved here from settings_view with its label registry,
and the hint registry lives beside it (035-9): every accepted toggle
key explains itself in one plain sentence, hovered as the native title
(no script anywhere) and named for a reader by the label's aria-label.
"""

import html
from typing import Sequence

# The seven Settings sections in bar order (spec 022). The key is the
# wrapper's data-settings-section and, where no card inside needs that id,
# the wrapper's own id; the address is what the bar links to. Preferences
# links to its card's own anchor, because a section and its card cannot
# share one id. Activity is the existing page of the same name.
SETTINGS_SECTIONS = (
    ("ai", "Your AI", "#ai"),
    ("tools", "Your tools", "#tools"),
    ("memory", "Memory", "#memory"),
    ("preferences", "Preferences", "#preferences"),
    ("activity", "Activity", "/settings/activity"),
    ("advanced", "Advanced", "#advanced"),
    ("diagnostics", "Diagnostics", "#diagnostics"),
)

# The plain words of the on/off rows, keyed by the setting they name. The
# dict covers every key the toggle endpoint accepts, so a row never needs
# a label of its own; a caller may still name one. The button text is
# rendered by toggle_row from the value.
TOGGLE_LABELS = {
    "excel_enabled": "Sales workbook watching",
    "calendar_enabled": "Calendar reading",
    "endpoint_enabled": "AI calls (assistant and research)",
    "quiet_hours": "Quiet hours (18:00-08:00)",
    "daily_cap": "Notifications per day",
    "mail_enabled": "Mail digest (headers only)",
    "mail_feeder": "Fetch Outlook alerts",
    "calendar_feeder": "Read Outlook reminders",
    "sample_data": "Sample data",
    "semantic_memory": "Semantic memory (embeddings)",
    "suggest_headers_only": "Suggest columns from headers only",
    "plugin_instance_cap": "Plugin instances per plugin",
    "recommendations": "Recommendations",
    "recommend_deadlines": "Deadline recommendations",
    "recommend_meetings": "Meeting prep recommendations",
    "recommend_horizon_days": "Look ahead",
    "recommend_model_rank": "Rank with my AI",
    "recommend_threshold": "Rank at or above",
    "autonomy": "Act on its own",
    "agent_loop_minutes": "Check every",
    "auto_update": "Install updates",
    "auto_update_plugins": "Update plugins too",
    "learn_topics": "Learn focus topics from repeated asks",
    "learn_profile": "Learn lines about you from your recent asks",
    "memory_capture": "Learn facts as you work",
    "memory_auto_approve": "Learn automatically",
    "memory_capture_assistant": "Learn from Assistant conversations",
    "memory_capture_research": "Learn from Research questions",
    "memory_capture_workbook": "Learn from the sales workbook",
    "memory_capture_agents": "Learn from the runs on the agents page",
    "skills_auto_create": "Skills: create from repeated asks",
    "skills_auto_refine": "Skills: improve from feedback",
    "skills_curator": "Skills: weekly curator",
    "plugins_auto_create": "Plugins: create from repeated asks",
}

# The one-sentence hint of each toggle row (035-9), keyed by the same
# setting as the labels. Copy comes from the settings registry's inline
# comments, the audit vocabulary and the cards' own explanation
# paragraphs, in glossary words (Learn automatically, Your AI, facts,
# tiles; never capture, endpoint, watch). toggle_row renders the hint as
# the label's native title (hover and focus explain the row with no
# script) and as the label's aria-label ("label. hint"), so a screen
# reader hears both the row's name and why it exists.
HINTS = {
    "excel_enabled": "Reads the sales workbook so tiles show current numbers.",
    "calendar_enabled": "Reads your calendar so meetings and deadlines reach the desk.",
    "endpoint_enabled": "Turns the calls to your AI on or off, for the assistant and for research.",
    "quiet_hours": "Holds notifications back between 18:00 and 08:00.",
    "daily_cap": "Caps the notifications of one day: three, one, or inbox only.",
    "mail_enabled": "Builds the mail digest from the headers of your exported mail files.",
    "mail_feeder": "Reads Outlook alerts from the notification store on this computer into the mail folder.",
    "calendar_feeder": "Reads Outlook reminders from the OS notification store into a calendar file.",
    "sample_data": "Fills a fresh desk with labelled example content, all tagged Sample; off removes exactly what it added.",
    "semantic_memory": "Finds facts by meaning as well as by their words.",
    "suggest_headers_only": "Suggestions see only your column names; off, up to five rows go too.",
    "plugin_instance_cap": "Caps how many copies of one plugin the desk can install.",
    "recommendations": "Turns suggestion cards on or off as a whole; off stops new ones and keeps the old.",
    "recommend_deadlines": "Turns a deadline saved in memory into a waiting card in Decisions.",
    "recommend_meetings": "Turns an upcoming meeting into a meeting prep card.",
    "recommend_horizon_days": "Sets how far ahead a saved deadline becomes a card.",
    "recommend_model_rank": "Asks your AI for a short reason and keeps only cards at or above the chosen score.",
    "recommend_threshold": "The score a card needs before it is shown; lower scores rest until the next morning.",
    "autonomy": "The desk acts on its own, and every change it makes is recorded on the Activity page with an Undo.",
    "agent_loop_minutes": "Sets how often the desk runs its own pass; off stops the automatic checks.",
    "auto_update": "Installs a newer version of the desk by itself when IT publishes one; off, it only tells you one exists.",
    "auto_update_plugins": "Includes your installed plugins when an update runs.",
    "learn_topics": "Learns your focus topics from asks you repeat.",
    "learn_profile": "Learns short lines about you from your recent asks; it needs your AI on too.",
    "memory_capture": "Lets the desk learn facts as you work.",
    "memory_auto_approve": "Saves a fact as soon as the desk notices it; off, it waits for you in the inbox.",
    "memory_capture_assistant": "Learns facts from what you tell the Assistant.",
    "memory_capture_research": "Learns facts from what you ask in Research.",
    "memory_capture_workbook": "Learns facts from the sales workbook you connected.",
    "memory_capture_agents": "Learns facts from the runs on the agents page.",
    "skills_auto_create": "Turns an ask you repeat into a saved skill, by itself.",
    "skills_auto_refine": "Improves desk-made skills from the feedback you queue.",
    "skills_curator": "Moves unused, unpinned desk-made skills toward archived once a week.",
    "plugins_auto_create": "Builds and installs a plugin from a repeated tile ask; every install lands in the ledger with an undo.",
}

# The Check every cycle's button words, keyed by the setting's minutes.
_INTERVAL_WORDS = {60: "1 hour", 30: "30 min", 240: "4 hours", 0: "Off"}


def settings_card(card_id: str, title: str, stamp_html: str = "",
                  body_html: str = "") -> str:
    """One settings card: the scaffolding and its live-state header.

    `<section class='card settings-card' id='{card_id}'>` with a `w-head`
    holding the title and, when one is given, the stamp. A stamp is the
    card's live state on this machine, read when the page rendered,
    never a decoration; a card with no live state to name carries none.
    The body is the caller's escaped markup, one idea per paragraph.
    """
    stamp = f"<span class='stamp'>{stamp_html}</span>" if stamp_html else ""
    return (f"<section class='card settings-card' id='{card_id}'>\n"
            f"<div class='w-head'><h2>{title}</h2>{stamp}</div>\n"
            f"{body_html}\n"
            f"</section>")


def settings_bar(active_href: str | None = None) -> str:
    """The section bar: six entries, one address each (Activity is a page).

    `active_href` marks the entry the reader is on with
    aria-current='page', which the stylesheet styles, so a sub-tab page
    (the Activity page) marks itself with no script. The main Settings
    page passes nothing: it shows every section at once and its script
    owns aria-current while switching.

    A hash names a card only on the Settings document. From the Activity
    page a bare #ai changes the address and the other tabs stay on this
    page, because that fragment is not here. Those entries name /settings.
    """
    links = []
    for _key, title, href in SETTINGS_SECTIONS:
        address = "/settings" + href if active_href and href.startswith("#") else href
        current = " aria-current='page'" if href == active_href else ""
        links.append(f"<a href='{address}'{current}>{title}</a>")
    links = "".join(links)
    return ("<nav class='settings-bar' data-settings-bar"
            " aria-label='Settings sections'>" + links + "</nav>")


def settings_table(headers: Sequence[str], rows_html: str,
                   scroller: bool = True) -> str:
    """The one table wrapper: a .rows table, in a scroller by default.

    Every table on the settings pages rides in this shape, so a wide
    trail scrolls inside its card instead of stretching the column
    (pinned by the text-fit suite). `rows_html` is the caller's
    pre-built `<tr>` markup. A page that is already one scroller passes
    scroller=False, so its tables add no nested scrollbar (038-11).
    """
    cells = "".join(f"<th scope='col'>{header}</th>" for header in headers)
    table = ("<table class='rows'>"
             f"<thead><tr>{cells}</tr></thead>"
             f"<tbody>{rows_html}</tbody></table>")
    return f"<div class='table-scroll'>{table}</div>" if scroller else table


def settings_links(items_html: str) -> str:
    """The one link group: chips of buttons in a flex row.

    `items_html` is the caller's pre-built `<a>` markup (deep links,
    filter chips); this is only the shared wrapper div.
    """
    return f"<div class='settings-links'>{items_html}</div>"


def hint_mark() -> str:
    """The quiet info icon that says a settings label carries a hint.

    The label owns the sentence's title and accessible name, so the mark
    is decorative, hidden from readers and left out of the tab order. Its
    size and ink come from the one .setting-hint rule in the server sheet.
    """
    return ("<svg class='setting-hint' aria-hidden='true' focusable='false' "
            "viewBox='0 0 24 24' fill='none' stroke='currentColor' "
            "stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
            "<circle cx='12' cy='12' r='9'/>"
            "<path d='M12 10.5v6'/><path d='M12 7.5h.01'/></svg>")


def toggle_row(key: str, value, label: str | None = None,
               section: str = "advanced", hint: str | None = None) -> str:
    """One settings row: its label and a switch showing the current value.

    daily_cap is shown as a named level, agent_loop_minutes as the cycle's words,
    plugin_instance_cap as a plain count, and every other key as State: On or
    State: Off. A binary button also carries aria-pressed and its full spoken
    name, so the value is a state rather than an instruction. The switch is a
    plain form post, so it works with no script; with the script the same form
    keeps the page and shows its busy state. data-setting names the key the
    client posts back, and return_to lands the no-script post on the section
    that holds it.

    The hint defaults to the row's HINTS sentence; an explicit hint replaces it
    and hint="" drops it. A hinted row's label carries the sentence as its
    native title (hovering explains the row with no script) and as its
    aria-label ("label. hint"), with a quiet mark saying a hint is there.
    """
    label = label or TOGGLE_LABELS.get(key, key)
    hint = HINTS.get(key, "") if hint is None else hint
    if key == "daily_cap":
        shown = {3: "3 (normal)", 1: "1 (quiet)", 0: "0 (inbox only)"}[value]
        state = shown
    elif key == "agent_loop_minutes":
        state = _INTERVAL_WORDS.get(value, str(value))
    elif key == "plugin_instance_cap":
        state = str(value)
    elif key == "recommend_horizon_days":
        state = f"{value} days"
    elif key == "recommend_threshold":
        state = f"{value} or higher"
    else:
        state = "On" if value else "Off"
    binary = key not in (
        "daily_cap", "agent_loop_minutes", "plugin_instance_cap",
        "recommend_horizon_days", "recommend_threshold",
    )
    pressed = (
        " aria-pressed='true'" if binary and value
        else " aria-pressed='false'" if binary else ""
    )
    button_spoken = html.escape(f"{label}: {state}", quote=True)
    state_label = (
        "<span class='setting-state' aria-hidden='true'>State</span>"
        if binary else ""
    )
    if hint:
        title = html.escape(hint, quote=True)
        spoken = html.escape(f"{label}. {hint}", quote=True)
        label_html = (f"<span title='{title}' aria-label='{spoken}'>{label}"
                      f"{hint_mark()}</span>")
    else:
        label_html = f"<span>{label}</span>"
    return (
        f"<div class='setting-row'>{label_html}"
        "<form method='post' action='/settings/toggle' class='setting-form'>"
        f"<input type='hidden' name='key' value='{key}'>"
        f"<input type='hidden' name='return_to' value='/settings#{section}'>"
        f"{state_label}"
        f"<button class='btn btn-secondary' type='submit' data-setting='{key}'"
        f"{pressed} aria-label='{button_spoken}'>{state}</button>"
        "</form></div>"
    )
