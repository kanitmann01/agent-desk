"""The action ledger, and the one gate that keeps four things ask-first.

Every change the desk makes by itself is recorded here with the before and
after state, so Activity can show it and Undo can put the earlier state
back. Recording is not permission: may_act decides whether a class of
action may ever happen without asking, and the ask-first classes cannot be
talked out of it by any setting.
"""

from nexuusbot.ledger.store import Entry, Ledger, LedgerError
from nexuusbot.settings import SettingsStore

# The four classes that always ask first, whatever the autonomy setting
# says (spec §8): sending mail, deleting user data, and installing or
# uninstalling a plugin. Enforced here, not at the call sites.
ASK_FIRST = frozenset({"mail.send", "data.delete", "plugin.uninstall", "plugin.install"})
# plugin.create is deliberately NOT ask-first (spec 034): a self-authored
# plugin stands behind its own switch, the shared validator, pilot mode and
# an undoable ledger entry, the same exception skill.create has. Do not
# "fix" it into this set without revisiting that spec.

# The reverse each ask-first class has in the ledger's undo registry, or
# "none". An install's reverse is the registered plugin-install undo (it
# uninstalls the plugin); accepting mail, deleting data and uninstalling
# have no ledger reverse, so Undo cannot act on them.
ASK_FIRST_UNDO = {
    "mail.send": "none",
    "data.delete": "none",
    "plugin.uninstall": "none",
    "plugin.install": "plugin-install",
}

# The plain sentence a confirm and its result show for an undoable class
# with no clock. A class with a real window gets the window sentence.
_UNDO_SENTENCES = {
    "plugin.install": "You can undo this: uninstalling the plugin removes it.",
}

# The same four classes in the words a person reads, in the order the
# Settings card has named them. ASK_FIRST stays the authority; the test
# pins these keys to it, so a fifth class cannot ship without words.
ASK_FIRST_WORDS = {
    "mail.send": "Send email or messages",
    "data.delete": "Delete your data",
    "plugin.uninstall": "Uninstall a plugin",
    "plugin.install": "Install a plugin",
}


def ask_first_lines() -> list[str]:
    """The ask-first classes as one plain-words line each, for both surfaces."""
    return list(ASK_FIRST_WORDS.values())


def may_act(settings: SettingsStore, action: str) -> bool:
    """Whether the desk may take this action by itself, without asking.

    Ask-first actions never may, whatever the setting; everything else
    follows the autonomy toggle, which is on by default.
    """
    return action not in ASK_FIRST and settings.get("autonomy") is True


def undo_answer(
    action: str,
    *,
    window_s: float | None = None,
    expires_ts: float | None = None,
) -> dict:
    """Whether an action can be undone, and until when, in the ledger's terms.

    canUndo is the ledger's own Entry.undoable answer for the action's
    reverse, so a class with no reverse says no. A window is passed only by
    a caller that really holds one (the memory removal buffer); without it
    the ledger's no-clock answer stands and none is invented. The sentence
    travels with the answer so a confirm and its result cannot disagree.
    """
    probe = Entry(
        id="",
        ts=0.0,
        actor="",
        action=action,
        subject="",
        why="",
        undo_kind=ASK_FIRST_UNDO.get(action, "none"),
    )
    window = window_s if window_s is not None and window_s > 0 else None
    can_undo = probe.undoable or window is not None
    if not can_undo:
        sentence = "This cannot be undone."
    elif window is not None:
        sentence = f"You can undo this for the next {window:g} seconds."
    else:
        sentence = _UNDO_SENTENCES[action]
    return {
        "canUndo": can_undo,
        "sentence": sentence,
        "windowS": window,
        "expiresTs": expires_ts if window is not None else None,
    }


__all__ = [
    "ASK_FIRST",
    "ASK_FIRST_UNDO",
    "ASK_FIRST_WORDS",
    "Entry",
    "Ledger",
    "LedgerError",
    "ask_first_lines",
    "may_act",
    "undo_answer",
]
