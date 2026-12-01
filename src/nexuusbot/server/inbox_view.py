"""The inbox page: cards, their age, their way back.

Server-rendered in the design language. Each waiting card has one primary
action; the reversible and follow-up actions sit in a native disclosure.
The empty state names what will appear and links to recent activity.
"""

import html
from datetime import datetime
from urllib.parse import quote

from nexuusbot.inbox.core import Card
from nexuusbot.ledger import undo_answer
from nexuusbot.server.demo import Widget  # noqa: F401  (contract reference)
from nexuusbot.server.demo_data import is_sample_card
from nexuusbot.server.pages import page_shell, status_line

_KIND_LABEL = {
    "suggestion": "Suggestion",
    "skill_proposal": "Pattern noticed",
    "update_consent": "Update needs your OK",
    "brief": "Before your meeting",
    "feature_request": "Feature request",
    "mail_digest": "Mail digest",
    "mail_follow_up": "Needs a reply",
    "memory_draft": "Save to memory",
    "memory_reflection": "Save observation",
}
_MAIL_KINDS = {"mail_digest", "mail_follow_up"}
CLEAR_DISMISSED_ID = "__clear_all__"


def _sample_tag(card: Card) -> str:
    """The Sample tag, shared by the waiting card and recovery shelf."""
    return " <span class='tag-sample'>Sample</span>" if is_sample_card(card) else ""


def _local_href(value: object) -> str:
    """A safe same-desk link, or an empty string for an absent or external one."""
    if not isinstance(value, str) or not value.startswith("/"):
        return ""
    return "" if value.startswith(("//", "/\\")) else value


def _source_href(card: Card, recommendation: dict) -> str:
    """The card's own source: its recommendation page or the mail message."""
    explicit = _local_href((card.meta or {}).get("sourceHref"))
    if explicit:
        return explicit
    if card.kind == "mail_follow_up":
        message_id = (card.meta or {}).get("messageId")
        if isinstance(message_id, str) and message_id:
            return "/mail/" + quote(message_id, safe="")
    if card.kind == "mail_digest":
        return "/mail"
    if card.kind in {"memory_draft", "memory_reflection"}:
        return "/memory"
    if card.kind == "brief":
        return "/walkthrough/calendar"
    return _local_href(recommendation.get("href")) or "/activity"


