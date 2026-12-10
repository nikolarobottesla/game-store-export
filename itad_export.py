#!/usr/bin/env python3
"""Export your IsThereAnyDeal collection + waitlist to JSON files.

Runs entirely on your machine. Uses OAuth 2.0 authorization code + PKCE
against your own registered ITAD app.

Setup (one time):
  1. At https://isthereanydeal.com/apps/my/ open your app and set the
     redirect URI to:  http://localhost:8765/callback
  2. Put your credentials in the environment (or a .env file beside this
     script):
        ITAD_CLIENT_ID=...
        ITAD_CLIENT_SECRET=...
     The secret is only sent to isthereanydeal.com during token exchange.

Usage:
  python3 itad_export.py            # authorize if needed, then export
  python3 itad_export.py --reauth   # force a fresh authorization

Output: collection.json, waitlist.json (and copies.json) in the current
directory. Tokens are cached in .itad_tokens.json (chmod 600) so later
runs skip the browser step until the refresh token expires.

Requires only the Python 3 standard library.
"""

import base64
import hashlib
import json
import os
import secrets
import sys
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

AUTHORIZE_URL = "https://isthereanydeal.com/oauth/authorize/"
TOKEN_URL = "https://isthereanydeal.com/oauth/token/"
API_BASE = "https://api.isthereanydeal.com"
REDIRECT_URI = "http://localhost:8765/callback"
SCOPES = "user_info coll_read wait_read"
TOKEN_FILE = Path(".itad_tokens.json")


def load_env():
    env_file = Path(__file__).with_name(".env")
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())
    client_id = os.environ.get("ITAD_CLIENT_ID")
    client_secret = os.environ.get("ITAD_CLIENT_SECRET")
    if not client_id or not client_secret:
        sys.exit("Set ITAD_CLIENT_ID and ITAD_CLIENT_SECRET (env or .env beside the script).")
    return client_id, client_secret


def post_form(url, fields):
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    req.add_header("User-Agent", "itad-export/1.0")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"POST {url} failed: HTTP {e.code} {e.read()[:300]!r}")


def authorize(client_id, client_secret):
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    url = AUTHORIZE_URL + "?" + urllib.parse.urlencode(params)

    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            result.update({k: v[0] for k, v in query.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Done - you can close this tab.</h1>")

        def log_message(self, *args):
            pass

    server = HTTPServer(("localhost", 8765), Handler)
    print("Opening browser to authorize... if it doesn't open, visit:\n" + url)
    webbrowser.open(url)
    server.handle_request()
    server.server_close()

    if result.get("state") != state:
        sys.exit("State mismatch - aborting.")
    if "code" not in result:
        sys.exit(f"No authorization code received: {result}")

    tokens = post_form(TOKEN_URL, {
        "grant_type": "authorization_code",
        "code": result["code"],
        "redirect_uri": REDIRECT_URI,
        "client_id": client_id,
        "client_secret": client_secret,
        "code_verifier": verifier,
    })
    save_tokens(tokens)
    return tokens


def save_tokens(tokens):
    TOKEN_FILE.write_text(json.dumps(tokens))
    TOKEN_FILE.chmod(0o600)


def refresh(client_id, client_secret, tokens):
    if "refresh_token" not in tokens:
        return None
    try:
        new = post_form(TOKEN_URL, {
            "grant_type": "refresh_token",
            "refresh_token": tokens["refresh_token"],
            "client_id": client_id,
            "client_secret": client_secret,
        })
    except SystemExit:
        return None
    save_tokens(new)
    return new


def get_tokens(client_id, client_secret, force_reauth):
    if not force_reauth and TOKEN_FILE.exists():
        tokens = json.loads(TOKEN_FILE.read_text())
        refreshed = refresh(client_id, client_secret, tokens)
        if refreshed:
            return refreshed
        print("Cached token could not be refreshed; re-authorizing.")
    return authorize(client_id, client_secret)


def api_get(path, access_token):
    req = urllib.request.Request(API_BASE + path)
    req.add_header("Authorization", f"Bearer {access_token}")
    req.add_header("User-Agent", "itad-export/1.0")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"GET {path} failed: HTTP {e.code} {e.read()[:300]!r}")


def main():
    client_id, client_secret = load_env()
    tokens = get_tokens(client_id, client_secret, "--reauth" in sys.argv)
    access = tokens["access_token"]

    for name, path in [
        ("collection", "/collection/games/v1"),
        ("copies", "/collection/copies/v1"),
        ("waitlist", "/waitlist/games/v1"),
    ]:
        data = api_get(path, access)
        out = Path(f"{name}.json")
        out.write_text(json.dumps(data, indent=2))
        count = len(data) if isinstance(data, list) else "?"
        print(f"{out}: {count} entries")


if __name__ == "__main__":
    main()
