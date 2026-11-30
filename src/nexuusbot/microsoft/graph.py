"""Microsoft Graph collectors behind the feeder contracts (calendar and mail).

Each collector is handed a ``get_json(url) -> dict`` that already
carries the bearer token, so nothing here touches a token, and tests
replay recorded Graph pages through a dict. Only metadata is asked for
($select): calendar times, subject, location and attendee names; mail
headers and never a body.
"""

import json
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from nexuusbot.calendar.core import CalendarEvent
from nexuusbot.feeder.calendar_contract import ReminderBatch
from nexuusbot.mail.core import Message

GRAPH = "https://graph.microsoft.com/v1.0"
COLLECTOR_NAME = "microsoft"
CALENDAR_DAYS = 14
NOT_CONNECTED_CAUSE = "No Microsoft account is connected. Use Connect Outlook to sign in."
# Graph answers calendarView times in this zone when asked, so every
# start/end parses the same way regardless of the mailbox's own zone.
PREFER_UTC = {"Prefer": 'outlook.timezone="UTC"'}


class GraphError(Exception):
    """Graph could not be read; the message names the status, never a token."""


def urllib_get_json(access_token: Callable[[], str]) -> Callable[..., dict]:
    """A get_json over plain urllib that asks for a fresh token per call."""

    def get_json(url: str, headers: dict | None = None) -> dict:
        """GET one Graph URL as JSON; failures become GraphError."""
        request = Request(url, headers={
            **(headers or {}),
            "Authorization": f"Bearer {access_token()}",
            "Accept": "application/json",
        })
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as exc:
            raise GraphError(f"Microsoft Graph answered {exc.code}") from None
        except URLError as exc:
            raise GraphError(f"Microsoft Graph could not be reached ({exc.reason})") from None

    return get_json


def _pages(get_json, url: str, headers: dict, limit: int):
    """Every item across @odata.nextLink pages, stopping at limit."""
    seen = 0
    while url and seen < limit:
        page = get_json(url, headers)
        for item in page.get("value", []):
            if seen >= limit:
                return
            seen += 1
            yield item
        url = page.get("@odata.nextLink")


def _utc(value: str) -> datetime:
    """A Graph dateTime ('2026-11-30T14:00:00.0000000', UTC asked) as aware local.

    The seven-digit fraction is cut because Python 3.10 cannot parse it,
    and the parse boundary normalizes to local like the file parser does.
    """
    return datetime.fromisoformat(value[:19]).replace(tzinfo=timezone.utc).astimezone()


class GraphCalendarCollector:
    """Today plus the next fortnight from /me/calendarView, as CalendarEvents."""

    name = COLLECTOR_NAME

    def __init__(self, connected: Callable[[], bool], get_json, clock: Callable[[], float] = time.time):
        """connected says whether an account is signed in; get_json carries its token."""
        self.connected = connected
        self.get_json = get_json
        self.clock = clock

    def available(self) -> tuple[bool, str]:
        """Available exactly while an account is connected."""
        return (True, "") if self.connected() else (False, NOT_CONNECTED_CAUSE)

    def collect(self, since: datetime, limit: int) -> ReminderBatch:
        """The calendar window from local midnight today; since is unused (the
        contract's look-back fits reminders, a calendar looks forward)."""
        start = datetime.fromtimestamp(self.clock()).astimezone().replace(
            hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=CALENDAR_DAYS + 1)
        url = f"{GRAPH}/me/calendarView?" + urlencode({
            "startDateTime": start.astimezone(timezone.utc).isoformat(),
            "endDateTime": end.astimezone(timezone.utc).isoformat(),
            "$select": "id,subject,start,end,location,attendees,isCancelled",
            "$orderby": "start/dateTime",
            "$top": "100",
        })
        events, skipped = [], 0
        for item in _pages(self.get_json, url, PREFER_UTC, limit):
            if item.get("isCancelled"):
                continue
            try:
                names = tuple(
                    (a.get("emailAddress") or {}).get("name")
                    or (a.get("emailAddress") or {}).get("address") or ""
                    for a in item.get("attendees") or []
                )
                names = tuple(n for n in names if n.strip())
                events.append(CalendarEvent(
                    id=str(item["id"]),
                    subject=str(item.get("subject") or ""),
                    start=_utc(item["start"]["dateTime"]),
                    end=_utc(item["end"]["dateTime"]),
                    location=str((item.get("location") or {}).get("displayName") or ""),
                    attendees=len(names),
                    attendee_names=names,
                ))
            except (KeyError, TypeError, ValueError):
                skipped += 1
        return ReminderBatch(events=events, skipped=skipped, complete=True)


def _address(recipient: dict) -> str:
    """A Graph recipient as a From-style value: 'Name <address>' or the address."""
    email = (recipient or {}).get("emailAddress") or {}
    name, address = str(email.get("name") or "").strip(), str(email.get("address") or "").strip()
    return f"{name} <{address}>" if name and address and name != address else address or name


class GraphMailCollector:
    """Recent message headers from /me/messages, as header-only Messages.

    $select names headers only, so no body ever crosses the wire. The
    In-Reply-To header needs Mail.Read, which this app does not ask for;
    the desk threads by subject, as it already does for files without it.
    """

    name = COLLECTOR_NAME

    def __init__(self, connected: Callable[[], bool], get_json):
        """connected says whether an account is signed in; get_json carries its token."""
        self.connected = connected
        self.get_json = get_json

    def available(self) -> tuple[bool, str]:
        """Available exactly while an account is connected."""
        return (True, "") if self.connected() else (False, NOT_CONNECTED_CAUSE)

    def collect(self, since: datetime, limit: int) -> list[Message]:
        """Headers received since the moment, newest first, up to limit."""
        url = f"{GRAPH}/me/messages?" + urlencode({
            "$select": "internetMessageId,from,toRecipients,ccRecipients,subject,receivedDateTime,importance",
            "$filter": f"receivedDateTime ge {since.astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}",
            "$orderby": "receivedDateTime desc",
            "$top": "100",
        })
        messages = []
        for item in _pages(self.get_json, url, {}, limit):
            received = str(item.get("receivedDateTime") or "")
            importance = str(item.get("importance") or "")
            messages.append(Message(
                id=str(item.get("internetMessageId") or ""),
                in_reply_to="",
                sender=_address(item.get("from")),
                to=", ".join(_address(r) for r in item.get("toRecipients") or []),
                cc=", ".join(_address(r) for r in item.get("ccRecipients") or []),
                subject=str(item.get("subject") or ""),
                date_ts=_utc(received).timestamp() if received else 0.0,
                importance="" if importance == "normal" else importance,
            ))
        return messages
