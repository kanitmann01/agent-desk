"""The thin agent loop behind research and the assistant.

One shape for both surfaces: context from the widgets, the user's ask,
one call to the corporate endpoint, a tolerant parse of the reply. The
loop never raises at the surface: unreachable endpoints and malformed
replies come back as a degraded status with a plain-language cause, and
every attempt is recorded in the audit store.
"""

import inspect
import json
import logging
import time as _time
from dataclasses import dataclass

from nexuusbot.assistant import audit
from nexuusbot.assistant.context import recalled_texts
from nexuusbot.llm import LlmUnavailable

LOG = logging.getLogger("nexuusbot.assistant")

STATUS_OK = "ok"
STATUS_DEGRADED = "degraded"

DEGRADED_CAUSE = (
    "Your AI is not answering right now, so this is running "
    "at reduced capacity. Everything else on the dashboard keeps working."
)


@dataclass(frozen=True)
class Answer:
    """What a research or assistant turn returns to the surface."""

    status: str
    summary: str = ""
    sources: list = None  # type: ignore[assignment]
    source_facts: list = None  # type: ignore[assignment]
    reply: str = ""
    cause: str = ""

    def __post_init__(self) -> None:
        """Give the frozen dataclass real lists when either was omitted.

        The None defaults exist only because a mutable default would be shared
        between instances; this replaces them per instance.
        """
        if self.sources is None:
            object.__setattr__(self, "sources", [])
        if self.source_facts is None:
            object.__setattr__(self, "source_facts", [])

    def to_json(self) -> dict:
        """Return the wire shape the research and assistant views render.

        The key set is the contract those views read; sources and sourceFacts
        are always lists by the time this runs.
        """
        return {
            "status": self.status,
            "summary": self.summary,
            "sources": self.sources,
            "sourceFacts": self.source_facts,
            "reply": self.reply,
            "cause": self.cause,
        }


def research(
    question: str,
    context: str,
    llm,
    audit_conn=None,
    endpoint: str = "",
    model: str = "",
    clock=None,
    timeout: float | None = None,
) -> Answer:
    """A sourced summary for a pasted question or context."""
    prompt = (
        f"{context}\n\n"
        "Research request (the user pasted it; search only what the company "
        "endpoint sanctions):\n"
        f"{question}\n\n"
        'Reply with JSON only: {"summary": "a short sourced summary", '
        '"sources": ["file or origin names that back it"]}'
    )
    return _ask(prompt, kind="research", llm=llm, audit_conn=audit_conn,
                endpoint=endpoint, model=model, clock=clock,
                summary_mode=True, timeout=timeout)


def assistant_prompt(question: str, context: str) -> str:
    """The one assistant prompt, shared by the blocking and streamed asks."""
    return (
        f"{context}\n\n"
        "The user asks (they will not restate their context; use it):\n"
        f"{question}\n\n"
        "Answer in two short parts at most. Be concrete; if the context "
        "does not cover it, say so plainly. When a workbook query result "
        "answers the question, name its source and value."
    )


def assistant_reply(
    question: str,
    context: str,
    llm,
    audit_conn=None,
    endpoint: str = "",
    model: str = "",
    clock=None,
    timeout: float | None = None,
) -> Answer:
    """One assistant turn: an answer that may lean on widget context."""
    prompt = assistant_prompt(question, context)
    return _ask(prompt, kind="assistant", llm=llm, audit_conn=audit_conn,
                endpoint=endpoint, model=model, clock=clock,
                summary_mode=False, timeout=timeout,
                used=recalled_texts(context))


def send_prompt(question: str, context: str, recipient: str) -> str:
    """The one compose prompt behind a proposed send (ticket #531)."""
    return (
        f"{context}\n\n"
        "The user asks for a message to be written; they will review it "
        "before anything is sent:\n"
        f"{question}\n\n"
        f"Write the message to {recipient}. Reply with JSON only: "
        '{"subject": "a short subject line", "body": "the full message '
        'text"}. Do not send anything.'
    )


