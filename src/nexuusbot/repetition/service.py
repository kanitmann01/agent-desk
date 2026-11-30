"""The consolidation run: activity in, at most one proposal out.

A pattern that has reached three similar interactions proposes once; a
dismissed pattern stays quiet for its cooldown while a genuinely new
pattern can still propose. Asks can activate a skill or plugin directly;
completed skill runs, insight presses and memory edits or deletes stay
proposals. Plugin runs and source refreshes are read out of the trail
before clustering: the person already did that work, so repetition never
proposes a skill for it. The proposal carries the pattern, the count,
and an honest will/will-not body, and its metadata is everything Accept
needs to activate the skill. With autonomy on and skills_auto_create
set, the same pattern becomes an active agent-made skill on the spot
(spec 016 section 6.6), and the proposal card is never made. With
plugins_auto_create set too, a tile ask the wizard engine can build
from its own words becomes an installed desk-made plugin instead
(spec 034): a compile refusal falls back to the skill-and-card path.
"""

import logging
import sqlite3
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from nexuusbot.inbox.store import InboxStore
from nexuusbot.repetition.activity import (
    ASK_KINDS,
    INTERACTION_KINDS,
    PLUGIN_KINDS,
    ActivityLog,
)
from nexuusbot.repetition.cluster import cluster_requests, pattern_hash, similarity
from nexuusbot.repetition.skills import SkillStore

LOG = logging.getLogger(__name__)

PROPOSAL_THRESHOLD = 3
COOLDOWN_DAYS = 14.0
_SEED_SIMILARITY = 0.6

_COOLDOWN_SCHEMA = """
CREATE TABLE IF NOT EXISTS proposal_cooldowns (
  pattern TEXT PRIMARY KEY,
  dismissed_ts REAL NOT NULL
);
"""


