"""The extractor port: conversation text in, candidate facts out.

Ticket #91 ports the donor's extraction pipeline exactly. Provenance:
the system prompt and user-message shape from src/extract/prompt.ts
(verbatim), the tolerant reply parse from src/extract/parse.ts (think
blocks stripped, first brace to last brace, a facts array required),
the per-fact bounds from src/extract/validate.ts (non-empty text at
most 2000 characters, the world/experience kind vocabulary, a parseable
occurrence or none, typed entities), and the retain post-filters from
src/bank.ts (knowledge gaps dropped, five candidates at most, and the
occurrence gate: an extracted time survives only when the retained
source text itself names one). The gap detector itself is a separate
verbatim port in memory/knowledge_gap.py.

Two errors, both raised before anything is written anywhere:
ExtractorUnavailable when the endpoint could not be asked at all, and
ExtractionFailed when it answered but the payload is unusable. The bank
stays untouched; remember and recall keep working either way.

Recorded divergences: the donor's Ollama extractor sends a system and a
user message; this chassis's llm seam is one prompt-to-text callable,
so the two ride as one prompt, system first (how every chassis caller
composes its prompt). A timestamp without an offset reads as UTC,
matching the port's UTC posture everywhere. The post-filters are pure
functions here and the retain route applies them, so an injected
extractor is filtered identically to the endpoint-backed one (in the
donor the filters live inside the retain write).
"""

import json
import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
UTC = timezone.utc  # datetime.UTC needs 3.11; the declared floor is 3.10

from nexuusbot.llm import LlmUnavailable
from nexuusbot.memory.knowledge_gap import is_assistant_knowledge_gap

MAX_FACT_CHARS = 2000
MAX_RETAINED_FACTS = 5
FACT_KINDS = ("world", "experience")
ENTITY_TYPES = ("person", "org", "place", "product", "concept", "other")


class ExtractorUnavailable(Exception):
    """The endpoint could not be asked at all. Nothing was written."""


class ExtractionFailed(Exception):
    """The endpoint answered but the payload is unusable. Nothing was
    written."""


@dataclass(frozen=True)
class CandidateFact:
    """One extracted candidate: what the inbox card would save.

    `occurrence_ts` is epoch seconds (the chassis stores epoch REAL
    timestamps, not the donor's ISO strings), `entities` is a tuple of
    (name, type) pairs, and `confidence` is how sure the write gate is of
    the reading it kept (1.0 for a fact it left alone). The confidence
    rides on the candidate and the review card, never on the stored fact.
    """

    text: str
    kind: str = "world"
    occurrence_ts: float | None = None
    entities: tuple[tuple[str, str], ...] = ()
    confidence: float = 1.0


# -- the donor prompt (src/extract/prompt.ts, verbatim) ---------------------

EXTRACTION_SYSTEM_PROMPT = """You turn a conversation snippet into a few durable memory facts for a personal agent.

Reply with one JSON object and nothing else:
{
  "facts": [
    {
      "text": "narrative sentence",
      "kind": "world",
      "entities": [{ "name": "Full Name", "type": "person" }]
    }
  ]
}

How to write facts:
- Write 2 to 5 facts. Combine related details. Do not emit one fact per sentence when neighboring sentences belong together.
- Each fact is one or two plain sentences. Keep names, places, dates, and commitments. Drop small talk.
- kind "world" is about other people, organizations, places, products, or events.
- kind "experience" is only for something the agent itself did or decided. Write those in first person, starting with "I".
- The speaker line says who produced the snippet. That person's own life is "world" unless they are describing the agent's action.
- Only output occurrenceTime when the text names a specific past or scheduled occurrence, such as "we met Tuesday" or "the standup was on Nov 10 at 9am". Use an ISO-8601 timestamp for that occurrence.
- Omit occurrenceTime for preferences, standing facts, and undated statements. "9am works for me" is a preference, not an event time.
- Never use "now" or the current clock as occurrenceTime. Never copy mentioned_at into occurrenceTime.
- entities lists the people, organizations, places, products, and concepts named in that fact. type is one of: person, org, place, product, concept, other.
- Use the most specific name written in the snippet. Do not invent surnames. If two names in this snippet are the same person, use one spelling.
- Skip a fact that only reports your own lack of knowledge, or the assistant's or the model's. Do not emit "I don't know who Pepper is", "I do not have any information about that", or "I'm not sure who that is". Keep a real negative about someone else, such as "Maya does not have a preference for morning meetings".
- Never turn a dashboard, pipeline, workbook or tracker snapshot into a fact. Drop row counts, rows added or removed, net changes, and "over the past 24 hours" change narration. A named deal or commitment with its own date may still be a fact.
- Never narrate the assistant's own tool use, such as checking a dashboard or reading a workbook. Only a durable fact stated by the person may be kept.
- Do not add facts the snippet does not support.
- If nothing is worth keeping, return {"facts":[]}."""


