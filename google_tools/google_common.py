"""Shared helpers for the Google tools (calendar, send mail, read mail, event nudge).

Each connected account has one token file on the volume (GOOGLE_TOKEN_DIR, mode 600) and one
entry in accounts.json: label -> {"email", "granted", "tz"}. Both are written by the "Google"
card in /setup (template_helpers/google_connect.py). Tokens never reach the model or the
sandbox: these tools run on the host as stdio MCP servers.

Google libraries are imported lazily so the pure functions can be tested anywhere.
"""
import json
import os
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TOKEN_DIR = Path(os.environ.get("GOOGLE_TOKEN_DIR")
                 or Path(os.environ.get("HERMES_HOME") or "/data/.hermes") / "google-tokens")
ACCOUNTS_FILE = TOKEN_DIR / "accounts.json"
# Capability name -> OAuth scope. Keep in sync with template_helpers/google_connect.py
# (tests/test_google_tools.py checks it).
SCOPE_URLS = {
    "calendar": "https://www.googleapis.com/auth/calendar",
    "send": "https://www.googleapis.com/auth/gmail.send",
    "read": "https://www.googleapis.com/auth/gmail.readonly",
}
DEFAULT_TZ = "America/Bogota"
DEFAULT_REMINDERS = [{"method": "popup", "minutes": 30}, {"method": "popup", "minutes": 10}]
NOT_CONNECTED = "No Google account is connected yet. The owner connects one in the setup page, card \"Google\"."


def accounts() -> dict[str, dict]:
    """label -> {"email", "granted", "tz"} for every connected account (empty when none)."""
    try:
        data = json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items()
            if isinstance(v, dict) and v.get("email") and (TOKEN_DIR / f"{k}.json").exists()}


def public_accounts() -> dict[str, dict]:
    """What a tool may show the model: address and what each account can do."""
    return {k: {"email": v["email"], "can": sorted(v.get("granted") or [])} for k, v in accounts().items()}


def connected_accounts(capability: str = "") -> list[str]:
    return [k for k, v in accounts().items() if not capability or capability in (v.get("granted") or [])]


def email_of(label: str) -> str:
    return require(label)["email"]


def require(label: str, capability: str = "") -> dict:
    """The account entry, or a ValueError the model can act on."""
    accs = accounts()
    if not accs:
        raise ValueError(NOT_CONNECTED)
    if label not in accs:
        raise ValueError(f"unknown account '{label}', use one of {sorted(accs)}")
    if capability and capability not in (accs[label].get("granted") or []):
        raise ValueError(f"account '{label}' was connected without the '{capability}' permission. "
                         "The owner can reconnect it in the setup page and tick every box Google shows.")
    return accs[label]


def tz_name() -> str:
    """ASSISTANT_TZ, else the time zone of the first connected calendar, else Bogotá."""
    name = os.environ.get("ASSISTANT_TZ", "").strip()
    if not name:
        name = next((v.get("tz") for v in accounts().values() if v.get("tz")), "") or DEFAULT_TZ
    try:
        ZoneInfo(name)
    except Exception:
        return DEFAULT_TZ
    return name


def tz() -> ZoneInfo:
    return ZoneInfo(tz_name())


def token_path(label: str) -> Path:
    require(label)
    return TOKEN_DIR / f"{label}.json"


def service(label: str, api: str = "calendar", version: str = "v3"):
    """Authorized Google API client (Calendar v3 by default, or gmail v1) for one account;
    refreshes and re-saves the token. The token file carries only the scopes the owner granted,
    so a refresh never asks for more."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    path = token_path(label)
    creds = Credentials.from_authorized_user_file(str(path))
    if not creds.valid:
        creds.refresh(Request())
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(creds.to_json(), encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(path)
    return build(api, version, credentials=creds, cache_discovery=False)


def parse_when(value: str) -> tuple[bool, datetime | date]:
    """'2026-12-18' -> (True, date) all-day; '2026-12-18T10:00' -> (False, aware datetime).
    A time without a zone is in the owner's time zone; an explicit offset or Z is respected."""
    value = value.strip()
    if "T" not in value and " " not in value:
        return True, date.fromisoformat(value)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00").replace(" ", "T"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz())
    return False, dt


def to_event_time(value: str) -> dict:
    all_day, v = parse_when(value)
    if all_day:
        return {"date": v.isoformat()}
    return {"dateTime": v.isoformat(), "timeZone": tz_name()}