def compose_send(
    question: str,
    context: str,
    recipient: str,
    llm,
    audit_conn=None,
    endpoint: str = "",
    model: str = "",
    clock=None,
    timeout: float | None = None,
) -> str:
    """One model call that drafts a proposed send; empty when it cannot.

    A failed call returns an empty string so the caller keeps the user's
    own words rather than a broken card. The call is audited under
    llm.assistant with the text it sent and its size.
    """
    prompt = send_prompt(question, context, recipient)
    now = clock if clock is not None else _time.time
    request_bytes = len(prompt.encode("utf-8"))
    try:
        text = _complete(llm, prompt, timeout)
    except Exception as exc:  # noqa: BLE001 - the card still gets filed
        if audit_conn is not None:
            audit.record(audit_conn, "llm.assistant", target=endpoint,
                         status="error", model=model,
                         request_bytes=request_bytes,
                         detail=str(exc)[:200], sent=prompt, clock=now)
        LOG.debug("send compose degraded: %s", exc)
        return ""
    if audit_conn is not None:
        audit.record(audit_conn, "llm.assistant", target=endpoint,
                     status="ok", model=model,
                     request_bytes=request_bytes, sent=prompt,
                     usage=getattr(text, "usage", None), clock=now)
    return text.strip()


def _complete(llm, prompt: str, timeout: float | None) -> str:
    """Call one model client, passing the timeout when its contract accepts it.

    Older injected test clients take only a prompt. Production clients from
    the adapter and connection hub accept the explicit timeout keyword. This
    keeps that seam compatible without retrying a call after a TypeError.
    """
    if timeout is None:
        return llm(prompt)
    try:
        parameters = inspect.signature(llm).parameters.values()
    except (TypeError, ValueError):
        return llm(prompt)
    accepts = any(
        parameter.name == "timeout"
        or parameter.kind == inspect.Parameter.VAR_KEYWORD
        for parameter in parameters
    )
    return llm(prompt, timeout=timeout) if accepts else llm(prompt)


def _ask(prompt: str, *, kind: str, llm, audit_conn, endpoint: str, model: str, clock,
         summary_mode: bool, timeout: float | None = None, used: list | None = None) -> Answer:
    """Run one model call for a surface, degrading instead of raising.

    A failed call returns a degraded Answer whose cause is the endpoint's own
    message for LlmUnavailable and DEGRADED_CAUSE for anything unexpected.
    Every attempt is audited under llm.<kind> with the text it sent and the
    prompt's size in UTF-8 bytes. In summary mode the reply is parsed into
    summary and sources; otherwise it is stripped and returned as reply.
    """
    now = clock if clock is not None else _time.time
    request_bytes = len(prompt.encode("utf-8"))
    try:
        text = _complete(llm, prompt, timeout)
    except Exception as exc:  # noqa: BLE001 - degrade at the surface
        if audit_conn is not None:
            audit.record(audit_conn, f"llm.{kind}", target=endpoint, status="error",
                         model=model, request_bytes=request_bytes,
                         detail=str(exc)[:200], sent=prompt, clock=now)
        LOG.debug("%s degraded: %s", kind, exc)
        # A named endpoint cause is the vocabulary the adapter pinned;
        # anything unexpected keeps the standing degraded line.
        cause = str(exc) if isinstance(exc, LlmUnavailable) else DEGRADED_CAUSE
        return Answer(status=STATUS_DEGRADED, cause=cause)
    if audit_conn is not None:
        audit.record(audit_conn, f"llm.{kind}", target=endpoint, status="ok",
                     model=model, request_bytes=request_bytes, sent=prompt,
                     usage=getattr(text, "usage", None), clock=now)
    if summary_mode:
        parsed = _parse_summary(text)
        return Answer(status=STATUS_OK, summary=parsed["summary"], sources=parsed["sources"])
    return Answer(status=STATUS_OK, reply=text.strip(), sources=list(used or []))


def _parse_summary(text: str) -> dict:
    """Tolerant parse of the research reply; prose becomes the summary."""
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:]
    try:
        parsed = json.loads(stripped)
        summary = str(parsed.get("summary", "")).strip()
        sources = [str(s) for s in parsed.get("sources", []) if str(s).strip()][:6]
    except ValueError:
        summary, sources = stripped, []
    if not summary:
        summary = stripped or "The endpoint returned an empty answer."
    if not sources:
        sources = ["your AI"]
    return {"summary": summary, "sources": sources}
