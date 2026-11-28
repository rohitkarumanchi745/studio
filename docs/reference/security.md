[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../security.md)

# Security model

- **One data gate** — every row-returning path calls `gateway.execute`,
  which runs RBAC → query guard → row limit → execution → governance → audit
  in a fixed order. Enforced twice: at runtime (a connector's `run_query`
  raises outside the gateway's scope) and statically (`tests/test_gateway.py`
  scans `app/` for any direct `.run_query(` or `unguarded()`).
- **RBAC** — roles (admin / analyst / viewer) map to sources and tables in
  `policies.py` (or the governance YAML, resolved by `rbac.py`), enforced in
  the catalog, the gateway, and the agent's schema context. A viewer cannot
  see `customers` (PII) at all; a forged catalog table name is a `400` and a
  well-formed name outside the role's allowlist an audited `403`.
- **Query guard, one per dialect** — one statement, read-only, a
  forbidden-keyword scan over tokens, the per-role allowlist and an enforced
  `LIMIT`: `queryguard.py` for SQL (`SELECT` / `WITH` only) and
  `cypherguard.py` for Cypher (`MATCH` … `RETURN`; no mutating or
  administrative clause, catalog procedures only, node labels allowlisted,
  unlabelled node patterns refused). The **guard** forks on
  `connector.dialect`; the execution path does not.
- **An identifier means what the engine says it means** — quotedness is kept
  and folding is per dialect (bare down on PostgreSQL, up on Snowflake, not at
  all on BigQuery, quoted exact on all three; case-insensitive everywhere
  else), and allowlist entries and declared qualifiers are read as the catalog
  spellings they are. Collapsing both readings to lower case let a quoted CTE
  stand in for a denied base table: `WITH "CUSTOMERS" AS (SELECT * FROM sales)
  SELECT * FROM customers` resolved the outer reference to the real
  `customers`.
- **A qualified name must stay inside the source's namespace** — the allowlist
  keys on *bare* table names, so the guard also checks any qualifier against
  the connector's own `qualifiers()`, built from the environment it connects
  with and declared **at the arity its engine gives it** (`schema`,
  `database.schema`, …; a whole prefix matches at its own arity or nothing
  does). `secret_schema.sales` is rejected — *"outside the configured namespace
  for this source"* — even though `sales` is allowed and the warehouse
  credential can see that schema, and a same-named CTE cannot launder it. A
  *bare* name carries no namespace to check, so the PostgreSQL connector pins
  `search_path` to the configured schema on every connection instead.
- **Cypher scope is Cypher's scope** — the "every node carries a label" test is
  answered against the variables in scope *where the pattern is written*:
  `WITH` replaces the scope, `UNION` starts an empty one, a `CALL {}` subquery
  sees only its importing `WITH`. Every label a pattern can match must be
  **named** — `:!A` and `:%` match by exclusion and are refused, a dynamic
  `:$(…)` label or relationship type is refused unless it is a static string
  literal — and a **pattern comprehension** in a projection is checked as the
  traversal it is, not skipped as a list.
- **Read-only by default** — writes / DDL / Spark jobs only run through the
  supervisor + human approval; Studio never executes generated code in-process.
  The supervisor dispatches on a **closed set** of job kinds and raises on an
  unknown one rather than falling through to `connector.run_script`, and the
  tool-builder kind (`mcp_build`) is an approval *record*: it is handled before
  any connector is resolved, records `executed: false`, and is not submittable
  over HTTP at all.
- **Generated Python is a deliverable, never a deployable** — **Build Python**
  drafts a module for you to review and run wherever you run code; nothing in
  Studio ever executes model-generated Python. Approved tool-builder MCP
  servers are the one code path that runs at all, and only inside the sandbox.
- **Built tools run sandboxed** — approved model-generated MCP servers launch
  only through `sandbox_runner` (path-confined, rlimits, watchdog, minimal
  explicit env — secrets reach a tool only via the `STUDIO_TOOL_ENV_ALLOW`
  allowlist) or, with `STUDIO_TOOL_RUNNER=docker`, inside a no-network,
  read-only, capability-dropped container. The runner is chosen at load time
  from the environment, so isolation is an operator setting, not something
  frozen into the DB at approval — and **production refuses to boot** on the
  in-process runner (unset or `process`) unless `STUDIO_TOOL_RUNNER=docker`,
  `STUDIO_TOOLBUILDER=0`, or the explicit `STUDIO_TOOL_RUNNER_ALLOW_PROCESS=1`
  opt-in is set. `sandbox.launch_spec()` refuses the process spec under the
  same condition, so getting past the boot gate only means the tool never
  loads, never that it loads less isolated.
- **Compliance filter, fail-closed** — governance strips denied columns, masks
  masked ones, and caps rows at every result exit — even `SELECT *` can't leak
  a denied field — and hides denied columns from schema metadata too. When the
  statement's lineage cannot be followed (a denied column referenced inside a
  derived table, CTE, set operation, or a projection that cannot be mapped
  one-to-one onto the returned columns) the read is **rejected with that column
  named**, not returned on a guess; a *masked* column in the same unmappable
  shape masks every value in the result instead. A policy applied on any
  replica is applied by **all** of them within `STUDIO_GOVERNANCE_REFRESH_S`
  (default 5 s) — the document's identity is a DB fact each process re-checks,
  not a per-process cache that only the process serving the `PUT` refreshed.
