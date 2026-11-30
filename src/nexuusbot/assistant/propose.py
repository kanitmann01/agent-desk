"""The assistant's one write tool: a send becomes a suggestion card.

The assistant may read the workbook, the calendar and the remembered
facts. Its one write is a proposal: a send or write ask becomes one
waiting suggestion card carrying the recipient and the draft. Nothing
leaves the desk until the card is accepted, and accepting runs the same
decision path a mail reply card runs (meta.mailDraft, written to the
local outbox). Ticket #531.
"""

import json
import re
from dataclasses import dataclass, replace

from nexuusbot.inbox.core import Card
from nexuusbot.inbox.store import InboxStore

# A send ask opens with one message verb, after an optional courtesy.
# A question ("What did Priya send me?") or a plain writing ask without a
# recipient ("Write a summary") never matches.
_SEND_ASK = re.compile(
    r"^\s*(?:(?:please|kindly|can you|could you|would you|will you|"
    r"i need you to|i want you to|go ahead and)\s+)*"
    r"(?:send|email|e-mail|message|write|draft|forward|reply)\b",
    re.IGNORECASE,
)
_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# A short group name stops before the sentence's own words: "the team
# that..." names the team, not the team and the clause after it.
_GROUP_NEXT = r"(?:\s+(?!(?:that|saying|about|and|with|so|because)\b)[A-Za-z][\w'-]*){0,2}"
_TO_NAME = re.compile(r"\bto\s+([A-Z][\w'-]*(?:\s+[A-Z][\w'-]*)?)")
_TO_THE = re.compile(r"\bto\s+(the\s+[A-Za-z][\w'-]*" + _GROUP_NEXT + ")")
_VERB_THE = re.compile(
    r"(?i:\b(?:send|email|e-mail|message|write|draft|forward|reply)\s+)"
    r"(?:an?\s+)?(?:email\s+|e-mail\s+|message\s+|note\s+)?"
    r"(the\s+[A-Za-z][\w'-]*" + _GROUP_NEXT + ")")
_AFTER_VERB = re.compile(
    r"(?i:\b(?:send|email|e-mail|message|write|draft|forward|reply)\s+)"
    r"(?:an?\s+)?(?:email\s+|e-mail\s+|message\s+|note\s+)?"
    r"(?:to\s+)?([A-Z][\w'-]*(?:\s+[A-Z][\w'-]*)?)")
_LEAD = re.compile(
    r"^(?:that|saying|to say|about|telling (?:them|him|her))\s+",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SendProposal:
    """One proposed send: who it goes to and the text awaiting Accept."""

    to: str
    subject: str = ""
    draft: str = ""


def _clean(value: str) -> str:
    """One header-safe recipient or subject: one line, bounded."""
    return re.sub(r"\s+", " ", str(value)).strip()[:120]


def _recipient(question: str) -> str:
    """The recipient the user named, or an empty string.

    An address wins; then "to <Name>", "to the <team>", the group the
    verb names ("Email the team") and the name that follows the verb
    ("Email Priya"). The card names exactly what the user said, so a name
    stays a name.
    """
    for pattern in (_ADDRESS, _TO_NAME, _TO_THE, _VERB_THE, _AFTER_VERB):
        match = pattern.search(question)
        if match is None:
            continue
        value = match.group(1) if pattern.groups else match.group(0)
        value = _clean(value)
        if value:
            return value
    return ""


def _own_words(question: str, recipient: str) -> str:
    """The user's ask as a fallback draft when the AI cannot write one."""
    index = question.find(recipient)
    rest = question[index + len(recipient):] if index >= 0 else ""
    rest = rest.strip(" \t\r\n,.;:-")
    rest = _LEAD.sub("", rest).strip()
    return rest or question.strip()


def send_request(question: str) -> SendProposal | None:
    """The proposal a send or write ask asks for, or None.

    Both a message verb at the ask's start and a named recipient are
    required, so a question about mail and a plain writing request keep
    answering normally.
    """
    if not _SEND_ASK.match(question):
        return None
    to = _recipient(question)
    if not to:
        return None
    return SendProposal(to=to, draft=_own_words(question, to))


def _json_object(text: str) -> dict:
    """The model's JSON object from a fenced or surrounded reply."""
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:]
    start, end = stripped.find("{"), stripped.rfind("}")
    if start == -1 or end <= start:
        return {}
    try:
        parsed = json.loads(stripped[start:end + 1])
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def with_composed(request: SendProposal, text: str) -> SendProposal:
    """The model's draft laid over the request's fallback fields.

    A JSON reply names the subject and the body; prose is the body. An
    empty or unusable reply keeps the user's own words, so the card is
    always something a person can edit.
    """
    document = _json_object(text)
    if document:
        subject = _clean(document.get("subject") or "")
        body = str(document.get("body") or document.get("draft") or "").strip()
    else:
        subject = ""
        body = text.strip()
    if not body:
        body = request.draft
    if not subject:
        subject = _clean(f"Message to {request.to}")
    return replace(request, subject=subject, draft=body)


def file_send_card(inbox: InboxStore, proposal: SendProposal, *,
                   drafted_by_ai: bool) -> Card:
    """File the one waiting card a proposed send carries.

    The card is an ordinary suggestion card and its meta is the shape the
    mail reply card already stores, so accepting it runs the existing
    acceptance path and writes the .eml to the local outbox. Nothing is
    written here; the card is the whole proposal.
    """
    origin = (
        "Drafted by your AI from your ask. " if drafted_by_ai
        else "Your own words, because your AI did not answer. "
    ) + ("Accepting writes the .eml to the local outbox folder; "
         "sending it stays yours.")
    body = f"To: {proposal.to}"
    if proposal.subject:
        body += f". Subject: {proposal.subject}"
    return inbox.add(
        kind="suggestion",
        origin=origin,
        title=f"Send email to {proposal.to}",
        body=body,
        action_label="Write to outbox",
        draft=proposal.draft,
        meta={"mailDraft": {
            "messageId": "",
            "to": proposal.to,
            "subject": proposal.subject,
            "thread": "",
        }},
    )
