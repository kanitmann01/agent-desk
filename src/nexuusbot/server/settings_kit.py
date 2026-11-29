"""The settings kit: the markup vocabulary every Settings sub-tab shares.

The main Settings page and its Activity sub-tab used to hand-write the
same card, bar, table and link-group wrappers, so the sub-tab drifted
(the 035 complaint). This module is the one home for that markup: a
stamped card, the six-entry section bar, the table scroller, the link
group, and the toggle row. The stylesheet in pages.py already styles
every class named here, so adopting the kit needs no new CSS.

Import direction: the kit imports from pages only, never from a view.
settings_view imports audit_view (an existing one-way cycle), so a view
importing the kit and the kit importing a view would close a loop.

The toggle row moved here from settings_view with its label registry, so
the tooltip ticket (035-9) has one place to add hints.
"""

from typing import Sequence

# The six Settings sections in bar order (spec 022). The key is the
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
)

# The plain words of the on/off rows, keyed by the setting they name. The
# button text is rendered by toggle_row from the value; this dict is the
# row's label when its caller does not name one.
TOGGLE_LABELS = {
    "excel_enabled": "Sales workbook watching",
    "calendar_enabled": "Calendar reading",
    "endpoint_enabled": "AI calls (assistant and research)",
    "quiet_hours": "Quiet hours (18:00-08:00)",
    "daily_cap": "Notifications per day",
    "mail_enabled": "Mail digest (headers only)",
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
}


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
    """
    links = "".join(
        f"<a href='{href}' aria-current='page'>{title}</a>"
        if href == active_href else f"<a href='{href}'>{title}</a>"
        for _key, title, href in SETTINGS_SECTIONS)
    return ("<nav class='settings-bar' data-settings-bar"
            " aria-label='Settings sections'>" + links + "</nav>")


def settings_table(headers: Sequence[str], rows_html: str) -> str:
    """The one table wrapper: a scroller with a .rows table.

    Every table on the settings pages rides in this shape, so a wide
    trail scrolls inside its card instead of stretching the column
    (pinned by the text-fit suite). `rows_html` is the caller's
    pre-built `<tr>` markup.
    """
    cells = "".join(f"<th scope='col'>{header}</th>" for header in headers)
    return ("<div class='table-scroll'><table class='rows'>"
            f"<thead><tr>{cells}</tr></thead>"
            f"<tbody>{rows_html}</tbody></table></div>")


def settings_links(items_html: str) -> str:
    """The one link group: chips of buttons in a flex row.

    `items_html` is the caller's pre-built `<a>` markup (deep links,
    filter chips); this is only the shared wrapper div.
    """
    return f"<div class='settings-links'>{items_html}</div>"


def toggle_row(key: str, value, label: str | None = None,
               section: str = "advanced") -> str:
    """One settings row: its label and a switch showing the current value.

    daily_cap is shown as a named level, plugin_instance_cap as a plain count, and every
    other key as On or Off, so the button text reads as the state the next click
    changes. The switch is a plain form post, so it works with no script; with the
    script the same form keeps the page and shows its busy state. data-setting names
    the key the client posts back, and return_to lands the no-script post on the
    section that holds it.
    """
    label = label or TOGGLE_LABELS.get(key, key)
    if key == "daily_cap":
        shown = {3: "3 (normal)", 1: "1 (quiet)", 0: "0 (inbox only)"}[value]
        state = shown
    elif key == "plugin_instance_cap":
        state = str(value)
    elif key == "recommend_horizon_days":
        state = f"{value} days"
    elif key == "recommend_threshold":
        state = f"{value} or higher"
    else:
        state = "On" if value else "Off"
    return (
        f"<div class='setting-row'><span>{label}</span>"
        "<form method='post' action='/settings/toggle' class='setting-form'>"
        f"<input type='hidden' name='key' value='{key}'>"
        f"<input type='hidden' name='return_to' value='/settings#{section}'>"
        f"<button class='btn btn-secondary' type='submit' data-setting='{key}'>{state}</button>"
        "</form></div>"
    )
