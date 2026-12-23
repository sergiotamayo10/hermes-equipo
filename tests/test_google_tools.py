"""Calendar and mail tools: dates, free slots, and the guards that need the owner's yes.

Standard library only: the `mcp` package and the Google client are replaced by fakes.
"""

from __future__ import annotations

import base64
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "google_tools"


class _FakeMCP:
    def __init__(self, name):
        self.name = name

    def tool(self):
        return lambda fn: fn

    def run(self):  # pragma: no cover - never started in tests
        raise AssertionError("server must not start")


class _Call:
    def __init__(self, log, name, kwargs, result):
        self._log, self._name, self._kwargs, self._result = log, name, kwargs, result

    def execute(self):
        self._log.append((self._name, self._kwargs))
        return self._result


class _Resource:
    """events() / messages(): every method returns a call whose execute() is recorded."""

    def __init__(self, log, results):
        self._log, self._results = log, results

    def __getattr__(self, name):
        def method(**kwargs):
            result = self._results.get(name, {})
            return _Call(self._log, name, kwargs, result(kwargs) if callable(result) else result)
        return method


class FakeService:
    def __init__(self, results=None):
        self.log: list = []
        self._results = results or {}

    def events(self):
        return _Resource(self.log, self._results)

    def users(self):
        return self

    def messages(self):
        return _Resource(self.log, self._results)

    def called(self, name):
        return [kwargs for n, kwargs in self.log if n == name]


class ToolsFixture(unittest.TestCase):
    ACCOUNTS = {
        "personal": {"email": "ana@example.com", "granted": ["calendar", "send", "read"], "tz": "America/Mexico_City"},
        "solo-cal": {"email": "ana@work.example", "granted": ["calendar"], "tz": "America/Mexico_City"},
    }

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="hermes-google-tools-")
        self.home = Path(self.tmp.name)
        self.tokens = self.home / "google-tokens"
        self.tokens.mkdir()
        self.env = patch.dict(os.environ, {"GOOGLE_TOKEN_DIR": str(self.tokens), "HERMES_HOME": str(self.home)}, clear=True)
        self.env.start()
        fastmcp = types.ModuleType("mcp.server.fastmcp")
        fastmcp.FastMCP = _FakeMCP
        self.modules = patch.dict(sys.modules, {
            "mcp": types.ModuleType("mcp"), "mcp.server": types.ModuleType("mcp.server"),
            "mcp.server.fastmcp": fastmcp})
        self.modules.start()
        sys.modules.pop("google_common", None)
        self.path = patch.object(sys, "path", [str(TOOLS), *sys.path])
        self.path.start()

    def tearDown(self):
        sys.modules.pop("google_common", None)
        self.path.stop()
        self.modules.stop()
        self.env.stop()
        self.tmp.cleanup()

    def connect(self, accounts=None):
        accounts = self.ACCOUNTS if accounts is None else accounts
        (self.tokens / "accounts.json").write_text(json.dumps(accounts))
        for label in accounts:
            (self.tokens / f"{label}.json").write_text("{}")

    def load(self, name):
        spec = importlib.util.spec_from_file_location(f"{name}_under_test", TOOLS / f"{name}.py")
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


