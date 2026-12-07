"""The artifact prepared for a recommendation before it is opened.

The card contract (spec 038 #624) already carries ``artifact`` and
``confidence``; this module is the producer that fills them. One pass asks
the endpoint for the short working text behind each of the top waiting
recommendations - the reply, the brief, the agenda - and writes it onto the
card, so the home screen shows a prepared answer instead of a button that
generates one.

Three guards keep the preparation from becoming its own flood:

- a daily cap: at most DAILY_CAP attempts per calendar day, counted on the
  ledger latch ``prepare:day`` as ``{"day": ..., "count": n}``. An attempt
  is counted before the call, so a failing endpoint cannot be hammered;
- a dedupe key: the recommendation's own stable key (``prepare:<key>``)
  remembers the content fingerprint the artifact was made from, so the same
  candidate is never prepared twice, and a changed candidate is prepared
  again;
- the dismissal latch: a dismissed recommendation already carries the
  builder's ``rec:<key>`` latch, so it is not waiting and never reaches
  here. That latch has no time expiry; see RecommendationBuilder.

A failure is never an error page: the step returns its counts, the card
keeps exactly today's shape (no artifact, no confidence), and the next
pass may try again within the day's cap.
"""

import hashlib
import json
import math

from nexuusbot.assistant import audit as audit_store
from nexuusbot.llm import LlmUnavailable, effective_llm_config, settings_chat
from nexuusbot.safety import first_threat_message

PROMPT = """You prepare the working artifact for one decision on a manager's desk, before they open it. Write the short text they will accept or edit: the reply, the brief, the agenda. Use only the card below; do not invent names, dates, amounts or facts.
Return only a JSON object: {"artifact": "the prepared text", "confidence": 0.0}
"confidence" is how sure you are the artifact is right, from 0 to 1; leave it out when you cannot honestly state one. No prose, code fences or markdown.
"""

# One artifact per Brief row: the Decisions cell shows three, so three a day
# is all the home screen can show, and the endpoint is never asked for more.
DAILY_CAP = 3
MAX_ARTIFACT = 1200
STEP_NAME = "prepare"

# The ledger latches: one per day for the cap, one per recommendation key for
# the dedupe. Both live in the existing ledger, so no new store exists. The day
# latch sits outside the candidate namespace: a candidate key is arbitrary
# text, and one named "day" must not overwrite the daily cap.
DAY_LATCH = "prepare-day"
CANDIDATE_LATCH_PREFIX = "prepare:"


def prepare_enabled(settings) -> bool:
    """The step runs when recommendations and the AI endpoint are both on."""
    return bool(
        settings is not None
        and settings.get("recommendations")
        and settings.get("endpoint_enabled")
    )


def _recommendation(card) -> dict | None:
    """The recommendation metadata a card carries, if it is one."""
    meta = card.meta if isinstance(card.meta, dict) else {}
    value = meta.get("recommendation")
    return value if isinstance(value, dict) else None


def _spent_today(ledger, day: str) -> int:
    """The attempts already counted for this calendar day, or zero."""
    if ledger is None:
        return 0
    raw = ledger.latch_value(DAY_LATCH)
    if not raw:
        return 0
    try:
        state = json.loads(raw)
    except (TypeError, ValueError):
        return 0
    if not isinstance(state, dict) or state.get("day") != day:
        return 0
    count = state.get("count")
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        return 0
    return count


def _spend(ledger, day: str, count: int) -> None:
    """Write the day's attempt count back to the one cap latch."""
    ledger.latch(DAY_LATCH, json.dumps({"day": day, "count": count}))


