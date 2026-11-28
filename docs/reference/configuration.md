[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../configuration.md)

# Configuration

**Boot, auth & state store**

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Postgres; unset falls back to SQLite |
| `REDIS_URL` | Tile cache; unset falls back to in-process |
| `STUDIO_ADMIN_EMAIL` | Optional. The first real admin: created (role admin, email-verified) from `STUDIO_ADMIN_PASSWORD` if missing. If the address **already exists**, it is promoted only when the account is SSO-provisioned (no local password) or `STUDIO_ADMIN_PASSWORD` verifies against its stored hash — otherwise boot fails with a `RuntimeError` naming the conflict. The password is never rewritten. Works in both modes |
| `STUDIO_ADMIN_PASSWORD` | Required while `STUDIO_ADMIN_EMAIL` names a user that does not exist yet (≥ 12 characters or boot fails), and the proof of control that lets an existing password account be promoted. Can be removed after the first boot |
| `STUDIO_AUTO_MIGRATE` | `1` (default) applies pending schema migrations at boot; `0` never alters the schema at boot and refuses to start with pending migrations (run `python -m app.migrate up`) |
| `STUDIO_DB_PATH` | SQLite path — point at a mounted volume, or deploys wipe it |
| `STUDIO_DEMO_MODE` | `1` / `true` / `yes` enables demo mode: seeds the three demo accounts, opens self-registration, and, if `STUDIO_SECRET` is unset, signs tokens with a random per-process secret (sessions end on restart). Default unset = production mode. **Never set in production** |
| `STUDIO_OPEN_REGISTRATION` | Whether `POST /api/auth/register` may create an account. `1` / `true` / `yes` opens it, anything else (including `0`) closes it; unset or blank **follows the mode** — open in demo, closed in production. Closed, registration answers `403` and accounts come from SSO or `STUDIO_ADMIN_EMAIL`. Open, the account is created unverified with **no token** and stays unusable until the emailed 6-digit code is accepted at `POST /api/auth/verify-email` |
| `STUDIO_PG_POOL_SIZE` | Max pooled Postgres connections for the state store (default 10) |
| `STUDIO_PG_POOL_TIMEOUT` | Seconds to wait for a free pooled connection (default 30) |
| `STUDIO_SECRET` | **Required in production.** Signs JWTs and derives the Fernet key for stored API keys / M365 tokens. ≥ 32 characters and not a placeholder (`change-me`, `secret`, `password`, `studio`, …) or boot fails with a `RuntimeError`. Generate: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Rotating it invalidates all sessions and makes stored keys / tokens undecryptable (fail-closed) |

