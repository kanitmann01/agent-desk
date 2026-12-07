"""Header-only mail parsing and the digest/follow-up thread sets.

Ported from the teammate's packages/host/src/mail/mail.ts with one
deliberate divergence that shapes everything here: the donor kept the
message body on the parsed record and read bodies into model prompts,
which breaks this product's data-egress rule. This port is
metadata-only by construction. The stdlib email parser extracts exactly
the named headers (From, To, Cc, Subject, Date, Message-ID,
In-Reply-To) and the payload is never read: the Message record has no
body field at all, so there is nothing downstream that could carry a
body into a prompt, a card, a store or a file. The thread
sets (24-hour digest, no-action follow-ups) are pure functions over the
parsed records with an injectable clock; the donor's digestThreads
called the model with thread names and is not ported: the digest card
carries thread metadata only and no LLM call exists anywhere in the
mail path.
"""

import errno
import hashlib
import logging
import os
import re
import secrets
import sys
import time
from dataclasses import dataclass, replace
from datetime import datetime
from email import policy
from email.header import decode_header
from email.parser import Parser
from email.utils import formatdate, parsedate_to_datetime
from pathlib import Path
from typing import Callable

LOG = logging.getLogger("nexuusbot.mail")

# The user's own address is a settings field (mail_self_address); an
# empty value means self-detection is off rather than wrong. Reply-all
# minus self and the follow-up exclusion both key on it.
FOLLOW_UP_DAYS = 2  # the donor's threshold for "nobody acted on this"
DIGEST_HOURS = 24   # a thread is "active today" when a message landed in this window

DAY_S = 24 * 60 * 60

_RE_PREFIX = re.compile(r"^re:\s*", re.IGNORECASE)
_ADDRESS_SPLIT = re.compile(r"[,;]")
_ADDRESS_IN_ANGLES = re.compile(r"<([^<>]+)>")
_PLIST_FOOTER_RE = re.compile(r"\n?<\?xml\b.*?</plist>\s*$", re.DOTALL)
_PLIST_FOOTER_BYTES_RE = re.compile(rb"\r?\n?<\?xml\b.*?</plist>\s*$", re.DOTALL)


@dataclass(frozen=True)
class Message:
    """One message's headers and nothing else.

    There is no body field by design: parse_eml cannot produce one, so
    no caller can leak body text through this module (the DLP rule,
    enforced by the shape of the record, not by discipline).
    """

    id: str            # Message-ID
    in_reply_to: str   # In-Reply-To
    sender: str        # From
    to: str
    cc: str
    subject: str
    date_ts: float     # epoch seconds from the Date header; 0.0 when absent or unparseable
    thread: str = ""   # the root subject (Re: stripped), filled by with_threads
    importance: str = ""  # Importance or X-Priority, as written; "" when absent


def sender_address(sender: str) -> str:
    """The address inside a From-style value, as written.

    "Priya Sharma <priya@corp.com>" is priya@corp.com; a value with no
    angle brackets is the whole string, which is what a bare address
    looks like. Self-detection compares this, never the display name.
    """
    match = _ADDRESS_IN_ANGLES.search(sender or "")
    return (match.group(1) if match else sender or "").strip()