def card_html(card: Card, now_ts: float) -> str:
    """One card with one primary action, a source link and secondary actions."""
    created = datetime.fromtimestamp(card.created_ts)
    age = f"Waiting since {created.strftime('%H:%M')}"
    expired = card.is_expired(now_ts)
    window = ""
    if card.window_hours is not None:
        window = f"<span class='empty'> Time window: {card.window_hours:g}h.</span>"
        if expired:
            age += ", window passed"
    expired_class = " amber" if expired else ""
    body_html = f"<p>{html.escape(card.body)}</p>" if card.body else ""
    # A mail card's text is the thing being accepted, so the card shows it
    # before the decision, not only inside the edit form.
    draft_preview = ""
    if (isinstance((card.meta or {}).get("mailDraft"), dict)
            and card.draft.strip()):
        draft_preview = (
            f"<pre class='draft-preview'>{html.escape(card.draft)}</pre>")
    instruction = (card.meta or {}).get("instruction")
    instruction_html = (
        f"<p class='card-instruction'><span class='empty'>Asked for more "
        f"info:</span> {html.escape(instruction)}</p>"
        if isinstance(instruction, str) and instruction.strip() else ""
    )
    # Accepting a proposed send is the ask-first mail.send action. The
    # card says whether that can be undone before the owner presses it,
    # in the ledger's own words.
    undo_html = ""
    if isinstance((card.meta or {}).get("mailDraft"), dict):
        undo_html = (
            f"<p class='card-instruction'>{html.escape(undo_answer('mail.send')['sentence'])}</p>"
        )
    recommendation = (card.meta or {}).get("recommendation")
    recommendation = recommendation if isinstance(recommendation, dict) else {}
    href = _local_href(recommendation.get("href"))
    label = card.action_label or recommendation.get("actionLabel") or "Open"
    card_id = html.escape(card.id)
    if href:
        # A page label opens that page. Accepting would consume the card.
        action = (
            f"<a class='btn btn-primary' href='{html.escape(href)}'>"
            f"{html.escape(label)}</a>"
        )
    else:
        action = (
            f"<form method='post' action='/inbox/cards/{card_id}/accept'>"
            f"<button class='btn btn-primary' data-accept='{html.escape(card.id)}'>"
            f"{html.escape(label)}</button>"
            "</form>"
        )
    forms = [
        f"<form method='post' action='/inbox/cards/{card_id}/dismiss'>"
        f"<button class='btn btn-secondary' data-dismiss='{html.escape(card.id)}'>Dismiss</button>"
        "</form>",
        f"<form method='post' action='/inbox/cards/{card_id}/snooze' class='cardform'>"
        f"<label class='empty' for='snooze-{card_id}'>Snooze</label>"
        f"<select id='snooze-{card_id}' name='choice'>"
        "<option value='1h'>One hour</option>"
        "<option value='tomorrow'>Tomorrow morning</option>"
        "</select>"
        "<button class='btn btn-secondary' type='submit'>Snooze</button>"
        "</form>",
        f"<form method='post' action='/inbox/cards/{card_id}/more-info' class='cardform'>"
        f"<label class='empty' for='info-{card_id}'>Clarify</label>"
        f"<input id='info-{card_id}' type='text' name='instruction' "
        "placeholder='What should the agent clarify?' required>"
        "<button class='btn btn-secondary' type='submit'>Ask for more info</button>"
        "</form>",
    ]
    edit_form = (
        f"<form method='post' action='/inbox/cards/{card_id}/edit' class='cardform'>"
        f"<label class='empty' for='draft-{card_id}'>Draft</label>"
        f"<textarea id='draft-{card_id}' name='draft' rows='2'>"
        f"{html.escape(card.draft)}</textarea>"
        "<button class='btn btn-secondary' type='submit'>Save draft</button>"
        "</form>"
    )
    if card.kind in _MAIL_KINDS:
        forms.insert(0,
            f"<form method='post' action='/inbox/cards/{card_id}/draft-reply' "
            f"data-draft-reply='{card_id}' data-wait='#card-{card_id}' "
            "data-wait-shape='answer' data-wait-label='Drafting the reply...' "
            "data-busy='Drafting...' class='cardform'>"
            "<button class='btn btn-secondary' type='submit'>Draft a reply</button>"
            "</form>"
        )
        forms.insert(1, edit_form)
    elif card.kind in {"memory_draft", "memory_reflection"}:
        forms.insert(0, edit_form)
    elif isinstance((card.meta or {}).get("mailDraft"), dict):
        # A proposed send's words are editable before Accept, like a
        # hand-typed reply's; accepting writes the edited draft.
        forms.insert(0, edit_form)
    if card.kind == "update_consent":
        forms.append(
            f"<form method='post' action='/inbox/cards/{card_id}/accept' class='cardform cardform-wide'>"
            "<label class='empty'>"
            "<input type='checkbox' name='for_plugin' value='1'>"
            " Also allow this exact widening for this plugin"
            "</label>"
            "<button class='btn btn-secondary' type='submit'>Allow and accept</button>"
            "</form>"
        )
    source_href = _source_href(card, recommendation)
    source = (
        f"<a class='card-source' href='{html.escape(source_href)}'>Open source</a>"
        if source_href else ""
    )
    return (
        f"<article class='widget{expired_class}' id='card-{html.escape(card.id)}' "
        f"data-freshness-status='{'attention' if expired else 'fresh'}'>"
        "<div class='w-head'>"
        f"<span class='origin-line nowrap'>{html.escape(_KIND_LABEL.get(card.kind, card.kind))}</span>"
        f"{_sample_tag(card)}"
        f"<span class='stamp'><span class='dot{' amber' if expired else ''}' aria-hidden='true'></span>"
        f"<time data-inbox-time data-created-ts='{card.created_ts}' "
        f"datetime='{created.isoformat()}'>{html.escape(age)}</time></span></div>"
        f"<h3>{html.escape(card.title)}</h3>"
        f"{body_html}"
        f"{draft_preview}"
        f"{instruction_html}"
        f"{undo_html}"
        f"<p class='origin-why'>{html.escape(card.origin)}{window}</p>"
        f"<div class='cardrow card-primary'>{action}</div>"
        f"{source}"
        "<details class='card-secondary'><summary>More actions</summary>"
        f"<div class='cardrow cardforms'>{''.join(forms)}</div></details>"
        "</article>"
    )


