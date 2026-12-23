"""Google Calendar MCP server: reads, creates, moves and deletes events in the owner's
connected Google accounts. Tokens stay on the volume (GOOGLE_TOKEN_DIR), never reach the model.

Guards in code (not only in the prompt):
- delete_event refuses unless confirmed=true.
- anything that invites or updates guests refuses unless confirmed=true; only then are guests emailed.
"""
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import google_common as g  # noqa: E402

try:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP
except ImportError:  # mcp 2.x renamed FastMCP to MCPServer
    from mcp.server.mcpserver import MCPServer as FastMCP

mcp = FastMCP("gcal")


def _svc(account: str):
    g.require(account, "calendar")
    return g.service(account)


@mcp.tool()
def list_accounts() -> dict:
    """Google accounts the assistant can use: label -> address and what each can do
    (calendar, send, read), plus the owner's time zone."""
    return {"accounts": g.public_accounts(), "timezone": g.tz_name()}


@mcp.tool()
def list_events(desde: str = "", hasta: str = "", account: str = "all") -> dict:
    """List events from ALL connected calendars, merged and sorted (read-only).

    desde / hasta: "YYYY-MM-DD" or "YYYY-MM-DDTHH:MM" (owner's time zone). Empty desde = now,
    empty hasta = 7 days after desde. A date-only hasta includes that whole day.
    account: "all" or one label from list_accounts. Each event carries its account, id and
    calendar_id (needed to move or delete it), start/end, guests and link."""
    if not g.connected_accounts("calendar"):
        return {"count": 0, "events": [], "errors": [g.NOT_CONNECTED]}
    start, end = g.window(desde, hasta)
    accs = None if account == "all" else [account]
    events, errors = g.fetch_events(start, end, accs)
    return {"count": len(events), "events": events, "errors": errors}


@mcp.tool()
def find_free_slots(desde: str, hasta: str, minutos: int = 60, hora_desde: int = 8, hora_hasta: int = 18) -> dict:
    """Free gaps of at least `minutos` across ALL calendars, inside working hours (owner's time
    zone, default 08-18). desde/hasta as in list_events. Use before proposing a time."""
    if not g.connected_accounts("calendar"):
        return {"slots": [], "errors": [g.NOT_CONNECTED]}
    start, end = g.window(desde, hasta)
    events, errors = g.fetch_events(start, end)
    return {"slots": g.free_slots(events, start, end, minutos, hora_desde, hora_hasta), "errors": errors}


@mcp.tool()
def create_event(account: str, summary: str, start: str, end: str = "", location: str = "",
                 description: str = "", attendees: list[str] | None = None,
                 reminders_minutes: list[int] | None = None, confirmed: bool = False) -> dict:
    """Create an event in the PRIMARY calendar of `account` (a label from list_accounts).

    start / end: "YYYY-MM-DDTHH:MM" (owner's time zone) or "YYYY-MM-DD" for all-day. end empty =
    1 hour after start (or the same single day). Google popup reminders default to 30 and 10
    minutes before; pass reminders_minutes to change them.
    attendees: emails to invite. Inviting EMAILS those people, so it needs confirmed=true,
    and you may set that only after the owner explicitly said yes in this chat."""
    attendees = [a.strip() for a in (attendees or []) if a.strip()]
    if attendees and not confirmed:
        return {"ok": False, "error": "Inviting guests emails them. Ask the owner, then call again with confirmed=true."}
    try:
        svc = _svc(account)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    all_day, s = g.parse_when(start)
    if not end:
        end = (s + timedelta(days=1)).isoformat() if all_day else (s + timedelta(hours=1)).isoformat()
    body = {"summary": summary, "start": g.to_event_time(start), "end": g.to_event_time(end)}
    if location:
        body["location"] = location
    if description:
        body["description"] = description
    if attendees:
        body["attendees"] = [{"email": a} for a in attendees]
    body["reminders"] = {"useDefault": False, "overrides": (
        [{"method": "popup", "minutes": m} for m in reminders_minutes]
        if reminders_minutes is not None else g.DEFAULT_REMINDERS)}
    ev = svc.events().insert(
        calendarId="primary", body=body, sendUpdates="all" if attendees else "none").execute()
    return {"ok": True, "id": ev["id"], "account": account, "link": ev.get("htmlLink"),
            "start": ev["start"], "end": ev["end"]}


@mcp.tool()
def update_event(account: str, event_id: str, calendar_id: str = "primary", summary: str = "", start: str = "", end: str = "",
                 location: str = "", description: str = "", add_attendees: list[str] | None = None,
                 confirmed: bool = False) -> dict:
    """Change or MOVE an event (only the fields you pass are changed). Get account, event_id
    and calendar_id from list_events. To move: pass the new start and end.
    If the event has guests, or you add some (add_attendees), they get an email, so it needs
    confirmed=true, which you may set only after the owner explicitly said yes in this chat."""
    try:
        svc = _svc(account)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    cal = calendar_id
    cur = svc.events().get(calendarId=cal, eventId=event_id).execute()
    guests = [a for a in cur.get("attendees", []) if not a.get("self")]
    add = [a.strip() for a in (add_attendees or []) if a.strip()]
    if (guests or add) and not confirmed:
        return {"ok": False, "error": "This event has/gets guests and the change emails them. Ask the owner, "
                                      "then call again with confirmed=true.", "guests": [a["email"] for a in guests] + add}
    patch = {}
    if summary:
        patch["summary"] = summary
    if location:
        patch["location"] = location
    if description:
        patch["description"] = description
    if start:
        patch["start"] = g.to_event_time(start)
        if not end:  # keep the duration when only the start moves
            old_s = cur["start"].get("dateTime") or cur["start"].get("date")
            old_e = cur["end"].get("dateTime") or cur["end"].get("date")
            _, a = g.parse_when(old_s)
            _, b = g.parse_when(old_e)
            _, new_s = g.parse_when(start)
            patch["end"] = g.to_event_time((new_s + (b - a)).isoformat())
    if end:
        patch["end"] = g.to_event_time(end)
    if add:
        patch["attendees"] = cur.get("attendees", []) + [{"email": a} for a in add]
    if not patch:
        return {"ok": False, "error": "nothing to change"}
    ev = svc.events().patch(calendarId=cal, eventId=event_id, body=patch,
                            sendUpdates="all" if (guests or add) else "none").execute()
    return {"ok": True, "id": ev["id"], "summary": ev.get("summary"), "start": ev["start"],
            "end": ev["end"], "link": ev.get("htmlLink")}


@mcp.tool()
def delete_event(account: str, event_id: str, calendar_id: str = "primary", confirmed: bool = False) -> dict:
    """Delete an event (account, event_id and calendar_id come from list_events). Refuses unless
    confirmed=true; set it only after the owner explicitly said yes in this chat for THIS event
    (say its title and time when you ask). Guests are notified."""
    try:
        svc = _svc(account)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    cur = svc.events().get(calendarId=calendar_id, eventId=event_id).execute()
    info = {"summary": cur.get("summary"), "start": cur["start"], "account": account}
    if not confirmed:
        return {"ok": False, "error": "Deleting needs the owner's explicit yes. Ask, then call again "
                                      "with confirmed=true.", "event": info}
    svc.events().delete(calendarId=calendar_id, eventId=event_id, sendUpdates="all").execute()
    return {"ok": True, "deleted": info}


if __name__ == "__main__":
    mcp.run()