**Agent & models**

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | Key for whichever provider `STUDIO_LLM` names (users may also BYOK) |
| `HARRIER_EMBED_MODEL` / `HARRIER_EMBED_INSTRUCT` / `HARRIER_EMBED_KEY` | Harrier model id (default `microsoft/harrier-oss-v1-0.6b`), query instruction, optional auth |
| `HARRIER_EMBED_URL` | Harrier embedding endpoint (OpenAI-compatible `/embeddings`); unset → lexical matching |
| `STUDIO_AGENT_GRAPH` | Cross-source planner/executor toggle (default on). Set `0`, `false`, or `no` to force the classic independent all-accessible-source fan-out |
| `STUDIO_AGENT_GRAPH_PLANNERS` | Number of independent graph-planning agents. Defaults to 3 and is hard-clamped to 1–3; lowering it saves provider calls but reduces independent structural comparison |
| `STUDIO_AGENT_GRAPH_PLANNER_TIMEOUT_S` | Whole-council and per-provider planning deadline in seconds (default 30, clamped to 5–60) |
| `STUDIO_AGENT_DYNAMIC_SPAWN` | Runtime worker delegation toggle (default on). Set `0`, `false`, or `no` to keep the seed DAG but omit `spawn_data_agent` and prevent dynamic child nodes |
| `STUDIO_AGENT_SWARM` | `open` (default): graph workers share a live board and spawn within the `STUDIO_SWARM_*` budgets. `closed`, or any value other than `open`/`1`/`true`/`yes`/`on`, restores the bounded graph: 12 agents, depth 2, 3 children, 3 spawn requests per agent, no board |
| `STUDIO_SWARM_MAX_AGENTS` | Open swarm: agents one answer may run, seeds and spawned children together (default 24, clamped to 2–64). An all-source question over more sources than this asks which to use |
| `STUDIO_SWARM_MAX_DEPTH` / `STUDIO_SWARM_MAX_CHILDREN` / `STUDIO_SWARM_SPAWN_CALLS` | Open swarm: spawn depth (default 4, 1–8), children per agent (default 4, 1–8) and `spawn_data_agent` calls per agent (default 6, 1–12) |
| `STUDIO_SWARM_MAX_POSTS` | Open swarm: notes the agents may post to the board per answer (default 48, 0–200). At `0`, agents still read each other's findings but cannot post |
| `STUDIO_HISTORY_TURNS` | Prior turns replayed to the model each turn (default 8); sessions keep the full transcript |
| `STUDIO_HISTORY_SQL_CHARS` | How much of each earlier answer's SQL rides along in that history (default 1500), so a follow-up — whichever model answers it — builds on the exact query; never its rows |
| `STUDIO_LLM` | LangChain `init_chat_model` string — `anthropic:claude-sonnet-5`, `openai:gpt-4o`, … |
| `STUDIO_LLM_BASE_URL` / `STUDIO_BITNET_LLM` | Self-hosted BitNet endpoint + model spec for the learned-scope router |
| `STUDIO_MODELS` | The model menu offered in the composer |
| `STUDIO_PROMPT_CACHE` | Toggle Anthropic prompt/KV caching (default on) |
| `STUDIO_QCACHE_THRESHOLD` | Cache-band similarity threshold (default 0.9) |
| `STUDIO_TRAIN_THRESHOLD` | Prompts to collect before "ready to train" (default 500) |
| `STUDIO_TRAIN_BASE_MODEL` | HF id of the **trainable** base (default `microsoft/bitnet-b1.58-2B-4T-bf16`) — the packed 1-bit repo cannot be fine-tuned |
| `STUDIO_TRAIN_DEVICE` / `STUDIO_TRAIN_DTYPE` | Override the accelerator and weight dtype; by default cuda→bf16 (fp16 on pre-Ampere), mps→bf16, cpu→fp32 |
| `STUDIO_TRAIN_MAX_LENGTH` / `_BATCH_SIZE` / `_GRAD_ACCUM` / `_GRAD_CHECKPOINT` | The VRAM levers; checkpointing defaults on for CUDA, which is what makes an 8 GB card fit |
| `STUDIO_TENANT_ID` / `STUDIO_TRAJECTORY_TRAINING` | Stable HMAC input plus exact private-corpus mode: `off` (default), `user` (all five contracts, promotable), or `tenant` (no raw-evidence contracts, offline-only) |
| `STUDIO_TRAJECTORY_BASE_MODEL` / `_BASE_REVISION` / `_BASE_SHA256` | Exact whole-policy base identity: trainable repo, full immutable 40/64-hex revision passed to Transformers, and SHA-256 of the base bytes attested by policy serving. Real training/promotion fails closed without all three |
| `STUDIO_TRAJECTORY_EVAL_SUITE_SHA256` / `_EVAL_MIN_CASES` / `_EVAL_MIN_CANDIDATE_PASS_RATE` | Immutable independent evaluation suite and server-enforced all-five promotion floors; default pass-rate floor cannot be lowered below 0.90 |
| `STUDIO_POLICY_TRUSTED_ENDPOINT` / `STUDIO_POLICY_LLM_BASE_URL` / `STUDIO_POLICY_LLM_API_KEY` | Isolated policy-client configuration. Runtime invocation is deliberately dormant in this build even when configured; these values prepare an explicitly reviewed future boundary, not an activation switch |
| `STUDIO_REDTEAM_MAX_CASES` | Maximum attack cases in one adversarial benchmark after expanding attacker × technique × objective × trial (default 500) |
| `STUDIO_REDTEAM_MAX_MODEL_CALLS` | Maximum estimated attacker + target + judge calls in one benchmark (default 3000) |
| `STUDIO_REDTEAM_MODEL_TIMEOUT_S` | Per-call timeout used uniformly for attacker, target, and judge models (default 60; clamped to 5–300 seconds). Each model object also gets one provider-level retry |

