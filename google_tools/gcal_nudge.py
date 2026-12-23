"""Cron script (no agent): prints a chat reminder for events starting within ~35 minutes across
all connected calendars. Prints NOTHING when there is nothing new, so the run is silent and
spends no model tokens. Each event is announced once (state file)."""
import json
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import google_common as g  # noqa: E402

STATE = g.TOKEN_DIR / "nudge-state.json"
AHEAD = timedelta(minutes=35)


def main():
    if not g.connected_accounts("calendar"):
        return
    zone = g.tz()
    now = datetime.now(zone)
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    state.setdefault("sent", {})
    events, errors = g.fetch_events(now, now + AHEAD)
    many = len(g.connected_accounts("calendar")) > 1
    lines = []
    for c in events:
        if c["all_day"] or c["my_response"] == "declined":
            continue
        start = datetime.fromisoformat(c["start"]).astimezone(zone)
        mins = round((start - now).total_seconds() / 60)
        key = f'{c["id"]}@{c["start"]}'
        if mins < 0 or key in state["sent"]:
            continue
        state["sent"][key] = now.isoformat()
        where = f' · {c["location"]}' if c["location"] else ""
        tag = f' [{c["account"]}]' if many else ""
        lines.append(f'⏰ En {max(mins, 1)} min ({start:%H:%M}): {c["summary"]}{where}{tag}')
    today = now.date().isoformat()
    if errors and state.get("err_day") != today:  # warn once a day, not every 5 minutes
        state["err_day"] = today
        lines.append("⚠️ Calendario: " + "; ".join(errors))
    cutoff = (now - timedelta(days=2)).isoformat()
    state["sent"] = {k: v for k, v in state["sent"].items() if v > cutoff}
    STATE.write_text(json.dumps(state), encoding="utf-8")
    os.chmod(STATE, 0o600)
    if lines:
        print("\n".join(lines))


if __name__ == "__main__":
    main()
