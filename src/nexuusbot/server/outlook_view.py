"""The one Connect Outlook control, for every server-rendered surface.

Settings, the commitments card and the connect page all render this,
and the dashboard payload carries the same status for the React strip
and brief, so a person meets one button with one set of states: not set
up on this desk, connect, connected and synced N minutes ago, or the
organisation's one-time approval with a link to hand to IT.
"""

import html

from nexuusbot.microsoft.oauth import NOT_CONFIGURED

CONNECT_PATH = "/sources/calendar-bridge/microsoft/connect"
DISCONNECT_PATH = "/oauth/microsoft/disconnect"


def outlook_status(server) -> dict:
    """The account's own status plus when its calendar last synced (the
    bridge's last good Graph pass); never a token."""
    status = server.microsoft.status()
    calendar = server.calendar
    fetch = (getattr(calendar, "_feeder_status", None) if calendar is not None else None) or {}
    ours = fetch.get("collector") == "microsoft" and fetch.get("lastResult") == "ok"
    return {**status, "syncedTs": fetch.get("lastRunTs") if ours else None}


def synced_text(ts, now: float) -> str:
    """'Synced just now' / 'Synced N min ago', or the waiting sentence."""
    if not ts:
        return "Connected. The first sync is on its way."
    minutes = int(max(0.0, now - float(ts)) // 60)
    return "Synced just now." if minutes < 1 else f"Synced {minutes} min ago."


def outlook_connect_html(status: dict, now: float, return_to: str = "") -> str:
    """The control for one status dict (see outlook_status); return_to is
    the /settings page a no-script Disconnect comes back to (default: the
    connect page)."""
    if not status.get("configured"):
        return ("<div class='outlook-connect'>"
                "<button class='btn btn-primary' type='button' disabled>Connect Outlook</button>"
                f"<p class='empty'>Not configured. {html.escape(NOT_CONFIGURED)}</p></div>")
    if status.get("connected"):
        who = html.escape(str(status.get("account") or "your Microsoft account"))
        body = (f"<p>Connected as <b>{who}</b>. {synced_text(status.get('syncedTs'), now)}</p>"
                f"<form method='post' action='{DISCONNECT_PATH}' class='cardform'>"
                + (f"<input type='hidden' name='return_to' value='{html.escape(return_to, quote=True)}'>"
                   if return_to else "") +
                "<button class='btn btn-secondary' type='submit'>Disconnect</button></form>")
    else:
        body = f"<a class='btn btn-primary' href='{CONNECT_PATH}'>Connect Outlook</a>"
    if status.get("error"):
        body += f"<p class='alert' role='status'>{html.escape(str(status['error']))}</p>"
    if status.get("adminConsentUrl"):
        link = html.escape(str(status["adminConsentUrl"]), quote=True)
        body += ("<label class='empty' for='outlook-consent'>Send this link to your IT admin;"
                 " after they approve, press Connect Outlook again.</label>"
                 f"<input id='outlook-consent' type='text' readonly value='{link}'>")
    return f"<div class='outlook-connect'>{body}</div>"