def _decode_value(raw: str) -> str:
    """One header value as readable text: RFC 2047 encoded words decoded,
    folding whitespace collapsed."""
    if "=?" not in raw:
        return re.sub(r"\s+", " ", raw).strip()
    parts = decode_header(raw)
    decoded = []
    for text, charset in parts:
        if isinstance(text, bytes):
            decoded.append(text.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(text)
    return re.sub(r"\s+", " ", "".join(decoded)).strip()


def _normalize_self_address(self_address: str) -> str:
    """Extract and lowercase the bare address from a configured self value."""
    return (sender_address(self_address) or (self_address or "").strip()).lower()


def _decode_eml_bytes(raw: bytes) -> str:
    """Decode raw mail bytes to text with normalized LF line endings.

    Handles UTF-16 with BOM, UTF-8 with or without BOM (so a leading BOM
    never corrupts the first header name), and CRLF or classic-Mac bare
    CR line endings.
    """
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16", errors="replace")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _strip_emlx_bytes(raw: bytes) -> bytes:
    """Strip the leading byte-count line and Apple plist trailer from .emlx bytes.

    Apple Mail .emlx files store an ASCII decimal byte length on line 1,
    followed by exactly that many bytes of RFC 822 message, followed by
    an XML plist footer. Slicing on raw bytes before decoding preserves
    exact byte offsets for multi-byte UTF-8 headers.
    """
    nl = raw.find(b"\n")
    cr = raw.find(b"\r")
    if nl == -1 and cr == -1:
        return raw
    if nl != -1 and (cr == -1 or nl < cr):
        head, rest = raw[:nl], raw[nl + 1:]
    elif cr != -1 and cr + 1 < len(raw) and raw[cr + 1:cr + 2] == b"\n":
        head, rest = raw[:cr], raw[cr + 2:]
    else:
        head, rest = raw[:cr], raw[cr + 1:]

    count_bytes = head.lstrip(b"\xef\xbb\xbf").strip()
    if count_bytes and count_bytes.isdigit():
        length = int(count_bytes)
        if 0 < length <= len(rest):
            return rest[:length]
        return _PLIST_FOOTER_BYTES_RE.sub(b"", rest)
    return _PLIST_FOOTER_BYTES_RE.sub(b"", raw)


def _strip_emlx_envelope(text: str) -> str:
    """Strip an Apple Mail .emlx byte-count header line and trailing XML plist."""
    normalized = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if "\n" not in normalized:
        return normalized
    head, rest = normalized.split("\n", 1)
    count_str = head.strip()
    if count_str and count_str.isascii() and count_str.isdigit():
        length = int(count_str)
        rest_bytes = rest.encode("utf-8")
        if 0 < length <= len(rest_bytes):
            return rest_bytes[:length].decode("utf-8", errors="replace")
        return _PLIST_FOOTER_RE.sub("", rest)
    return _PLIST_FOOTER_RE.sub("", normalized)


def _fallback_message_id(rel_name: str, msg: Message) -> str:
    """Synthesize a deterministic Message-ID when a mail file omits the header."""
    seed = "\x1f".join((
        rel_name,
        msg.sender,
        msg.to,
        msg.cc,
        msg.subject,
        repr(msg.date_ts),
        msg.in_reply_to,
    ))
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]
    return f"<local-{digest}@eml>"