def render_inbox_page(
    waiting: list[Card],
    dismissed: list[Card],
    version: str,
    now_ts: float,
    sample_data_on: bool = False,
    notice: str = "",
    notice_kind: str = "status",
    notice_href: str = "",
    notice_label: str = "",
) -> str:
    """The full inbox with a body count and a destructive dismissed-pile clear."""
    if waiting:
        cards_html = (
            "<div class='card-stack'>"
            + "".join(card_html(c, now_ts) for c in waiting)
            + "</div>"
        )
        empty = ""
    else:
        cards_html = ""
        offer = (
            "<form method='post' action='/settings/toggle' class='cardform'>"
            "<input type='hidden' name='key' value='sample_data'>"
            "<button class='btn btn-secondary' type='submit'>"
            "Show me what this looks like with sample data</button>"
            "</form>"
            "<p class='empty'>Sample data is labelled Sample everywhere it "
            "appears and is removed the moment the switch goes off. The "
            "switch also lives in <a href='/settings'>Settings</a>.</p>"
            if not sample_data_on
            else ""
        )
        empty = (
            "<div class='widget' id='inbox-empty'>"
            "<div class='w-head'><h2>Nothing needs your attention</h2></div>"
            "<p>When the agent notices a pattern, an update, or a brief worth "
            "seeing, it lands here as a card. It never interrupts you otherwise.</p>"
            f"{offer}"
            "<p><a href='/what-this-touches'>See what the app has been doing</a></p>"
            "</div>"
        )
    count = len(waiting)
    count_html = (
        f"<p class='inbox-count' data-inbox-count role='status'>"
        f"{count} waiting {('card' if count == 1 else 'cards')}</p>"
    )
    if dismissed:
        shelf = "".join(
            f"<div class='ask'><b>{html.escape(c.title)}</b>{_sample_tag(c)} "
            f"<span class='empty'>dismissed {c.dismissed_for_days(now_ts):.0f} days ago,"
            " recoverable for 30 days total</span> "
            f"<form method='post' action='/inbox/dismissed/{html.escape(c.id)}/restore'>"
            f"<button class='btn btn-secondary btn-start' data-restore='{html.escape(c.id)}'>"
            "Restore</button></form></div>"
            for c in dismissed
        )
        shelf = (
            "<section class='dismissed-pile' aria-labelledby='dismissed-title'>"
            "<div class='dismissed-head'><h2 id='dismissed-title'>Dismissed</h2>"
            f"<form method='post' action='/inbox/dismissed/{CLEAR_DISMISSED_ID}/restore'>"
            "<button class='btn btn-danger' data-clear-dismissed>Clear all dismissed</button>"
            "</form></div>"
            "<p class='empty'>Clearing permanently removes these cards. "
            "Waiting cards are not affected.</p>"
            f"{shelf}</section>"
        )
    else:
        shelf = "<p class='empty'>Dismissed cards stay recoverable here for 30 days. Nothing expires silently.</p>"
    content = f"""<h1>Inbox</h1>
{status_line(notice, notice_kind, notice_href, notice_label)}
<p>Everything the agent initiates waits here under your interruption
budget: quiet hours 18:00-08:00, at most three notifications a day.</p>
{count_html}
{empty}
{cards_html}
{shelf}"""
    return page_shell("Inbox", "/inbox", content, version, inbox_count=count)
