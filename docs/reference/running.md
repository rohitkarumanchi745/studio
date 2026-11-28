[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../running.md)

# Run it

## Backend
```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add ANTHROPIC_API_KEY or OPENAI_API_KEY
export STUDIO_DEMO_MODE=1        # seeds the demo logins; without it the server
                                 # refuses to start unless STUDIO_SECRET is set
uvicorn app.main:app --reload --port 8000
```

Demo mode with no `STUDIO_SECRET` signs tokens with a random per-process
secret, so a backend restart logs everyone out — fine for a local demo, never
for production. Background jobs and the tickers run inside the web process
(`STUDIO_WORKER_MODE=thread`); `python -m app.worker` runs them separately.

To watch rollouts land in a real Agent Lightning store, run its server from the
installed package and point Studio at it — the worker delivers, the turn does
not wait:

The bare development server below is sufficient as a rollout trace sink. It is
not the agent-owned recovery runtime: model registration, durable state, the
local controller, and recovery-model smoke are covered by the
[portable runtime guide](../../deploy/portable/README.md).

```bash
# its own CLI (hydra; add hydra.run.dir=. to keep it from making an outputs/ tree)
python -m agentlightning.server host=127.0.0.1 port=9099 key=$AGL_KEY
export STUDIO_AGL_URL=http://127.0.0.1:9099 STUDIO_AGL_TOKEN=$AGL_KEY   # in Studio's env

curl http://127.0.0.1:9099/healthz                      # the only unauthenticated route
# after a chat turn AND its queued job (a worker, or python -m app.worker):
curl -H "Authorization: Bearer $AGL_KEY" http://127.0.0.1:9099/api/rollouts/studio-<trace id>
curl -H "Authorization: Bearer $AGL_KEY" http://127.0.0.1:9099/api/rollouts/studio-<trace id>/events
curl -H "Authorization: Bearer $AGL_KEY" http://127.0.0.1:9099/api/rollouts/terminal
```

The rollout comes back in Agent Lightning's own schema — `input.data_id` is the
Studio trace id, the trajectory is `studio.run` / `studio.query` / `studio.chart`
events, and the reward is a `RewardData` event whose `source` is `heuristic`
until somebody votes and `user` after.

## Frontend
```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173 — the Vite proxy forwards
                                 # /api/* to http://localhost:8000/api/* unchanged
```

Or run it exactly as production does — `npm run build`, then start the backend
alone; FastAPI serves the built frontend on one origin, with an SPA fallback
so a refresh on a nested route still works.

Every surface has a URL — `/dashboards`, `/dashboards/<id>`, `/queries`,
`/governance`, `/semantic`, `/jobs`, `/py`, `/sessions`,
`/agents`, `/skills`, `/autopilot`, `/toolbuilder`, `/kag`, and
`/c/<conversation-id>` for a chat (`/` is a new chat; unknown paths redirect to
`/`) — bookmarkable, shareable, and the browser back button works between
them (React Router; the Vite dev server handles deep links itself).

## Demo logins

These accounts exist **only** when the backend runs with `STUDIO_DEMO_MODE=1`.
In production mode (the default) they are never created, and any that were
seeded by an earlier version have their default passwords revoked on the first
production boot. Demo mode also opens self-registration; in production the
Register form is hidden and `POST /api/auth/register` answers `403` unless
`STUDIO_OPEN_REGISTRATION=1`. When it is open, registering does **not** sign
you in: the account is created unverified and the emailed 6-digit code
(`backend/outbox/` without SMTP) must be entered before you can log in.

| Email | Password | Role | Sees |
|---|---|---|---|
| admin@studio.local | admin123 | admin | everything + governance, jobs, training |
| analyst@studio.local | analyst123 | analyst | everything (no admin surfaces) |
| viewer@studio.local | viewer123 | viewer | demo: sales, web_traffic only |
