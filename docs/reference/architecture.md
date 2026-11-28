[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../architecture.md)

# Architecture

![Studio's full architecture](../images/architecture-full.png)

**One gate for data.** Every path that returns rows — the agent's `run_sql`
tool, the keyless fallback preview, canvas panels, a chat rerun, dashboard
tiles, catalog samples and suggestions, freshness probes, a semantic-cache
hit, a supervised read, and `queries.verify_sql` (the verified-SQL library and
the semantic layer) — calls
`gateway.execute(user, source, sql, purpose)` (`gateway.py`), which applies
RBAC check → query guard → row limit → execution → governance compliance
filter → audit, in that fixed order and nowhere else. The `purpose` becomes
the `audit_log` action (`agent_sql`, `fallback_preview`, `canvas_compose`,
`rerun`, `dashboard_tile`, `catalog_sample`, `catalog_suggest`, `freshness`,
`cache_replay`, `supervised_read`, `verify`), so the activity feed says *why*
a read happened; a rejected or failed read is audited `ok=false`, and a read
whose audit row cannot be written never returns its rows. `gateway.check()`
validates without executing (dashboard pin time) and `gateway.scope()` returns
a source's connector plus the role-visible tables. There is no second way to
reach the warehouse: a connector's `run_query` raises `RuntimeError` outside
the gateway's scope at runtime, and `tests/test_gateway.py` fails the build on
any `.run_query(` under `app/` outside `gateway.py` — a permission can never be
skipped by taking a different route. An interactive read is limited to 300s by
default (`STUDIO_QUERY_TIMEOUT_S` overrides it) and cancelled on the warehouse
when its connector supports that (Databricks does); each source allows
`STUDIO_QUERY_CONCURRENCY` reads in flight. `STUDIO_MAX_ROWS` (read by
`limits.py`) is the server ceiling for any result.

This is Studio's row-returning read plane. Approved Airflow DAG tasks execute
outside it, through the operator-mapped warehouse connection; their separate
static/governance checks and limitations are described below. They do not
return result rows to chat or use a second in-process `run_query` path.

**The allowlist is a namespace, not just a name.** RBAC keys on *bare* table
names, so an allowlist entry for `sales` also admitted `secret_schema.sales` —
and a warehouse credential almost always sees more schemas than the catalog
ever described. Every connector declares `qualifiers()`: the prefixes a table
reference may carry, built from the same environment it connects with and never
from a network call. `gateway.check()` hands that set to the guard, so
`check()` and `execute()` both refuse a cross-schema reference: *"Table
'secret_schema.sales' is outside the configured namespace for this source"*.
Matching is whole-**prefix** — matching only the *last* part would re-open the
same hole one database over, so `acme.public.sales` validates on a connector
configured for the `acme` database's `public` schema while
`other_db.public.sales` does not — and a same-named CTE can no longer launder a
qualified reference, because the engine resolves a qualified name to the base
table. Unqualified names are untouched: they are what RBAC keys on.

**Arity is part of the declaration.** One part and two parts are different
questions, because the vendors answer them differently, and declaring a name at
the wrong arity was itself a hole: with the database declared as a one-part
prefix, Snowflake read `ANALYTICS.sales` as the *schema* `ANALYTICS` — a
namespace the catalog had never described. Each connector declares each
spelling at the arity its own engine gives it, and the guard matches a whole
prefix at its own arity only:

| Source | One part | Two parts | Case of the declared prefix |
|---|---|---|---|
| PostgreSQL | `POSTGRES_SCHEMA` (a schema) | `dbname.schema` from the DSN | verbatim — the stored name |
| Snowflake | `SNOWFLAKE_SCHEMA` (a schema) | `database.schema` | folded **UP**, the name Snowflake stores |
| Databricks | `DATABRICKS_SCHEMA` (a schema) | `catalog.schema` | folded **down** (Spark folds everything) |
| BigQuery | `BIGQUERY_DATASET` | `project.dataset` | verbatim — BigQuery ids are case-**sensitive** |
| demo · object store · marketing · Neo4j · Power BI | — | — | **empty**: a source that cannot vouch for a namespace accepts no qualifier at all |

**Identifiers are compared the way the engine resolves them.** `"CUSTOMERS"`
and `customers` are two different tables on PostgreSQL and Snowflake, and a
guard that lowercased both believed a quoted CTE was answering a bare
reference: with only `sales` allowed, `WITH "CUSTOMERS" AS (SELECT * FROM
sales) SELECT * FROM customers` bound a CTE named `CUSTOMERS` while the outer
reference resolved to the **denied base relation** `customers`. So the guard
keeps each identifier's *quotedness* and folds it per dialect — bare folds
**down** on PostgreSQL, **up** on Snowflake, not at all on BigQuery, and a
quoted name is exact on all three; every other engine we target (SQLite,
DuckDB, Spark/Databricks) is case-insensitive for quoted names too and keeps
the single case-insensitive reading. Allowlist entries and declared qualifiers
are read as *catalog* spellings — the name the engine stores — so both sides of
every comparison mean the same thing. Two consequences worth knowing: on
PostgreSQL and Snowflake, SQL that quotes a name in a case the catalog does not
use is now rejected (the engine would not have found that relation either), and
`POSTGRES_SCHEMA` / `SNOWFLAKE_SCHEMA` are read as *identifiers*, not free text
— see *Configuration*.

**An unqualified name can only mean the configured schema.** The guard cannot
check a bare name's namespace — there is nothing written to check — so the
PostgreSQL connector pins it on the connection instead: every connection is
opened with `options=-c search_path="<POSTGRES_SCHEMA>"` (a keyword argument,
which beats anything the DSN carries; double-quoted so the server does not fold
it). Without the pin, an allowlisted `sales` resolved to whichever schema came
first on the server's default `search_path`, which can be one the catalog never
listed. `POSTGRES_SCHEMA` must therefore be a plain identifier
(`[A-Za-z0-9_$]+`); anything else raises at connect time rather than being
pasted into libpq's option string.

**One gate, two dialects.** Neo4j speaks Cypher, where `MATCH (n:Person)
RETURN n` is the read shape and `SELECT` does not exist — so the SQL-only guard
rejected every valid graph query and the source was unusable. The fork is in
the **guard, never the execution path**: `gateway._guard()` picks
`cypherguard.py` when `connector.dialect == "cypher"` and `queryguard.py`
otherwise, and both expose `validate(text, allowed, qualifiers=…)` /
`enforce_limit(text, max_rows)`, raise the same `QueryRejected`, and return the
comment-free text the caller must execute. The SQL guard takes one argument
more — `dialect`, which decides how identifiers fold — because that question
exists on a warehouse and not in Cypher; `gateway.check()` therefore passes it
only to `queryguard`. RBAC, the row cap,
`governance.filter_result` and the audit row therefore run in the same order
for every source (see *Extending the agent* for what Cypher may say).

**Import layering.** `tests/test_layering.py` (an AST analysis, no third-party
deps) asserts that the module-level import graph of `backend/app` is a DAG and
that the leaf modules — `limits`, `policies`, `matching`, `queryguard`, `util`
(import nothing from the app), `sources` (→ `connectors`, the registry it
wraps) and `bootstrap` (→ `db`, lazily) — stay leaves. `grains.py` (the
time-grain vocabulary shared by the agent's keyless fallback and the pipeline
drafter) is written to the same rule — stdlib only, no `app` import — though it
is not yet named in the test's `LAYERS` map; `cypherguard.py` sits one step
above `queryguard` (its only app import, for the shared `QueryRejected`) and
below `gateway`, so it adds no cycle and needs no `LAYERS` entry. `policies.py`
holds the built-in RBAC dict; `rbac.py` resolves a role's policy through
`governance.policies()` with `POLICIES` as the fallback, so rbac sits *above*
governance and governance never imports rbac. `matching.py` holds the
deterministic prompt → table ranking so chat and pipelines can rank without
importing the catalog router (`rbac.POLICIES` and `catalog.match_tables`
remain as re-exports for one release; new code imports from `app.policies` /
`app.matching`). One lazy-import cycle is intentional and pinned
(`INTENTIONAL_LAZY_CYCLES`; the test fails if it grows or a new one appears):
`db ⇄ bootstrap` (db needs `demo_mode()`, bootstrap needs db only inside
`enforce()`), `db → extraction` (signup auto-onboards the user's M365
documents, best-effort) and `kag ⇄ extraction` (parser plug-in registration vs
ingestion). The other lazy imports — agent → router / trainer / kag / viz / mcp,
qcache and router → gateway, semantic → agent — are not cycles; they exist for
dormancy or optional dependencies.

## How a question becomes a chart

![How one question is answered, step by step](../images/request-flow.png)

## Answers, Copilot-style

An answer in the chat and the D3 & artifacts window reads like a Microsoft
Copilot response, top to bottom, with no box around it:

1. **Who answered:** the gradient ◆ avatar and **Studio**, then one quiet
   line: how it was answered (model, certified metric, cached plan,
   preview), the database badge, the scope, and the agents.
2. **The steps:** Agent activity on one line, opening to the steps with
   their icons.
3. **The answer**, in reading type.
4. **The result:** a card with the chart's title, rows and columns that
   opens it in the canvas. The D3 window draws it inline instead.
5. **Sources**, numbered: the Auto route, every table the answer read or
   matched (click one for its latest rows) and every document it was
   grounded on.
6. **One row of actions:** 👍 👎, **⧉ Copy**, **‹/› SQL**, **⟳ Refresh**,
   **⬇ Export** (CSV, Excel, Report, email) and **⏱ Automate**, then a short
   note that the answer is AI-generated.
7. **Follow-ups**, under the latest answer: up to three questions read off
   the answer's own columns, such as "Show revenue over time by region",
   "Top 5 region by revenue" or "Compare revenue with the previous period".
   A click asks one.

While Studio works, the same avatar and name sit above the live steps.

**The composer** works the way ChatGPT's and Copilot's do:
- **One rounded box.** The message grows as you type, up to about eight
  lines. Enter sends; Shift+Enter starts a new line.
- **＋** opens the Airflow option ("Build an approval-gated Airflow DAG from
  this prompt") and "Run on Airflow / another platform". A chosen DAG build
  shows as a removable ⚙ chip in the box.
- **The model** is a small pill, and **send** is a round ↑.
- **■ Stop.** While an answer is being worked on, send becomes Stop, as in
  ChatGPT (`POST /api/tasks/{id}/stop`):
  - The question is answered at once with "You stopped this answer before
    it finished", which takes its one reply slot, so whatever the agent
    would still have said is refused when it tries to write.
  - The task is marked stopped, and nothing later overwrites that.
  - Queries the turn hasn't run yet are refused at the gateway. A model call
    already under way finishes and is discarded.
  - Pressed before the server has returned the task's id, Stop stops it as
    soon as it has one.
  - An answer that landed first stays; only the task's owner can stop it.

## Auto — the question picks its source and tables

The chat toolbar's **Auto** switch is on by default, and each browser
remembers its setting. With Auto on, nobody picks a source or a table. Each
question is matched against what every source the user's role may query
contains, and goes where its answer is (`autoroute.py`):

- **One source has it all** → that source answers, exactly as if it had been
  picked. The agent's own grounding then chooses the tables.
- **It is split** (one term only in one source, another only in another) →
  the multi-agent path, its roster limited to the sources the question needs.
- **Two sources have it about equally** (the same tables in two places) →
  those sources together, and the multi-agent path asks which one was meant
  before it guesses.
- **Nothing matches** → a follow-up stays where the conversation was, whether
  that source was picked by Auto or by hand. A first question goes to the
  only usable source, or across every source as *All sources* always has.

The match is the metadata graph's grounding (`metaground.relevance`): table
and column names, descriptions, the certified metrics' names and synonyms,
and meaning when Harrier is configured. It reads the graph's record, so
routing runs no warehouse query; a source not discovered yet is matched by
its table names. Routing respects permissions: only sources the role may
query, only tables it may read, only columns governance shows it.

The route is decided once, when the question arrives, and written into the
queued request and the user message. Every answer then says where it went:
"✳ Auto · picked shop · orders — matched amount, region". A route is never
taken from a client. With Auto off, the Source and Table pickers work as
before.

While a turn runs, the chat shows a **live activity feed** — the routing
tier taken, which named agent is running which SQL, charts being rendered,
DAG planning/execution, fan-out fallback, and aggregation across sources —
streamed by the worker running the turn through the background-task row the UI
already polls (`progress.py`), so
nothing new to deploy or open.

**Each step has an icon** for what it is doing, in the chat and the D3 &
artifacts window. A step records its kind, and for work on a source, the
source, its type and its engine.
- **Work on a database** shows that database's own icon: Postgres, Snowflake,
  LanceDB, the demo data. For an *Any SQL database* connection, it's the
  engine its URL names (MySQL, SQL Server…).
- **Other work** shows its own glyph:
  - 🧭 finding the data, 🗺 planning, 👥 agents, ∑ combining results;
  - 📊 a chart, 🎨 D3, ▣ a certified metric, ✓ a verified query, ⚡ a cached
    plan;
  - 📄 your documents, 🔧 tools, 🧠 a model, ⚙ a pipeline, ⚠ a problem.
- **Which database, by name:** a step on a source also names it with a
  badge (icon, name and type), for example "shop · Any SQL database ·
  SQLite" or "sales_sf · Snowflake".
- **The grounding step** (🧭) shows ▦ each table it picked, with the
  question words that matched as a tooltip. A table only used to join the
  others is marked ⇄.
- **A single-source answer** shows the same badge in its header.
- **The Auto line** shows each routed source's icon.
- **The step being worked on now** shows its icon in the panel's header.
- **Steps recorded before kinds existed** get theirs from their wording.

Without an API key the agent degrades to a deterministic preview
(`SELECT * … LIMIT` + auto chart), so the whole flow stays demoable. An
*invalid* key is a different case and is called out as one — "the server's key
was rejected; fix it or connect your own under ⚿ API keys" — instead of
pretending no key was set. A key you bring yourself (⚿ API keys) unlocks the
same model paths the server's key does — including multi-chart **canvas
composition**, which used to check only for a server key and left a BYOK user
in the single-chart editor.