def extraction_user_message(
    content: str,
    speaker: str = "",
    context: str = "",
    mentioned_at: str | None = None,
) -> str:
    """The donor's extractionUserMessage: the recording time, the
    speaker and the context on labeled lines, the content last."""
    return "\n".join(
        [
            "mentioned_at is when this text was recorded, not when an event "
            "happened. Do not copy it into occurrenceTime.",
            f"mentioned_at: {mentioned_at if mentioned_at else 'unknown'}",
            f"speaker: {speaker if speaker else 'unknown'}",
            f"context: {context if context else 'none'}",
            "content:",
            content,
        ]
    )


# -- the tolerant reply parse (src/extract/parse.ts) -------------------------


def strip_think_blocks(text: str) -> str:
    """Drop model reasoning blocks before JSON is parsed. A thinking
    field is never read."""
    return re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()


def model_json_object(content, error, subject: str) -> dict:
    """The parsed JSON object from one model reply, or `error` (the
    caller's failure class; `subject` names the caller in both
    messages). The shared tolerant parse behind the extractor and the
    reflector (tickets #91 and #93): think blocks strip first, then the
    slice from the first brace to the last brace is parsed, and a
    non-object payload refuses here."""
    if not isinstance(content, str):
        raise error(f"The {subject.lower()} reply was not text. Nothing was written.")
    stripped = strip_think_blocks(content)
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end < start:
        raise error(
            f"{subject} did not return a JSON object. Nothing was written."
        )
    try:
        parsed = json.loads(stripped[start:end + 1])
    except ValueError:
        raise error(
            f"{subject} returned invalid JSON. Nothing was written."
        ) from None
    if not isinstance(parsed, dict):
        raise error(
            f"{subject} did not return a JSON object. Nothing was written."
        )
    return parsed


def parse_model_payload(content) -> list:
    """The facts array from one endpoint reply, or ExtractionFailed.

    The shared tolerant parse (model_json_object), then a strict shape
    check: an object with a facts array."""
    parsed = model_json_object(content, ExtractionFailed, "Extractor")
    if not isinstance(parsed.get("facts"), list):
        raise ExtractionFailed(
            "Extractor JSON must contain a facts array. Nothing was written."
        )
    return parsed["facts"]


# -- validation (src/extract/validate.ts) ------------------------------------


def normalize_extracted_facts(value) -> list[CandidateFact]:
    """Validates extractor output. The retain route decides which of
    these are kept."""
    if not isinstance(value, list):
        raise ExtractionFailed(
            "Extractor must return a list of facts. Nothing was written."
        )
    return [_normalize_fact(item) for item in value]


