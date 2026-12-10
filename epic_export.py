#!/usr/bin/env python3
"""Export your Epic Games Store library to JSON.

Runs entirely on your machine, using the same unofficial endpoints as the
open-source Legendary CLI / Heroic launcher. Epic has no official public
API for your library, so this may break if Epic changes the endpoints.

Usage:
  python3 epic_export.py            # authorize if needed, then export
  python3 epic_export.py --reauth   # force a fresh authorization

First run: opens Epic's login page in your browser. After signing in,
Epic shows a JSON page containing an "authorizationCode" - copy that code
and paste it into the terminal when prompted. Your password is only ever
entered on epicgames.com.

Output: epic_library.json (simplified: title, namespace, catalogItemId,
appName, sandboxType) and epic_library_raw.json (full API records).
Tokens are cached in .epic_tokens.json (chmod 600) so later runs skip
the browser step until the refresh token expires.

Requires only the Python 3 standard library.
"""

import base64
import json
import sys
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

# Public client credentials of the Epic Games Launcher itself, as used by
# Legendary/Heroic. These identify the launcher app, not you.
CLIENT_ID = "34a02cf8f4414e29b15921876da36f9a"
CLIENT_SECRET = "daafbccc737745039dffe53d94fc76cf"
OAUTH_HOST = "account-public-service-prod03.ol.epicgames.com"
LIBRARY_HOST = "library-service.live.use1a.on.epicgames.com"
CATALOG_HOST = "catalog-public-service-prod06.ol.epicgames.com"
USER_AGENT = "UELauncher/11.0.1-14907503+++Portal+Release-Live Windows/10.0.19041.1.256.64bit"
TOKEN_FILE = Path(".epic_tokens.json")


def request(method, url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("User-Agent", USER_AGENT)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read()[:500]
        raise RuntimeError(f"{method} {url} -> HTTP {e.code} {body!r}") from None


def token_request(fields):
    basic = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    data = urllib.parse.urlencode(fields).encode()
    return request(
        "POST",
        f"https://{OAUTH_HOST}/account/api/oauth/token",
        data=data,
        headers={
            "Authorization": f"basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )


def save_tokens(tokens):
    TOKEN_FILE.write_text(json.dumps(tokens))
    TOKEN_FILE.chmod(0o600)


def authorize():
    redirect = (
        f"https://www.epicgames.com/id/api/redirect"
        f"?clientId={CLIENT_ID}&responseType=code"
    )
    login_url = "https://www.epicgames.com/id/login?redirectUrl=" + urllib.parse.quote(redirect)
    print("Opening Epic login in your browser...")
    print("After signing in, Epic shows a JSON page with an authorizationCode.")
    print("If the browser doesn't open, visit:\n" + login_url)
    webbrowser.open(login_url)
    code = input("Paste the authorizationCode here: ").strip()
    if not code:
        sys.exit("No code entered.")
    tokens = token_request({
        "grant_type": "authorization_code",
        "code": code,
        "token_type": "eg1",
    })
    save_tokens(tokens)
    return tokens


def get_tokens(force_reauth):
    if not force_reauth and TOKEN_FILE.exists():
        cached = json.loads(TOKEN_FILE.read_text())
        refresh = cached.get("refresh_token")
        if refresh:
            try:
                tokens = token_request({
                    "grant_type": "refresh_token",
                    "refresh_token": refresh,
                    "token_type": "eg1",
                })
                save_tokens(tokens)
                return tokens
            except RuntimeError:
                print("Cached token could not be refreshed; re-authorizing.")
    return authorize()


def fetch_library(access_token):
    records = []
    cursor = None
    while True:
        params = {"includeMetadata": "true"}
        if cursor:
            params["cursor"] = cursor
        url = f"https://{LIBRARY_HOST}/library/api/public/items?" + urllib.parse.urlencode(params)
        page = request("GET", url, headers={"Authorization": f"bearer {access_token}"})
        records.extend(page.get("records", []))
        cursor = page.get("responseMetadata", {}).get("nextCursor")
        if not cursor:
            return records


def fetch_titles(records, access_token):
    """Resolve real titles via the catalog bulk endpoint, grouped by namespace."""
    by_namespace = {}
    for r in records:
        by_namespace.setdefault(r["namespace"], set()).add(r["catalogItemId"])
    titles = {}
    work = []
    for namespace, item_ids in by_namespace.items():
        ids = sorted(item_ids)
        for i in range(0, len(ids), 50):
            work.append((namespace, ids[i:i + 50]))
    total = len(work)
    for current, (namespace, chunk) in enumerate(work, start=1):
        print(f"Fetching titles {current}/{total} (namespace {namespace})")
        params = [("id", item_id) for item_id in chunk]
        params += [("includeDLCDetails", "true"), ("includeMainGameDetails", "true"),
                   ("country", "US"), ("locale", "en")]
        url = (f"https://{CATALOG_HOST}/catalog/api/shared/namespace/{namespace}"
               f"/bulk/items?" + urllib.parse.urlencode(params))
        try:
            data = request("GET", url, headers={"Authorization": f"bearer {access_token}"})
        except RuntimeError as e:
            print(f"catalog lookup failed for namespace {namespace}: {e}")
            continue
        for item_id, info in data.items():
            if info and info.get("title"):
                titles[item_id] = info["title"]
    return titles


def simplify(records, titles):
    games = []
    for r in records:
        sandbox = r.get("sandboxName")
        title = titles.get(r["catalogItemId"]) or (sandbox if sandbox != "Live" else None)
        games.append({
            "title": title,
            "namespace": r.get("namespace"),
            "catalogItemId": r.get("catalogItemId"),
            "appName": r.get("appName"),
            "sandboxName": sandbox,
            "sandboxType": r.get("sandboxType"),
            "acquisitionDate": r.get("acquisitionDate"),
        })
    games.sort(key=lambda g: (g["title"] or "").lower())
    return games


def main():
    tokens = get_tokens("--reauth" in sys.argv)
    records = fetch_library(tokens["access_token"])
    Path("epic_library_raw.json").write_text(json.dumps(records, indent=2))
    titles = fetch_titles(records, tokens["access_token"])
    games = simplify(records, titles)
    Path("epic_library.json").write_text(json.dumps(games, indent=2))
    print(f"epic_library.json: {len(games)} entries")
    print(f"epic_library_raw.json: {len(records)} records")


if __name__ == "__main__":
    main()