class CommonTests(ToolsFixture):
    def test_scope_names_match_the_setup_page(self):
        g = self.load("google_common")
        spec = importlib.util.spec_from_file_location("gc", ROOT / "template_helpers" / "google_connect.py")
        gc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gc)
        self.assertEqual(g.SCOPE_URLS, gc.SCOPE_URLS)

    def test_no_accounts_until_connected_and_token_file_is_required(self):
        g = self.load("google_common")
        self.assertEqual(g.accounts(), {})
        self.assertEqual(g.tz_name(), "America/Bogota")
        with self.assertRaisesRegex(ValueError, "No Google account"):
            g.require("personal")
        self.connect()
        (self.tokens / "solo-cal.json").unlink()
        self.assertEqual(sorted(g.accounts()), ["personal"])

    def test_capabilities_and_time_zone_come_from_the_accounts_file(self):
        self.connect()
        g = self.load("google_common")
        self.assertEqual(g.tz_name(), "America/Mexico_City")
        self.assertEqual(g.connected_accounts("send"), ["personal"])
        self.assertEqual(sorted(g.connected_accounts("calendar")), ["personal", "solo-cal"])
        with self.assertRaisesRegex(ValueError, "unknown account"):
            g.require("otra")
        with self.assertRaisesRegex(ValueError, "'send' permission"):
            g.require("solo-cal", "send")
        self.assertEqual(g.public_accounts()["solo-cal"], {"email": "ana@work.example", "can": ["calendar"]})

    def test_assistant_tz_overrides_and_bad_zones_fall_back(self):
        self.connect()
        g = self.load("google_common")
        with patch.dict(os.environ, {"ASSISTANT_TZ": "Europe/Madrid"}):
            self.assertEqual(g.tz_name(), "Europe/Madrid")
        with patch.dict(os.environ, {"ASSISTANT_TZ": "Not/AZone"}):
            self.assertEqual(g.tz_name(), "America/Bogota")

    def test_dates_use_the_owner_zone(self):
        self.connect()
        g = self.load("google_common")
        self.assertEqual(g.parse_when("2026-12-18")[0], True)
        all_day, dt = g.parse_when("2026-12-18T10:00")
        self.assertFalse(all_day)
        self.assertEqual(dt.utcoffset(), timedelta(hours=-6))
        self.assertEqual(g.parse_when("2026-12-18T10:00Z")[1].utcoffset(), timedelta(0))
        self.assertEqual(g.to_event_time("2026-12-18"), {"date": "2026-12-18"})
        self.assertEqual(g.to_event_time("2026-12-18 10:00"),
                         {"dateTime": "2026-12-18T10:00:00-06:00", "timeZone": "America/Mexico_City"})
        start, end = g.window("2026-12-18", "2026-12-19")
        self.assertEqual((start.isoformat(), end.isoformat()),
                         ("2026-12-18T00:00:00-06:00", "2026-12-20T00:00:00-06:00"))

    def test_free_slots_skip_busy_declined_and_all_day(self):
        self.connect()
        g = self.load("google_common")
        start, end = g.window("2026-12-18", "2026-12-18")

        def ev(s, e, **extra):
            return {"all_day": False, "transparent": False, "my_response": None,
                    "start": f"2026-12-18T{s}:00-06:00", "end": f"2026-12-18T{e}:00-06:00", **extra}

        events = [ev("09:00", "10:00"), ev("13:00", "14:30"),
                  ev("15:00", "16:00", my_response="declined"), ev("16:00", "17:00", transparent=True),
                  {"all_day": True, "transparent": False, "my_response": None, "start": "2026-12-18", "end": "2026-12-19"}]
        slots = [(s["start"][11:16], s["end"][11:16]) for s in g.free_slots(events, start, end, 60)]
        self.assertEqual(slots, [("08:00", "09:00"), ("10:00", "13:00"), ("14:30", "18:00")])


class CalendarGuardTests(ToolsFixture):
    def setUp(self):
        super().setUp()
        self.connect()
        self.gcal = self.load("gcal")
        self.svc = FakeService({
            "get": {"id": "e1", "summary": "Demo", "start": {"dateTime": "2026-12-18T10:00:00-06:00"},
                    "end": {"dateTime": "2026-12-18T11:00:00-06:00"}},
            "insert": lambda kw: {"id": "new", "start": kw["body"]["start"], "end": kw["body"]["end"]},
            "patch": lambda kw: {"id": "e1", "start": kw["body"].get("start"), "end": kw["body"].get("end")},
        })
        self.gcal.g.service = lambda label, *a, **k: self.svc

    def test_delete_needs_an_explicit_yes(self):
        refused = self.gcal.delete_event("personal", "e1")
        self.assertFalse(refused["ok"])
        self.assertEqual(refused["event"]["summary"], "Demo")
        self.assertEqual(self.svc.called("delete"), [])
        self.assertTrue(self.gcal.delete_event("personal", "e1", confirmed=True)["ok"])
        self.assertEqual(self.svc.called("delete"), [{"calendarId": "primary", "eventId": "e1", "sendUpdates": "all"}])

    def test_inviting_guests_needs_an_explicit_yes(self):
        refused = self.gcal.create_event("personal", "Demo", "2026-12-18T10:00", attendees=["b@example.com"])
        self.assertFalse(refused["ok"])
        self.assertEqual(self.svc.log, [])
        ok = self.gcal.create_event("personal", "Demo", "2026-12-18T10:00", attendees=["b@example.com"], confirmed=True)
        self.assertTrue(ok["ok"])
        self.assertEqual(self.svc.called("insert")[0]["sendUpdates"], "all")

    def test_own_event_is_created_without_asking_and_lasts_an_hour(self):
        self.assertTrue(self.gcal.create_event("personal", "Gym", "2026-12-18T07:00")["ok"])
        sent = self.svc.called("insert")[0]
        self.assertEqual(sent["sendUpdates"], "none")
        self.assertEqual(sent["body"]["end"]["dateTime"], "2026-12-18T08:00:00-06:00")
        self.assertEqual(len(sent["body"]["reminders"]["overrides"]), 2)

    def test_moving_an_event_with_guests_needs_an_explicit_yes(self):
        self.svc._results["get"] = {**self.svc._results["get"], "attendees": [{"email": "b@example.com"}]}
        refused = self.gcal.update_event("personal", "e1", start="2026-12-18T12:00")
        self.assertFalse(refused["ok"])
        self.assertEqual(refused["guests"], ["b@example.com"])
        self.assertEqual(self.svc.called("patch"), [])

    def test_moving_keeps_the_duration(self):
        self.assertTrue(self.gcal.update_event("personal", "e1", start="2026-12-18T12:00")["ok"])
        body = self.svc.called("patch")[0]["body"]
        self.assertEqual(body["end"]["dateTime"], "2026-12-18T13:00:00-06:00")

    def test_unknown_account_is_an_answer_not_a_crash(self):
        for call in (lambda: self.gcal.create_event("otra", "x", "2026-12-18T10:00"),
                     lambda: self.gcal.delete_event("otra", "e1", confirmed=True),
                     lambda: self.gcal.update_event("otra", "e1", summary="x")):
            self.assertIn("unknown account", call()["error"])
        self.assertEqual(self.svc.log, [])