- **Private documents are owner-only** — Microsoft 365-ingested docs carry a
  per-user KAG scope; retrieval is identity-gated even for admins (the source ACL
  is the authority, not Studio's role), and an unresolved ACL fails closed.
- **Sharing is an RBAC boundary, re-validated at read time** — messages carry
  rows, so enforcement happens when messages are **read**, keyed off the
  *reader's* role (an owner gets no bypass). Messages are stamped server-side
  with the author's role and released only to a role at least as privileged;
  hidden ones return a 🔒 placeholder. The check is against the *live*
  governance document: a role tightened by YAML loses access to previously
  visible whole-source messages, a message's actual SQL (every base table,
  `queryguard.base_tables`) decides visibility rather than its table label, and
  later `deny_columns` / `mask_columns` rules are applied to stored rows for
  every reader, the owner included.
- **No credentials at boot** — production mode (the default) refuses to start
  without a strong `STUDIO_SECRET` (≥ 32 random characters, no placeholder),
  never seeds the demo accounts, and revokes the documented default password
  on any seeded account left over from an earlier version; the first real
  admin comes from `STUDIO_ADMIN_EMAIL` / `STUDIO_ADMIN_PASSWORD` or SSO.
  `STUDIO_DEMO_MODE=1` is the only way to get the demo logins.
- **Self-registration is closed in production** — `POST /api/auth/register` is
  gated on `bootstrap.open_registration()`: ON in demo mode, OFF in production,
  either way overridable with `STUDIO_OPEN_REGISTRATION`. Closed, it answers
  `403` and accounts come only from SSO, `STUDIO_ADMIN_EMAIL`, or the shared
  login below. Open, it takes
  a 10+ character password, creates the account **unverified**, and returns
  **no token** — the emailed 6-digit code is the gate, not decoration. Until
  `POST /api/auth/verify-email` accepts it, `/auth/login` *and* every
  authenticated request answer `403 Verify your email before signing in`
  (re-checked on every request, so a token minted by an older build cannot
  outlive the gate). SSO / Entra users are provisioned verified and never see
  it.
- **A shared login is a deliberate, bounded exception** — a public test
  deployment can hand every tester ONE account via
  `STUDIO_SHARED_LOGIN_EMAIL` / `_PASSWORD` (12+ characters), created
  pre-verified at boot so it works with no SMTP and with self-registration
  still closed. Unlike `STUDIO_ADMIN_*`, the environment OWNS this credential:
  each boot re-asserts its password and role, so rotating the variable rotates
  the login for everyone. It is an ordinary account everywhere else — RBAC,
  governance, the gateway and the audit log treat it like any user — with two
  costs the operator accepts knowingly. Attribution: every tester's prompts,
  SQL and approvals are recorded against this one identity. And role:
  `analyst` (the default) reaches every analytics feature and all configured
  sources, `viewer` only the demo warehouse's `sales` and `web_traffic`, while
  `admin` also gets governance editing and job approval — and approving a
  tool-builder artifact runs model-written Python with this app's filesystem,
  network and secrets unless `STUDIO_TOOLBUILDER=0` or
  `STUDIO_TOOL_RUNNER=docker`. Boot logs a prominent warning for a public
  admin. `STUDIO_SHARED_LOGIN_SHOW=1` advertises the address (never the
  password) on the login page.
- **`STUDIO_ADMIN_EMAIL` cannot be used to steal an account** — if the address
  already belongs to an account, it is promoted only when the operator can
  prove control: the account is SSO-provisioned (no usable local password) or
  `STUDIO_ADMIN_PASSWORD` verifies against its stored hash. Otherwise boot
  **fails** with a `RuntimeError` naming the conflict rather than handing admin
  to whoever registered that address first. The stored password is never
  rewritten.
- **Single API surface** — every endpoint lives under `/api` exactly once, so
  a reverse proxy or auth gateway that protects `/api` covers all of them
  (`/health` stays unprefixed for the platform healthcheck).
- **No existence oracle** — a resource you cannot see returns **404, never 403**
  (`_own_or_404` everywhere), so the id space can't be probed.
- **Admin-only surfaces** — governance, the MCP + GitHub-repo registries, job
  approval, learning stats, and training readiness are all admin-gated.
- **Auth** — email/password JWT, plus an Entra ID seam (redirect flow + bearer
  validation against Microsoft's JWKS) converging on the same user + RBAC.
- **The SSO redirect carries no session** — the Entra callback used to hand the
  SPA its JWT in the URL, where it lands in browser history, the `Referer`
  header and every proxy log in between. It now parks the minted token under a
  random **single-use code** (`{FRONTEND_URL}/?sso_code=…`, 60-second TTL) that
  `POST /api/auth/sso/exchange` trades for `{access_token, user}` exactly once;
  the entry is popped *before* it is validated, so unknown, expired and
  replayed codes are indistinguishable `400`s. The SPA scrubs the code from the
  URL before spending it. `?sso_error=` is unchanged.