def _normalize_fact(item) -> CandidateFact:
    """One validated candidate: trimmed text, checked kind, parsed occurrence.

    Raises ExtractionFailed, and therefore writes nothing, for a non-object, a
    missing or blank text, a text over MAX_FACT_CHARS, a kind outside
    world/experience, a non-string occurrenceTime, or a bad entity list. An
    absent occurrenceTime stays None rather than defaulting to now.
    """
    if not isinstance(item, dict):
        raise ExtractionFailed("Each fact must be an object. Nothing was written.")
    text = item.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ExtractionFailed("Each fact needs text. Nothing was written.")
    text = text.strip()
    if len(text) > MAX_FACT_CHARS:
        raise ExtractionFailed("A fact is too long to store. Nothing was written.")
    kind = item.get("kind")
    if kind not in FACT_KINDS:
        raise ExtractionFailed(
            'Fact kind must be "world" or "experience". Nothing was written.'
        )
    occurrence = item.get("occurrenceTime")
    occurrence_ts = None
    if occurrence is not None:
        if not isinstance(occurrence, str):
            raise ExtractionFailed(
                "occurrenceTime must be an ISO-8601 string or null."
                " Nothing was written."
            )
        occurrence_ts = _parse_occurrence(occurrence)
    return CandidateFact(
        text=text,
        kind=kind,
        occurrence_ts=occurrence_ts,
        entities=_normalize_entities(item.get("entities")),
    )


def _parse_occurrence(value: str) -> float:
    """One ISO-8601 string as epoch seconds. A timestamp without an
    offset reads as UTC (the chassis keeps UTC everywhere)."""
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise ExtractionFailed(
            "occurrenceTime must be an ISO-8601 string or null. Nothing was written."
        ) from None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.timestamp()


def _normalize_entities(value) -> tuple[tuple[str, str], ...]:
    """Validated (name, type) pairs, in the order the reply listed them.

    None means no entities and yields an empty tuple; any other non-list, or a
    list holding something without a non-blank name and a type from
    ENTITY_TYPES, raises ExtractionFailed before anything is written. Names are
    trimmed; duplicates are kept as given rather than folded.
    """
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ExtractionFailed("Fact entities must be a list. Nothing was written.")
    entities: list[tuple[str, str]] = []
    for entity in value:
        if not isinstance(entity, dict):
            raise ExtractionFailed(
                "Each entity needs a name and type. Nothing was written."
            )
        name = entity.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ExtractionFailed("Each entity needs a name. Nothing was written.")
        entity_type = entity.get("type")
        if entity_type not in ENTITY_TYPES:
            raise ExtractionFailed(
                f"Entity type must be one of: {', '.join(ENTITY_TYPES)}."
                " Nothing was written."
            )
        entities.append((name.strip(), entity_type))
    return tuple(entities)


# -- the retain post-filters (src/bank.ts) -----------------------------------


def facts_to_retain(candidates: list[CandidateFact]) -> list[CandidateFact]:
    """The donor's factsToRetain: assistant knowledge-gap texts dropped,
    at most five candidates kept."""
    kept = [c for c in candidates if not is_assistant_knowledge_gap(c.text)]
    return kept[:MAX_RETAINED_FACTS]


_RECENT_WINDOW = re.compile(
    r"\b(?:over|during|for|in)\s+(?:the\s+)?(?:past|last)\s+\d+\s+"
    r"(?:hours?|days?|weeks?)\b",
    re.I,
)
_CHANGE_WORD = re.compile(
    r"\b(?:added|removed|created|deleted|changed|updated|new|net|delta|grew|grown"
    r"|fell|increased|decreased|rose|dropped|closed|lost|won)\b",
    re.I,
)
_ROW_COUNT_CHANGE = re.compile(
    r"\b\d+\s+(?:rows?|records?|entries?|deals?)\s+(?:were\s+)?"
    r"(?:added|removed|created|deleted|changed|updated)\b"
    r"|\b(?:rows?|records?|entries?|deals?)\s+(?:added|removed|created|deleted)\b",
    re.I,
)
_NET_SNAPSHOT = re.compile(
    r"\b(?:net\s+(?:pipeline|sales|change|delta)|pipeline\s+(?:delta|change|growth)"
    r"|dashboard\s+snapshot)\b",
    re.I,
)
_SELF_SUBJECT = re.compile(
    r"^(?:i|we|the assistant|this assistant|an assistant|the model|this model"
    r"|the ai|this ai)\b",
    re.I,
)
_TOOL_NOUN = re.compile(
    r"\b(?:dashboard|pipeline|tracker|workbook|spreadsheet|calendar|data|rows?"
    r"|deals?|records?|report|screen|page|file)\b",
    re.I,
)
_TOOL_ACTION = re.compile(
    r"\b(?:check(?:ed|ing)?|review(?:ed|ing)?|read|reading|open(?:ed|ing)?"
    r"|inspect(?:ed|ing)?|analy[sz](?:e|ed|ing)|queried|querying|searched"
    r"|found|seeing|saw|looked|loaded|ran|pulled|counted)\b",
    re.I,
)


