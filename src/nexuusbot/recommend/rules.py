"""The recommendation rules: facts, meetings and the last action become cards.

A rule is a pure function: its source rows in, candidate rows out. The
deadline rule's date grammar is the same one recall parses with, imported
from memory/hybrid.py rather than copied, so a date the desk can recall is a
date it can recommend from. Resolution is forward: a bare month and day
means the next occurrence on or after today, because a recommendation is
about what is still ahead.
"""

import calendar
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time, timedelta
from urllib.parse import urlencode

from nexuusbot.memory import hybrid
from nexuusbot.server.core import SRC_CALENDAR, SRC_EXCEL, SRC_MAIL
from nexuusbot.server.demo_data import SAMPLE_MEMORY_SOURCE


@dataclass(frozen=True)
class Candidate:
    """One recommendation the rules propose, before the builder stores it.

    cites holds fact ids only; the body carries the quoted fact for the card
    the builder will make, and never leaves the store via the API.
    """

    rule: str
    key: str
    title: str
    why: str
    body: str
    cites: tuple[int, ...]
    href: str
    action_label: str
    due_ts: float | None
    sample: bool


def deadline_candidates(
    facts: list,
    superseded: set[int],
    entity_names: dict[int, str],
    now: datetime,
    horizon_days: int,
) -> list[Candidate]:
    """One candidate per saved fact and resolved day inside the horizon.

    Superseded facts are skipped, entity_names picks the subject when a fact
    is linked to one, and the horizon counts calendar days from now, both
    ends inclusive, so a date saved for today is a candidate.
    """
    today = now.date()
    candidates: list[Candidate] = []
    for fact in facts:
        if fact.id in superseded:
            continue
        subject = _subject(fact, entity_names)
        found: set[date] = set()
        for day in _described_days(fact.text, today):
            days = (day - today).days
            if days < 0 or days > horizon_days or day in found:
                continue
            found.add(day)
            when = _when_phrase(days)
            candidates.append(
                Candidate(
                    rule="deadline",
                    key=f"deadline:{fact.id}:{day.isoformat()}",
                    title=f"{subject}: {calendar.month_name[day.month]} {day.day} {when}",
                    why=_why(days),
                    body=f'"{fact.text}"\nSaved {_saved_on(fact.created_ts)}',
                    cites=(fact.id,),
                    href="/assistant?" + urlencode(
                        {"question": f"Help me prepare for: {subject}, due {calendar.month_name[day.month]} {day.day}.\n\n{fact.text[:300]}"}
                    ),
                    action_label="Prep in Assistant",
                    due_ts=datetime.combine(day, dt_time.min).timestamp(),
                    sample=fact.source == SAMPLE_MEMORY_SOURCE,
                )
            )
    candidates.sort(key=lambda candidate: (candidate.due_ts or 0.0, candidate.key))
    return candidates


def _prep_assistant_href(subject: str, entity_name: str, facts: list, start) -> str:
    """Carry the meeting and its saved facts into the assistant composer."""
    known = "\n".join(f"- {fact.text[:500]}" for fact in facts)
    prompt = (
        f"Help me prepare for {subject} at {start.isoformat()}.\n\n"
        f"What I know about {entity_name}:\n{known}\n\n"
        "Using Dashboard + Memory, give me a short brief with the key facts, "
        "risks, open questions and next steps."
    )
    return "/assistant?" + urlencode({"question": prompt})