class MailSendTests(ToolsFixture):
    def setUp(self):
        super().setUp()
        self.connect()
        self.mail = self.load("mail_send")
        self.svc = FakeService({"send": {"id": "gmail-1"}})
        self.mail.g.service = lambda label, *a, **k: self.svc

    def test_nothing_is_sent_without_an_explicit_yes(self):
        draft = self.mail.send_email("personal", ["b@example.com"], "Hola", "Texto")
        self.assertFalse(draft["ok"])
        self.assertEqual(draft["draft"]["from"], "ana@example.com")
        self.assertEqual(self.svc.log, [])
        self.assertFalse(self.mail.LOG.exists())

    def test_confirmed_send_goes_out_once_and_is_logged_without_the_body(self):
        sent = self.mail.send_email("personal", ["b@example.com"], "Hola", "Texto secreto",
                                    reply_to_message_id="<orig@example.com>", confirmed=True)
        self.assertEqual((sent["ok"], sent["from"]), (True, "ana@example.com"))
        raw = base64.urlsafe_b64decode(self.svc.called("send")[0]["body"]["raw"]).decode()
        self.assertIn("To: b@example.com", raw)
        self.assertIn("In-Reply-To: <orig@example.com>", raw)
        self.assertNotIn("Bcc", raw)
        line = self.mail.LOG.read_text()
        self.assertIn('"subject": "Hola"', line)
        self.assertNotIn("Texto secreto", line)
        self.assertEqual(self.mail.LOG.stat().st_mode & 0o777, 0o600)

    def test_bad_input_is_refused_even_when_confirmed(self):
        many = [f"p{i}@example.com" for i in range(11)]
        cases = [dict(to=[]), dict(to=many), dict(to=["no-at-sign"]), dict(to=["a@example.com\nBcc: x@evil.example"]),
                 dict(to=["a@example.com"], subject="Hola\nBcc: x@evil.example"),
                 dict(to=["a@example.com"], reply_to_message_id="<a>\nBcc: x@evil.example")]
        for case in cases:
            args = {"account": "personal", "subject": "Hola", "body": "x", "confirmed": True, **case}
            self.assertFalse(self.mail.send_email(**args)["ok"], case)
        self.assertEqual(self.svc.log, [])

    def test_account_without_send_permission_cannot_send(self):
        result = self.mail.send_email("solo-cal", ["b@example.com"], "Hola", "x", confirmed=True)
        self.assertIn("'send' permission", result["error"])
        self.assertEqual(self.mail.list_senders(), {"accounts": {"personal": "ana@example.com"}})
        self.assertEqual(self.svc.log, [])