def is_dashboard_snapshot(text: str) -> bool:
    """True for aggregate dashboard or tracker change narration.

    The test is structural: a row-count delta, an explicit net snapshot, or a
    recent change window with change narration. A named deal with its own date
    is not an aggregate delta and stays eligible for learning.
    """
    return bool(
        _NET_SNAPSHOT.search(text)
        or _ROW_COUNT_CHANGE.search(text)
        or (_RECENT_WINDOW.search(text) and _CHANGE_WORD.search(text))
    )


def is_assistant_self_narration(candidate: CandidateFact) -> bool:
    """True when an auto-learned candidate reports the assistant's tool use.

    The extractor reserves kind ``experience`` for the agent's own actions, so
    automatic learning drops that kind outright. A mislabeled world fact still
    fails when a self subject is paired with a tool action and object.
    """
    if candidate.kind == "experience":
        return True
    return bool(
        _SELF_SUBJECT.search(candidate.text)
        and _TOOL_ACTION.search(candidate.text)
        and _TOOL_NOUN.search(candidate.text)
    )


def auto_learning_rejection_reason(candidate: CandidateFact) -> str | None:
    """Why automatic learning must drop one candidate, or None to keep it."""
    if is_assistant_knowledge_gap(candidate.text):
        return "assistant-junk"
    if is_dashboard_snapshot(candidate.text):
        return "dashboard-snapshot"
    if is_assistant_self_narration(candidate):
        return "assistant-self-narration"
    return None


# -- the write gate: what automatic learning may store ----------------------
#
# A candidate is read as one of four things before it can reach the bank.
# A request or a generic definition is never stored as a fact; a stated
# preference is rephrased in the user's own first person; everything else
# is an environment fact and keeps its words. The confidence travels on
# the candidate (and the review card) so a later wave can ask about a
# doubtful reading; it never changes the stored fact.

GATE_CONFIDENCE = 0.7


@dataclass(frozen=True)
class FactClassification:
    """What one candidate reads as, and how sure the gate is of that."""

    kind: str
    confidence: float


_ACTION_VERB = (
    r"(?:e-?mail|send|draft|write|summari[sz]e|schedule|book|remind|forward"
    r"|reply|share|export|generate|create|make|build|prepare|update|delete"
    r"|remove|add|change|check|review|open|compare|show|tell|give|list|find"
    r"|look\s+up|put|set|turn|keep)"
)
_ASSISTANT_SUBJECT = r"(?:the\s+assistant|the\s+agent|the\s+model|the\s+ai)"
_REQUEST_OBJECT = rf"(?:{_ASSISTANT_SUBJECT}|you|me|the\s+desk)"

_REQUEST_IMPERATIVE = re.compile(
    rf"^(?:please|kindly)\s+{_ACTION_VERB}\b", re.I
)
_REQUEST_BARE_IMPERATIVE = re.compile(
    rf"^(?i:{_ACTION_VERB})\s+"
    r"(?=(?:the|a|an|this|that|these|those|my|our|your|me|us|him|her|them"
    r"|it)\b|[A-Z])"
)
_REQUEST_YOU = re.compile(
    r"^(?:can|could|would|will)\s+you\b"
    r"|\b(?:i|we)\s+(?:want|need|would\s+like|'d\s+like)\s+you\s+to\b"
    r"|\byou\s+(?:need|have)\s+to\b"
    r"|^let'?s\b",
    re.I,
)
_REQUEST_NARRATED = re.compile(
    rf"\b(?:the\s+user|the\s+assistant)\s+(?:asked|asks|requested|requests"
    rf"|wanted|wants|needed|needs|told|tells|instructed|instructs)\s+"
    rf"{_REQUEST_OBJECT}\s+to\s+{_ACTION_VERB}\b"
    rf"|\b{_ASSISTANT_SUBJECT}\s+(?:was|is|were)\s+(?:asked|told|instructed)"
    rf"\s+to\s+{_ACTION_VERB}\b"
    rf"|\b(?:the\s+user|the\s+assistant)\s+(?:asked|requested)\s+for\b"
    rf"|\bthe\s+user's\s+request\b"
    rf"|\bthe\s+request\s+(?:was|is|has\s+been)\s+(?:refused|declined|denied)\b",
    re.I,
)
_REFUSAL = re.compile(
    rf"\b{_ASSISTANT_SUBJECT}\s+(?:refused|declined|cannot|can\s+not"
    rf"|could\s+not|will\s+not|is\s+unable|was\s+unable|did\s+not|failed)\b"
    rf"[^.]{{0,60}}?\b{_ACTION_VERB}\b",
    re.I,
)

