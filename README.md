# ITAD Export

Small Python script to export your [IsThereAnyDeal](https://isthereanydeal.com/) collection and waitlist to local JSON files.

It runs on your machine and uses OAuth 2.0 (authorization code + PKCE) against your own registered ITAD app. Only the Python 3 standard library is required.

## Setup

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

## Usage

Authorize (opens a browser on first run) and export:

```bash
python3 itad_export.py
```

Force a fresh authorization:

```bash
python3 itad_export.py --reauth
```

During authorization the script listens locally on `http://localhost:8765/callback` to receive the OAuth callback.

## Output

The script writes these files in the current directory:

- `collection.json` - games in your collection
- `copies.json` - collection copies
- `waitlist.json` - games in your waitlist

OAuth tokens are cached in `.itad_tokens.json` (mode `600`) so later runs can refresh without opening the browser until re-authorization is needed.

## Notes

- If the browser shows an authorization error, double-check that the ITAD app redirect URI is exactly `http://localhost:8765/callback`.
- If token refresh fails or you want to re-authenticate, run with `--reauth`.
- Do not commit `.env` or `.itad_tokens.json` (they contain secrets/tokens).