def parse_eml(text: str) -> Message:
    """Parse one .eml into its named headers, discarding the body.

    The parser runs in compat32 mode, which returns header values as the
    plain strings the sender wrote; only encoded words are decoded. This
    is a deliberate divergence from the plan's email.policy.default: the
    strict header registry parses address lists and silently drops what
    it cannot parse (a Cc line like "c@x.com; d@y.com" collapses to
    "<>"), while reply-all needs the addresses exactly as written. The
    parser object (which holds the payload) is local to this function
    and only the header values are copied out; the body is never read,
    stored or returned. A missing or unparseable Date header becomes
    0.0, which sorts oldest and never reads as recent.
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    parsed = Parser(policy=policy.compat32).parsestr(text)
    date_ts = 0.0
    raw_date = parsed.get("Date")
    if raw_date:
        try:
            date_ts = parsedate_to_datetime(raw_date.strip()).timestamp()
        except (TypeError, ValueError):
            date_ts = 0.0

    def header(name: str) -> str:
        """One named header as readable text; empty when the header is absent."""
        value = parsed.get(name)
        return _decode_value(value) if value is not None else ""

    message = Message(
        id=header("Message-ID"),
        in_reply_to=header("In-Reply-To"),
        sender=header("From"),
        to=header("To"),
        cc=header("Cc"),
        subject=header("Subject"),
        date_ts=date_ts,
        importance=(header("Importance") or header("X-Priority")),
    )
    return message  # the parsed object, body included, dies here


def folder_error_message(exc: OSError) -> str:
    """A folder failure in the reader's words, without an OS error dump.

    The exception class and errno distinguish the recovery action. The raw
    exception text can contain local paths and platform wording, so it stays
    in the log rather than reaching a page or an API client.
    """
    if isinstance(exc, PermissionError) or exc.errno in (errno.EACCES, errno.EPERM):
        if sys.platform == "darwin":
            return (
                "Nexuus can't open your mail folder. On macOS, check "
                "System Settings > Privacy & Security > Files and Folders "
                "(or Full Disk Access if reading ~/Library/Mail), then try again."
            )
        return (
            "Nexuus can't open your mail folder. Check that this app has "
            "permission to read it.")
    if isinstance(exc, NotADirectoryError) or exc.errno == errno.ENOTDIR:
        return (
            "The mail folder path points to a file, not a folder. "
            "Choose a folder in Settings.")
    if isinstance(exc, FileNotFoundError) or exc.errno == errno.ENOENT:
        return (
            "Nexuus can't find your mail folder. Choose the folder in "
            "Settings, then try again.")
    return (
        "Nexuus can't read your mail folder. Check that the folder is "
        "available and try again.")


def read_eml_folder_reported(folder: Path) -> tuple[list[Message], int]:
    """Every .eml and .emlx in the folder (including subfolders), parsed to
    headers only, date ascending, plus the count of files that could not
    be parsed.

    Per-file isolation: a file that raises while parsing (an unknown
    encoded-word charset, truncated headers, binary content, or anything
    else a malformed export can produce) is skipped and counted, so one
    bad file cannot kill a whole poll or the mail page. The folder itself
    missing (or naming a file, or unreadable) still raises OSError, which
    the watcher reports as its error state; an existing but empty folder
    is simply no messages.
    """
    folder = Path(folder)
    os.listdir(folder)  # raises FileNotFoundError, NotADirectoryError, or PermissionError
    messages: list[Message] = []
    unparsed = 0
    for dirpath, dirnames, filenames in os.walk(folder, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames
            if not d.startswith(".") or d.lower().endswith(".mbox")
        )
        for name in sorted(filenames):
            if name == ".DS_Store" or name.startswith("._"):
                continue
            lower = name.lower()
            if not (lower.endswith(".eml") or lower.endswith(".emlx")):
                continue
            path = Path(dirpath) / name
            if not path.is_file():
                continue
            rel_name = path.relative_to(folder).as_posix()
            try:
                raw = path.read_bytes()
                if lower.endswith(".emlx"):
                    raw = _strip_emlx_bytes(raw)
                text = _decode_eml_bytes(raw)
                msg = parse_eml(text)
            except Exception as exc:  # noqa: BLE001 - one bad file must not kill the read
                LOG.warning(
                    "skipping unreadable mail file %s: %s",
                    rel_name, type(exc).__name__,
                )
                unparsed += 1
                continue
            if not (msg.sender or msg.to or msg.subject or msg.id or msg.date_ts):
                LOG.warning(
                    "skipping unreadable mail file %s: EmptyHeaders",
                    rel_name,
                )
                unparsed += 1
                continue
            if not msg.id:
                msg = replace(msg, id=_fallback_message_id(rel_name, msg))
            messages.append(msg)
    messages.sort(key=lambda m: (m.date_ts, m.id))
    return messages, unparsed


def read_eml_folder(folder: Path) -> list[Message]:
    """The plain reader: the good messages only. See
    read_eml_folder_reported for the isolation contract and the count."""
    return read_eml_folder_reported(folder)[0]


def thread_of(message: Message, by_id: dict[str, Message]) -> str:
    """Walk In-Reply-To to the root and take its subject, Re: stripped.

    The donor's walk, with the same cycle guard: a thread whose parents
    loop (or point at themselves) terminates because no id is visited
    twice. An orphan (In-Reply-To names an absent message) threads under
    its own subject.
    """
    current = message
    seen: set[str] = set()
    while (
        current.in_reply_to
        and current.in_reply_to in by_id
        and current.id not in seen
    ):
        seen.add(current.id)
        current = by_id[current.in_reply_to]
    return _RE_PREFIX.sub("", current.subject).strip()


def with_threads(messages: list[Message]) -> list[Message]:
    """Fill the thread field on every message, date ascending."""
    by_id = {m.id: m for m in messages}
    threaded = [replace(m, thread=thread_of(m, by_id)) for m in messages]
    return sorted(threaded, key=lambda m: (m.date_ts, m.id))


def latest_by_thread(messages: list[Message]) -> dict[str, Message]:
    """The newest message per thread, the donor's follow-up window."""
    latest: dict[str, Message] = {}
    for message in messages:
        current = latest.get(message.thread)
        if current is None or message.date_ts > current.date_ts:
            latest[message.thread] = message
    return latest


def recent_threads(messages: list[Message], now: float, hours: float = DIGEST_HOURS) -> list[str]:
    """Threads with at least one message inside the window, sorted.

    The donor's recentThreads as a pure function: the thread NAMES are
    metadata, and this set is exactly what the digest card carries.
    """
    cutoff = now - hours * 3600
    names = {m.thread for m in messages if m.date_ts >= cutoff}
    return sorted(names)


def digest_details(messages: list[Message], now: float, hours: float = DIGEST_HOURS) -> list[dict]:
    """The digest as card/page metadata: thread, message count, last sender."""
    latest = latest_by_thread(messages)
    details = []
    for name in recent_threads(messages, now, hours):
        last = latest[name]
        count = sum(1 for m in messages if m.thread == name)
        details.append({
            "thread": name,
            "count": count,
            "lastFrom": last.sender,
            "lastTs": last.date_ts,
        })
    return details


def follow_ups(
    messages: list[Message],
    handled: set[str],
    now: float,
    days: float = FOLLOW_UP_DAYS,
    self_address: str = "",
) -> list[str]:
    """Threads whose newest message is not the user's, sits past the
    threshold, and is not handled, sorted.

    The donor's followUps with the handled set passed in instead of
    queried from a database: the store is the watcher's concern, this
    stays pure. An empty self_address disables the set: without the
    configured address the claim "nothing from you" cannot be made, and
    an honest empty set beats a wrong nudge.
    """
    cutoff = now - days * DAY_S
    mine = _normalize_self_address(self_address)
    if not mine:
        return []
    names = []
    for name, message in latest_by_thread(messages).items():
        if (
            name
            and sender_address(message.sender).lower() != mine
            and message.date_ts < cutoff
            and name not in handled
        ):
            names.append(name)
    return sorted(names)


