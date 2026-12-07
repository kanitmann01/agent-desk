"""Prepared decks: offer one before a meeting, write it on one click.

The offer is an inbox card, made by the same read-time pass that makes the
pre-meeting brief. Nothing is scheduled and no store is added: the card
carries the meeting id and the outline the story planner already produced,
so one click can write the deck from it, and a dismissed card is the only
record needed to keep that meeting quiet.

The deck is written from the Deck Kit shell and recipe with the standard
writer, so the offer needs no template install and no model call. Its
slides name the calendar fields and the brief's own lines, each with the
receipt the planner attached.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from uuid import uuid4

from nexuusbot.inbox.core import KIND_DECK_OFFER
from nexuusbot.presentations.datapacks import calendar_pack
from nexuusbot.presentations.ooxml import build_deck_kit_shell, deck_kit_recipe
from nexuusbot.presentations.pipeline import plan_outline
from nexuusbot.presentations.writer import package_problems, write_deck

OFFER_LEAD_HOURS = 24.0
ACTION_LABEL = "Prepare deck"

# A small, prose recipe: the prepared deck is a briefing, not a role tour.
PREPARED_SECTIONS = [
    {"id": "context", "title": "The meeting"},
    {"id": "open", "title": "What is open"},
]
PREPARED_RECIPE = {
    "id": "prepared-briefing",
    "name": "Prepared briefing",
    "sections": PREPARED_SECTIONS,
    "slides": [
        {"role": "title"},
        {"role": "section"},
        {"role": "content", "repeat": "1-3 per section"},
        {"role": "closing"},
    ],
}


def event_record(event) -> dict:
    """One CalendarEvent under the field names the calendar pack cites."""
    record = {
        "id": event.id,
        "subject": event.subject,
        "start": event.start.isoformat(),
        "end": event.end.isoformat(),
    }
    if event.location:
        record["location"] = event.location
    if event.attendee_names:
        record["attendee_names"] = list(event.attendee_names)
    elif event.attendees:
        record["attendees"] = event.attendees
    return record


def prepared_plan(event, lines: list[str]) -> dict:
    """The outline the offer carries: calendar facts, then the brief lines.

    Pure: the calendar pack is an adapter over the event already in hand,
    and the planner is the same deterministic one a deck run uses.
    """
    pack = calendar_pack({"events": [event_record(event)]}, PREPARED_SECTIONS)
    pack["title"] = event.subject
    claims = pack.setdefault("claims", {})
    open_claims = claims.setdefault("open", [])
    for line in lines:
        text = " ".join(str(line).split())
        if text:
            open_claims.append({"claim": text})
    return plan_outline(PREPARED_RECIPE, pack)


def build_offer(event, lines: list[str], now: datetime) -> dict:
    """The card fields for one meeting's offer, with its outline prepared."""
    hours = max(0.5, (event.start - now).total_seconds() / 3600)
    body = "\n".join(lines) if lines else "The meeting is on your calendar."
    return {
        "origin": f"Before your {event.start.strftime('%H:%M')} {event.subject}.",
        "title": event.subject,
        "body": body,
        "action_label": ACTION_LABEL,
        "window_hours": round(hours, 2),
        "meta": {
            "meetingId": event.id,
            "deck": {
                "title": event.subject,
                "variant": "dark",
                "outline": prepared_plan(event, lines),
            },
        },
    }


def has_offer(inbox, meeting_id: str) -> bool:
    """Whether any card, in any status, already offered this meeting's deck.

    Dismissed and accepted cards count: an offer answered once is not made
    again, so dismissing it keeps it dismissed for that meeting.
    """
    return any(
        card.kind == KIND_DECK_OFFER
        and isinstance(card.meta, dict)
        and card.meta.get("meetingId") == meeting_id
        for card in inbox.all_cards()
    )


