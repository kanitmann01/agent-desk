"""Portions adapted from Hermes Agent (github.com/NousResearch/hermes-agent, commit f6c3eb1, cron/suggestions.py), Copyright (c) 2025 Nous Research, MIT License; see licenses/third-party/hermes-agent-LICENSE.txt.

The recommendation builder: candidates become waiting inbox cards.

Recommendations are ordinary suggestion cards, so the inbox, its budget and
its Undo already know what to do with them; this module only decides which
candidates deserve a card. Hermes' add_suggestion supplies the shape kept
here: a stable dedup key, a pending cap, and no repeat while one waits. The
latch makes Not now permanent even if the card row is later removed.

The dismissal latch has no time expiry: a Not now is remembered for the life
of the data folder, not for the 30-day window that only governs recovering
the dismissed card row. It is released when the recommendation's own
grounding changes (an edited or superseded fact), because the withdrawal of
the stale card is a different decision from the one dismissed. That is the
expiry rule: content, never the clock.
"""

import hashlib
import json
import logging
import time
from datetime import datetime

from nexuusbot.inbox.core import KIND_SUGGESTION
from nexuusbot.recommend.rank import KNOWN_DISMISS_REASONS, outcome_scores
from nexuusbot.recommend.rules import (
    NOTICED_KINDS,
    Candidate,
    deadline_candidates,
    meeting_candidates,
    noticed_candidates,
)

LOG = logging.getLogger(__name__)

# Hermes cron/suggestions.py MAX_PENDING: the desk never stacks more than
# this many waiting suggestions; the soonest deadline earns the slot.
MAX_PENDING = 5

# The builder's latch prefix in the ledger, and the reason a withdrawn card
# shows in place of its original why line.
LATCH_PREFIX = "rec:"
WITHDRAWN_ORIGIN = "Withdrawn: the fact behind it was removed or replaced."
MEETING_WITHDRAWN_ORIGIN = "Withdrawn: the meeting is no longer in the next 24 hours."
NOTICE_WITHDRAWN_ORIGIN = "Withdrawn: a newer notice replaced it."


def _recommendation(card) -> dict | None:
    """The recommendation metadata a card carries, if it is one."""
    meta = card.meta if isinstance(card.meta, dict) else {}
    value = meta.get("recommendation")
    return value if isinstance(value, dict) else None