def follow_up_details(
    messages: list[Message],
    handled: set[str],
    now: float,
    days: float = FOLLOW_UP_DAYS,
    self_address: str = "",
) -> list[dict]:
    """The follow-ups as card/page metadata: thread and its latest message."""
    latest = latest_by_thread(messages)
    details = []
    for name in follow_ups(messages, handled, now, days, self_address):
        last = latest[name]
        details.append({
            "thread": name,
            "messageId": last.id,
            "from": last.sender,
            "dateTs": last.date_ts,
            "days": days,
        })
    return details


def reply_recipients(message: Message, self_address: str = "") -> str:
    """Reply-all minus this user's own address, deduped, From first.

    The donor's replyRecipients: split on commas and semicolons, drop
    empties, drop the self address case-insensitively (comparing the
    address inside each token, so a display name never keeps self in the
    draft), keep the first spelling of every address. Raises when nobody
    else is left, because a reply to no one is not a reply.
    """
    mine = _normalize_self_address(self_address)
    seen: set[str] = set()
    kept: list[str] = []
    for raw in _ADDRESS_SPLIT.split(f"{message.sender},{message.to},{message.cc}"):
        address = raw.strip()
        key = sender_address(address).lower()
        if not address or (mine and key == mine) or key in seen:
            continue
        seen.add(key)
        kept.append(address)
    if not kept:
        raise ValueError("There is nobody else to reply to on this message.")
    return ", ".join(kept)


def reply_subject(subject: str) -> str:
    """The subject a reply carries: Re: once, never Re: Re:."""
    if _RE_PREFIX.match(subject):
        return subject
    return f"Re: {subject}"


def write_reply(
    outbox: Path,
    original_id: str,
    to: str,
    subject: str,
    body: str,
    clock: Callable[[], float] = time.time,
    self_address: str = "",
) -> Path:
    """Write the accepted message as an .eml file into the outbox folder.

    The donor's writeReply: proper headers, a fresh Message-ID, and an
    In-Reply-To that points at the original when there is one, so a
    proposed new message carries no reply header. CRLF line endings. The
    body is what the user accepted on the card; this function is the only
    place a mail file is ever written, and sending it remains the user's
    own act in their own mail client.

    Header injection guard: to, subject and original_id are written
    verbatim into the header block, and they can arrive from places
    this app does not compose (the generic cards route stores a card's
    meta as given). Any CR or LF in them raises ValueError BEFORE
    anything is created, because a line break there would smuggle a
    second header line (a Bcc:, say) into a file the user later sends
    from their own mail client. The body is exempt: newlines there are
    the user's own words, and they live after the header block.
    """
    for name, value in (("original id", original_id), ("recipients", to), ("subject", subject)):
        if "\r" in value or "\n" in value:
            raise ValueError(
                f"The reply's {name} contain a line break, which could "
                "smuggle a header line into the reply file; nothing was written."
            )
    outbox = Path(outbox)
    outbox.mkdir(parents=True, exist_ok=True)
    stamp = int(clock() * 1000)
    message_id = f"<reply-{stamp}@example.com>"
    file = outbox / f"{stamp}-{secrets.token_hex(4)}.eml"
    # From is the configured address and nothing else: the user's mail
    # client fills its own identity on send, so an unset address writes
    # no From line rather than a placeholder that belongs to nobody.
    from_line = f"From: {self_address.strip()}" if self_address.strip() else ""
    headers = [
        f"To: {to}",
        f"Subject: {subject}",
        f"Date: {formatdate(stamp / 1000, usegmt=True)}",
        f"Message-ID: {message_id}",
        "MIME-Version: 1.0",
        "Content-Type: text/plain; charset=utf-8",
        "",
        body,
        "",
    ]
    # A reply threads to its original; a proposed new message has no
    # original, so it carries no empty In-Reply-To header.
    if original_id:
        headers.insert(4, f"In-Reply-To: {original_id}")
    if from_line:
        headers.insert(0, from_line)
    text = "\r\n".join(headers)
    file.write_bytes(text.encode("utf-8"))
    return file


def format_header_ts(date_ts: float) -> str:
    """A message date for the page and cards, plain local words. Odd
    Date headers (a pre-1970 date raises OSError on Windows, an
    out-of-range one raises OverflowError) read as 'unknown date'
    instead of losing the whole render."""
    if not date_ts:
        return "unknown date"
    try:
        return datetime.fromtimestamp(date_ts).astimezone().strftime("%Y-%m-%d %H:%M")
    except (OSError, OverflowError, ValueError):
        return "unknown date"