_DEFINITION_INDEFINITE = re.compile(
    r"^(?:a|an)\s+(?P<subject>[a-z][\w-]*(?:\s+[a-z][\w-]*){0,2})\s+"
    r"(?:is|are)\s+(?:a|an|the)\s+\w",
    re.I,
)
_DEFINITION_STRONG = re.compile(
    r"\b(?:means|refers\s+to|is\s+defined\s+as|are\s+defined\s+as)\b", re.I
)
_SUBJECT_STOP_WORDS = frozenset({
    "of", "the", "this", "that", "these", "those", "my", "your", "our",
    "their", "his", "her", "its", "a", "an",
})
_DIGIT = re.compile(r"\d")
_PROPER_WORD = re.compile(r"[A-Za-z][\w'-]*")
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")


def _names_a_thing(text: str) -> bool:
    """True when a capitalized word after a sentence's first word names a
    person, company or product: a definition is generic and names none."""
    for sentence in _SENTENCE_BREAK.split(text.strip()):
        words = _PROPER_WORD.findall(sentence)
        if any(word[:1].isupper() for word in words[1:]):
            return True
    return False


def _is_generic_statement(text: str) -> bool:
    """True when nothing in the sentence names a particular thing or a
    number: the shape a dictionary answer takes."""
    return not _names_a_thing(text) and not _DIGIT.search(text)


def _request_confidence(text: str) -> float:
    """How sure the gate is that the candidate is a request or a refusal."""
    if _REQUEST_NARRATED.search(text) or _REFUSAL.search(text):
        return 0.9
    if _REQUEST_YOU.search(text):
        return 0.9
    if _REQUEST_IMPERATIVE.match(text):
        return 0.85
    if _REQUEST_BARE_IMPERATIVE.match(text):
        return 0.75
    return 0.0


def _definition_confidence(text: str) -> float:
    """How sure the gate is that the candidate is a generic definition."""
    if not _is_generic_statement(text):
        return 0.0
    match = _DEFINITION_INDEFINITE.match(text)
    if match:
        subject = {word.lower() for word in match.group("subject").split()}
        if not subject & _SUBJECT_STOP_WORDS:
            return 0.85
        return 0.0
    if _DEFINITION_STRONG.search(text) and not re.match(r"^the\b", text, re.I):
        return 0.9
    return 0.0


_PREFERENCE_ADVERBS = (
    r"(?:really\s+|usually\s+|always\s+|generally\s+|strongly\s+|much\s+"
    r"|definitely\s+)?"
)
_PREFERENCE_FIRST_PERSON = re.compile(
    rf"\bi\s+{_PREFERENCE_ADVERBS}(?:prefer|like|love|hate|dislike|enjoy"
    rf"|avoid|would\s+rather|'d\s+rather)\b",
    re.I,
)
_PREFERENCE_WANT = re.compile(
    rf"\bi\s+{_PREFERENCE_ADVERBS}(?:want|need)\b(?!\s+(?:you\s+)?to\b)", re.I
)
_PREFERENCE_THIRD_PERSON = re.compile(
    rf"\b(?:the\s+user|you)\s+{_PREFERENCE_ADVERBS}"
    rf"(?:prefers?|likes?|loves?|hates?|dislikes?|enjoys?|avoids?|wants?"
    rf"|would\s+rather|'d\s+rather)\b",
    re.I,
)
_PREFERENCE_NOUN = re.compile(
    r"\b(?:the\s+user's|your|my)\s+preference\s+is\b", re.I
)