def window(desde: str, hasta: str, default_days: int = 7) -> tuple[datetime, datetime]:
    """Time window in the owner's zone. Empty desde = now; empty hasta = desde + default_days.
    A date-only hasta includes that whole day."""
    zone = tz()
    if desde:
        ad, d = parse_when(desde)
        start = datetime.combine(d, time.min, zone) if ad else d
    else:
        start = datetime.now(zone)
    if hasta:
        ad, h = parse_when(hasta)
        end = datetime.combine(h + timedelta(days=1), time.min, zone) if ad else h
    else:
        end = start + timedelta(days=default_days)
    return start, end


def calendars(svc) -> list[dict]:
    """Calendars worth reading: the ones the user can write to (own + shared-with-edit), selected."""
    out = []
    for c in svc.calendarList().list().execute().get("items", []):
        if c.get("selected", False) and c.get("accessRole") in ("owner", "writer"):
            out.append(c)
    return out


def compact(ev: dict, account: str, cal_name: str, cal_id: str = "primary") -> dict:
    s, e = ev.get("start", {}), ev.get("end", {})
    atts = [a for a in ev.get("attendees", []) if not a.get("self")]
    return {
        "account": account,
        "calendar": cal_name,
        "calendar_id": cal_id,
        "id": ev["id"],
        "summary": ev.get("summary", "(sin título)"),
        "start": s.get("dateTime") or s.get("date"),
        "end": e.get("dateTime") or e.get("date"),
        "all_day": "date" in s,
        "location": ev.get("location", ""),
        "guests": [a.get("email") for a in atts],
        "my_response": next((a.get("responseStatus") for a in ev.get("attendees", []) if a.get("self")), None),
        "transparent": ev.get("transparency") == "transparent",
        "link": ev.get("htmlLink"),
        "_uid": ev.get("iCalUID"),
    }


def fetch_events(start: datetime, end: datetime, accounts_: list[str] | None = None) -> tuple[list[dict], list[str]]:
    """Events of all (or the given) accounts in [start, end), merged, de-duplicated by iCalUID
    (a calendar shared between two of the accounts shows the same event twice), sorted."""
    events, errors, seen = [], [], set()
    for acc in accounts_ or connected_accounts("calendar"):
        try:
            require(acc, "calendar")
            svc = service(acc)
            for cal in calendars(svc):
                token = None
                while True:
                    res = svc.events().list(
                        calendarId=cal["id"], timeMin=start.isoformat(), timeMax=end.isoformat(),
                        singleEvents=True, orderBy="startTime", maxResults=250, pageToken=token,
                    ).execute()
                    for ev in res.get("items", []):
                        if ev.get("status") == "cancelled":
                            continue
                        c = compact(ev, acc, cal.get("summaryOverride") or cal.get("summary", ""), cal["id"])
                        key = (c["_uid"], c["start"])
                        if c["_uid"] and key in seen:
                            continue
                        seen.add(key)
                        events.append(c)
                    token = res.get("nextPageToken")
                    if not token:
                        break
        except Exception as exc:  # one broken account must not hide the others
            errors.append(f"{acc}: {type(exc).__name__}: {str(exc)[:200]}")
    events.sort(key=lambda c: (c["start"] or "", c["summary"]))
    for c in events:
        c.pop("_uid", None)
    return events, errors


def free_slots(events: list[dict], start: datetime, end: datetime, minutes: int,
               hour_from: int = 8, hour_to: int = 18) -> list[dict]:
    """Gaps of at least `minutes` inside [hour_from, hour_to) in the owner's zone, every day of
    the window. Busy = timed, non-transparent events not declined; all-day events do not block."""
    zone = tz()
    busy = []
    for c in events:
        if c["all_day"] or c["transparent"] or c["my_response"] == "declined":
            continue
        busy.append((datetime.fromisoformat(c["start"]).astimezone(zone),
                     datetime.fromisoformat(c["end"]).astimezone(zone)))
    busy.sort()
    slots, day = [], start.astimezone(zone).date()
    last = (end.astimezone(zone) - timedelta(seconds=1)).date()
    while day <= last:
        lo = max(datetime.combine(day, time(hour_from), zone), start)
        hi = min(datetime.combine(day, time(hour_to), zone), end)
        cur = lo
        for b0, b1 in busy:
            if b1 <= cur or b0 >= hi:
                continue
            if b0 - cur >= timedelta(minutes=minutes):
                slots.append({"start": cur.isoformat(), "end": b0.isoformat()})
            cur = max(cur, b1)
        if hi - cur >= timedelta(minutes=minutes):
            slots.append({"start": cur.isoformat(), "end": hi.isoformat()})
        day += timedelta(days=1)
    return slots
