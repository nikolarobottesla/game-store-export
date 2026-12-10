# Game Store Export

Small Python scripts to export your game library data to local JSON files.

Runs on your machine and uses only the Python 3 standard library.

## Scripts

### ITAD (`itad_export.py`) (Steam and GOG)

Exports your [IsThereAnyDeal](https://isthereanydeal.com/) collection and waitlist using OAuth 2.0 (authorization code + PKCE) against your own registered ITAD app.

#### Setup

1. Create an app at <https://isthereanydeal.com/apps/my/>.
2. In the app settings, set the redirect URI to exactly:

   ```text
   http://localhost:8765/callback
   ```

   The value must match exactly (scheme, host, port, and path).

3. Create a local `.env` file next to the script (you can copy `.env.example`):

   ```bash
   cp .env.example .env
   ```

   Then fill in your credentials:

   ```env
   ITAD_CLIENT_ID=your_client_id_here
   ITAD_CLIENT_SECRET=your_client_secret_here
   ```

   The client secret is only sent to `isthereanydeal.com` during token exchange/refresh.

#### Usage

```bash
python3 itad_export.py
```

Force a fresh authorization:

```bash
python3 itad_export.py --reauth
```

During authorization the script listens locally on `http://localhost:8765/callback` to receive the OAuth callback.

#### Output

- `collection.json` - games in your collection
- `copies.json` - collection copies
- `waitlist.json` - games in your waitlist

OAuth tokens are cached in `.itad_tokens.json` (mode `600`).

### Epic Games Store (`epic_export.py`)

Exports your Epic Games Store library using the same unofficial endpoints used by open-source tools like Legendary/Heroic. Epic has no official public API for library access, so this may break if Epic changes the endpoints.

#### Usage

```bash
python3 epic_export.py
```

Force a fresh authorization:

```bash
python3 epic_export.py --reauth
```

On first run, the script opens Epic's login page in your browser. After signing in, Epic shows a JSON page containing an `authorizationCode` - copy that code and paste it into the terminal when prompted. Your password is only entered on `epicgames.com`.

#### Output

- `epic_library.json` - simplified library export (title, namespace, catalogItemId, appName, sandboxType)
- `epic_library_raw.json` - full API records

OAuth tokens are cached in `.epic_tokens.json` (mode `600`).

## Install as a package

```bash
python3 -m pip install .
```

This installs console commands:

- `itad-export`
- `epic-export`

## Notes

- Do not commit `.env` or token cache files (`.itad_tokens.json`, `.epic_tokens.json`); they contain secrets/tokens.
- Exported JSON files may contain personal library data; review before sharing.