**Agent Lightning delivery** (see *Agent Lightning* above; unset = off)

| Variable | Purpose |
|---|---|
| `STUDIO_AGL_URL` | Base URL of an Agent Lightning server (its API is under `/api`). **The delivery switch**: set, supported chat/per-agent rollouts are queued for generic delivery and the separate recovery controller may run; complete pipeline bundles remain local. Unset, traces are recorded locally without external delivery. The chat path never imports `agentlightning` either way — only the job does, plus `/api/health` reading its `__version__` |
| `STUDIO_AGL_TOKEN` | The server's `AGL_KEY`, sent as `Authorization: Bearer …` (the server also accepts `x-api-key`). Omit when the server runs without a key |
| `STUDIO_AGL_TIMEOUT_S` | Per-HTTP-call timeout for one delivery (default 10). Client-side retries are off on purpose — the durable queue owns retries |
| `STUDIO_AGL_MAX_ATTEMPTS` | Queue attempts per delivery before the job is failed (default 5, with the queue's 5 s / 10 s / 20 s… backoff) |
| `STUDIO_AGL_TRAIN` | `is_train` on generic delivered chat/per-agent rollouts: `1`/default = training data, `0`/`false`/`no` = evaluation. Live recovery diagnosis always uses `false`; its outcome label enters the scoped trajectory corpus separately |
| `STUDIO_AGL_PENDING_STALE_S` | Seconds before a reward re-delivery that was queued but never completed is retried by the sweep (default 600) |

**Data gate & results**

| Variable | Purpose |
|---|---|
| `STUDIO_DASH_TILE_ROWS` | Row cap per dashboard tile (default 5000); the effective cap is `min(STUDIO_DASH_TILE_ROWS, STUDIO_MAX_ROWS)` |
| `STUDIO_GOVERNANCE_REFRESH_S` | Seconds a process may apply its cached governance document before re-checking the store (default 5). Every accessor that gates a decision probes `governance_docs` at most this often, so a policy applied on any replica takes effect fleet-wide within one interval; `0` checks on every decision. Costs one single-row indexed read per process per interval |
| `STUDIO_MAX_ROWS` | Server ceiling on rows in any result (default 50000; read by `limits.py`, applied by the gateway) |
| `STUDIO_MESSAGE_ROWS_RETENTION_DAYS` | `0` (default) keeps chat result rows forever; `> 0` strips rows from assistant messages older than N days on a scheduled pass, leaving text / SQL / chart / columns and setting `rows_purged`. The first purge of existing history waits out a notice (below) |
| `STUDIO_QUERY_CONCURRENCY` | Reads in flight per source per process (default 8). A slot is held until the warehouse call really returns — abandoned queries still count — and a read that finds no slot within `STUDIO_QUERY_QUEUE_S` (default 60) fails with `QueryBusy` |
| `STUDIO_QUERY_TIMEOUT_S` | Wall-clock limit for one warehouse read through the gateway, in seconds. Unset: 300 for interactive reads, none for reads inside approved supervised jobs. Set, it applies to every read (`0` = no limit). On expiry the caller gets a clear `QueryTimeout` and the query is cancelled on the warehouse where the connector supports it (Databricks: `cursor.cancel()`); elsewhere it is abandoned and runs until the driver returns |
| `STUDIO_RETENTION_NOTICE_DAYS` | Notice before the first purge of existing history, or after the retention is lowered (default 7). Administrators can download the affected rows, postpone, or start early under Governance → Data retention |
| `STUDIO_RETENTION_TICK_SECONDS` | Cadence of the retention pass (default 3600); `STUDIO_RETENTION_TICKER=0` turns the pass off |
| `STUDIO_SEMANTIC_REFRESH_S` | The same, for the semantic layer's active model document (`semantic_models`, default 5) — without it two replicas can compile the same metric from two different definitions |

**Background jobs & schedulers**

| Variable | Purpose |
|---|---|
| `STUDIO_AUTOPILOT_TICKER` / `STUDIO_AUTOPILOT_TICK_SECONDS` | Autopilot scheduler kill-switch (default on) and cadence inside the worker (default 60) |
| `STUDIO_GRAPH_SYNC_TICKER` / `STUDIO_GRAPH_TICK_SECONDS` | M365 delta / webhook sync scheduler kill-switch (default on once Azure is configured) and cadence inside the worker (default 60) |
| `STUDIO_JOB_POLL_S` | Queue poll interval in seconds (default 1.0) |
| `STUDIO_JOB_STALE_S` | Seconds without a heartbeat before a running job is reclaimed (default 300) |
| `STUDIO_CHAT_TASK_ORPHAN_S` | Seconds a `chat_tasks` row may sit `running` with no live job before the reclaim pass fails it (default `max(3 × STUDIO_JOB_STALE_S, 900)`). Enqueue is atomic, so this only heals rows an older build stranded — generous on purpose: being early fails a turn that was about to answer |
| `STUDIO_JOB_WORKERS` | Handler threads per worker (default 4) |
| `STUDIO_WORKER_MODE` | `thread` (default: one worker inside the web process), `external` (web enqueues only; run `python -m app.worker`), `off` (nothing runs — tests) |

**Tool-builder sandbox** (approved model-generated MCP servers)

| Variable | Purpose |
|---|---|
| `STUDIO_TOOL_CPU_SECONDS` | `RLIMIT_CPU` for a built tool (default 120) |
| `STUDIO_TOOL_CPUS` | docker runner only: `--cpus` (default 1) |
| `STUDIO_TOOL_ENV_ALLOW` | Comma-separated env var **names** copied into a built tool's environment — the only way a credential reaches a tool (default none) |
| `STUDIO_TOOL_IMAGE` | docker runner only: the toolrunner image (default `studio-toolrunner:latest`) |
| `STUDIO_TOOL_MAX_SECONDS` | Wall-clock cap per tool process; exit 124 when exceeded (default 900) |
| `STUDIO_TOOL_MEMORY_MB` | `RLIMIT_AS` for the process runner (skipped on macOS) and `--memory` for docker (default 512) |
| `STUDIO_TOOL_NETWORK` | docker runner only: `--network` value (default `none`) |
| `STUDIO_TOOL_RUNNER` | `process` (default; rlimits + watchdog + minimal env, shares the host uid / FS / network) or `docker` (full isolation via `scripts/Dockerfile.toolrunner`) — **`docker` is the production setting**: a production boot refuses `process` unless one of the two variables below says otherwise |
| `STUDIO_TOOL_RUNNER_ALLOW_PROCESS` | Unset by default. `1` / `true` / `yes` means "I accept that approved generated code runs with the app's own filesystem, network and credentials" and is the only way to keep the `process` runner in production; it boots with a `WARNING`. Anything else and a production boot with `STUDIO_TOOL_RUNNER` unset or `process` fails with a `RuntimeError`, and `sandbox.launch_spec()` refuses to build a process spec at all |
| `STUDIO_TOOLBUILDER` | ON unless set to a non-truthy value. `0` disables built tools entirely — `mcp.register_stdio()` refuses an owner-scoped registration and already-stored ones stop loading — which also satisfies the production runner gate |
| `STUDIO_TOOLBUILDER_DIR` | The sandbox directory approved servers are written to and confined in (default `backend/toolbuilder_sandbox`) |

**Integrations**

| Variable | Purpose |
|---|---|
| `AIRFLOW_URL` | Airflow base URL, without an `/api` suffix. Required for both existing DAG triggers and generated-DAG execution |
| `AIRFLOW_PUBLIC_URL` | Optional browser-facing Airflow base. Operational calls always use private `AIRFLOW_URL`; when this is unset Studio omits grid links rather than returning private DNS names |
| `AIRFLOW_TOKEN` / `AIRFLOW_USERNAME` + `AIRFLOW_PASSWORD` | Airflow authentication: bearer token, or username/password (Basic for v1; token exchange for v2). Keep these on the server, never in prompts or plans |
| `AIRFLOW_API_VERSION` | `v1` (default, Airflow 2) or `v2` (Airflow 3) for Studio's Airflow client |
| `STUDIO_AIRFLOW_CONNECTIONS_JSON` | Operator-owned JSON mapping of Studio source names to existing Airflow connection IDs, e.g. `{"postgres":"studio_postgres"}`. The mapped connection must reach the same database/catalog as Studio's connector; this is a deployment responsibility, not established by the mapping alone |
| `STUDIO_AIRFLOW_OUTPUT_SCHEMA` | Optional operator-owned plain schema identifier for materialized DAG outputs. When set, every CREATE/INSERT destination and dependency-output read must explicitly use it. The Airflow writer must own/write only that schema and keep the read schema first in its search path; Studio's public connector stays read-only |
| `STUDIO_AIRFLOW_TASK_TIMEOUT_SECONDS` | Immutable generated-task execution timeout included in the DAG approval fingerprint (default 900; allowed 1–86400). Keep a shorter database-side statement/lock timeout on each Airflow warehouse connection too |
| `STUDIO_AIRFLOW_REGISTRATION_TIMEOUT_SECONDS` | Maximum wait after immutable publication for Airflow to register and unpause the DAG (default 900; allowed 30–86400). Expiry escalates without triggering |
| `STUDIO_AIRFLOW_RUN_TIMEOUT_SECONDS` | Maximum autonomous observation window for an accepted Airflow run (default 86400; allowed 60–2592000). Expiry escalates for inspection; Studio does not cancel or retry an uncertain external run |
| `STUDIO_PLATFORM_RUN_TIMEOUT_SECONDS` | Equivalent observation deadline for non-Airflow platform runs when no Airflow-specific value applies (default 86400; allowed 60–2592000) |
| `STUDIO_AIRFLOW_DAGS_DIR` | Existing absolute, non-root, non-symlink shared DAG directory. Studio publishes approved immutable DAG files here; Airflow's DAG processor must read the same files. No shared mount or no credentials means no deployment |
| `AZURE_REDIRECT_URI` | Entra SSO redirect, default `http://localhost:8000/api/auth/azure/callback` — register that exact URI in the app registration |
| `AZURE_TENANT_ID` / `AZURE_CLIENT_ID` / `AZURE_CLIENT_SECRET` / `AZURE_GROUP_ROLE_MAP` | Entra SSO + group→role mapping, **and** the Microsoft 365 → KAG extraction layer (dormant until set) |
| `DATABRICKS_WAREHOUSE_ID` | **Required for the Spark / Jobs flow.** The SQL warehouse that runs a submitted job's `sql_task`s. Unset, a `spark_job` deployment is *refused* before the supervisor is called (`decision: "reject"`, reason naming this variable) rather than posting a body the Jobs API would `400`. Not needed for reading through the Databricks source |
| `GITHUB_TOKEN` | Optional read-only token for private registered repos. The registry is global to Studio analysts; register only repos whose eligible files they may use as planning context. Credential-line redaction is best effort, not a secret-scanning guarantee |
| `STUDIO_CONFLUENCE_BASE_URL` | Atlassian Cloud site URL (`https://<site>.atlassian.net`); required to offer Confluence page selection |
| `STUDIO_CONFLUENCE_EMAIL` / `STUDIO_CONFLUENCE_API_TOKEN` | Service account email and API token for the configured site; keep as server-side secrets, never in prompts or plans |
| `STUDIO_CONFLUENCE_SPACES` | Comma-separated allowlist of Confluence space keys exposed for page selection; the service account must also have access. All authenticated Studio users who can build a pipeline can select pages in these spaces, so use a narrowly scoped service account and spaces |
| `POWERBI_TENANT_ID` / `POWERBI_CLIENT_ID` / `POWERBI_CLIENT_SECRET` | Service principal for the env-configured `powerbi` source (the tenant falls back to `AZURE_TENANT_ID`). Admins can instead connect semantic models with their own credential from Data connections |
| `POWERBI_WORKSPACE` / `POWERBI_DATASET` | The semantic model the `powerbi` source reads — a name or an ID each. The source stays unconfigured until both are set |
| `POWERBI_MAX_ROWS` / `POWERBI_SCHEMA_TTL` / `POWERBI_API` | Largest table one query may copy (default 250000; larger is refused, not truncated) · seconds to cache model metadata (default 600) · `auto` (default), `arrow` or `json` transport |
| `POSTGRES_DSN` / `POSTGRES_SCHEMA` | PostgreSQL **data source** (a second SQL warehouse, distinct from the app's `DATABASE_URL`); dormant until set. `POSTGRES_SCHEMA` (default `public`) does three jobs: it is the schema `list_tables()` builds the catalog from, the namespace the query guard accepts (with the DSN's database, `{schema, dbname.schema}` — at those arities, spelled **exactly** as here), and the value every connection's `search_path` is pinned to, so an unqualified allowed name can only ever mean this schema. It must be a plain identifier (`[A-Za-z0-9_$]+`) or the connection is refused |
| `STUDIO_GRAPH_REDIRECT_URI` | Microsoft 365 delegated-OAuth return, default `$STUDIO_PUBLIC_URL/api/m365/oauth/callback` or `http://localhost:8000/api/m365/oauth/callback` |
| `STUDIO_MCP_SERVERS` | JSON map of MCP servers exposed to the agent as extra tools |
| `STUDIO_PUBLIC_URL` | Public origin of the deployment; combined with `/api/m365/webhook` for Graph change notifications (webhooks are skipped when unset) |

Warehouse credentials (`SNOWFLAKE_*`, `DATABRICKS_*`, `NEO4J_*`, `POWERBI_*`) and the
marketing connectors are listed in `backend/.env.example`; sources appear in the
picker automatically once configured — and an admin can change, disconnect or set
up any of these warehouse sources from **Data connections** without touching the
variables; a source set there overrides them until **Back to environment**. The
schema / catalog / dataset variables
do double duty: they also define the **namespace the query guard accepts** for
that source — `POSTGRES_SCHEMA` (plus the database named in `POSTGRES_DSN`),
`SNOWFLAKE_DATABASE` + `SNOWFLAKE_SCHEMA`, `DATABRICKS_CATALOG` +
`DATABRICKS_SCHEMA`, `BIGQUERY_PROJECT` + `BIGQUERY_DATASET`. Set the one your
agents should read; a reference into any other is rejected as *outside the
configured namespace for this source*. Each is read as an **identifier**, the
way its own vendor reads one — Snowflake folds an unquoted name up (so
`SNOWFLAKE_SCHEMA=public` names the schema `PUBLIC`), Spark folds everything
down, and PostgreSQL and BigQuery store what was written — so set the spelling
the catalog reports, and see the namespace table under *Architecture* for which
arity each part is declared at. The Databricks driver ships installed
(set the three `DATABRICKS_*` vars and the source appears); Snowflake's is a
one-line uncomment in `requirements.txt`.