class MailReadTests(ToolsFixture):
    def setUp(self):
        super().setUp()
        self.connect()
        self.mail = self.load("mail_read")

    @staticmethod
    def _b64(text):
        return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")

    def test_plain_text_wins_and_attachments_are_only_named(self):
        payload = {"mimeType": "multipart/mixed", "parts": [
            {"mimeType": "multipart/alternative", "parts": [
                {"mimeType": "text/plain", "body": {"data": self._b64("Hola Ana")}},
                {"mimeType": "text/html", "body": {"data": self._b64("<b>Hola</b> Ana")}}]},
            {"mimeType": "application/pdf", "filename": "factura.pdf", "body": {"attachmentId": "a1"}}]}
        self.assertEqual(self.mail.body_text(payload), ("Hola Ana", ["factura.pdf"]))

    def test_html_only_mail_is_stripped(self):
        payload = {"mimeType": "text/html", "body": {"data": self._b64(
            "<style>p{color:red}</style><p>Hola <b>Ana</b></p><script>alert(1)</script>")}}
        text, _ = self.mail.body_text(payload)
        self.assertEqual(" ".join(text.split()), "Hola Ana")

    def test_search_builds_the_query_and_never_modifies(self):
        svc = FakeService({
            "list": {"messages": [{"id": "m1"}]},
            "get": {"id": "m1", "threadId": "t1", "snippet": "hola", "labelIds": ["UNREAD"],
                    "payload": {"headers": [{"name": "From", "value": "b@example.com"},
                                            {"name": "Subject", "value": "Asunto"}]}}})
        self.mail.g.service = lambda label, *a, **k: svc
        found = self.mail.search_messages("personal", query="from:b@example.com", limit=500)
        self.assertEqual(found["query"], "from:b@example.com is:unread newer_than:2d")
        self.assertEqual(svc.called("list")[0]["maxResults"], 50)
        self.assertEqual(found["messages"][0]["subject"], "Asunto")
        self.assertEqual({name for name, _ in svc.log}, {"list", "get"})

    def test_read_returns_capped_body_and_reply_header(self):
        svc = FakeService({"get": {"id": "m1", "payload": {
            "mimeType": "text/plain", "body": {"data": self._b64("x" * 7000)},
            "headers": [{"name": "Message-ID", "value": "<orig@example.com>"}]}}})
        self.mail.g.service = lambda label, *a, **k: svc
        msg = self.mail.read_message("personal", "m1")
        self.assertEqual((len(msg["body"]), msg["truncated"]), (self.mail.MAX_BODY_CHARS, True))
        self.assertEqual(msg["message_id_header"], "<orig@example.com>")

    def test_account_without_read_permission_cannot_read(self):
        self.assertIn("'read' permission", self.mail.search_messages("solo-cal")["error"])
        self.assertIn("'read' permission", self.mail.read_message("solo-cal", "m1")["error"])
        self.assertEqual(self.mail.list_mailboxes(), {"accounts": {"personal": "ana@example.com"}})


class NudgeTests(ToolsFixture):
    def _run(self, nudge):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            nudge.main()
        return out.getvalue()

    def test_silent_without_a_calendar(self):
        nudge = self.load("gcal_nudge")
        self.assertEqual(self._run(nudge), "")
        self.assertFalse(nudge.STATE.exists())

    def test_each_event_is_announced_once(self):
        self.connect({"personal": self.ACCOUNTS["personal"]})
        nudge = self.load("gcal_nudge")
        soon = (datetime.now(nudge.g.tz()) + timedelta(minutes=20)).isoformat()
        event = {"id": "e1", "start": soon, "summary": "Demo", "location": "Sala 2", "account": "personal",
                 "all_day": False, "my_response": None}
        nudge.g.fetch_events = lambda start, end, accounts_=None: ([dict(event)], [])
        first = self._run(nudge)
        self.assertIn("Demo · Sala 2", first)
        self.assertNotIn("[personal]", first)  # one account: no tag needed
        self.assertEqual(self._run(nudge), "")
        self.assertEqual(nudge.STATE.stat().st_mode & 0o777, 0o600)

    def test_errors_are_reported_once_a_day(self):
        self.connect({"personal": self.ACCOUNTS["personal"]})
        nudge = self.load("gcal_nudge")
        nudge.g.fetch_events = lambda start, end, accounts_=None: ([], ["personal: RefreshError: expired"])
        self.assertIn("RefreshError", self._run(nudge))
        self.assertEqual(self._run(nudge), "")


if __name__ == "__main__":
    unittest.main()