def generate_deck_offers(bridge, inbox, brief_lines, clock,
                         lead_hours: float = OFFER_LEAD_HOURS) -> int:
    """Offer a prepared deck for each upcoming meeting not offered yet.

    `brief_lines` turns one event into the lines the brief would show, so
    the offer and the brief cannot drift. Returns how many offers were
    added. The work rides the caller's existing pass; there is no timer.
    """
    now = datetime.fromtimestamp(clock()).astimezone()
    upcoming = bridge.upcoming(now, within_hours=lead_hours)
    if not upcoming:
        return 0
    created = 0
    for event in upcoming:
        if has_offer(inbox, event.id):
            continue
        lines = brief_lines(bridge.conn, event)
        offer = build_offer(event, lines, now)
        inbox.add(kind=KIND_DECK_OFFER, **offer)
        created += 1
    return created


def _support(entry: dict) -> list[str]:
    """The bullets for one planned claim: the claim, then its receipts."""
    bullets = [str(entry.get("claim") or "").strip()]
    for receipt in entry.get("receipts") or []:
        if not isinstance(receipt, dict):
            continue
        source = str(receipt.get("source") or "source")
        field = str(receipt.get("field") or "").strip()
        value = str(receipt.get("value") or "").strip()
        line = f"{source}: {field} {value}".strip()
        if line and line not in bullets:
            bullets.append(line)
    return [line for line in bullets if line][:5]


def _receipt_notes(entry: dict) -> str:
    """Speaker notes: the source and field behind the slide, when there is one."""
    notes = []
    for receipt in entry.get("receipts") or []:
        if not isinstance(receipt, dict):
            continue
        source = str(receipt.get("source") or "source")
        field = str(receipt.get("field") or "").strip()
        value = str(receipt.get("value") or "").strip()
        notes.append(f"{source} field {field}: {value}".strip())
    return "; ".join(notes)


def writer_outline(plan: dict) -> dict:
    """Turn the planner's outline into the writer's flat slide list.

    Every claim keeps its own slide, and the section still gets its divider,
    so the deck reads in the planner's order.
    """
    title = " ".join(str(plan.get("title") or "Prepared briefing").split())[:60]
    slides = [{"role": "title", "title": title}]
    for section in plan.get("sections") or []:
        if not isinstance(section, dict):
            continue
        heading = " ".join(str(section.get("title") or "Section").split())[:40]
        slides.append({"role": "section", "title": heading})
        for entry in section.get("slides") or []:
            if not isinstance(entry, dict):
                continue
            claim = " ".join(str(entry.get("claim") or "").split())
            if not claim:
                continue
            slide = {
                "role": "content",
                "title": claim[:60],
                "bullets": _support(entry),
            }
            notes = _receipt_notes(entry)
            if notes:
                slide["notes"] = notes
            slides.append(slide)
    slides.append({"role": "closing"})
    return {"title": title, "slides": slides}


def prepare_deck(deck: dict, root, variant: str | None = None) -> dict:
    """Write one prepared deck under `root` and return its relative file.

    The outline is the offer's own, so the click costs one write and no
    model call. A deck that fails the package check raises instead of
    leaving a broken file behind.
    """
    plan = deck.get("outline") if isinstance(deck, dict) else None
    if not isinstance(plan, dict) or not plan.get("sections"):
        raise ValueError("the offer carries no prepared outline")
    look = variant or str(deck.get("variant") or "dark")
    outline = writer_outline(plan)
    blob = write_deck(build_deck_kit_shell(variant=look),
                      deck_kit_recipe(look), outline)
    problems = package_problems(blob)
    if problems:
        raise ValueError("the deck did not validate: " + "; ".join(problems[:4]))
    folder = Path(root) / uuid4().hex[:12]
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "deck.pptx"
    target.write_bytes(blob)
    return {
        "folder": folder.name,
        "file": f"{folder.name}/deck.pptx",
        "title": outline["title"],
        "variant": look,
        "slides": len(outline["slides"]),
        "bytes": len(blob),
    }