_THIRD_PERSON_PREFERENCE_LEAD = re.compile(
    rf"^(?:the\s+user|you)\s+"
    rf"(?P<adverb>(?:really|usually|always|generally|strongly|much|definitely)\s+)?"
    rf"(?P<verb>prefers?|likes?|loves?|hates?|dislikes?|enjoys?|avoids?|wants?)\b",
    re.I,
)
_THIRD_PERSON_VERBS = {
    "prefer": "prefer",
    "prefers": "prefer",
    "like": "like",
    "likes": "like",
    "love": "love",
    "loves": "love",
    "hate": "hate",
    "hates": "hate",
    "dislike": "dislike",
    "dislikes": "dislike",
    "enjoy": "enjoy",
    "enjoys": "enjoy",
    "avoid": "avoid",
    "avoids": "avoid",
    "want": "want",
    "wants": "want",
}
_THIRD_PERSON_WOULD_RATHER = re.compile(
    r"^(?:the\s+user|you)\s+(?:would|'d)\s+rather\b", re.I
)
_PREFERENCE_NOUN_LEAD = re.compile(
    r"^(?:the\s+user's|your)\s+preference\s+is\s+(?:for\s+)?", re.I
)


def _preference_confidence(text: str) -> float:
    """How sure the gate is that the candidate states a preference."""
    if _PREFERENCE_THIRD_PERSON.search(text):
        return 0.8
    if _PREFERENCE_NOUN.search(text):
        return 0.85
    if _PREFERENCE_FIRST_PERSON.search(text):
        return 0.9
    if _PREFERENCE_WANT.search(text):
        return 0.75
    return 0.0


def first_person_preference(text: str) -> str:
    """One stated preference in the user's own voice.

    "The user prefers short bullet answers" becomes "I prefer short bullet
    answers", and "Your preference is for short answers" becomes "I prefer
    short answers". A preference already in the first person keeps its words.
    Nothing else is rewritten.
    """
    body = " ".join((text or "").split())
    match = _THIRD_PERSON_PREFERENCE_LEAD.match(body)
    if match:
        adverb = (match.group("adverb") or "").lower()
        verb = _THIRD_PERSON_VERBS[match.group("verb").lower()]
        body = f"I {adverb}{verb}" + body[match.end():]
    else:
        would = _THIRD_PERSON_WOULD_RATHER.match(body)
        if would:
            body = "I would rather" + body[would.end():]
        else:
            noun = _PREFERENCE_NOUN_LEAD.match(body)
            if noun:
                body = "I prefer " + body[noun.end():]
    return body[:1].upper() + body[1:] if body else body


def classify_candidate_fact(text: str) -> FactClassification:
    """Read one candidate as a preference, environment fact, request or
    definition, with the gate's confidence in that reading.

    `environment` is the catch-all that keeps an ordinary fact unchanged.
    A stated preference is phrased by `first_person_preference`; a request
    or a generic definition is never stored.
    """
    clean = " ".join((text or "").split())
    request = _request_confidence(clean)
    if request:
        return FactClassification("request", request)
    definition = _definition_confidence(clean)
    if definition:
        return FactClassification("definition", definition)
    preference = _preference_confidence(clean)
    if preference:
        return FactClassification("preference", preference)
    return FactClassification("environment", 1.0)


def auto_facts_to_retain(candidates: list[CandidateFact]) -> list[CandidateFact]:
    """Auto-learning's stricter retain filter, capped after bad facts drop.

    Manual extraction keeps the donor's broader contract. Captured facts also
    refuse transient snapshots and the assistant's own tool narration, even if
    the model ignored the extraction prompt. The write gate then reads each
    survivor: a request or a generic definition drops, and a stated preference
    is rephrased in the first person with the gate's confidence carried on the
    candidate.
    """
    kept: list[CandidateFact] = []
    for candidate in candidates:
        if auto_learning_rejection_reason(candidate) is not None:
            continue
        reading = classify_candidate_fact(candidate.text)
        if reading.kind in ("request", "definition"):
            if reading.confidence >= GATE_CONFIDENCE:
                continue
        if reading.kind == "preference":
            candidate = replace(
                candidate,
                text=first_person_preference(candidate.text),
                confidence=reading.confidence,
            )
        kept.append(candidate)
    return kept[:MAX_RETAINED_FACTS]


