"""Google sign-in from the setup page: client validation, pending state, saved tokens.

Standard library only: the Google libraries are replaced by fakes, so this runs anywhere.
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CLIENT = json.dumps({"installed": {
    "client_id": "id.apps.googleusercontent.com", "client_secret": "s3cret",
    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
    "token_uri": "https://oauth2.googleapis.com/token",
    "redirect_uris": ["http://localhost"],
}})


def _load():
    spec = importlib.util.spec_from_file_location(
        "google_connect_under_test", ROOT / "template_helpers" / "google_connect.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeCreds:
    def __init__(self, scopes, refresh_token="refresh-1"):
        self.refresh_token = refresh_token
        self.granted_scopes = scopes

    def to_json(self):
        return json.dumps({"token": "access-1", "refresh_token": self.refresh_token,
                           "client_id": "id", "client_secret": "s3cret",
                           "scopes": ["requested-but-maybe-not-granted"]})


class FakeFlow:
    """Stands in for google_auth_oauthlib's Flow; records what it was built and called with."""
    built: list = []

    def __init__(self, config, verifier, *, scopes, refresh_token="refresh-1", fail=False):
        self.config, self.verifier_in = config, verifier
        self.code_verifier = verifier or "verifier-1"
        self._scopes, self._refresh, self._fail = scopes, refresh_token, fail
        self.codes: list[str] = []
        self.credentials = None
        FakeFlow.built.append(self)

    def authorization_url(self, **kwargs):
        self.url_kwargs = kwargs
        return "https://accounts.google.com/o/oauth2/auth?client_id=id&state=state-1", "state-1"

    def fetch_token(self, code):
        self.codes.append(code)
        if self._fail:
            raise RuntimeError("invalid_grant")
        self.credentials = FakeCreds(self._scopes, self._refresh)


