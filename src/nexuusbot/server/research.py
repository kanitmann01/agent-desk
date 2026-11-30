"""The research panel and the assistant page, rendered server-side.

Mapping only; every dynamic value is escaped here. The research card is
an action surface: its stamp says Ready or shows when it last answered,
and progress is stated in words while the endpoint is being asked.
"""

import html
from datetime import datetime

from nexuusbot.assistant import LEGACY_UNANSWERED_MARKER, UNANSWERED_MARKER
from nexuusbot.server.core import ATTENTION, FRESH, Freshness
from nexuusbot.server.pages import page_shell, status_line
from nexuusbot.server.demo import Widget

RESEARCH_BUSY = "Asking your AI for a sourced summary"

# The save-to-memory excerpt's bound (ticket #91): a few thousand
# characters of the visible conversation, recent turns kept first.
RETAIN_EXCERPT_MAX_CHARS = 4000


def is_unanswered_turn(turn: dict) -> bool:
    """Return whether one stored assistant turn is a failure, not an answer."""
    return (turn.get("role") != "user"
            and str(turn.get("text") or "").startswith(
                (UNANSWERED_MARKER, LEGACY_UNANSWERED_MARKER)))


def _retain_excerpt(turns: list) -> str:
    """The visible conversation as plain text, turn structure kept
    ("You: ..." / "Assistant: ..." lines), newest turn last. A turn the
    model did not answer is not part of the conversation to keep. Recent
    turns fill the cap from the end, so an older turn is dropped whole
    rather than cut."""
    lines = [
        ("You" if turn["role"] == "user" else "Assistant") + ": " + turn["text"]
        for turn in turns
        if not is_unanswered_turn(turn)
    ]
    excerpt = ""
    for line in reversed(lines):
        candidate = line if not excerpt else line + "\n" + excerpt
        if len(candidate) > RETAIN_EXCERPT_MAX_CHARS:
            break
        excerpt = candidate
    return excerpt


def render_research_widget(last_answered_ts: float | None, now: datetime) -> Widget:
    """The research card: the ask well, the answer area, honest stamp."""
    if last_answered_ts is not None:
        answered = datetime.fromtimestamp(last_answered_ts)
        fresh = Freshness(FRESH, f"Answered {answered.strftime('%H:%M')}",
                          answered.strftime("%Y-%m-%dT%H:%M:%S"))
    else:
        # An action surface, not a data widget: Ready, and never quiet.
        fresh = Freshness(FRESH, "Ready", now.strftime("%Y-%m-%dT%H:%M:%S"))
    return Widget(
        id="research",
        title="Research",
        col="col-8",
        freshness=fresh,
        body_html=(
            '<div class="well"><textarea id="research-question" class="well-input" '
            'rows="2" placeholder="Ask anything, or paste what you did and ask '
            'what to look for." aria-label="Research question"></textarea>'
            '<button class="btn btn-secondary" id="research-ask">Research</button></div>'
            '<div class="answer" id="research-answer" hidden></div>'
            f'<p class="empty" id="research-status" data-busy-text="{RESEARCH_BUSY}"></p>'
        ),
        foot_html="Searches run through your AI. Every call is logged: what was asked, never file contents.",
    )


def render_research_disabled(now: datetime) -> Widget:
    """The designed paused state: research is off in settings, so no ask
    surface is offered and the reconnect path is one click away."""
    return Widget(
        id="research",
        title="Research",
        col="col-8",
        freshness=Freshness(ATTENTION, "Paused", now.strftime("%Y-%m-%dT%H:%M:%S")),
        body_html=(
            '<div class="well"><p class="q">Research is turned off in settings. '
            "Nothing is being asked of your AI right now.</p></div>"
            '<a class="btn btn-primary btn-start" href="/settings">Turn it back on</a>'
        ),
        foot_html="Nothing is sent anywhere while it is off.",
    )


NO_AI_NOTICE = (
    "Add your AI key to ask questions. The assistant, your calendar "
    "breakdowns and memory all use it. Add a key once: it is kept in "
    "this computer's keychain."
)

# The plain sentence a desk without the learning engine shows (ticket
# 035-16): what "autonomous" means on this desk today, said once, where
# the owner is looking, instead of buried in a settings table.
ENGINE_ABSENT_SENTENCE = (
    "The desk runs its fixed checks; the learning engine is not installed."
)


