# Connectify repair notes

## Changes made

### Frontend
- Corrected the New Chat contact model to match the actual flat `ContactItem` API response (`id`, `userId`, `name`, `email`). The conversation request now uses the contact user's ID (`userId`) rather than the relationship row ID.
- Added loading and error feedback when loading contacts, conversations, and messages.
- Added a retry action for message-history loading failures.
- Added a protected Profile screen using `GET /api/v1/users/me`, and connected both Profile navigation entries to `/dashboard/profile`.
- Added deep-link conversation loading using `GET /api/v1/conversations/{conversation_id}` so direct conversation URLs do not remain blank while the list is loading.
- Added WebSocket `chat.error` handling and draft restoration; REST fallback is used if the socket closes while sending.
- Avoided reloading message history on presence-only changes.
- Added a shared authenticated WebSocket manager under the Auth route so the same socket survives navigation from Dashboard to `/meeting`.
- Added reconnect behavior and a refresh attempt after WebSocket authentication expiry.
- Added an Axios 401 refresh-and-retry flow for expired access cookies.
- Fixed the incoming-call ICE buffer being passed as a ref object rather than an array.
- Queued ICE candidates until the remote description is set, handled missing `/meeting` navigation state, and improved camera/microphone failure handling.
- Corrected default development API/WebSocket routing by adding Vite proxies for `/api` and `/ws`; explicit `VITE_API_URL` / `VITE_WS_URL` overrides remain supported.

### Backend
- Required access JWTs to carry a valid, active database-backed session ID (`sid`) and verified that the session belongs to the token subject.
- Applied the same mandatory session validation to WebSocket handshakes, including user active-status checks.
- Included the failed message content in `chat.error` events so the frontend can restore the draft.
- Added a composite message pagination cursor (`before` + `before_id`) to avoid skipping messages with identical timestamps.
- Added deterministic tie-breaking to last-message selection.
- Prevented inactive users from appearing in contacts or being added to new contacts/conversations.
- Added production configuration checks requiring DEBUG off, a unique strong SECRET_KEY, and secure cookies.

### Tests
- Updated WebSocket tests to use database-backed sessions and added a sessionless-token rejection test.
- Added assertions for the flat contact response contract and composite pagination cursor.

## Important compatibility note

Access tokens created before database-backed session enforcement (tokens without `sid`) are no longer accepted by protected APIs or WebSockets. Users with such old tokens must sign in again. Existing user accounts, contact relationships, conversations, and messages are not intentionally modified by these code changes. No schema migration was added.

## Validation status in this environment

- Python source compilation: passed (`python -m compileall -q backend/app backend/tests`).
- Settings import/default validation: passed.
- Full backend pytest suite: not run because `aiosqlite` is not installed in this execution environment and package installation is unavailable (no registry/network access).
- Frontend production build: not run because `node_modules` is excluded from the source ZIP and npm package installation is unavailable offline.

## Run validation on the development machine

Backend (PowerShell):

```powershell
cd D:\ChatApp\backend
.\.venv\Scripts\python.exe -m pytest tests -v
```

Frontend (PowerShell):

```powershell
cd D:\ChatApp\connectify
npm.cmd ci
npm.cmd run build
```

The Vite development server now proxies `/api` and `/ws` to `http://127.0.0.1:8000` / `ws://127.0.0.1:8000`, so no frontend `.env` values are required for the default local setup.