def meeting_candidates(
    events: list,
    entity_names: dict[int, str],
    facts_by_entity: dict[int, list],
    now: datetime,
) -> list[Candidate]:
    """One prep card for each upcoming event whose subject names an account.

    The calendar bridge supplies the events already inside the 24 hour
    window; this function keeps the window check too, so a caller cannot
    turn a far-future meeting into a card by accident. The longest matching
    entity name wins when a subject names more than one, and the newest
    three linked facts are quoted, newest first.
    """
    horizon = now + timedelta(hours=24)
    candidates: list[Candidate] = []
    for event in events:
        start = getattr(event, "start", None)
        subject = str(getattr(event, "subject", "") or "").strip()
        if not subject or start is None or not (now <= start <= horizon):
            continue
        entity_id, entity_name = _matching_entity(subject, entity_names)
        if entity_id is None:
            continue
        facts = sorted(
            facts_by_entity.get(entity_id, []),
            key=lambda fact: (getattr(fact, "created_ts", 0.0), getattr(fact, "id", 0)),
            reverse=True,
        )[:3]
        if not facts:
            continue
        day = start.date()
        candidates.append(
            Candidate(
                rule="meeting-prep",
                key=f"meeting-prep:{getattr(event, 'id', '')}:{day.isoformat()}",
                title=(
                    f"Prep for {subject}: {len(facts)} "
                    f"{'thing' if len(facts) == 1 else 'things'} you know about {entity_name}"
                ),
                why=(
                    f"The meeting starts {start.strftime('%b %d, %H:%M')}, and you saved "
                    f"{len(facts)} {'thing' if len(facts) == 1 else 'things'} about {entity_name}."
                ),
                body="\n".join(f'"{fact.text}"' for fact in facts),
                cites=tuple(fact.id for fact in facts),
                href=_prep_assistant_href(subject, entity_name, facts, start),
                action_label="Prep in Assistant",
                due_ts=start.timestamp(),
                sample=any(
                    getattr(fact, "source", "") == SAMPLE_MEMORY_SOURCE for fact in facts
                ),
            )
        )
    candidates.sort(key=lambda candidate: (candidate.due_ts or 0.0, candidate.key))
    return candidates


# The activity kinds a notice may quote: the work the person did in the
# desk. A memory edit or removal logs a fact id rather than an action, so
# housekeeping is not said back as something the desk noticed.
NOTICED_KINDS = (
    "research", "assistant", "skill.run", "insight.press",
    "plugin.run", "plugin.refresh",
)

# One day: yesterday's action is what the next morning names.
NOTICED_MAX_AGE_DAYS = 1
NOTICED_TITLE_LIMIT = 96

# How each quoted kind reads in the source line.
_NOTICED_LABELS = {
    "research": "an ask",
    "assistant": "an ask",
    "skill.run": "a skill run",
    "insight.press": "an insight",
    "plugin.run": "a plugin run",
    "plugin.refresh": "a source refresh",
}

# The source ids a refresh names, in the glossary's own words.
_NOTICED_SOURCES = {
    SRC_EXCEL: "the sales workbook",
    SRC_CALENDAR: "the calendar",
    SRC_MAIL: "the mail folder",
}


def noticed_candidates(entries: list[dict], now: datetime,
                       digest: dict | None = None) -> list[Candidate]:
    """One candidate naming the newest real action in the activity log.

    The notice is what the person did in the desk, said back to them with
    the reason it is offered and the log line that proves it (rows 52 and
    55). Only the actions that read as a sentence are quoted: a memory
    edit's log row names a fact id, not an action, so housekeeping stays
    out. The window is one day, so opening the desk the next day names a
    day-1 action and a desk left closed longer does not nag with an old
    one. The previous digest row is quoted beside the action when it is
    that day's row, so the surface shows both stores behind the finding.
    """
    if not entries:
        return []
    entry = entries[-1]
    kind = str(entry.get("kind") or "")
    if kind not in NOTICED_KINDS:
        return []
    try:
        stamp = datetime.fromtimestamp(float(entry["ts"]))
    except (KeyError, TypeError, ValueError):
        return []
    day = stamp.date()
    today = now.date()
    if day > today:
        # A clock that ran ahead cannot make the action tomorrow's.
        day = today
    if (today - day).days > NOTICED_MAX_AGE_DAYS:
        return []
    text = str(entry.get("text") or "").strip()
    # The title opens a sentence: today's notice has no day phrase, so the
    # first word is capitalised rather than carrying a stray "Today".
    phrase = "" if day == today else "Yesterday "
    title = f"{phrase}you {_noticed_action(kind, text)}"
    title = title[:1].upper() + title[1:]
    body = (
        f"From your activity log: {_NOTICED_LABELS.get(kind, 'an action')} on "
        f"{day.strftime('%b')} {day.day} at {stamp.strftime('%H:%M')}."
    )
    if digest and str(digest.get("day") or "") == day.isoformat() and digest.get("text"):
        body += f"\nYour digest for that day: {digest['text']}"
    return [
        Candidate(
            rule="noticed",
            key=f"noticed:{today.isoformat()}",
            title=title,
            why="The desk noticed what you did; this comes from your activity log.",
            body=body,
            cites=(),
            href="",
            action_label="Got it",
            due_ts=None,
            sample=False,
        )
    ]