def render_suggestions_block(suggestions: list) -> str:
    """The waiting suggestion cards (ticket 035-16): up to three, each a
    link into the inbox, where accept and dismiss live so one action
    owns one route. Empty means no block at all, not an empty box.

    Each item is a dict with `title` and `origin`, the card's own reason
    line shown beside it.
    """
    if not suggestions:
        return ""
    items = []
    for suggestion in suggestions:
        title = html.escape(str(suggestion.get("title") or ""))
        origin = html.escape(str(suggestion.get("origin") or ""))
        items.append(
            '<li><a href="/inbox">'
            f'<span class="suggestion-title">{title}</span>'
            f'<span class="suggestion-origin">{origin}</span>'
            "</a></li>"
        )
    return (
        '<div id="assistant-suggestions" aria-label="Waiting suggestions">'
        '<p class="q">Waiting in your inbox</p>'
        f'<ul class="suggestionlist">{"".join(items)}</ul>'
        "</div>"
    )


def render_digest_line(digest: dict | None) -> str:
    """The latest digest as the one line above the thread (ticket
    035-16). The stored text is the deterministic summary the pass
    wrote; the stamp is when it was written."""
    if not digest:
        return ""
    text = html.escape(str(digest.get("text") or ""))
    stamp = ""
    ts = digest.get("ts")
    if isinstance(ts, (int, float)):
        stamp = (f'<span class="digest-stamp mono">'
                 f'{datetime.fromtimestamp(ts).strftime("%H:%M")}</span>')
    return (
        f'<p class="digest-line" id="assistant-digest">{stamp}{text}</p>'
    )


def render_engine_note(engine_installed: bool) -> str:
    """The one plain sentence about the learning engine, shown only when
    it is absent (ticket 035-16)."""
    if engine_installed:
        return ""
    return (
        '<p class="empty" id="assistant-engine-note">'
        f"{html.escape(ENGINE_ABSENT_SENTENCE)}</p>"
    )


def chat_title(chat: dict) -> str:
    """One chat's display title: what it was named, or the honest
    fallback for a chat no message has named yet."""
    title = str(chat.get("title") or "").strip()
    return title or "New chat"


def render_chat_list(chats: list, active_chat: int | None) -> str:
    """The chat list: one link per chat, the active chat marked, and a
    New chat control (ticket 035-14).

    The active chat carries its rename and delete forms, so the actions
    live beside the list they change and every one of them is a plain
    form post. Untitled chats show as New chat until a first message or
    a rename names them.
    """
    items = []
    for chat in chats:
        chat_id = int(chat["id"])
        active = chat_id == active_chat
        title = html.escape(chat_title(chat))
        link = (
            f'<a href="/assistant?chat={chat_id}" title="{title}">'
            + (f"<strong>{title}</strong>" if active else title)
            + "</a>"
        )
        mark = ' aria-current="page"' if active else ""
        item = f"<li{mark}>{link}"
        if active:
            item += (
                f'<form class="cardrow" method="post" '
                f'action="/assistant/chats/{chat_id}/rename">'
                f'<input class="well-input grow" type="text" name="title" '
                f'value="{html.escape(chat_title(chat), quote=True)}" '
                f'aria-label="Rename this chat">'
                f'<button class="btn btn-secondary" type="submit">Rename</button>'
                f"</form>"
                f'<form class="cardrow" method="post" '
                f'action="/assistant/chats/{chat_id}/delete">'
                f'<button class="btn btn-secondary" type="submit">'
                f"Delete chat</button></form>"
            )
        item += "</li>"
        items.append(item)
    new_form = (
        '<form class="cardrow" method="post" action="/assistant/new">'
        '<button class="btn btn-secondary" type="submit">New chat</button>'
        "</form>"
    )
    return (
        '<div id="assistant-chats" aria-label="Chats">'
        '<p class="q">Chats</p>'
        f'<ul class="chatlist">{"".join(items)}</ul>'
        f"{new_form}</div>"
    )