class RecommendationBuilder:
    """Turn saved facts, meetings and the last action into waiting cards."""

    def __init__(self, inbox, memory, calendar, settings, ledger, clock=time.time,
                 activity=None, digests=None) -> None:
        """Hold the stores the builder reads.

        activity is the interaction log the noticed rule quotes, and digests
        is the pass's digest store whose previous row a next-day notice
        shows. A missing one offers no notice and never breaks a refresh.
        """
        self._inbox = inbox
        self._memory = memory
        self._calendar = calendar
        self._settings = settings
        self._ledger = ledger
        self._clock = clock
        self._activity = activity
        self._digests = digests

    def refresh(self) -> dict:
        """Withdraw stale cards and add the soonest new candidates.

        Returns {"added": n, "withdrawn": m}. With recommendations off the
        builder does nothing at all, so existing cards keep waiting until
        the user dismisses them.
        """
        if not self._settings.get("recommendations"):
            return {"added": 0, "withdrawn": 0}
        live = self._live()
        dismissed = [
            card for card in self._inbox.all_cards()
            if card.status == "dismissed" and _recommendation(card)
        ]
        candidates = self._candidates()
        withdrawn, kept = self._withdraw_stale([*live, *dismissed], candidates)
        kept_ids = {card.id for card in kept}
        added = self._add_candidates(
            [card for card in live if card.id in kept_ids], candidates
        )
        return {"added": added, "withdrawn": withdrawn}

    def waiting(self) -> list:
        """The waiting recommendation cards, tuned by past decisions first.

        The reasons with the best outcomes come first, then the soonest
        due card, then the oldest. Snoozed cards are waiting too, but they
        are not visible; the dashboard reads this list, so only visible
        cards are returned.
        """
        cards = [card for card in self._inbox.waiting() if _recommendation(card)]
        scores = outcome_scores(self._ledger)
        cards.sort(key=lambda card: (
            -scores.get(self._rule(card), 0),
            self._due_sort_key(card),
        ))
        return cards

    def record_decision(self, card, decision: str, reason: str | None = None):
        """Record one accept, edit or dismiss with the card's reason and source.

        The three signals are distinct ledger actions: accept, edit and
        dismiss. An edit is the user keeping the card but changing its words,
        so it is never recorded as an accept. A dismissal carries the reason
        the interface offered (one of KNOWN_DISMISS_REASONS); a reason this
        desk does not know is dropped rather than invented. The entry names
        the rule, the cited fact ids and, for a dismissal, the reason code -
        never their text - so the next rank can weigh that reason without
        Activity repeating memory. A card that is not a recommendation, or a
        decision this desk does not know, records nothing.
        """
        recommendation = _recommendation(card)
        if recommendation is None or self._ledger is None:
            return None
        action = {
            "accept": "recommend.accepted",
            "edit": "recommend.edited",
            "dismiss": "recommend.dismissed",
        }.get(decision)
        if action is None:
            return None
        detail = {
            "rule": str(recommendation.get("rule") or ""),
            "cites": [
                cite for cite in recommendation.get("cites") or []
                if isinstance(cite, int)
            ],
        }
        if decision == "dismiss" and isinstance(reason, str) and reason in KNOWN_DISMISS_REASONS:
            detail["reason"] = reason
        word = {"accept": "accepted", "edit": "edited", "dismiss": "dismissed"}[decision]
        direction = "fewer" if decision == "dismiss" else "more"
        key = str(recommendation.get("key") or card.id)
        return self._ledger.record(
            actor="user",
            action=action,
            subject=f"recommendation/{key}",
            why=(
                f"You {word} a decision with this reason; the desk will suggest "
                f"{direction} of the same reason."
            ),
            undo_kind="none",
            detail=detail,
        )

    @staticmethod
    def _rule(card) -> str:
        """The reason a recommendation card carries, or an empty string."""
        return str((_recommendation(card) or {}).get("rule") or "")

    def _live(self) -> list:
        """Every unsettled recommendation card, snoozed ones included.

        The cap and the dedup key count a snoozed card as taken: it will
        come back, so a second card for the same deadline would be a repeat.
        """
        return [
            card
            for card in self._inbox.waiting(include_snoozed=True)
            if _recommendation(card) is not None
        ]

    def add_engine_card(self, *, title: str, body: str, why: str = "",
                        href: str = "/inbox",
                        action_label: str = "Review") -> tuple | None:
        """Add one suggestion the desk's engine proposed, as an ordinary card.

        The card takes the same shape, cap, latch and ledger entry every
        recommendation does (rule "engine", no cites, so the withdrawal
        check never retracts it on a guess), and its entry carries the
        card-added undo kind, so Undo dismisses it. None when
        recommendations are off, when the waiting cap is already full,
        or when a card for the same content is already waiting or was
        latched: the desk never floods or stacks the same suggestion.
        A record that fails removes the card and the latch it wrote, so
        a suggestion without its ledger entry leaves nothing behind.
        """
        if self._ledger is None or self._inbox is None:
            return None
        if not self._settings.get("recommendations"):
            return None
        live = self._live()
        if len(live) >= MAX_PENDING:
            return None
        key = "engine:" + hashlib.sha256(
            f"{title}\n{body}".encode("utf-8")).hexdigest()[:16]
        taken = {self._key(card) for card in live}
        if key in taken or self._ledger.latched(LATCH_PREFIX + key):
            return None
        candidate = Candidate(
            rule="engine", key=key, title=title, why=why or "The desk suggests this.",
            body=body, cites=(), href=href, action_label=action_label,
            due_ts=None, sample=False,
        )
        card = self._inbox.add(
            kind=KIND_SUGGESTION,
            origin=candidate.why,
            title=candidate.title,
            body=candidate.body,
            action_label=candidate.action_label,
            meta=self._meta(candidate),
        )
        self._ledger.latch(LATCH_PREFIX + key)
        try:
            entry = self._record(
                "recommend.added",
                card,
                candidate,
                "The desk suggested this while working on its own.",
                undo_kind="card-added",
            )
        except Exception:
            # The card and its latch are this call's only writes; a record
            # that failed cannot leave them standing.
            try:
                self._inbox.delete(card.id)
            except Exception:  # noqa: BLE001 - the original failure is the news
                LOG.exception("engine card %s could not be removed after a failed record",
                              card.id)
            try:
                self._ledger.unlatch(LATCH_PREFIX + key)
            except Exception:  # noqa: BLE001 - the original failure is the news
                LOG.exception("the engine card latch %s could not be cleared", key)
            raise
        return card, entry

    def _candidates(self) -> list[Candidate]:
        """The current derived recommendations from the standing sources."""
        candidates: list[Candidate] = []
        if self._settings.get("recommend_deadlines"):
            candidates.extend(deadline_candidates(
                self._memory.all(),
                set(self._memory.superseded_map()),
                self._entity_names(),
                self._now(),
                int(self._settings.get("recommend_horizon_days")),
            ))
        if self._settings.get("recommend_meetings"):
            candidates.extend(
                meeting_candidates(
                    self._calendar_events(),
                    self._entity_id_names(),
                    self._facts_by_entity(),
                    self._now_aware(),
                )
            )
        candidates.sort(key=lambda candidate: (candidate.due_ts or 0.0, candidate.key))
        # The notice joins after the dated work, so the cap never spends a
        # deadline's slot on it.
        notice = self._noticed_candidate()
        if notice is not None:
            candidates.append(notice)
        return candidates

    def _noticed_candidate(self) -> Candidate | None:
        """The newest real action in the activity log, as one candidate.

        One notice per day: the candidate's key carries today's date, so
        the latch keeps a decided notice decided and the next morning's
        reopen gets its own card. The previous digest row is read beside
        the log and quoted when it is the action day's row. A missing or
        unreadable log, or digest, offers no notice and never breaks the
        refresh.
        """
        if self._activity is None:
            return None
        try:
            entries = self._activity.entries(limit=1, kinds=NOTICED_KINDS)
        except Exception:  # noqa: BLE001 - an unreadable log hides no other card
            return None
        digest = None
        if self._digests is not None:
            try:
                digest = self._digests.latest()
            except Exception:  # noqa: BLE001 - a broken digest is no notice
                digest = None
        found = noticed_candidates(entries, self._now(), digest)
        return found[0] if found else None

    def _add_candidates(self, live: list, candidates: list[Candidate]) -> int:
        """Add cards for kept candidates until the pending cap is reached.

        A candidate whose key is already live adds no second card, but its
        rule may have learned a better href since the card was written (a
        Prep card once stored a bare /assistant that carried no question).
        That stored href is repaired in place, so an old card recovers the
        composed ask without waiting for the fact behind it to change.
        """
        taken = {self._key(card): card for card in live}
        added = 0
        for candidate in candidates:
            if len(live) >= MAX_PENDING:
                break
            existing = taken.get(candidate.key)
            if existing is not None:
                self._repair_href(existing, candidate)
                continue
            if self._ledger.latched(LATCH_PREFIX + candidate.key):
                continue
            card = self._inbox.add(
                kind=KIND_SUGGESTION,
                origin=candidate.why,
                title=candidate.title,
                body=candidate.body,
                action_label=candidate.action_label,
                meta=self._meta(candidate),
            )
            self._ledger.latch(LATCH_PREFIX + candidate.key)
            self._record(
                "recommend.added",
                card,
                candidate,
                "The desk added a recommendation built from facts you saved.",
                undo_kind="card-added",
            )
            taken[candidate.key] = card
            live.append(card)
            added += 1
        return added

    def _repair_href(self, card, candidate: Candidate) -> None:
        """Give a live card the href its rule composes today, when it differs.

        Only a card whose stored href is a bare page is repaired: one that
        names no query carries no ask, so the rule's composed href is
        strictly better. A card already pointing at a specific page keeps
        it, so a rule that changes its destination cannot rewrite history.
        """
        meta = card.meta if isinstance(card.meta, dict) else {}
        stored = meta.get("recommendation")
        if not isinstance(stored, dict):
            return
        current = str(stored.get("href") or "")
        wanted = str(candidate.href or "")
        if not wanted or wanted == current or "?" in current:
            return
        if current not in ("", "/assistant", "/inbox"):
            return
        try:
            self._inbox.update_meta(card.id, {**meta, "recommendation": {**stored, "href": wanted}})
        except (ValueError, KeyError):  # a card withdrawn mid-pass is not a failure
            return

    def _withdraw_stale(self, cards: list, candidates: list[Candidate]) -> tuple[int, list]:
        """Remove derived cards whose source or rendered content is stale.

        Waiting and dismissed recommendation rows are both checked, so an
        edit cannot leave an orphan in the recovery pile. A user-dismissed
        card whose fact is unchanged stays dismissed and keeps its latch.
        """
        existing = {fact.id for fact in self._memory.all()}
        superseded = set(self._memory.superseded_map())
        now_ts = self._now_aware().timestamp()
        current = {(candidate.rule, candidate.key): candidate for candidate in candidates}
        meetings_authoritative = self._meetings_authoritative()
        noticed_today = any(candidate.rule == "noticed" for candidate in candidates)
        withdrawn = 0
        kept: list = []
        for card in cards:
            metadata = _recommendation(card) or {}
            cites = [cite for cite in metadata.get("cites") or [] if isinstance(cite, int)]
            rule = str(metadata.get("rule") or "")
            key = str(metadata.get("key") or "")
            candidate = current.get((rule, key))
            derived_gone = False
            content_changed = False
            if rule == "deadline" and self._settings.get("recommend_deadlines"):
                derived_gone = candidate is None
                content_changed = candidate is not None and (
                    self._fingerprint(card) != self._fingerprint(candidate)
                )
            elif rule == "meeting-prep" and meetings_authoritative:
                due = metadata.get("dueTs")
                derived_gone = (
                    candidate is None
                    and isinstance(due, (int, float))
                    and due >= now_ts
                )
                content_changed = candidate is not None and (
                    self._fingerprint(card) != self._fingerprint(candidate)
                )
            elif rule == "noticed" and noticed_today:
                # One notice at a time: yesterday's gives way to today's.
                # Without today's candidate (an unreadable log) it stays.
                derived_gone = candidate is None
            cites_gone = bool(cites) and all(
                cite in superseded or cite not in existing for cite in cites
            )
            if derived_gone or content_changed or cites_gone:
                if rule == "noticed" and derived_gone:
                    origin = NOTICE_WITHDRAWN_ORIGIN
                elif derived_gone and rule == "meeting-prep":
                    origin = MEETING_WITHDRAWN_ORIGIN
                else:
                    origin = WITHDRAWN_ORIGIN
                self._withdraw(
                    card, metadata, origin, release_latch=content_changed
                )
                withdrawn += 1
            else:
                kept.append(card)
        return withdrawn, kept

    @staticmethod
    def _fingerprint(source) -> str:
        """The rendered recommendation content that an edit can make stale."""
        if isinstance(source, Candidate):
            body, due, cites = source.body, source.due_ts, list(source.cites)
        else:
            metadata = _recommendation(source) or {}
            body = source.body
            due, cites = metadata.get("dueTs"), metadata.get("cites") or []
        # Ranking may replace the visible why line. Only source-derived content
        # participates in staleness, so a ranked card is not recreated hourly.
        payload = json.dumps([body, due, cites], ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _withdraw(self, card, metadata: dict, origin: str, *, release_latch: bool = False) -> None:
        """Record one withdrawal, then remove its card from active and dismissed piles."""
        self._inbox.withdraw(card.id, origin)
        candidate = Candidate(
            rule=str(metadata.get("rule") or ""),
            key=str(metadata.get("key") or ""),
            title=card.title,
            why=origin,
            body=card.body,
            cites=tuple(metadata.get("cites") or ()),
            href=str(metadata.get("href") or ""),
            action_label=card.action_label,
            due_ts=None,
            sample=bool(metadata.get("sample")),
        )
        self._record("recommend.withdrawn", card, candidate, origin, undo_kind="none")
        self._inbox.delete(card.id)
        if release_latch:
            self._ledger.unlatch(LATCH_PREFIX + candidate.key)

    def _record(self, action: str, card, candidate: Candidate, why: str, *, undo_kind: str):
        """Append the ledger entry that the Activity page shows.

        The detail holds the rule and fact ids only; the quoted fact stays
        on the card body, so the ledger never captures memory text.
        """
        return self._ledger.record(
            actor="agent",
            action=action,
            subject=f"recommendation/{candidate.key}",
            why=why,
            undo_kind=undo_kind,
            before=(
                json.dumps(card.to_json(self._inbox.now_ts()), ensure_ascii=False).encode("utf-8")
                if undo_kind != "none"
                else None
            ),
            detail={"rule": candidate.rule, "cites": list(candidate.cites)},
        )

    def _meta(self, candidate: Candidate) -> dict:
        """The card metadata the dashboard and the inbox read."""
        return {
            "recommendation": {
                "rule": candidate.rule,
                "key": candidate.key,
                "cites": list(candidate.cites),
                "href": candidate.href,
                "dueTs": candidate.due_ts,
                "sample": candidate.sample,
                "score": None,
                "whySource": "engine" if candidate.rule == "engine" else "rule",
            }
        }

    def _calendar_events(self) -> list:
        """The next 24 hours of events, or nothing when no calendar is wired."""
        if self._calendar is None:
            return []
        return self._calendar.upcoming(self._now_aware(), within_hours=24)

    def _meetings_authoritative(self) -> bool:
        """Whether an empty current meeting list can prove a card is stale.

        A missing calendar, or a bridge that has never read a document, is
        not an empty day. Its existing meeting cards keep waiting.
        """
        if not self._settings.get("recommend_meetings") or self._calendar is None:
            return False
        has_document = getattr(self._calendar, "has_document", None)
        return not callable(has_document) or bool(has_document())

    def _entity_id_names(self) -> dict[int, str]:
        """The account-like entities the meeting rule may match.

        Concepts are deliberately left out: an event called "Q4 pipeline
        review" names a topic, not an account to prepare for.
        """
        return {
            entity.id: entity.canonical_name
            for entity in self._memory.entities()
            if entity.type in ("org", "person")
        }

    def _facts_by_entity(self) -> dict[int, list]:
        """Each entity's linked facts, newest first, for the prep card body."""
        by_id = {fact.id: fact for fact in self._memory.all()}
        linked: dict[int, list] = {}
        for fact_id, entity_ids in self._memory.fact_entity_ids().items():
            fact = by_id.get(fact_id)
            if fact is None:
                continue
            for entity_id in entity_ids:
                linked.setdefault(entity_id, []).append(fact)
        for facts in linked.values():
            facts.sort(
                key=lambda fact: (getattr(fact, "created_ts", 0.0), getattr(fact, "id", 0)),
                reverse=True,
            )
        return linked

    def _entity_names(self) -> dict[int, str]:
        """Each linked fact's first entity name, for the card subject."""
        names = {entity.id: entity.canonical_name for entity in self._memory.entities()}
        linked: dict[int, str] = {}
        for fact_id, entity_ids in self._memory.fact_entity_ids().items():
            for entity_id in entity_ids:
                if entity_id in names:
                    linked[fact_id] = names[entity_id]
                    break
        return linked

    def _now(self):
        """The local wall clock the deadline rule resolves dates against."""
        return datetime.fromtimestamp(self._clock())

    def _now_aware(self):
        """The local wall clock, timezone-aware for comparing calendar starts."""
        return datetime.fromtimestamp(self._clock()).astimezone()

    def _due_sort_key(self, card) -> tuple:
        """Soonest due first; a card with no due time sorts last."""
        due = (_recommendation(card) or {}).get("dueTs")
        return (due if isinstance(due, (int, float)) else float("inf"), card.created_ts)

    @staticmethod
    def _key(card) -> str:
        """The dedup key a live card holds, if it holds one."""
        return str((_recommendation(card) or {}).get("key") or "")