class GoogleConnectTests(unittest.TestCase):
    def setUp(self):
        self.gc = _load()
        self.tmp = tempfile.TemporaryDirectory(prefix="hermes-google-")
        self.home = Path(self.tmp.name)
        self.folder = self.home / "google-tokens"
        self.all = list(self.gc.SCOPE_URLS.values())
        FakeFlow.built = []

    def tearDown(self):
        self.tmp.cleanup()

    def _factory(self, scopes=None, **kwargs):
        scopes = self.all if scopes is None else scopes
        return lambda config, verifier: FakeFlow(config, verifier, scopes=scopes, **kwargs)

    def _identify(self, email="ana@example.com", zone="America/Mexico_City"):
        return lambda creds, granted: (email, zone)

    def _start(self, label="personal"):
        self.gc.save_client(self.home, CLIENT)
        return self.gc.start(self.home, label, env={}, flow_factory=self._factory())

    def _finish(self, pasted="http://localhost:8765/?state=state-1&code=code-1&scope=x", **kwargs):
        kwargs.setdefault("flow_factory", self._factory())
        kwargs.setdefault("identify", self._identify())
        return self.gc.finish(self.home, pasted, env={}, **kwargs)

    # ── client JSON ──────────────────────────────────────────────────────────
    def test_client_must_be_a_desktop_google_client(self):
        for bad in ("", "not json", "[]", json.dumps({"installed": {"client_id": "x"}})):
            with self.assertRaises(self.gc.ConnectError):
                self.gc.parse_client(bad)
        with self.assertRaisesRegex(self.gc.ConnectError, "Web"):
            self.gc.parse_client(json.dumps({"web": {"client_id": "x"}}))
        evil = json.loads(CLIENT)
        evil["installed"]["token_uri"] = "https://evil.example/token"
        with self.assertRaisesRegex(self.gc.ConnectError, "Google"):
            self.gc.parse_client(json.dumps(evil))
        self.assertIn("installed", self.gc.parse_client(CLIENT))

    def test_saved_client_is_private_and_the_folder_too(self):
        self.gc.save_client(self.home, CLIENT)
        self.assertEqual((self.folder / "client_secret.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.folder.stat().st_mode & 0o777, 0o700)

    def test_client_can_come_from_the_environment(self):
        self.assertIsNone(self.gc.client_config(self.home, {}))
        self.assertIsNotNone(self.gc.client_config(self.home, {"GOOGLE_OAUTH_CLIENT_JSON": CLIENT}))
        self.assertIsNone(self.gc.client_config(self.home, {"GOOGLE_OAUTH_CLIENT_JSON": "broken"}))

    # ── start ────────────────────────────────────────────────────────────────
    def test_start_needs_a_client_and_a_sane_label(self):
        with self.assertRaisesRegex(self.gc.ConnectError, "código de conexión"):
            self.gc.start(self.home, "personal", env={}, flow_factory=self._factory())
        self.gc.save_client(self.home, CLIENT)
        for bad in ("", "Mi Cuenta", "../x", "a" * 21, "accounts", "pending", "client_secret"):
            with self.assertRaises(self.gc.ConnectError, msg=bad):
                self.gc.start(self.home, bad, env={}, flow_factory=self._factory())

    def test_start_returns_the_google_url_and_stores_private_pending_state(self):
        url = self._start("Trabajo")  # normalised to lower case
        self.assertTrue(url.startswith("https://accounts.google.com/"))
        pending = json.loads((self.folder / "pending.json").read_text())
        self.assertEqual((pending["label"], pending["state"], pending["verifier"]), ("trabajo", "state-1", "verifier-1"))
        self.assertEqual((self.folder / "pending.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(FakeFlow.built[0].url_kwargs, {"access_type": "offline", "prompt": "consent"})

    # ── finish ───────────────────────────────────────────────────────────────
    def test_finish_saves_token_and_account(self):
        self._start()
        entry = self._finish()
        self.assertEqual(entry, {"label": "personal", "email": "ana@example.com",
                                 "granted": ["calendar", "send", "read"], "tz": "America/Mexico_City"})
        token_file = self.folder / "personal.json"
        self.assertEqual(token_file.stat().st_mode & 0o777, 0o600)
        token = json.loads(token_file.read_text())
        self.assertEqual(token["refresh_token"], "refresh-1")
        self.assertEqual(token["scopes"], self.all)
        self.assertEqual(self.gc.load_accounts(self.home)["personal"]["email"], "ana@example.com")
        self.assertEqual((self.folder / "accounts.json").stat().st_mode & 0o777, 0o600)
        self.assertFalse((self.folder / "pending.json").exists())
        finishing = FakeFlow.built[-1]
        self.assertEqual((finishing.verifier_in, finishing.codes), ("verifier-1", ["code-1"]))

    def test_partial_consent_keeps_only_what_was_granted(self):
        self._start()
        only_calendar = [self.gc.SCOPE_URLS["calendar"]]
        entry = self._finish(flow_factory=self._factory(only_calendar))
        self.assertEqual(entry["granted"], ["calendar"])
        self.assertEqual(json.loads((self.folder / "personal.json").read_text())["scopes"], only_calendar)

    def test_granted_scopes_may_arrive_as_one_string(self):
        self._start()
        entry = self._finish(flow_factory=self._factory(" ".join(self.all)))
        self.assertEqual(entry["granted"], ["calendar", "send", "read"])

    def test_wrong_state_saves_nothing_and_keeps_the_attempt(self):
        self._start()
        with self.assertRaisesRegex(self.gc.ConnectError, "intento anterior"):
            self._finish("http://localhost:8765/?state=old&code=code-1")
        self.assertFalse((self.folder / "personal.json").exists())
        self.assertTrue((self.folder / "pending.json").exists())
        self.assertEqual(self._finish()["email"], "ana@example.com")  # the right address still works

    def test_pasting_something_else_is_explained(self):
        self._start()
        for junk in ("", "hola", "https://accounts.google.com/signin", "http://localhost:8765/"):
            with self.assertRaisesRegex(self.gc.ConnectError, "dirección"):
                self._finish(junk)

    def test_denied_consent_clears_the_attempt(self):
        self._start()
        with self.assertRaisesRegex(self.gc.ConnectError, "no dio el permiso"):
            self._finish("http://localhost:8765/?error=access_denied&state=state-1")
        self.assertFalse((self.folder / "pending.json").exists())

    def test_finish_without_or_after_an_expired_start(self):
        with self.assertRaisesRegex(self.gc.ConnectError, "No hay una conexión en curso"):
            self._finish()
        self._start()
        pending = json.loads((self.folder / "pending.json").read_text())
        pending["created"] = time.time() - self.gc.PENDING_TTL - 5
        (self.folder / "pending.json").write_text(json.dumps(pending))
        with self.assertRaisesRegex(self.gc.ConnectError, "venció"):
            self._finish()

    def test_google_rejecting_the_code_or_no_refresh_token_saves_nothing(self):
        self._start()
        with self.assertRaisesRegex(self.gc.ConnectError, "rechazó"):
            self._finish(flow_factory=self._factory(fail=True))
        with self.assertRaisesRegex(self.gc.ConnectError, "permiso duradero"):
            self._finish(flow_factory=self._factory(refresh_token=None))
        with self.assertRaisesRegex(self.gc.ConnectError, "ningún permiso"):
            self._finish(flow_factory=self._factory(scopes=[]))
        self.assertEqual(self.gc.load_accounts(self.home), {})
        self.assertFalse((self.folder / "personal.json").exists())

    def test_identify_failure_is_reported_without_leaking_details(self):
        self._start()

        def boom(creds, granted):
            raise RuntimeError("secret-token-in-message")

        with self.assertRaises(self.gc.ConnectError) as ctx:
            self._finish(identify=boom)
        self.assertNotIn("secret-token-in-message", str(ctx.exception))
        self.assertFalse((self.folder / "personal.json").exists())

    def test_same_address_under_a_second_label_is_refused(self):
        self._start()
        self._finish()
        self.gc.start(self.home, "trabajo", env={}, flow_factory=self._factory())
        with self.assertRaisesRegex(self.gc.ConnectError, "ya está conectada"):
            self._finish()
        self.assertEqual(sorted(self.gc.load_accounts(self.home)), ["personal"])

    def test_reconnecting_the_same_label_replaces_it(self):
        self._start()
        self._finish(flow_factory=self._factory([self.gc.SCOPE_URLS["calendar"]]))
        self.gc.start(self.home, "personal", env={}, flow_factory=self._factory())
        self.assertEqual(self._finish()["granted"], ["calendar", "send", "read"])

    # ── status, disconnect, tool registration ────────────────────────────────
    def test_status_never_contains_secrets(self):
        self.assertEqual(self.gc.status(self.home, {}), {
            "client_configured": False, "accounts": [], "pending_label": "", "redirect": self.gc.REDIRECT})
        self._start()
        self.assertEqual(self.gc.status(self.home, {})["pending_label"], "personal")
        self._finish()
        text = json.dumps(self.gc.status(self.home, {}))
        for secret in ("s3cret", "refresh-1", "access-1", "verifier-1"):
            self.assertNotIn(secret, text)
        self.assertEqual(self.gc.status(self.home, {})["accounts"], [
            {"label": "personal", "email": "ana@example.com", "granted": ["calendar", "send", "read"]}])

    def test_disconnect_removes_token_and_entry(self):
        self._start()
        self._finish()
        self.gc.disconnect(self.home, "personal")
        self.assertFalse((self.folder / "personal.json").exists())
        self.assertEqual(self.gc.load_accounts(self.home), {})
        self.gc.disconnect(self.home, "personal")  # twice is harmless
        with self.assertRaises(self.gc.ConnectError):
            self.gc.disconnect(self.home, "../accounts")

    def test_account_without_its_token_file_does_not_count(self):
        self._start()
        self._finish()
        (self.folder / "personal.json").unlink()
        self.assertEqual(self.gc.load_accounts(self.home), {})

    def test_tools_are_registered_only_after_a_connect(self):
        tools = Path("/app/google_tools")
        self.assertEqual(self.gc.mcp_entries(self.home, "/py", tools), {})
        self._start()
        self._finish()
        entries = self.gc.mcp_entries(self.home, "/py", tools)
        self.assertEqual(sorted(entries), ["gcal", "mail-read", "mail-send"])
        self.assertEqual(entries["gcal"], {
            "command": "/py", "args": ["/app/google_tools/gcal.py"], "enabled": True,
            "env": {"GOOGLE_TOKEN_DIR": str(self.folder), "HERMES_HOME": str(self.home)}})
        for script in self.gc.MCP_SERVERS.values():
            self.assertTrue((ROOT / "google_tools" / script).is_file(), script)


if __name__ == "__main__":
    unittest.main()