def render_assistant_page(
    turns: list, version: str, inbox_count: int = 0, retain_error: str = "",
    ai_connected: bool = True, notice: str = "", notice_kind: str = "status",
    question: str = "", chats: list | None = None, active_chat: int | None = None,
    suggestions: list | None = None, digest: dict | None = None,
    engine_installed: bool = True,
) -> str:
    """The assistant page: the chat list above one chat's thread, one
    input, one button, and the save-to-memory action (ticket #91, chats
    in ticket 035-14). `chats` is the chat list the page shows and
    `active_chat` the id whose thread `turns` carries; the ask form
    posts that id along, so a turn lands in the chat the reader is
    looking at, and it all works with the script off. `retain_error` is
    the plain-language cause a failed retain shows on its re-render.
    With no AI connection (`ai_connected` False) the page leads with the
    one sentence and the one button that fix it (spec 022). `notice` is
    the outcome line the page that arrives after a form post says, and
    `question` pre-fills the ask box when a refusal kept the typed words.
    The desk's own activity sits above the thread (ticket 035-16): the
    waiting suggestion cards (`suggestions`, already capped by the
    caller), the latest digest line (`digest`), and, when the learning
    engine is absent (`engine_installed` False), the one plain sentence
    saying what runs instead.
    """
    # No scripting is needed for the one action that matters here.
    ai_notice = "" if ai_connected else (
        '<div class="answer" role="status"><p>'
        f"<strong>{html.escape(NO_AI_NOTICE)}</strong></p>"
        '<a class="btn btn-primary" href="/settings#ai">Add your AI key</a></div>'
    )
    chat_block = ""
    if chats:
        chat_block = render_chat_list(chats, active_chat)
    if turns:
        blocks = []
        for turn in turns:
            if is_unanswered_turn(turn):
                continue
            role = "You" if turn["role"] == "user" else "Assistant"
            body_class = "ask" if turn["role"] == "user" else "answer reply"
            blocks.append(
                f'<div class="{body_class}"><div class="who">{role}</div>'
                f"<p>{html.escape(turn['text'])}</p></div>"
            )
        thread = "".join(blocks)
    elif active_chat is not None:
        # A fresh chat: honest about being empty, never borrowing
        # another chat's thread to look busy.
        thread = (
            '<div class="answer"><p>This chat is empty so far. Ask your '
            "first question below; the dashboard stays in the picture "
            "either way.</p></div>"
        )
    else:
        thread = (
            '<div class="answer"><p>Ask about your numbers, your day, or '
            "anything you pasted. I already know what the connected widgets "
            "know; you never have to re-explain it.</p></div>"
        )
    error_line = (
        f'<p class="empty">{html.escape(retain_error)}</p>' if retain_error else ""
    )
    retain_form = ""
    if turns:
        excerpt = html.escape(_retain_excerpt(turns), quote=True)
        retain_form = (
            '<form class="cardrow" method="post" action="/memory/retain" '
            'data-wait="#retain-result" data-wait-shape="list" '
            'data-wait-label="Saving the conversation to memory..." data-busy="Saving...">'
            f'<input type="hidden" name="excerpt" value="{excerpt}">'
            '<button class="btn btn-secondary" type="submit">Save to memory</button>'
            "</form>"
            '<div id="retain-result"></div>'
            '<p class="empty">Saving sends the visible conversation to the '
            "endpoint to be turned into candidate facts. Nothing is written "
            "until you accept a card in the inbox.</p>"
        )
    chat_field = (
        f'<input type="hidden" name="chat" value="{int(active_chat)}">'
        if active_chat is not None else ""
    )
    content = f"""<h1>Assistant</h1>
{status_line(notice, notice_kind)}
<p>Chats about your numbers and your day, with your dashboard as
context. Every call is logged.</p>
{ai_notice}
{chat_block}
{render_suggestions_block(suggestions or [])}
{render_digest_line(digest)}
{render_engine_note(engine_installed)}
<div class="thread" id="assistant-thread" aria-label="Conversation">
{thread}
</div>
{error_line}
<form class="cardrow" method="post" action="/assistant/ask"
 data-wait="#assistant-thread" data-wait-shape="answer"
 data-wait-label="Asking your AI..." data-busy="Asking...">
{chat_field}<textarea class="well-input grow" name="question" rows="2" required
 aria-label="Ask the assistant" placeholder="What changed, and what should I do about it?">{html.escape(question)}</textarea>
<button class="btn btn-primary" type="submit">Ask</button>
</form>
{retain_form}
<p class="empty">Answers lean on the connected widgets when they can; they
say so when they cannot.</p>"""
    return page_shell("Assistant", "/assistant", content, version, inbox_count=inbox_count)