_WEEKDAY = re.compile(
    r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I
)
_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?"
    r"|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?"
    r"|dec(?:ember)?)"
)
_MONTH_THEN_DAY = re.compile(rf"\b{_MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b", re.I)
_DAY_THEN_MONTH = re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}\b", re.I)
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?!\d)")
_NUMERIC_DATE = re.compile(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?(?!\d)|\b\d{1,2}-\d{1,2}-\d{4}\b")
_ORDINAL_DAY = re.compile(r"\b(?:on|the)\s+\d{1,2}(?:st|nd|rd|th)\b", re.I)
_RELATIVE_DAY = re.compile(
    r"\b(?:yesterday|today|tomorrow|tonight)\b|\bago\b|\b(?:this|last|next)\s+"
    r"(?:morning|afternoon|evening|night|week|month|year|monday|tuesday"
    r"|wednesday|thursday|friday|saturday|sunday)\b",
    re.I,
)


def source_names_occurrence(text: str) -> bool:
    """True when the text names an occurrence in any of the donor's
    shapes: weekday, month-day, day-month, ISO date, numeric date,
    ordinal day, relative day."""
    return bool(
        _WEEKDAY.search(text)
        or _MONTH_THEN_DAY.search(text)
        or _DAY_THEN_MONTH.search(text)
        or _ISO_DATE.search(text)
        or _NUMERIC_DATE.search(text)
        or _ORDINAL_DAY.search(text)
        or _RELATIVE_DAY.search(text)
    )


def occurrence_from_source(content: str, extracted: float | None) -> float | None:
    """A clock time or a preference is not an occurrence. Missing stays
    None, never "now"."""
    if extracted is None:
        return None
    if not source_names_occurrence(content):
        return None
    return extracted


# -- the endpoint-backed implementation (src/extract/ollama.ts, adapted) -----


class EndpointExtractor:
    """The extractor port backed by the app's llm callable.

    One call, one prompt: the donor's system prompt verbatim, then the
    donor's user message. Endpoint failures map to ExtractorUnavailable
    with the llm seam's pinned plain-language cause; a reply that cannot
    be parsed or validated raises ExtractionFailed. Both leave the bank
    untouched. `last_request_bytes` is the size of the prompt that
    actually went out, for the audit row.
    """

    def __init__(self, llm) -> None:
        """Bind the prompt-to-text callable; nothing is called here.

        last_request_bytes starts at zero and only means anything once an
        extract call has set it.
        """
        self._llm = llm
        self.last_request_bytes = 0

    def extract(
        self,
        content: str,
        speaker: str = "",
        context: str = "",
        mentioned_at: str | None = None,
    ) -> list[CandidateFact]:
        """One extraction call: the system prompt, then the donor's user message.

        Returns candidates that still need the retain filters applied; this
        method writes nothing. Raises ExtractorUnavailable when the callable
        fails at all (LlmUnavailable keeps its pinned cause, any other exception
        becomes the generic one) and ExtractionFailed when the reply cannot be
        parsed or validated. last_request_bytes is set before the call, so a
        failed call still reports the prompt size it sent.
        """
        prompt = EXTRACTION_SYSTEM_PROMPT + "\n\n" + extraction_user_message(
            content, speaker=speaker, context=context, mentioned_at=mentioned_at
        )
        self.last_request_bytes = len(prompt.encode("utf-8"))
        try:
            reply = self._llm(prompt)
        except LlmUnavailable as exc:
            raise ExtractorUnavailable(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001 - one attempt, classified failure
            raise ExtractorUnavailable(
                "The endpoint did not answer, so nothing was extracted"
                " and nothing was written."
            ) from exc
        return normalize_extracted_facts(parse_model_payload(reply))