class Consolidator:
    """Activity + inbox + skills + cooldowns, one pass per run."""

    def __init__(
        self,
        activity: ActivityLog,
        inbox: InboxStore,
        skills: SkillStore,
        clock: Callable[[], float] = time.time,
        create_directly: Callable[[], bool] | None = None,
        on_created: Callable[[dict], None] | None = None,
        create_plugin_directly: Callable[[], bool] | None = None,
        on_plugin_created: Callable[[dict], None] | None = None,
        plugin_maker=None,
    ) -> None:
        """Wire the three stores and create the cooldown table on the activity db.

        clock is injectable so cooldown expiry is testable without waiting.
        create_directly is read on every consolidate run: when true the
        pattern becomes an active agent-made skill on the spot instead of a
        proposal card (spec 016 section 6.6); on_created then lets the
        server record the skill.created ledger entry. Both default off, so
        a Consolidator built the old way keeps today's card behaviour.

        The plugin pair mirrors the skills one (spec 034):
        create_plugin_directly is the plugins_auto_create switch read per
        run; plugin_maker compiles the ask and installs it (its create
        raises when the ask is not buildable, its remove uninstalls);
        on_plugin_created records the plugin.created ledger entry, and a
        callback that raises un-installs, like the skills un-create.
        """
        self.activity = activity
        self.inbox = inbox
        self.skills = skills
        self.clock = clock
        self.create_directly = create_directly
        self.on_created = on_created
        self.create_plugin_directly = create_plugin_directly
        self.on_plugin_created = on_plugin_created
        self.plugin_maker = plugin_maker
        with activity.locked():
            with activity.conn:
                activity.conn.executescript(_COOLDOWN_SCHEMA)

    def consolidate(self, now: datetime | None = None) -> dict:
        """One pass: cluster, find a countable new pattern, propose once."""
        now = now or datetime.fromtimestamp(self.clock()).astimezone()
        # Plugin runs and refreshes are counted by the learned line, but
        # they are the person doing the work: repetition never turns them
        # into a skill proposal.
        interactions = [
            row for row in self.activity.entries(500, kinds=INTERACTION_KINDS)
            if row["kind"] not in PLUGIN_KINDS
        ]
        if not interactions:
            return {"proposed": False}
        texts = [e["text"] for e in interactions]
        for cluster in cluster_requests(texts):
            if len(cluster) < PROPOSAL_THRESHOLD:
                continue
            seed = interactions[cluster[0]]
            seed_text = seed["text"]
            pattern = pattern_hash(seed_text)
            if self._on_cooldown(pattern, now):
                continue
            if self._already_proposed(pattern, seed_text.strip()):
                continue
            count = len(cluster)
            sample = seed_text.strip()
            name = _skill_name(sample)
            if seed["kind"] == "skill.run":
                skill = next((item for item in self.skills.all_skills()
                              if item["name"] == sample), None)
                if skill is not None:
                    sample = skill["prompt"].strip()
                    name = skill["name"]
                origin = (f"Pattern noticed, {_ordinal(count)} time: you ran "
                          f"{seed_text.strip()[:80]} {count} times")
                lead = (f"You ran this {count} times. The repeated skill was "
                        f"{seed_text.strip()[:80]}. ")
            elif seed["kind"] == "insight.press":
                origin = (f"Pattern noticed, {_ordinal(count)} time: you pressed "
                          f"{sample[:80]} {count} times")
                lead = f"You pressed this {count} times. "
            elif seed["kind"] == "memory.edit":
                origin = (f"Pattern noticed, {_ordinal(count)} time: you edited "
                          f"{sample[:80]} {count} times")
                lead = f"You edited this {count} times. "
            elif seed["kind"] == "memory.delete":
                origin = (f"Pattern noticed, {_ordinal(count)} time: you deleted "
                          f"{sample[:80]} {count} times")
                lead = f"You deleted this {count} times. "
            else:
                origin = (f"Pattern noticed, {_ordinal(count)} time: you keep asking to "
                          f"{sample[:80]}")
                lead = ""
            if (seed["kind"] in ASK_KINDS
                    and self.create_plugin_directly is not None
                    and self.create_plugin_directly()
                    and self.plugin_maker is not None):
                made = self._create_plugin(pattern, count, sample)
                if made is not None:
                    return made
                # The desk could not build this ask into a plugin; the
                # skill-and-card path it had stands unchanged.
            if (seed["kind"] in ASK_KINDS
                    and self.create_directly is not None and self.create_directly()):
                return self._create_skill(pattern, count, name, sample)
            card = self.inbox.add(
                kind="skill_proposal",
                origin=origin,
                title=f"Turn this into one click? ({count} times)",
                body=(
                    lead
                    + f"The skill would re-run this exact ask: {sample[:120]}. "
                    "It will use your connected widgets' context and the company "
                    "endpoint, and it will be logged like every other call. "
                    "It will not read anything the dashboard cannot already see, "
                    "and it will not send anything new anywhere."
                ),
                action_label="Accept skill",
                meta={"patternHash": pattern, "count": count, "skillName": name, "prompt": sample},
            )
            return {"proposed": True, "cardId": card.id, "pattern": pattern, "count": count}
        return {"proposed": False}

    def _create_skill(self, pattern: str, count: int, name: str, sample: str) -> dict:
        """Activate the pattern's skill directly, as the desk's own change.

        The description is exactly what accepting the proposal card would
        have written (its title and origin), so the desk-made skill and the
        accepted one are the same skill. A ledger entry that cannot be
        recorded un-creates the skill: an unrecorded autonomous change is
        not allowed to stand.
        """
        description = (
            f"Turn this into one click? ({count} times): Pattern noticed,"
            f" {_ordinal(count)} time: you keep asking to {sample[:80]}"
        )[:1024]
        skill = self.skills.activate(
            name=name, description=description, prompt=sample, created_by="agent"
        )
        if self.on_created is not None:
            try:
                self.on_created(skill)
            except Exception:
                self.skills.deactivate(skill["id"])
                raise
        return {"proposed": False, "created": True, "skillId": skill["id"],
                "pattern": pattern, "count": count}

    def _create_plugin(self, pattern: str, count: int, sample: str) -> dict | None:
        """Compile the pattern's ask into a plugin and install it, as the
        desk's own change, or None when the ask is not buildable.

        A compile, validation or install refusal returns None so the pass
        falls back to the behavior it had (the proposal card or the
        skill branch): nothing installs broken and nothing fails
        silently, because the fallback is visible. An install that
        succeeded but cannot be ledgered is un-installed, exactly like
        an unrecordable skill creation un-creates.
        """
        try:
            result = self.plugin_maker.create(sample)
        except Exception as exc:  # noqa: BLE001 - the fallback is the honest outcome
            LOG.warning("the desk could not build a plugin for its repeated"
                        " ask (%s): %s", sample[:60], exc)
            return None
        if self.on_plugin_created is not None:
            try:
                self.on_plugin_created(result)
            except Exception:
                self.plugin_maker.remove(result["id"])
                raise
        return {"proposed": False, "createdPlugin": True,
                "pluginId": result["id"], "pattern": pattern, "count": count}

    def dismiss_cooldown(self, pattern: str) -> None:
        """Start the cooldown for one pattern, replacing any earlier dismissal."""
        with self.activity.locked():
            with self.activity.conn:
                self.activity.conn.execute(
                    "INSERT INTO proposal_cooldowns (pattern, dismissed_ts) VALUES (?, ?)"
                    " ON CONFLICT(pattern) DO UPDATE SET dismissed_ts = excluded.dismissed_ts",
                    (pattern, self.clock()),
                )

    def _on_cooldown(self, pattern: str, now: datetime) -> bool:
        """Whether the pattern was dismissed inside the cooldown window.

        A dismissal older than COOLDOWN_DAYS no longer suppresses a proposal.
        """
        with self.activity.locked():
            row = self.activity.conn.execute(
                "SELECT dismissed_ts FROM proposal_cooldowns WHERE pattern = ?", (pattern,)
            ).fetchone()
        if row is None:
            return False
        dismissed = datetime.fromtimestamp(row[0]).astimezone()
        return now - dismissed < timedelta(days=COOLDOWN_DAYS)

    def _already_proposed(self, pattern: str, sample: str = "") -> bool:
        """One live proposal per pattern: accepted or waiting is enough
        (a snoozed proposal counts: snoozing defers, it does not mint a
        twin). A desk-made plugin for this ask counts too: the pattern
        already has its tile, and a second pass must not install-over it."""
        for card in self.inbox.waiting(include_snoozed=True) + self.inbox.dismissed():
            if card.meta.get("patternHash") == pattern:
                return True
        for skill in self.skills.active():
            if pattern_hash(skill["prompt"]) == pattern:
                return True
            if (pattern_hash(skill["name"]) == pattern
                    and skill["description"].startswith("Turn this into one click?")):
                return True
        if sample and self.plugin_maker is not None \
                and self.plugin_maker.already_made(sample):
            return True
        return False


def _ordinal(count: int) -> str:
    """The count as an ordinal: 1st, 2nd, 3rd, 11th, 23rd."""
    if 10 <= count % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(count % 10, "th")
    return f"{count}{suffix}"


def _skill_name(sample: str) -> str:
    """A short skill name from the first few words of the sample ask."""
    words = sample.strip().split()[:5]
    return " ".join(words) if words else "saved ask"
