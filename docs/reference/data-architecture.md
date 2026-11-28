[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../data-architecture.md)

# Data architecture

State lives in **PostgreSQL** when `DATABASE_URL` is set, otherwise SQLite.
`db.py` wraps psycopg in a SQLite-shaped facade, so every statement is written
once and runs on both. On Postgres, `db._conn()` borrows from a process-wide
`psycopg_pool` (min 1, max `STUDIO_PG_POOL_SIZE`, waits up to
`STUDIO_PG_POOL_TIMEOUT` seconds for a free connection); `close()` returns the
connection and rolls back anything left open. If `psycopg_pool` is not
installed the app falls back to one direct connection per call and logs a
single warning. `/health` reports `db_pool` gauges (`null` on SQLite or before
first use).

![Studio's state-store tables](../images/data-model.png)

Alongside these: `governance_docs`, `mcp_servers`, `github_repos`, `chat_tasks`,
`training_adapters`, `policy_trajectories`, `scheduler_leases` — each a small table with a TEXT-uuid
primary key (Postgres has no implicit autoincrement, and a `REAL` epoch would
round; the facade maps `REAL → DOUBLE PRECISION`). `query_cache` doubles as
the semantic cache and BitNet's learned-scope repertoire (repetition + reward +
Harrier embedding). `background_jobs` is the durable job queue and
`scheduler_leases` makes the periodic tickers single-instance (see *Sessions &
concurrent tasks*). `policy_trajectories` is deliberately separate from
`agent_traces`: its complete five-contract envelopes are encrypted, revisions
are monotonic, and its scope/lineage/evidence identities are keyed tokens.

**Schema migrations.** The `CREATE TABLE IF NOT EXISTS` baseline in
`init_db()` / each module's `init_tables()` is the complete schema for a fresh
database. `app/migrations.py` holds numbered, idempotent, dialect-aware
migrations (currently 1–11, including verified users, folders/task progress,
cache routing columns, fenced assistant replies, red-team model revisions,
adapter SHA-256 attestation, and monotonic trace training revisions) recorded in
`schema_migrations`
(`version`, `name`, `applied_at`) and run after the last `init_tables()` at
startup, each in its own transaction; a migration never creates a table.
`apply_pending()` is **serialized across replicas**, so web and worker booting
at the same moment on the first start after an upgrade is safe: a process-local
mutex covers threads, Postgres takes a session-level `pg_advisory_lock` on a
fixed key (released in a `finally`), and SQLite opens `BEGIN IMMEDIATE` with a
30 s `busy_timeout` so the second replica *waits* for the write lock instead of
dying mid-migration. The applied set is re-read once the lock is held, so the
loser applies nothing and returns an empty list rather than crashing, and a
version another process committed in the remaining window is recognised as
applied and skipped. `python -m app.migrate up` racing a booting replica is
safe for the same reason. `STUDIO_AUTO_MIGRATE=1` (default) applies pending
migrations at boot;
`STUDIO_AUTO_MIGRATE=0` makes boot refuse (a `RuntimeError` listing the pending
versions) until `python -m app.migrate up` has been run. `python -m app.migrate
status` prints the store, the current version and the pending list — same env
as the server (`DATABASE_URL` / `STUDIO_DB_PATH`, loads `backend/.env`).

Warehouse connectors coerce every result cell to JSON-safe values
(`base.to_jsonable`: dates/times → ISO strings, `Decimal` → numbers so numeric
columns stay numeric for charts, bytes → text, nested structs recursed). Real
warehouses return Python objects SQLite never did, and both the API response
and the Redis tile-cache round-trip need plain JSON — this surfaced as a real
production bug the day Databricks was connected.

**Two deliberate choices:** dashboards and saved queries store the **recipe**
(SQL + spec), never rows, so RBAC is evaluated at *view* time; messages **do**
store rows (that is what makes a chat replayable), which is exactly why sharing
is an RBAC boundary enforced at read time. Stored rows need not live forever:
`STUDIO_MESSAGE_ROWS_RETENTION_DAYS` (default `0` = keep) strips `rows` and
`panels[*].rows` from assistant messages older than N days, keeping text, SQL,
chart and columns and setting `content.rows_purged = true`; the answer then
says "Result rows expired" and offers a re-run for current data. The purge is
a scheduled, lease-guarded pass (`retention.py`), never a boot step, and every
pass is recorded in `retention_runs`. The first purge that would remove
existing history — and any later one after the retention is lowered — waits
out `STUDIO_RETENTION_NOTICE_DAYS` (default 7): Governance → Data retention
shows what will go and when, downloads exactly those rows as a backup, and can
postpone it or start it once a backup is confirmed.

## Tile cache

![The dashboard tile cache](../images/tile-cache.png)

The key is **(role, source, `sha1(sql)`, governance version)**. The role is in
it, so two roles never share rows; the governance version is in it, so a policy
change is a **miss** — on every instance sharing the Redis, not only the one
that applied the edit — and the in-process L1 is cleared outright by a
`governance.on_change` hook. A cache hit is still re-checked with
`gateway.check()` **and** re-run through `governance.filter_result` on every
request — the cache only skips the warehouse round-trip and the audit row,
never a permission or compliance check. A miss
runs `gateway.execute(…, "dashboard_tile")` (one audit row per warehouse trip;
cached reads write none), capped at `min(STUDIO_DASH_TILE_ROWS, STUDIO_MAX_ROWS)`;
a `STUDIO_QUERY_TIMEOUT_S` expiry surfaces as a per-tile `source_error`, an
RBAC refusal as `forbidden`, a guard rejection as `query_rejected`. Redis is
optional and falls back to the in-process cache silently.
