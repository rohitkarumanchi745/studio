[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../deployment.md)

# Deployment

![The Railway deployment](../images/deployment.png)

A two-stage Dockerfile builds the frontend with Node, then serves it from
FastAPI alongside the API — one service, one origin, no CORS in production.
`railway.json` gates each deploy on `/health`, which reports which backends are
live: `{ "store": "postgres", "tile_cache": "redis", "agent": "ready",
"db_pool": {…} }`.

- **Secrets.** `STUDIO_SECRET` is **required**: at least 32 random characters
  and not a placeholder, or the container refuses to start (the startup log
  names the missing or weak variable). Generate one with
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`. It signs JWTs
  and derives the Fernet key for stored API keys and Microsoft 365 tokens, so
  rotating it logs everyone out and makes stored keys / tokens undecryptable
  (fail-closed). Never set `STUDIO_DEMO_MODE` in production.
- **First admin.** Set `STUDIO_ADMIN_EMAIL` (+ `STUDIO_ADMIN_PASSWORD`, ≥ 12
  characters, only needed until the account exists) or sign in through SSO;
  the demo accounts are not created in production. If that address **already
  has an account**, it is promoted to admin only when the account is
  SSO-provisioned (no local password) or `STUDIO_ADMIN_PASSWORD` matches its
  stored password — otherwise the boot **fails** with a `RuntimeError` naming
  the email and its current role. That refusal is the point: it means someone
  else owns that address, and silently promoting them would be the bug. Pick a
  different `STUDIO_ADMIN_EMAIL`, or reset that account and set
  `STUDIO_ADMIN_PASSWORD` to the new password.
- **Signups.** Self-registration is **off** in production. Leave it off and
  hand out accounts via SSO or `STUDIO_ADMIN_EMAIL`, or set
  `STUDIO_OPEN_REGISTRATION=1` to open it — new accounts are then created
  unverified and cannot sign in until the emailed 6-digit code is accepted, so
  configure SMTP (otherwise the message only lands in `backend/outbox/`).
- **Built tools.** A production boot **refuses** the in-process tool runner:
  set `STUDIO_TOOL_RUNNER=docker` (and build the image once —
  `docker build -f scripts/Dockerfile.toolrunner -t studio-toolrunner:latest scripts/`),
  or `STUDIO_TOOLBUILDER=0` if you do not want built tools at all, or
  `STUDIO_TOOL_RUNNER_ALLOW_PROCESS=1` to accept that approved generated code
  runs with the app's own filesystem, network and credentials (it boots with a
  `WARNING`). `docker` is the production setting.
- **SSO.** The Entra callback redirects to `{FRONTEND_URL}/?sso_code=<code>` —
  a single-use, 60-second code, never the token — which the SPA trades at
  `POST /api/auth/sso/exchange`. That map, like the OAuth state map, lives in
  the process that handled the callback, so behind more than one replica enable
  **sticky sessions** (or move both maps into the app DB) or the exchange can
  land on a replica that never saw the code and answer `400`.
- **Governance & semantic reload.** A document applied through the API reaches
  every web replica and the worker within `STUDIO_GOVERNANCE_REFRESH_S` /
  `STUDIO_SEMANTIC_REFRESH_S` (default 5 s each): every process re-checks the
  newest applied document's `(id, applied_at)` at most that often and reloads
  when it changed. The window is bounded, not zero — a replica may apply the
  previous document for up to one interval. `0` checks on every decision.
- **Worker.** `STUDIO_WORKER_MODE=thread` (default) runs the job worker inside
  the web process — the single-service deploy. To scale it separately, add a
  second service from the **same** Dockerfile with start command
  `python -m app.worker` (no `PORT` or healthcheck needed; it shares
  `DATABASE_URL` and every other variable) and set
  `STUDIO_WORKER_MODE=external` on the web service. Multiple worker replicas
  are safe. Both services run the same `init_state()` + migrations at boot, so
  keep `STUDIO_AUTO_MIGRATE` consistent across them.
- **Migrations.** With `STUDIO_AUTO_MIGRATE=0`, run `python -m app.migrate up`
  as a release step (after the previous version has booted at least once, so
  the baseline tables exist) before starting the new version. Either way the
  race is handled: `apply_pending()` serializes across processes (a Postgres
  advisory lock, `BEGIN IMMEDIATE` on SQLite), so web and worker starting
  together — or a release step overlapping a booting replica — applies each
  version exactly once and the loser exits cleanly having applied nothing.
- **URLs.** The API lives **only** under `/api` (`/api/auth/login`, `/api/chat`,
  `/api/m365/status`, …); `/docs` and `/openapi.json` show the real paths.
  Any non-`/api` path serves the built frontend's `index.html` (React Router:
  `/c/<id>`, `/dashboards/<id>`, `/jobs`, …) and `/assets` is served with
  caching, so a reverse proxy only needs to protect `/api`. `GET /health`
  remains unprefixed for the Railway healthcheck (`GET /api/health` is the
  canonical one). Azure app registrations must carry the `/api/…` redirect
  URIs: `AZURE_REDIRECT_URI` (default
  `http://localhost:8000/api/auth/azure/callback`) for SSO and
  `STUDIO_GRAPH_REDIRECT_URI` (default
  `http://localhost:8000/api/m365/oauth/callback`) for the Microsoft 365
  connector; Graph change notifications go to `$STUDIO_PUBLIC_URL/api/m365/webhook`.

**Upgrading an existing deployment.** Set `STUDIO_SECRET` (≥ 32 random chars)
before the next deploy or the container will refuse to start. On the first
production boot any `admin` / `analyst` / `viewer@studio.local` account still
using its documented default password has that password revoked (logged as a
`WARNING`); use `STUDIO_ADMIN_EMAIL` / `STUDIO_ADMIN_PASSWORD` or SSO to get an
admin back. Two boot behaviours changed and can bite an existing deployment,
both in the fail-safe direction: `STUDIO_ADMIN_EMAIL` pointing at an account
whose password `STUDIO_ADMIN_PASSWORD` does not match now **refuses the boot**
instead of promoting it (see *First admin*), and self-registration is now
**closed** in production — set `STUDIO_OPEN_REGISTRATION=1` if you were relying
on open signup. A third joins them: a production deploy that never set
`STUDIO_TOOL_RUNNER` (or set it to `process`) now **refuses to start** — pick
`docker`, `STUDIO_TOOLBUILDER=0`, or `STUDIO_TOOL_RUNNER_ALLOW_PROCESS=1`
before the next deploy. The SSO change needs no configuration (both halves ship
together), but an in-flight `?sso_token=` link minted by the old build no longer
signs anyone in — sign in again. Any live session belonging to a
self-registered, never-verified account stops working on upgrade; that account verifies its email and signs in
again. Update the Azure redirect URIs to the `/api/…` forms above — the
unprefixed twins now `404` — and reinstall requirements (`psycopg[binary,pool]`
adds the connection pool). Existing Graph subscriptions created with the old
webhook URL keep notifying the old path until they expire and are re-created at
the new one; sync degrades to delta polling meanwhile.