def _noticed_action(kind: str, text: str) -> str:
    """The action phrase the title carries, cut to one readable line."""
    if kind in ("research", "assistant"):
        return f"asked the desk: {_cut(text)}"
    if kind == "skill.run":
        return f"ran the skill: {_cut(text)}"
    if kind == "insight.press":
        return f"opened an insight: {_cut(text)}"
    if kind == "plugin.run":
        return "ran a plugin"
    if kind == "plugin.refresh":
        return "refreshed " + _NOTICED_SOURCES.get(text, "a source")
    return f"used the desk: {_cut(text)}"


def _cut(text: str, limit: int = NOTICED_TITLE_LIMIT) -> str:
    """One line of the action, no longer than the title can hold."""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def _matching_entity(subject: str, entity_names: dict[int, str]) -> tuple[int | None, str]:
    """The longest entity name the subject contains, case-insensitively."""
    lowered = subject.lower()
    matches = [
        (len(name), -entity_id, entity_id, name)
        for entity_id, name in entity_names.items()
        if name and name.lower() in lowered
    ]
    if not matches:
        return None, ""
    _length, _order, entity_id, name = max(matches)
    return entity_id, name


def _subject(fact, entity_names: dict[int, str]) -> str:
    """The first linked entity's name, else the fact text cut at 48 characters."""
    name = entity_names.get(fact.id)
    if name:
        return name
    return fact.text.strip()[:48].strip()


def _described_days(text: str, today: date):
    """Every real day the fact's text names, resolved forward from today.

    An explicit year is used as written; a bare month and day rolls to the
    next occurrence on or after today, skipping years where the date does not
    exist (February 29). Patterns fold case the way recall does."""
    text = text.lower()
    for match in hybrid._ISO_DAY.finditer(text):
        yield from _explicit_day(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    for match in hybrid._MONTH_DAY.finditer(text):
        month = hybrid._month_index(match.group(1))
        if month is not None:
            yield from _resolved_day(month + 1, int(match.group(2)), match.group(3), today)
    for match in hybrid._DAY_MONTH.finditer(text):
        month = hybrid._month_index(match.group(2))
        if month is not None:
            yield from _resolved_day(month + 1, int(match.group(1)), match.group(3), today)


def _explicit_day(year: int, month: int, day: int):
    """The written calendar day when it is real, else nothing."""
    try:
        yield date(year, month, day)
    except ValueError:
        return


def _resolved_day(month: int, day: int, explicit_year: str | None, today: date):
    """The written year's day, or the next real occurrence from today on."""
    if explicit_year is not None:
        yield from _explicit_day(int(explicit_year), month, day)
        return
    for offset in range(9):
        try:
            candidate = date(today.year + offset, month, day)
        except ValueError:
            continue
        if candidate >= today:
            yield candidate
            return


def _when_phrase(days: int) -> str:
    """The title's day phrase: today, tomorrow, or the days still ahead."""
    if days == 0:
        return "(today)"
    if days == 1:
        return "(tomorrow)"
    return f"(in {days} days)"


def _why(days: int) -> str:
    """The card's why line, in the desk's voice."""
    if days == 0:
        return "You told the desk this deadline; it is today."
    if days == 1:
        return "You told the desk this deadline; it is tomorrow."
    return f"You told the desk this deadline; it is {days} days away."


def _saved_on(created_ts: float) -> str:
    """The fact's created day as 'Nov 3', which the card body cites."""
    created = datetime.fromtimestamp(created_ts)
    return f"{created.strftime('%b')} {created.day}"
