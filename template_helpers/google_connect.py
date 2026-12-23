"""Connect the owner's Google accounts from the setup page (calendar, send mail, read mail).

The owner pastes the team's Google "connection code" (a Desktop OAuth client JSON) once, opens
Google's consent page, and pastes back the address of the page that fails to load
(http://localhost:8765/?code=...). Nothing here needs a terminal.

Files, all under $HERMES_HOME/google-tokens (dir 700, files 600):
  client_secret.json   the OAuth client the owner pasted
  pending.json         state + PKCE verifier of the sign-in in progress
  <label>.json         one token per connected account (only the scopes that were granted)
  accounts.json        label -> {"email", "granted", "tz"}; read by google_tools/google_common.py

Google libraries are imported lazily and can be replaced by fakes (flow_factory, identify), so
this module is testable without them.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Capability name -> OAuth scope. Keep in sync with google_tools/google_common.py.
SCOPE_URLS = {
    "calendar": "https://www.googleapis.com/auth/calendar",
    "send": "https://www.googleapis.com/auth/gmail.send",
    "read": "https://www.googleapis.com/auth/gmail.readonly",
}
SCOPES = list(SCOPE_URLS.values())
# Desktop OAuth clients accept any loopback port. Nothing listens here, so the browser shows
# an error page and the owner copies the address, which carries the one-time code.
REDIRECT = "http://localhost:8765"
PENDING_TTL = 900
LABEL_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,19}")
RESERVED_LABELS = {"accounts", "pending", "client_secret", "nudge-state", "all", "start", "finish"}
MCP_SERVERS = {"gcal": "gcal.py", "mail-send": "mail_send.py", "mail-read": "mail_read.py"}


class ConnectError(Exception):
    """A problem the owner can fix; the message is shown in the setup page (Spanish)."""


def token_dir(home: Path) -> Path:
    path = Path(home) / "google-tokens"
    if path.is_symlink():
        raise ConnectError("La carpeta de Google en el servidor no es válida.")
    path.mkdir(parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def _write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _read_json(path: Path):
    try:
        if path.is_symlink():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_accounts(home: Path) -> dict[str, dict]:
    folder = Path(home) / "google-tokens"
    data = _read_json(folder / "accounts.json")
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items()
            if isinstance(v, dict) and v.get("email") and (folder / f"{k}.json").is_file()}


def parse_client(text: str) -> dict:
    """Validate a pasted OAuth client JSON and return it. Only Desktop clients work here."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        raise ConnectError("El código de conexión no es válido. Pégalo completo, desde { hasta }.") from None
    if isinstance(data, dict) and "web" in data and "installed" not in data:
        raise ConnectError("Ese código es de tipo \"Web\". Se necesita uno de tipo \"App de escritorio\".")
    inst = data.get("installed") if isinstance(data, dict) else None
    if not isinstance(inst, dict) or not all(isinstance(inst.get(k), str) and inst.get(k)
                                             for k in ("client_id", "client_secret", "auth_uri", "token_uri")):
        raise ConnectError("El código de conexión no es válido. Pégalo completo, desde { hasta }.")
    for key in ("auth_uri", "token_uri"):
        url = urlparse(inst[key])
        if url.scheme != "https" or not (url.hostname or "").endswith((".google.com", ".googleapis.com")):
            raise ConnectError("El código de conexión no es de Google.")
    return {"installed": inst}


def save_client(home: Path, text: str) -> None:
    config = parse_client(text)
    _write(token_dir(home) / "client_secret.json", json.dumps(config))


def client_config(home: Path, env=None) -> dict | None:
    """The saved client, or the one in GOOGLE_OAUTH_CLIENT_JSON (a Railway variable)."""
    saved = _read_json(Path(home) / "google-tokens" / "client_secret.json")
    if isinstance(saved, dict) and isinstance(saved.get("installed"), dict):
        return saved
    raw = (env if env is not None else os.environ).get("GOOGLE_OAUTH_CLIENT_JSON", "")
    if raw.strip():
        try:
            return parse_client(raw)
        except ConnectError:
            return None
    return None


def _default_flow(config: dict, verifier: str | None):
    # Google lets the owner untick single permissions; accept what was granted.
    os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = "1"
    from google_auth_oauthlib.flow import Flow
    return Flow.from_client_config(config, scopes=SCOPES, redirect_uri=REDIRECT,
                                   code_verifier=verifier, autogenerate_code_verifier=verifier is None)


def _default_identify(creds, granted: list[str]) -> tuple[str, str]:
    """(email, time zone) of the account that just signed in."""
    from googleapiclient.discovery import build
    if "calendar" in granted:
        cal = build("calendar", "v3", credentials=creds, cache_discovery=False).calendars().get(
            calendarId="primary").execute()
        return str(cal.get("id", "")), str(cal.get("timeZone", ""))
    profile = build("gmail", "v1", credentials=creds, cache_discovery=False).users().getProfile(
        userId="me").execute()
    return str(profile.get("emailAddress", "")), ""


def start(home: Path, label: str, *, env=None, flow_factory=None) -> str:
    """Begin a sign-in for `label`; returns the Google URL the owner must open."""
    label = (label or "").strip().lower()
    if not LABEL_RE.fullmatch(label) or label in RESERVED_LABELS:
        raise ConnectError("El nombre de la cuenta debe ser corto, en minúsculas y sin espacios (ej.: personal, trabajo).")
    config = client_config(home, env)
    if config is None:
        raise ConnectError("Primero pega el código de conexión de Google que te enviaron con el regalo.")
    flow = (flow_factory or _default_flow)(config, None)
    url, state = flow.authorization_url(access_type="offline", prompt="consent")
    _write(token_dir(home) / "pending.json", json.dumps(
        {"label": label, "state": state, "verifier": flow.code_verifier, "created": time.time()}))
    return url