def _fingerprint(card, recommendation: dict) -> str:
    """The card content an artifact is made from.

    Only the grounding participates: a rank step rewriting the why line, or a
    stored score, must not make the same artifact be prepared again.
    """
    payload = json.dumps(
        [
            card.title,
            card.body,
            recommendation.get("rule"),
            recommendation.get("key"),
            recommendation.get("dueTs"),
            recommendation.get("cites") or [],
        ],
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _already_prepared(ledger, key: str, fingerprint: str) -> bool:
    """Whether the dedupe latch holds this exact candidate content."""
    if ledger is None:
        return False
    return ledger.latch_value(CANDIDATE_LATCH_PREFIX + key) == fingerprint


def _render_prompt(card, recommendation: dict) -> str:
    """The endpoint prompt: the card as the manager sees it, deterministically."""
    payload = {
        "title": card.title,
        "why": card.origin,
        "body": card.body,
        "dueTs": recommendation.get("dueTs"),
        "factIds": recommendation.get("cites") or [],
        "action": card.action_label,
    }
    return PROMPT + json.dumps(payload, ensure_ascii=False, sort_keys=True)


def _confidence(value) -> float | None:
    """A real confidence from 0 to 1, or None. Never a score in disguise."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or not 0 <= number <= 1:
        return None
    return number


def parse_reply(text: str) -> tuple[str, float | None] | None:
    """The artifact and optional confidence in one reply, or None.

    A JSON object is read by its fields; any other non-empty text is the
    artifact itself. Blank text, a threat, and a JSON object without an
    artifact are refused rather than stored as an empty frame.
    """
    raw = str(text or "").strip()
    if not raw:
        return None
    artifact = raw
    confidence = None
    try:
        decoded = json.loads(raw)
        is_json = True
    except (TypeError, ValueError):
        decoded = None
        is_json = False
    if is_json and decoded is None:
        # JSON null is not an artifact: the literal text "null" is not stored.
        return None
    if isinstance(decoded, dict):
        value = decoded.get("artifact")
        if not isinstance(value, str) or not value.strip():
            return None
        artifact = value
        confidence = _confidence(decoded.get("confidence"))
    elif is_json:
        # A JSON array, number or string is not an artifact shape.
        return None
    artifact = artifact.strip()
    if not artifact:
        return None
    if len(artifact) > MAX_ARTIFACT:
        artifact = artifact[:MAX_ARTIFACT].rstrip()
    if first_threat_message(artifact, "strict") is not None:
        return None
    return artifact, confidence


def _audit(server, base: str, model: str, prompt: str, status: str, detail: str) -> None:
    """Record the model and request size, never the prompt or the artifact."""
    conn = getattr(server, "audit_conn", None)
    if conn is None:
        return
    try:
        audit_store.record(
            conn,
            "llm.prepare",
            target=base or "settings",
            status=status,
            detail=(detail or "")[:200],
            model=model,
            request_bytes=len(prompt.encode("utf-8")),
        )
    except Exception:  # noqa: BLE001 - audit trouble must not stop the pass
        pass


def run_prepare(server, ctx, chat=None) -> dict:
    """Prepare the artifact of the top waiting recommendations, within the cap."""
    inbox = getattr(server, "inbox", None)
    recommender = getattr(server, "recommender", None)
    settings = getattr(server, "settings", None)
    ledger = getattr(server, "ledger", None)
    if inbox is None or recommender is None or settings is None or ledger is None:
        return {"prepared": 0, "failed": 0, "skipped": "the desk has no recommendations"}
    if not prepare_enabled(settings):
        return {"prepared": 0, "failed": 0, "skipped": "preparation is off"}

    day = ctx.now.date().isoformat()
    spent = _spent_today(ledger, day)
    if spent >= DAILY_CAP:
        return {"prepared": 0, "failed": 0, "capped": True}

    base, _key, model = effective_llm_config(settings)
    call = chat or settings_chat(settings)
    prepared = 0
    failed = 0
    for card in recommender.waiting():
        if spent >= DAILY_CAP:
            break
        recommendation = _recommendation(card)
        if recommendation is None:
            continue
        existing = recommendation.get("artifact")
        if isinstance(existing, str) and existing.strip():
            continue
        # The card's own draft is already the artifact the payload serves; the
        # day's budget is for cards that arrive without one.
        draft = getattr(card, "draft", "")
        if isinstance(draft, str) and draft.strip():
            continue
        key = str(recommendation.get("key") or card.id)
        fingerprint = _fingerprint(card, recommendation)
        if _already_prepared(ledger, key, fingerprint):
            continue

        # The attempt is spent before the call: the cap bounds the endpoint,
        # not only the successes.
        spent += 1
        _spend(ledger, day, spent)
        prompt = _render_prompt(card, recommendation)
        try:
            reply = call(prompt)
        except LlmUnavailable as exc:
            _audit(server, base, model, prompt, "error", str(exc))
            failed += 1
            continue
        except Exception as exc:  # noqa: BLE001 - one card never stops the pass
            _audit(server, base, model, prompt, "error", f"{type(exc).__name__}: {exc}")
            failed += 1
            continue

        parsed = parse_reply(reply)
        if parsed is None:
            _audit(server, base, model, prompt, "error", "The endpoint reply held no usable artifact.")
            failed += 1
            continue
        artifact, confidence = parsed
        try:
            before = json.dumps(
                card.to_json(inbox.now_ts()), ensure_ascii=False
            ).encode("utf-8")
            ledger.record(
                actor="agent",
                action="recommend.prepared",
                subject=f"recommendation/{key}",
                why="The desk prepared this decision's artifact before you opened it.",
                undo_kind="card-prepared",
                before=before,
                detail={"rule": str(recommendation.get("rule") or ""),
                        "latch": CANDIDATE_LATCH_PREFIX + key,
                        "cites": [
                            cite for cite in recommendation.get("cites") or []
                            if isinstance(cite, int)
                        ]},
            )
            meta = dict(card.meta or {})
            updated = dict(meta.get("recommendation") or {})
            updated["artifact"] = artifact
            if confidence is None:
                updated.pop("confidence", None)
            else:
                updated["confidence"] = confidence
            meta["recommendation"] = updated
            inbox.update_meta(card.id, meta)
        except Exception as exc:  # noqa: BLE001 - the card keeps today's shape
            _audit(server, base, model, prompt, "error", f"{type(exc).__name__}: {exc}")
            failed += 1
            continue

        ledger.latch(CANDIDATE_LATCH_PREFIX + key, fingerprint)
        _audit(server, base, model, prompt, "ok", "")
        prepared += 1
    return {"prepared": prepared, "failed": failed}


def prepare_step(ctx) -> dict:
    """The agent loop's entry point: prepare the server's waiting cards."""
    return run_prepare(ctx.server, ctx)