def _granted(flow, creds) -> list[str]:
    raw = getattr(creds, "granted_scopes", None)
    if not raw:
        token = getattr(getattr(flow, "oauth2session", None), "token", None) or {}
        raw = token.get("scope") or getattr(creds, "scopes", None) or []
    if isinstance(raw, str):
        raw = raw.split()
    have = set(raw)
    return [name for name, url in SCOPE_URLS.items() if url in have]


def finish(home: Path, pasted: str, *, env=None, flow_factory=None, identify=None) -> dict:
    """Complete the pending sign-in with the address the owner pasted. Returns the new entry."""
    folder = token_dir(home)
    pending_path = folder / "pending.json"
    pending = _read_json(pending_path)
    if not isinstance(pending, dict) or time.time() - float(pending.get("created") or 0) > PENDING_TTL:
        pending_path.unlink(missing_ok=True)
        raise ConnectError("No hay una conexión en curso (o venció). Pulsa «Conectar con Google» de nuevo.")
    pasted = (pasted or "").strip()
    query = parse_qs(urlparse(pasted).query)
    if query.get("error"):
        pending_path.unlink(missing_ok=True)
        raise ConnectError("Google no dio el permiso (se canceló o se negó). Vuelve a intentarlo.")
    code = (query.get("code") or [""])[0]
    if not code:
        raise ConnectError("Esa no es la dirección correcta. Copia TODA la dirección de la página que no cargó "
                           "(empieza por http://localhost:8765/?...).")
    if (query.get("state") or [""])[0] != pending.get("state"):
        raise ConnectError("Esa dirección es de un intento anterior. Usa solo la del último intento.")
    config = client_config(home, env)
    if config is None:
        raise ConnectError("Falta el código de conexión de Google.")
    flow = (flow_factory or _default_flow)(config, pending.get("verifier"))
    try:
        flow.fetch_token(code=code)
    except Exception as exc:
        raise ConnectError(f"Google rechazó el código ({type(exc).__name__}). Pulsa «Conectar con Google» "
                           "y repite los pasos sin demorarte.") from None
    creds = flow.credentials
    if not getattr(creds, "refresh_token", None):
        raise ConnectError("Google no entregó un permiso duradero. Quita la app en "
                           "myaccount.google.com/permissions y conéctala de nuevo.")
    granted = _granted(flow, creds)
    if not granted:
        raise ConnectError("No marcaste ningún permiso. Repite la conexión y marca todas las casillas.")
    try:
        email, zone = (identify or _default_identify)(creds, granted)
    except Exception as exc:
        raise ConnectError(f"La cuenta se autorizó, pero no se pudo leer ({type(exc).__name__}). Revisa que las APIs "
                           "de Calendar y Gmail estén activadas en el proyecto de Google.") from None
    if not email or "@" not in email:
        raise ConnectError("No se pudo saber qué cuenta se conectó. Inténtalo de nuevo.")
    label = pending["label"]
    accounts = load_accounts(home)
    other = next((k for k, v in accounts.items() if v["email"].lower() == email.lower() and k != label), None)
    if other:
        raise ConnectError(f"{email} ya está conectada con el nombre «{other}». Desconéctala primero si quieres cambiarlo.")
    token = json.loads(creds.to_json())
    token["scopes"] = [SCOPE_URLS[name] for name in granted]  # a refresh must not ask for more
    _write(folder / f"{label}.json", json.dumps(token))
    entry = {"email": email, "granted": granted, "tz": zone}
    accounts[label] = entry
    _write(folder / "accounts.json", json.dumps(accounts, indent=1))
    pending_path.unlink(missing_ok=True)
    return {"label": label, **entry}


def disconnect(home: Path, label: str) -> None:
    folder = token_dir(home)
    if not LABEL_RE.fullmatch(label or "") or label in RESERVED_LABELS:
        raise ConnectError("Cuenta desconocida.")
    accounts = load_accounts(home)
    (folder / f"{label}.json").unlink(missing_ok=True)
    if accounts.pop(label, None) is not None or (folder / "accounts.json").exists():
        _write(folder / "accounts.json", json.dumps(accounts, indent=1))


def status(home: Path, env=None) -> dict:
    pending = _read_json(Path(home) / "google-tokens" / "pending.json")
    waiting = isinstance(pending, dict) and time.time() - float(pending.get("created") or 0) <= PENDING_TTL
    return {
        "client_configured": client_config(home, env) is not None,
        "accounts": [{"label": k, "email": v["email"], "granted": v.get("granted") or []}
                     for k, v in sorted(load_accounts(home).items())],
        "pending_label": pending.get("label") if waiting else "",
        "redirect": REDIRECT,
    }


def mcp_entries(home: Path, python: str, mcp_dir: Path) -> dict[str, dict]:
    """config.yaml `mcp_servers` entries for the Google tools; empty until an account is connected."""
    if not load_accounts(home):
        return {}
    env = {"GOOGLE_TOKEN_DIR": str(Path(home) / "google-tokens"), "HERMES_HOME": str(home)}
    return {name: {"command": python, "args": [str(Path(mcp_dir) / script)], "env": dict(env), "enabled": True}
            for name, script in MCP_SERVERS.items()}
