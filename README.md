# Studio

An agentic analytics platform. Ask your data anything in plain English — a crew
of named agents writes the SQL, runs it (read-only, RBAC-enforced), and renders
Power BI / Tableau-class visualizations you can pin, cross-filter, and share.
Every answer is **verified SQL** run through one governed gate, and anything
that writes (a script, a Spark job) goes through **supervised Jobs** with a
human in the loop. Python that Studio drafts (**Build Python**) is a
**deliverable Studio never executes in-process** — it can run on a **Ray**
cluster as an approved platform run. A chat workflow path builds
dependency-aware, single-source SQL DAGs for Airflow from declarative plans,
using a trusted compiler and administrator-approved publication and execution.
Around these paths sit **governance-as-code** and two deliberately separate
learning channels: **Agent Lightning** controls live recovery and can receive
supported chat/per-agent rewarded rollouts, while complete orchestration labels
enter an encrypted five-contract corpus. Separately operated trainers can use
eligible data to train **self-hosted BitNet** adapters for recurring SQL or the
whole orchestration policy. Recording a run does not
update model weights or activate an adapter; serving and a verified training
result must be configured before learned-scope routing can take over.

**Live demo:** https://studio-production-ac35.up.railway.app

Chat builds Airflow DAGs from the conversation: tick **Build an approval-gated
Airflow DAG from this prompt** in the composer, or ask for one (see below).
Chat's earlier read-only SQL pipelines, and the **Pipelines** and **Pipeline
flow** screens, were removed. A pipeline drafted that way in an old
conversation stays visible as a record of its SQL, still checked against the
reader's current permissions, but it no longer runs.

Chat answers anything, not only questions about your data. A question no
connected source has goes to a general assistant first, which hands it back to
the data agents if it turns out to be about data. Every agent can tell the time
anywhere and read a page with Studio's own reader. A **web toggle** in the
composer (Off, Auto, or a provider) lets it search the web with Bing, Google
(Gemini grounding), Brave or Claude's own search. Bing and Google answers are
shown exactly as they come back, as their terms require. Agents can also read
files from a folder on the machine Studio runs on (`STUDIO_LOCAL_FILES_DIR`).
Answers list the pages, searches and files they used; setup is in
[deploy/web-search](deploy/web-search/README.md).

Chat also submits runs to **Airflow, Databricks Jobs, dbt Cloud, Spark on
Kubernetes, and Ray Jobs**, asked for in plain English: **"kick off the daily sales
pipeline on Airflow"**, **"run /opt/jobs/etl.py on Spark on Kubernetes with image
my/spark:3.5 with args --day 2026-11-01"**, **"run `python etl.py` on Ray"**, **"run
Databricks job 123"**, or **"run dbt job 456"**. Supply parameters as JSON, or
open **Run on Airflow / another platform** in the composer to choose a platform
and enter its payload. Every external run requires an administrator's approval
in Jobs. **"Check job status"** follows the selected run; the chat card
also refreshes its status, logs, and quality checks. These commands address
existing DAGs/jobs or an explicit job definition with deployed code; they do
not publish a chat answer as an Airflow DAG or execute generated Python.

For a **new dependency-aware pipeline**, ask **"build an Airflow pipeline"**
and describe the input, transformations, duplicate key/winner rule, and explicit
output tables. Chat drafts supported SQL tasks and their dependencies, asks
about missing details, and offers **Submit for approval** and **Download DAG**.
For either pipeline build path, you can explicitly select one administrator-
registered GitHub repository and up to three pages from configured Confluence
spaces. Studio reads a bounded snapshot of those sources to inform planning;
it never runs repository scripts or page code. The usual SQL checks and, for
Airflow, administrator approval still decide what can execute.
Its SQL checks are static: unlike a read-only bundle, a DAG draft has **not run**.
Successful private recipes can be retrieved for the same or a similar prompt;
exact reuse is revalidated, and changed requirements need model adaptation and
fresh validation. A failed or unconfirmed adaptation is not made runnable.
See [Natural prompts → reusable Airflow SQL DAGs](#natural-prompts--reusable-airflow-sql-dags)
for the supported scope and deployment requirements. This path is implemented
and locally tested. The [portable runtime guide](deploy/portable/README.md)
packages the required Studio worker, Airflow 3, Agent Lightning, recovery-model,
storage, and cloud/Kubernetes contracts; its target-cloud build and live smoke
tests remain operator acceptance gates.

---

## Architecture

```mermaid
flowchart TB
    subgraph client["Browser — React + Vite · light Fluent / Data-Formulator UI"]
        chat["Chat + Canvas + encoding shelf<br/>ask · fields→channels · pin · cross-filter"]
        views["Semantic layer · Autopilot · Jobs<br/>Governance · Agents · Dashboards"]
    end

    subgraph api["FastAPI — one origin, API at /api/*"]
        subgraph tiers["Answer tiers, in order"]
            sem["semantic.py<br/>metric layer · one definition of truth"]
            qc["qcache.py · semantic cache"]
            route["router.py · learned-scope cascade"]
        end
        subgraph agents["Agent layer"]
            orch["orchestrator.py · planned DAG / fan-out"]
            agent["agent.py · LangGraph ReAct"]
            auto["autopilot.py · proactive agents"]
            sup["supervisor.py · risk + human-in-loop"]
        end
        vsql["queries.verify_sql · dashboards · catalog<br/>freshness · cache · supervised reads"]
        gate["gateway.execute — the ONE data gate<br/>rbac · guard (SQL / Cypher) · limit · governance · audit"]
        jobs["jobs.py · durable queue + worker<br/>chat turns · autopilot / M365 tickers (leased)"]
        subgraph learn["Agent Lightning · learning"]
            light["lightning.py · rollouts + reward<br/>+ delivery to an Agent Lightning server"]
            tr["trainer.py · rollout stream + adapter registry"]
            emb2["embed.py · Harrier"]
            sess["sessions.py · serialize + prompt cache"]
        end
    end

    subgraph state["State + cache"]
        pg[("PostgreSQL")]
        redis[("Redis · tile cache")]
    end

    subgraph data["Data connectors — run_query reachable only inside the gateway"]
        src[("demo · Snowflake · Databricks<br/>Neo4j · Power BI · marketing")]
        obj[("Object store · S3 / Azure / GCS<br/>DuckDB views")]
        bq[("BigQuery · cost-capped")]
    end

    subgraph selfh["Self-hosted BitNet loop (CPU, self-hosted)"]
        trn{{"trainer worker · scripts/train_online.py<br/>reward-filtered SFT / DPO LoRA"}}
        srv{{"serving unit · gateway + vLLM / BitNet.cpp"}}
    end

    subgraph ext["External"]
        llm{{"Frontier LLM · Claude / GPT (BYOK)"}}
        harr{{"Harrier · embeddings"}}
        mcp{{"MCP servers · built tools sandboxed"}}
        plat{{"Platforms · Airflow / Databricks Jobs<br/>dbt Cloud / K8s-Spark / Ray Jobs"}}
    end

    client -->|JWT| tiers
    tiers --> agents
    sem --> vsql
    vsql --> gate
    agents --> gate
    jobs -->|runs turns + tickers| agents
    jobs --- pg
    auto --> sup
    route <--> llm
    route <--> srv
    gate --> data
    obj -. spark output auto-registers .-> data
    agents --> learn
    light --> tr
    tr -->|rollouts| trn
    trn -. LoRA adapters .-> srv
    emb2 <--> harr
    agent -. tools .-> mcp
    sup -. governed run .-> plat
    api --> pg
    api --> redis

    classDef store fill:#1f6f4a,stroke:#2e9e6b,color:#fff
    classDef extc fill:#2b4a7d,stroke:#3d6bb3,color:#fff
    class pg,redis,src,obj,bq store
    class llm,srv,trn,harr,mcp,plat extc
```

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

### How a question becomes a chart

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant API as FastAPI
    participant S as Semantic layer
    participant R as Router · cache/BitNet/frontier
    participant A as Agent (LangGraph)
    participant G as gateway.execute · RBAC+guard+gov+audit
    participant W as Warehouse
    participant L as Agent Lightning (trace now, server via the queue)

    U->>API: "revenue by region"
    API->>S: resolves to a defined metric?
    alt in the semantic layer
        S->>G: compiled canonical SQL (no model)
    else novel prompt
        API->>R: cache hit? BitNet learned it? else frontier
        R->>A: prompt + source skill file (RBAC-scoped)
        A->>G: run_sql(SELECT …)
    end
    G->>G: RBAC · read-only (SQL or Cypher) · allowlist + namespace · LIMIT
    G->>W: execute (live — data changes every time)
    W-->>G: columns + rows
    G->>G: governance deny / mask / cap · audit_log(action = purpose)
    G-->>API: rows + chart
    API->>L: record rollout (prompt, sql, reward) + queue its delivery
    API-->>U: answer + chart on the canvas
```

### Answers, Copilot-style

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

### Auto — the question picks its source and tables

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

---

## Semantic layer — one definition of truth

Left to itself, the agent writes SQL from scratch for every question. That makes
"revenue" a moving target: two phrasings of the same question can compile to
different SQL and return *different numbers*, and nobody can say how any figure
was computed. That's the classic self-serve-analytics failure — the numbers are
fast but untrustworthy.

The **semantic layer** (`semantic.py`) fixes it. An admin defines each metric and
dimension **once**, in YAML:

```yaml
models:
  - source: demo
    table: sales
    metrics:
      - name: revenue
        agg: sum
        expr: revenue
        synonyms: [sales, turnover, income, earnings]
    dimensions:
      - name: region
        expr: region
        synonyms: [geography, area, market, location]
      - name: month
        expr: order_date
        grain: month              # truncated per the source's SQL dialect
        synonyms: [over time, monthly, trend]
```

Now a chat turn tries the semantic layer **first** (a tier ahead of the cache,
the BitNet router, and the frontier agent). A deterministic resolver maps the
prompt to defined metrics/dimensions (whole-word + light-stem synonym matching —
it never *force-fits*), and a dialect-aware compiler produces the one canonical
SQL. `revenue by region`, `sales across geographies`, `turnover by market`, and
`income by location` all resolve to the same metric+dimension and compile to
**byte-identical SQL → identical numbers**. Anything the layer can't resolve
returns nothing and falls through to the agent, untouched.

Because it's deterministic it needs **no model at all** — the governed metrics
work with no API key, and can't drift. And it decides only *what* to compute:
the compiled SQL still goes through `queries.verify_sql` — a thin wrapper over
`gateway.execute(…, "verify")` — so **RBAC, the query guard, and governance
masking apply exactly as they do to any query**, and the run is audited. The
layer never widens access.

The answer is labelled **▣ Semantic layer** in chat and carries its own
definition note ("revenue = SUM(revenue) · by region"), so a number is never a
black box. Admins edit the YAML under **▣ Semantic layer**; everyone can browse
the metric catalog and type a prompt to preview the exact SQL it compiles to
(`POST /semantic/compile`, no execution) — the consistency guarantee, made
inspectable. The active model document is a DB fact, not a per-process one:
`models_for()` and `catalog()` re-check the newest applied model's
`(id, applied_at)` at most once per `STUDIO_SEMANTIC_REFRESH_S` (default 5 s)
per process and reload when it differs, so an edited definition reaches every
replica within that interval instead of leaving two workers compiling the same
metric from two different definitions.

```mermaid
flowchart LR
    Q["prompt"] --> R{resolves to a<br/>defined metric?}
    R -- yes --> C["compile canonical SQL<br/>(deterministic, no model)"]
    C --> V["verify_sql → gateway.execute<br/>RBAC + guard + governance + audit"]
    V --> ANS["▣ Semantic layer answer"]
    R -- no --> AG["cache → BitNet → agent"]
```

---

## The agent platform

### A named crew, not one model

Every connected source gets its own **worker agent**, briefed by an
auto-generated *skill file* (`skills.py`) that lists only the tables the current
user's role may touch. For each cross-source user prompt, three tool-less
planning agents start concurrently and independently: a source mapper, a
dependency planner, and a minimal-graph planner. Each gets only the same root
prompt and RBAC-filtered source roster—never chat history, another planner's
output, tools, or shared scratch state—and proposes a complete DAG. The server
strictly validates every proposal and deterministically elects one whole graph
by structural agreement. It never splices proposals, and planner-authored task
prose is discarded before workers run. The former supervisor node is therefore
a deterministic formation gate, not a single LLM deciding the topology.

While executing the selected graph, a worker can call
`spawn_data_agent` to request one or more specialized children. The call does
not execute anything: it writes a narrow `{source, task, context, reason}` request
to a node-local inbox. After the worker finishes, the server validates the
request against the same roster and hard depth/fan-out/total-node budgets, mints
the child id, and schedules it in the next wave. Model output can never choose a
role, credentials, tools, executable task prose, dependencies, or a new source
permission. Planner calls have a bounded 30-second council deadline by default.

Independent nodes run in parallel (with one active node per connector instance);
a child using `context=parent_rows` starts only after its parent succeeds and
receives a bounded, explicitly data-only projection of those rows. A child using
`context=none` records spawn lineage without copying data. Failed/skipped parents
cannot spawn. Every worker in the graph, including seeds, uses a closed
graph-worker tool profile: guarded SQL, charts, freshness, and read-only
knowledge search, but no email, durable-memory mutation, or unclassified MCP
tools. The graph is therefore actual scheduler state, not a UI diagram
constructed after the fact. Its serialized form exposes
typed `spawn`, `data`, and terminal `result` edges for audit and observability.
For background chat, the existing fenced durable job owns the whole graph turn:
claim loss aborts at a wave boundary and the new owner replays the read-only
turn from its durable root request. Intermediate rows are intentionally not
checkpointed to a second store. Synchronous chat remains request-scoped.
Row-conditioned and runtime-spawned child prompts are redacted before trace
persistence and excluded from shared Agent Lightning/BitNet training. Migration
14 scrubs the same reference blocks from traces written by older DAG builds.
Terminal Aggregator conditioning is reduced to the root prompt and blocked at
the remote Agent Lightning boundary, including legacy queued traces, because
worker answers and SQL may contain tenant data. Successful independent seed
workers remain reusable training examples because they receive the exact root
prompt—no planner rewrite—while dependent nodes remain excluded.

The terminal **Aggregator** either synthesizes the workers' answers or, for a
`combine="table"` plan, sends every verified part through the guarded in-memory
blend path and returns one table. Table membership is frozen from the validated
seed plan; a runtime diagnostic child can inform the reasoner but cannot insert
itself into the join. A partial or failed blend is reported as a failure, not
presented as a complete table. The successful combine statement is
retained as `blend_sql` provenance, not ordinary replayable warehouse SQL: its
input tables exist only inside that request's locked-down DuckDB, so chat does
not mislabel it as a refresh action or reusable pipeline.

Planning is a safe optimization, not an availability dependency: provider
failure and malformed, cyclic, duplicate-source, or out-of-roster proposals are
isolated to the planner that produced them. The remaining valid council members
can still form the graph; if none survive, Studio falls back once to the classic
all-accessible-source parallel fan-out. Formation metadata retains only planner
identity, status, node/edge counts, selection, and agreement—never proposals,
hidden reasoning, task prose, or provider errors. If that safe fallback would
exceed the runtime agent budget (24 in an open swarm, 12 closed), the turn asks for a narrower source scope before any
worker runs; it never truncates sources or silently bypasses the budget.
`STUDIO_AGENT_DYNAMIC_SPAWN=0` keeps the validated seed DAG but removes the
delegation tool; `STUDIO_AGENT_GRAPH=0`
forces the classic path. The current BitNet adapter deliberately does not receive
the delegation tool because its trained action contract covers guarded SQL and
charts only. When BitNet is selected, the configured frontier model runs the
independent planning council. BitNet may execute independent seed nodes because
they receive the exact root prompt; dependency-context nodes and the terminal
reasoner escalate to the frontier, and a failed independent BitNet worker is
retried once on the frontier. BitNet itself needs a separate, versioned
spawn-action training stream before it can delegate safely. The verified-SQL
path is served by a **SQL verifier**. `roster.py` gives each a
stable name, so every answer reports which agent(s) ran and each executed node's
rollout is attributed to it.

```mermaid
flowchart LR
    q["Question"] --> p1["Source mapper"]
    q --> p2["Dependency planner"]
    q --> p3["Minimal graph planner"]
    p1 -->|"proposal"| plan{"deterministic validation<br/>+ whole-plan election"}
    p2 -->|"proposal"| plan
    p3 -->|"proposal"| plan
    plan --> w1["Postgres agent<br/>top accounts"]
    w1 -->|"spawn_data_agent request"| gate{"server validates<br/>roster + budgets"}
    gate -->|"bounded parent rows"| w2["Snowflake child agent<br/>spend for those accounts"]
    plan --> w3["Databricks agent<br/>inventory"]
    w1 --> agg["Reasoner / table combiner"]
    w2 --> agg
    w3 --> agg
    agg --> ans["one answer or<br/>one guarded blended table"]
```

The skill file carries a fingerprint of `(dialect, allowed tables, schemas)` and
rebuilds itself the moment a schema or a role's access changes — the **Skill
files** view shows exactly what each agent knows.

### Open swarm — agents that talk to each other

By default the graph runs as an **open swarm** (`STUDIO_AGENT_SWARM=open`).
The workers on one answer share a live board (`SwarmBoard` in `agent_graph.py`):

- **Findings go up as soon as an agent finishes:** its answer, column names,
  row count and up to 5 clipped rows. Any agent can build on any other's
  result, not only on a declared upstream. A failed agent is posted as a bare
  `failed` status, with no connector or provider error text.
- **Agents talk while they work.** A frontier worker starts with a briefing of
  who else is on the question and the newest posts it can see. It gets two
  tools: `post_to_swarm`, to send a note to everyone or to one agent by source
  name, and `read_swarm`. Agents that run at the same time can ask and answer
  each other inside one wave. Nothing waits on a reply.
- **Spawning opens up.** The budgets are settings instead of constants:
  24 agents per answer, depth 4, 4 children per agent and 6 spawn requests per
  agent by default, each clamped to a hard ceiling (64 / 8 / 8 / 12).
- **Council children hear their parent.** A child spawned under the planning
  council still runs a server-written task on the exact root request. Its
  parent's request now reaches it as a board message addressed to it: data,
  never the task.

What stays shut:

- **What may be read.** Every author on the board is a worker in the same
  user's turn, querying through its RBAC-filtered connector. The board moves
  nothing across a permission boundary.
- **Posts are quoted data, not instructions.** Each read returns posts as JSON
  lines inside a frame that says so: 600 characters a post, 6 posts and 6 reads
  per agent, and `STUDIO_SWARM_MAX_POSTS` (default 48) for the whole answer.
  Whitespace is collapsed, so no post can fake the frame's end.
- **No new capabilities.** A post cannot query, spawn or change a task. Graph
  workers keep the closed tool profile, and spawning still passes the server
  broker.
- **BitNet stays out.** Its trained contract is guarded SQL and charts, so it
  gets no board. Keyless workers get none either. Their findings are still
  posted, because the server writes those.
- **Training data stays faithful.** A worker that was shown another agent's
  post acted on something its recorded prompt doesn't contain. Its trace is
  marked `graph.swarm`, redacted to the root prompt and kept out of shared
  training and Agent Lightning. So is the turn's own trace.
- **The planning council stays independent.** Its election compares
  proposals, and proposals that copied each other would not be a vote.

The answer's `graph` carries a `swarm` block: the limits, counts, and a
transcript of the messages and requests, with typed `message` edges between
agents. Findings in the transcript keep only status, row count and columns:
their rows are already on the panels, and row retention must reach them. The
live activity feed names who sent what to whom. Arrival order isn't
deterministic, so node ids are stable but the transcript's order is not.
`STUDIO_AGENT_SWARM=closed` restores the bounded graph described above, with
no board.

### Verified SQL library

The agent writes SQL; a user can edit it, **verify** it (RBAC + guard + real
execution), and only then save it with the requirement prompt that produced it.
Verification is a hard gate — a query that doesn't run is never stored, and
re-running a saved query re-validates against the *runner's* role, so the
library can never become an RBAC bypass. `verify_sql` itself is a wrapper over
`gateway.execute` with purpose `verify`, so every verification — the verify
button, save / re-verify, a saved query's `/run`, and the internal callers in
blend, autopilot, flow, pipelines and the semantic layer — leaves a `verify`
row in the audit log (`ok=0` with the error on rejection or failure).

**Chat consults the library first.** Precedence in every mode is: certified
semantic definitions → **verified SQL** → the plan cache → the agents
(`verified_sql.py`).
- **Candidates:** the asker's own verified queries and those shared with the
  organization, on the same source.
- **An exact match** has the same intent, the same values (numbers, years,
  quoted strings) and the same ranking direction. It is re-run as the asker,
  through the gateway with purpose `verified_sql`, and the answer names the
  query.
- **A related question** gets the saved SQL as a starting point the agent
  adapts and verifies. It is never executed as the answer.
- **Dependencies:** a query is linked to the metadata graph by the tables it
  reads. If one is gone, it is *broken*: never used, and badged in the
  library. If a semantic definition on its tables changed after it was
  verified, it may only guide.
- **Search by meaning:** with Harrier configured, requirements are matched by
  meaning too. They are embedded on save and re-embedded when a requirement
  is edited.
- **Verified is not certified.** It means the query was authorized and ran
  when it was saved, and the answer says so.

### Data freshness — "as of when"

Studio reads live data on every question, but it doesn't own the warehouse's
ingestion (dbt / Fivetran / Airflow do). It answers *"how current is this?"*
from what each table records about itself: `freshness.py` detects the best
freshness column — a load/ingest stamp (`loaded_at`, `snapshot_date`, `_ts`)
beats a business date, time-*typed* columns beat date-*named* ones (TEXT dates
are common) — and reads `MAX(col)` + row count through the gateway like
everything else (RBAC, guard and governance apply; the probe is deliberately
*not* audited, because a 30-table fan-out must not write 30 audit rows). Load stamps and record dates are labeled
distinctly: *when the pipeline last wrote* vs *the newest business date
present*. Surfaced three ways: a `data_freshness` agent tool (ask "as of when
is this data current?" in chat), a 🕒 button per source in the **Skill files**
panel, and `GET /freshness/{source}`. Honest limit: it reports what's *in* the
tables — a silently failed pipeline shows up as a freshness value that stops
advancing, not as a schedule alert.

### Autopilot — agents that act on a trigger

An Autopilot agent has a goal ("summarize revenue by region and flag anything
unusual"), a scope (a source and optionally its tables) and a trigger. It
runs as its owner, re-checked on every run, so it never reads more than the
owner may (`autopilot.py`).

**Triggers**
- **Schedule:** every N minutes, hours or days.
- **Threshold:** a certified metric or a SQL value crosses a rule. It fires
  when the condition becomes true, not again while it stays true.
- **New data:** a table's newest row moves past the one seen before. The
  first check only records where to start.
- **Manual:** on **run now**.

**Answers.** A run answers its goal in the order chat answers a question, so
a scheduled report and a chat answer agree: a certified metric's definition,
then an exact verified query, then the agent. A tier's answer counts only
when its SQL stays inside the agent's tables.

**Writes need approval.** An optional action (a SQL script, Spark job or
platform run) is proposed to the supervisor and waits for an admin in Jobs.
It never runs on its own. If the proposal fails, the run says so.

**What you see**
- **Every card says what its last check found:** "not met (334,200)",
  "watching for rows newer than 2026-10-16", or, in red, "couldn't check:
  the threshold SQL reads tables outside this agent's scope". A check that
  doesn't fire writes no run.
- **A check that starts failing is one failed run, then a red line.** It is
  not a new failure every poll.
- **Every table a SQL reads counts,** comma joins and CTEs included, so an
  agent's declared tables hold.
- **Alerts.** A run the agent started itself is an alert until its owner
  reads it:
  - the sidebar shows **🔔 N new Autopilot alerts** even with Tools &
    settings collapsed;
  - the Autopilot screen opens with the unread ones, and **open** shows the
    run in full: its text, charts, data (the first 200 rows), SQL, where
    the answer came from, and any action awaiting approval;
  - alerts are the owner's own, an admin's included; **run now** is not an
    alert.
- **History.** Each agent keeps its newest 200 runs. Changing a trigger or
  its tables starts the watch over.
- **Email.** The owner is also emailed when SMTP is configured.

**From chat.** The chat, and the D3 & artifacts window, create agents too:

- **Ask in words.** A message that asks for something to happen again
  becomes a proposed agent card, not a one-off answer:
  - "every morning show me revenue by region" (a schedule);
  - "alert me when revenue drops below 1M" (a threshold);
  - "whenever web_traffic gets new rows, summarize visits by page" (new data).

  The card shows the trigger, goal, source and name, all editable, and an
  agent is created only when you press **✓ Create agent**. Leave **Run once
  now** ticked to get the first answer straight away.
- **⏱ Automate** on any answer opens the same card for that question: daily,
  on the same source.
- **Recognizing a request** is deterministic (`autopilot_intent.py`), so the
  same words always propose the same agent.
  - "every day" alone doesn't count; it needs a cue: the schedule comes
    first, a time of day or weekday ("every morning", "every Monday"), a
    delivery ("send me"), or a report or monitoring word.
  - Ordinary questions stay questions: "show daily revenue", "orders each
    day", "what was in the report every day last week?".
- **Every run is posted back to that chat** as an ordinary answer, under a
  "✦ Autopilot · name" line, with its charts, data, downloads and canvas.
  - A run that fails posts why it couldn't run.
  - The chat is marked unread (the sidebar's blue dot) unless you started the
    run yourself.
- **Visual agents.** An agent made in the D3 & artifacts window draws its
  answers with D3 (custom visuals included). Its card on the Autopilot
  screen is tagged 🎨 D3 and links back to its chat.
- **Permissions.** Only someone who can edit a chat can point an agent at it,
  and a run is never posted to a chat its owner can no longer edit.

### Planning context for DAG drafts

An admin can register GitHub repositories from the **GitHub tile in Data
Connections** (also available in Governance). Builders can then select a
repository and up to three Confluence pages in Chat when drafting an Airflow
DAG. The selected repository's allowlisted pipeline files and the selected
pages' text become **bounded, untrusted reference context** for the model, with
repository commit/page-version provenance in the draft. A URL in the prompt
cannot register a repository, choose a different site, or grant access. A
failed fetch or missing planning model blocks a source-backed draft instead of
claiming to have used material it did not read. Source selection is a planning
input, not a command to clone, import, deploy, or run code from GitHub or
Confluence; execution uses the separately approved, trusted-compiled Airflow
DAG path below.
Selected file excerpts and page text are sent to the configured planning
model provider, which may be external; choose only material approved for that
provider and the intended Studio users.
The GitHub registry is global: treat eligible files in a registered repo as
readable by every Studio analyst who can build pipelines. Register only repos
appropriate for that audience and give `GITHUB_TOKEN` read-only access. Studio
redacts lines matching common credential markers, but this cannot guarantee
arbitrary secrets are absent. Likewise, analysts can select pages readable by
the Confluence service account within the configured spaces; scope that
account and allowlist accordingly.

Read-only SQL pipelines — the Pipelines screen, Pipeline flow, and the
pipeline card chat attached to every data answer — were removed: they re-ran
SQL on demand but kept no results and had no schedule, so asking again did the
same job. Drafts saved in old conversations are history. Each stored step is
still checked against the reader's **current** role before it is shown
(`stored_access.py`, the same rule chat applies to every stored statement), and
none of them can run.

### Natural prompts → reusable Airflow SQL DAGs

`chat_workflows.py` connects natural requests to `pipeline_dags.py`'s typed plan,
`airflow_dags.py`'s trusted compiler, and `workflow_runs.py`'s supervised runner.
Analysts and admins can draft a graph of up to 12 tasks on **one selected SQL
source**. Supported statements are read-only `SELECT`/`WITH`,
`CREATE TABLE <output> AS SELECT`, and `INSERT INTO <output> SELECT`.
Each materialized output must be named explicitly, permitted by the caller's
role, and produced by one task. A downstream reader must depend on its producer;
cycles, unknown dependencies, duplicate tasks, and cross-namespace references
are refused. Existing output tables are never overwritten: CTAS needs a new
destination, and append requires an existing destination and fresh approval.
Dependencies order tasks; materialized tables carry data between them. A
read-only SELECT does not implicitly pass its rows to the next task. Compiled
tasks disable result XCom pushes, and learning stores recipes/outcomes, not
copies of warehouse result rows.

The planner needs a working model and the actual authorized input schema. It
asks for missing source/output names, deduplication keys, winner rules, and
create-versus-append intent; it does not substitute a generic SQL preview for
an ETL request. There is **no arbitrary model-written Python, shell, MERGE,
UPDATE, DELETE, multi-source DAG, backfill, or recurring schedule** in this
contract. Parameter values are concrete reviewed SQL constants, not runtime
Jinja templates or a string-replacement mechanism.

A selected GitHub repository or Confluence page can inform this plan, but its
text has no authority over source/table permissions, SQL shape, dependencies,
destinations, or approval. Selection does not execute existing repository DAGs
or scripts. To trigger an **already deployed** Airflow DAG, use the separate
explicit external-run command; to turn a natural-language request into a new
DAG, review and submit the generated SQL plan for approval as described below.

**Validation is not execution.** Planning checks SQL shape, input/output RBAC,
the connector's namespace, dependencies, and current governance without running
the SQL. Inputs requiring Studio's masking, denied-column handling, or result
row limits are refused on this external path because Airflow cannot apply those
gateway transformations. Use the governed read-only path or an independently
governed warehouse view. Static checks cannot prove database privileges,
statement success, or the business correctness of a deduplication rule; the
administrator must review the actual SQL and destination before approval.

The execution sequence is:

1. Chat returns a draft and downloadable DAG; nothing is published or running.
2. **Submit for approval** creates an immutable supervised request. An admin
   approves it in **Jobs**. Approval is saved together with a durable publication
   job; `approved` means waiting for that worker, not published or running.
3. The publication worker rechecks current requester permissions and the
   artifact fingerprint. The trusted compiler publishes a content-addressed `.py` DAG file into the
   configured shared folder without overwriting another file. Airflow runs that
   generated wrapper, not arbitrary model-written code. DAGs are manual-only
   (`schedule=None`, `catchup=False`, automatic task retries disabled).
4. The durable worker waits for Airflow registration and an unpaused DAG, then
   makes one trigger attempt. A lost/uncertain trigger response escalates for
   human inspection; it is not automatically retried. Status GETs never trigger
   a run. Chat/Jobs display publication, launch, and execution as separate states.
5. The worker records the actual terminal outcome, even after chat closes.
   **"Repair this pipeline"** includes the observed failure in a new plan; the
   correction needs fresh approval. Its terminal `airflow_dag` action stores
   the complete plan and `repairs_run_id` for later prompt retrieval and, when
   private trajectory collection is enabled, the typed five-contract corpus.
   A plain repair follow-up retains the original
   business requirement as its learning prompt, so a future matching request
   finds the corrected recipe rather than an example named only "fix it".
   Exact recipes still need current validation;
   similar requests need adaptation, and unchanged failed SQL is not a repair.

**Example** (only if the selected PostgreSQL source really exposes these columns
and your role permits both new outputs):

> Build an Airflow pipeline on postgres. Read sales for 2026-09-10 using
> order_date. Deduplicate by order_id: keep the greatest updated_at, breaking
> ties with the greatest unique ingestion_id. Create sales_clean_20260910 as a
> new table. Then create revenue_region_20260910 from that output, summing
> revenue by region. Do not overwrite or append to any existing table.

Review the SQL/dependencies, submit, approve in Jobs, then ask **"check pipeline
status"**. For a later date, explicitly give its new date and output names;
Studio can adapt an eligible prior success, then validates and requests approval
again. An old CTAS output already existing can make an exact rerun need input
without discarding that success as an adaptation example; current security and
dependency checks still apply before it is offered to the planner.
Re-running CTAS against its already-created output is not idempotent;
appending the same rows can duplicate data. Neither is silently converted to an
overwrite or an upsert.

**Agent-owned recovery.** New chat pipeline executions enroll in a durable,
two-attempt recovery policy. A known failed run queues an Agent Lightning v1
rollout using `app.recovery_planner.PipelineRecoveryAgent`; Lightning's local
controller launches it and injects the rollout-specific model proxy and event
endpoints. The agent returns `retry`, a typed `repair`, or `escalate`.
Studio does not substitute a local LLM if Lightning is unavailable. Missing
configuration, invalid decisions, expired diagnosis, or exhausted budget stop
automatic recovery with a visible reason. Model/queue polling does not consume
the execution-attempt budget.

Studio rechecks current permissions and the returned recipe before execution.
Read-only SQL retries can execute automatically. Read-only Airflow corrections
can inherit the original recorded approval only within its original read-table
scope. Write-capable corrections require **fresh administrator approval**;
partial CTAS/INSERT execution is not assumed rolled back. An unknown/uncertain
trigger never enters automatic recovery, and another trigger is never sent
just because its earlier HTTP response was lost. A recovery has separate run
identities and retains the failed parent. Its actual execution reward is also
posted to the **same Lightning diagnosis rollout**, not awarded merely because
the agent produced an answer. The ordinary immutable `agent_traces` records
and successful-recipe retrieval remain in place. No trainer or BitNet weight
update is started by this loop.

Recovery requires `STUDIO_AGL_URL`, `STUDIO_AGL_TOKEN` when the server requires
authentication, and `STUDIO_AGL_RECOVERY_MODEL` naming a model registered with
the Lightning gateway. `STUDIO_AGL_RECOVERY_TIMEOUT_S` defaults to 300 seconds
(bounded to 30–900). Run a trusted Lightning **local controller** with this
backend package importable, alongside Studio's durable worker. The portable
single-server wrapper registers the configured recovery model, restores and
snapshots Agent Lightning 1.0.1's process-local history, and fails closed if a
second server tries to own the same state:

```sh
python scripts/run_agent_lightning.py server
python scripts/run_agent_lightning.py controller
python scripts/run_agent_lightning.py check
python scripts/run_agent_lightning.py controller-check
```

Configure controller authentication through its deployment secrets. The
recovery agent makes model calls only through the controller-injected
`AGL_OPENAI_BASE_URL` and posts decisions to `AGL_EVENT_URL`; it does not need
warehouse credentials or Studio database access. This implementation supplies
a local-agent class and a single-server/local-controller deployment, not a
distributed controller or horizontally scalable Lightning store. See the
[portable runtime guide](deploy/portable/README.md), Microsoft's
[v1 execution model](https://microsoft.github.io/agent-lightning/stable/05-basics/)
and [controller configuration](https://microsoft.github.io/agent-lightning/stable/30-controller-configuration/).
Tests exercise the real rollout/event routes and controller class entry point
with a stub model; no live controller, model backend, or Airflow service was
deployed by these tests. The frontend shows recovery separately from the failed
parent, including the current attempt, reason, and correction job/run.

**Airflow operator setup** is required before publication, independently of BitNet:

- Configure the Studio source and an Airflow connection pointing to the **same
  database/catalog**, with distinct least-privilege identities. Set, for example,
  `STUDIO_AIRFLOW_CONNECTIONS_JSON='{"postgres":"studio_postgres"}'`. The mapping
  is operator-owned; model output cannot choose credentials or connection IDs.
  Operators must verify the endpoints really match; an ID mapping alone does
  not prove that. For materializing PostgreSQL pipelines, set
  `STUDIO_AIRFLOW_OUTPUT_SCHEMA=pipeline_output`, require generated destinations
  and dependency-output reads to use that qualifier, grant only the Airflow
  identity write access there, and give its connection a source-first
  `public,pipeline_output` search path so stale outputs cannot shadow inputs.
  Studio's connector remains SELECT-only and pinned to `POSTGRES_SCHEMA=public`.
  Pin database `statement_timeout`/`lock_timeout`, revoke the writer's access to
  unreviewed user-defined functions, and set a bounded Airflow task timeout.
- Set `STUDIO_AIRFLOW_DAGS_DIR` to an **existing absolute non-root directory**
  shared with Airflow's DAG processor, writable by the Studio execution process
  and readable by Airflow, with no symlink path components. Merely creating a
  directory in an unrelated Railway container does not publish a DAG to Airflow.
- Configure `AIRFLOW_URL`, its authentication, and `AIRFLOW_API_VERSION`; install
  Airflow's common-SQL provider and the database provider for the mapped
  connection in the Airflow runtime.
- Keep the durable worker running (`STUDIO_WORKER_MODE=thread`, or `external`
  with `python -m app.worker`) with the same application database, mapping, and
  shared-folder access. No worker means no registration/trigger/terminal monitor.

Local tests cover typed planning, guards, compilation, immutable publication,
approval, mocked Airflow lifecycle, and learning/reuse. **A real Airflow runtime
and Docker/container deployment have not been exercised for this path**;
provider imports, shared mounts, real credentials, and execution must be smoke
tested in the target environment. The [portable deployment assets and acceptance
checks](deploy/portable/README.md) make those requirements explicit. Nothing in
these tests deploys a service or proves that the live demo has this configuration.

### Training the whole prompt-to-pipeline policy

Studio now has a separate, typed training path for the orchestration decisions
that cannot be represented as one SQL tool call. It records exactly five
versioned contracts:

| Contract | Label comes from | When it is eligible |
|---|---|---|
| `airflow_dag` | The complete validated DAG, including every task and dependency | After a real terminal platform outcome; success is reward `1`, failure is `0` |
| `agent_graph` | The independent planner council's selected seed topology | After the governed graph ran; dynamically spawned children remain outcomes, not rewritten planning labels |
| `recovery_decision` | Agent Lightning's `retry`, typed `repair`, or safe `escalate` decision | Escalation is terminal and safe; retry/repair waits for the child run's physical outcome |
| `aggregator_output` | The frontier aggregator's answer plus server-owned citations | Only when every contribution is cited and numeric/lexical grounding passes |
| `dependent_agent` | The exact server-built prompt actually sent to a provider worker | Only with bounded, real upstream rows; failed/deterministic previews are excluded |

```mermaid
flowchart LR
    prompt["Natural-language request"] --> runtime["Governed runtime<br/>planner · graph · Airflow · Lightning recovery"]
    runtime --> outcome["Observed topology, evidence<br/>and terminal outcomes"]
    outcome --> store[("policy_trajectories<br/>Fernet ciphertext · HMAC scope")]
    store --> trainer["Five-way balanced SFT or DPO<br/>full-context · no truncation"]
    trainer --> candidate["Private PEFT candidate"]
    candidate --> gate{"Pinned independent evaluation<br/>all five · task + safety · no regression"}
    gate -->|pass| registry[("trajectory_policy registry<br/>exact scope + artifact provenance")]
    registry -. "mount + attest + acknowledge" .-> isolated["Dedicated policy gateway"]
    isolated -. "live invocation deliberately dormant" .-> runtime
```

This is not the global SQL adapter. Complete inputs/targets are encrypted in
the application database; plaintext user, tenant, run, and evidence identifiers
are replaced by keyed identities. `STUDIO_TRAJECTORY_TRAINING=off` is the
default. `user` mode can collect all five contracts and is the only promotable
scope. `tenant` mode records only the three contracts without raw worker
evidence and is intentionally offline-only. A user-scoped trainer can read only
that exact scope through the admin endpoint.

The private trainer keeps mode-0600 cursor, pending, cumulative replay,
candidate, and release-manifest files on its own volume. It tokenizes complete
examples without truncation, requires enough new eligible data from every
contract, balances the final dataset equally, and supports reward-filtered SFT
or exact-prompt DPO. A pending example must actually appear in the selected
dataset before a successful release can consume it.

Training is not activation. The portable Compose profile and Kubernetes Job run
one `--defer-publish` round, then stop. An operator must convert the PEFT output
to the serving runtime's real artifact, evaluate those exact final bytes against
the immutable five-contract suite, publish the digest/provenance, mount and
attest the same identity, and only then acknowledge the release so the cursor
can advance. See [the trainer guide](scripts/README-training.md) and the
[cloud-neutral portable deployment](deploy/portable/README.md).

That identity includes the trainable repository, a full immutable model commit
actually passed to every Transformers load, and the SHA-256 of the exact base
artifact measured by the supervised policy gateway. A mutable model name is not
promotion evidence, and vLLM/unattested gateways cannot serve this strict path.

The registry and dedicated gateway are prepared, but **this build does not call
the external trajectory-policy endpoint at runtime**. Frontier planners and
aggregators continue to serve live traffic, while Agent Lightning remains the
live recovery controller. This avoids silently exporting upstream result rows,
failure diagnostics, or private prompts merely because an adapter was
published. Enabling live learned-policy inference needs a separate reviewed
disclosure and execution boundary; setting an endpoint alone does not do it.

Private-corpus retention is currently operator-managed. Turning
`STUDIO_TRAJECTORY_TRAINING` off stops new collection, but it does not delete
existing encrypted database rows, a trainer's cumulative plaintext replay and
diagnostic JSONL, candidate adapters, or externally published immutable
artifacts. Candidate files are owner-only (`0700` directories / `0600` files),
but Studio does not yet provide a coordinated exact-user purge across those
stores. Do not enable collection where an automated deletion SLA is required;
removing that data and revoking its registry release is a separate destructive
operator procedure.

### Spark job submissions

A supervised `spark_job` (submitted from Jobs or proposed by an autopilot
agent) posts a Databricks Jobs 2.1 run-submit body. `validate_submission()`
runs at the top of `submit_spark_job()`, before any HTTP call: unique task
keys, exactly one recognized task type per task, compute present
(`warehouse_id` inside a `sql_task`, `existing_cluster_id` / `new_cluster` /
`job_cluster_key` otherwise). Studio's private `output` key is stripped from
what is posted (`api_body()`) while the stored script keeps it for the
lakehouse bridge.

### Supervised execution + human-in-the-loop

Studio is read-only by default. Running a script or Spark job against a real
environment passes a **supervisor agent** (`supervisor.py`): read-only
statements auto-approve; writes, DDL, and jobs require a human (admin) to
approve before anything runs. Source execution failures retry, then escalate —
the requester is emailed and an admin approves a retry or aborts. Platform
trigger errors escalate after one attempt: a lost HTTP response can hide an
already-started remote job, so an admin must check the platform before approving
another attempt. Studio *generates*
Python but never executes generated code in-process: running a script goes
through this gate, and approved tool-builder servers run only inside the
sandbox described under *Extending the agent*. Each `SELECT` / `WITH` statement
of an approved script is executed through the gateway as the requester
(audited `supervised_read`); the write / DDL branch stays outside the gateway
on purpose — its authority is the admin approval, and the gateway is the read
pipeline. A triggered **platform run** stays `running` until a live poll
(`GET /jobs/{id}/live`) or the durable worker's platform monitor sees the
platform's genuine terminal state — trigger success is not job success — and
Spark / platform payloads are validated as
JSON at submit, so a malformed script is a clear 400 rather than a run-time
retry loop.

**Conversation-driven platform runs.** `chat_platforms.py` resolves explicit
commands and the composer's platform/JSON form into the same supervised
request. Commands are plain English — "kick off", "launch", "I'd like to run…",
"let's run…" all work — and words become fields only when they say so outright:
- **Airflow:** a DAG named in words ("the daily sales pipeline") is looked up
  among the DAGs Airflow has (`GET /dags`, cached a minute): the one whose id
  says the same words; several are offered on the card as buttons; none is
  answered with the DAGs it does have. Without a listing, an exact id is taken
  as typed and anything else is asked about. `key=value` pairs become `conf`
  (Databricks: `job_parameters`). A request that names an existing DAG is a
  run of it, even when it starts with "run" and says "pipeline" — describing
  new work ("run an Airflow pipeline that loads orders into …") still goes to
  the DAG builder.
- **Spark on Kubernetes:** the file (a path, a URI, or a bare name under
  `K8S_SPARK_JOBS_DIR`), "image X", "class X", "named X" and "with args …";
  a `.jar` is a Scala (or, said so, Java) job and needs its class. The only
  default image is the cluster's own, else the operator's `K8S_SPARK_IMAGE`.
  It runs on AKS, GKE or a local cluster (kind, minikube, Docker Desktop)
  that an administrator connects in **Integrations › Compute for Spark**
  (`clusters.py`; setup in [deploy/spark-k8s](deploy/spark-k8s/README.md)).
  "On AKS", "on GKE" or "locally" picks one. A request that names none runs
  on the first connected of AKS, GKE, the server's `K8S_API_URL`, local, so
  with no cloud cluster connected it runs locally. The approval card names
  the cluster.
- **Ray:** a `quoted` command, or one that starts with python / bash / sh.

Anything left over ("tomorrow") is asked about, never guessed; questions and
negations ("how do I…", "don't run…") never submit. This existing-job path requires an Airflow `dag_id`; new typed SQL DAGs
use the separate approval-gated chat workflow path above. Databricks accepts an existing
`job_id` (`jobs/run-now`) or explicit `tasks` (`runs/submit`), dbt Cloud uses an
existing `job_id`, Kubernetes accepts a SparkApplication definition that
names its image and deployed entry point, and Ray Jobs takes an `entrypoint`
with a `runtime_env` — or a Python `script`, which Studio packages, uploads to
the cluster and runs as `python main.py`. Missing or malformed identifiers, omitted
parameters, and unconfigured credentials produce a clarification/configuration
card; the agent does not invent a deployment. A follow-up can check status or
submit a corrected run for fresh approval. Queue retries reuse one submission
ID, and concurrent approve/reject requests atomically claim a decision, so
neither repeats the external trigger. Closing chat does not stop monitoring
while the durable worker is running. Platform success/failure becomes a
rewarded outcome only when the platform reports that terminal state.

**Ray Jobs** (`platforms.RayJobsPlatform`) is the platform for Python at
cluster scale. Studio speaks the Jobs API of a Ray head's dashboard
(`RAY_ADDRESS` — what `ray job submit --address` takes; a KubeRay or Anyscale
head works the same) with no `ray` dependency of its own.
- A payload is the API's own body — `entrypoint`, `runtime_env`, `metadata`,
  the `entrypoint_*` resource keys — or a Python `script`. A script is
  packaged as `main.py`, uploaded to the cluster's package store under a hash
  of its bytes (a resubmission reuses it) and run as `python main.py` with
  `args` appended; `runtime_env` (`pip`, `env_vars`…) applies to it.
- **Build Python → Run on Ray Jobs** submits the drafted module that way. It
  is still never executed in-process: the submission is a platform run, so an
  administrator approves it in Jobs before the cluster sees it, and its
  status, logs and failure diagnostic come back through the same live poll as
  every platform's.
- States map to the canonical set (`PENDING` queued, `RUNNING`, `SUCCEEDED`,
  `FAILED`, `STOPPED` canceled). Logs are the driver's, tail-bounded; the
  failure diagnostic is the job's message plus those logs, redacted. A
  browser link appears only when `RAY_PUBLIC_URL` names a dashboard the
  browser can reach; `RAY_JOBS_TOKEN` is sent as a Bearer token for a cluster
  behind an authenticating proxy; `RAY_VERIFY_SSL=false` accepts a
  self-signed dashboard.

**One job kind is an approval record, not an execution.** A tool-builder
registration (`mcp_build`, `supervisor.ARTIFACT_KIND`) is Python, and it went
through the same `_execute` that hands a script to `connector.run_script` — so
an approved artifact job was one connector lookup away from running generated
Python against a warehouse, and `classify` was reading Python as SQL to decide
its risk. The kinds are named constants now (`SQL_KIND`, `SPARK_KIND`,
`PLATFORM_KIND`, `ARTIFACT_KIND`), `classify` returns its own risk
(`"artifact"`) without parsing the body as SQL, and `_execute` dispatches
**exhaustively**: the artifact branch runs before any connector is resolved,
records `{"executed": false, "approved_by": …}`, fails closed with no approver,
and **never touches a warehouse**; an unknown kind now *raises* instead of
falling through to `run_script`. The kind is not submittable over HTTP either —
only the tool builder mints one — and registration additionally requires the
linked job to *be* an artifact job.

### Governance-as-code

One YAML document (`governance.py`) owns per-role source/table access **and**
per-table compliance (deny columns, mask columns, row caps). Validate, then
apply — it hot-reloads with no redeploy, on every replica (below), and is
enforced inside the gateway on every result, so even `SELECT *` can't leak a
denied column. `deny_columns` also hide the column from schema metadata —
`/schema`, the source skill file, and suggestion prompts
(`governance.column_rules`) — while `mask_columns` stay listed and are masked
at result time; the catalog's auto-bar preview never
picks a masked column. A schema fingerprint change from a governance edit
naturally invalidates the suggestion cache. The same rules are re-applied to
stored chat rows at read time (see *Security model*). Clearing the document
reverts to built-in RBAC (`policies.py`).

**Applied once, enforced everywhere.** The active document is loaded into each
process and kept there — which used to mean a policy applied through
`PUT /api/governance` was enforced by the one process that served the request,
while every other web replica and the job worker went on applying the older,
more permissive rules indefinitely. Now every accessor that gates a decision —
`policies()`, `version()`, `_rules_for()`, `column_rules()`, `filter_result()`
and the admin `GET` — first calls `_refresh_if_stale()`, which reads the newest
applied document's `(id, applied_at)` from `governance_docs` at most once per
`STUDIO_GOVERNANCE_REFRESH_S` (default 5 s) per process and reloads `_STATE`
only when it differs. So a policy applied anywhere is enforced **fleet-wide
within one interval** — bounded, not zero: a replica may still apply the
previous document for up to that long, so set the variable to `0` to check on
every decision, or raise it when the store is remote. The cost is stated
plainly: one single-row indexed read per process per interval whether or not
anything changed, in exchange for convergence with no pub/sub and no sticky
routing. `version()` moves with the document, so the tile-cache key that
already carries it misses on stale replicas too, and `on_change` hooks still
fire in the process that reloads. Fail-closed behaviour is unchanged and
pinned by tests: no document means built-in RBAC, a malformed stored document
means built-in RBAC (loaded once, not re-loaded every interval), and a store
that cannot be read keeps the document already in hand rather than falling
open. The `STUDIO_GOVERNANCE` **file** fallback is still only re-read on an
explicit reload, so editing it on disk still needs a restart or a
`PUT`/`DELETE`. The semantic layer's model document works the same way
(`STUDIO_SEMANTIC_REFRESH_S`).

**Fail-closed when lineage is unknowable.** Result-time filtering has to answer
"which output column came from `lifetime_value`?". For a plain projection
`governance._shape` maps every output column to the select-list item that
defined it (positionally, else by name) and strips or masks exactly that
column; a `SELECT *` is a known shape too. But when the statement hides the
answer — a **denied column referenced inside a derived table, a CTE, a set
operation, or a projection whose items cannot be mapped one-to-one onto the
returned columns** — the value could be in *any* column, so
`governance.filter_result` raises `QueryRejected` and the read is **refused
with the offending column named**, never returned on a guess. (A *masked*
column in that same unmappable shape is not refused: every value in the result
is masked instead, which is the same fail-closed direction without losing the
row count.) Callers that re-filter stored rows at read time catch the rejection
and hide the rows. The cost is honest: a legitimate query that mentions a
denied column inside a CTE is rejected until it is rewritten to select that
column at the top level or drop it.

### Extending the agent — MCP, Build Python, graph DBs

Register **MCP servers** (`mcp.py`) exposing your existing scripts or internal
tools and agents pick them up automatically. **Build Python** (`pybuild.py`)
drafts a module in the style of your existing scripts using that MCP context.
A **Neo4j / Cypher** connector (`graph_conn.py`) sits behind the same
interface — and, since the guard forked by dialect, behind the same gate.
`cypherguard.py` is written to `queryguard`'s discipline: rules run over
**tokens**, never regexes (so `//` and `/* */` cannot hide a write, `'CREATE'`
inside a string literal is not one, and `` `Delete` `` is a quoted name), and
the comment-free text it returns is the text the gateway executes — validating
one string and running another is the bug class both guards exist to prevent.
It accepts exactly **one read-only statement** (`MATCH` / `OPTIONAL MATCH` /
`WITH` / `UNWIND` / `RETURN` / `CALL`): a `;` anywhere is refused; every
mutating or administrative clause is refused by token wherever it appears
(`CREATE`, `MERGE`, `DELETE`, `DETACH`, `SET`, `REMOVE`, `DROP`, `FOREACH`,
`LOAD CSV`, `USE`, `SHOW`, `GRANT`, …); `apoc.*`, `dbms.*` and `gds.*` are
refused in any position, procedure or function (the surface is far too large to
vet call by call, and `apoc.cypher.doIt` writes from what looks like a
projection), leaving `CALL` only the read-only catalog procedures `db.labels`,
`db.relationshipTypes`, `db.propertyKeys` and `db.schema.*`. Node **labels are
this source's tables** — `list_tables()` is `CALL db.labels()` — so every label
in a pattern must be in the role's allowlist, and a node pattern carrying **no**
label is refused, because `MATCH (n) RETURN n` and the anonymous hop in
`(a:Person)-[]->(x)` read the whole graph; re-using a variable a labelled
pattern already bound is the one exemption. A top-level `RETURN` is required so
the row cap has a well-defined place, and a `LIMIT` is appended when the final
`RETURN` has none (a `LIMIT` on an intermediate `WITH` does not count).

**That exemption is answered in Cypher's own scope, not a statement-global
table.** Cypher throws names away, and a guard that did not throw them away too
kept vouching for a `Person` the engine no longer had — so with only `Person`
allowed, `MATCH (n:Person) WITH count(*) AS c MATCH (n) RETURN n` and
`MATCH (n:Person) RETURN n UNION MATCH (n) RETURN n` both read the whole graph
through a variable that was no longer pinned to anything. The guard now walks
clauses in order threading the same scope Cypher does: **`WITH` replaces** the
scope with exactly what it projects (`WITH *` carries it all through; an
aliased item never pins its alias), **`UNION` starts a new query part** with an
empty one, and a **`CALL {}` subquery starts empty** and sees only what its
importing `WITH` hands it (what its `RETURN` projects becomes visible after
it). `EXISTS {}` / `COUNT {}` / `COLLECT {}` import a copy and export nothing.
Out of scope, a bare `(n)` is a **fresh** binding over the whole graph and is
refused exactly like `MATCH (n)`.

**Every label a pattern can match must be named.** `:A|B`, `:A&B`, `:A:B` and
the parenthesised `:(A|B)` are each checked name by name. `:!A` and `:%` match
by *exclusion* — `(n:!Person)` is the whole graph minus one label — so they
name nothing an allowlist can approve and are refused outright. A **dynamic**
label or relationship type (`(s:$(row.kind))`) names whatever the expression
evaluates to at run time, which no check made before execution can bound, so it
is refused unless it is a **static string literal**: `:$("Person")` is recorded
as if written `:Person` and decided by the ordinary allowlist check, while
`:$(x)`, `:$param` and `:$("Per" + "son")` all fail closed.

**A pattern comprehension is a traversal, not a list.** `RETURN [ (a)-->(b) | b
]` is a `MATCH` wearing list brackets, and its brackets hid it twice over: its
node patterns were never visited (so it streamed the whole graph from a
projection), and every `:Label` inside a `[…]` was classified as a relationship
*type*, which this guard deliberately does not allowlist (so a denied label was
reachable from any `RETURN`, `WITH`, `WHERE`, `UNWIND` or `ORDER BY`). Only a
bracket that follows a `-` opens a relationship; every other one is a list, and
a list holding a pattern is checked as the pattern it is. Ordinary lists,
indexes, slices, list comprehensions and arithmetic are untouched.
Governance needs no special case: `filter_result` keys on **column** names, so
the returned aliases are denied or masked exactly as on a SQL source, and a
statement whose lineage cannot be attributed falls back to every governed table
of that source. Known boundary, stated plainly: relationship **types**
(`[r:KNOWS]`) are not allowlisted — RBAC for this source knows only node
labels, which is all `list_tables()` can enumerate — so what bounds a traversal
is that the nodes at both ends of every hop must be allowed labels.

Approved **tool-builder** servers (`toolbuilder.py` — model-generated code,
human-approved) never run as a bare interpreter. At load time `mcp.registered()`
swaps each owner-scoped row for `sandbox.launch_spec()`, chosen by
`STUDIO_TOOL_RUNNER`: **process** (default) launches
`python -I -u app/sandbox_runner.py <server>` with a minimal explicit
environment (`PATH`, `HOME`=sandbox, `LANG`, the `STUDIO_TOOL_*` limits —
nothing else from the app's env; a credential reaches a tool only when named in
`STUDIO_TOOL_ENV_ALLOW`), CPU / memory / file-size / open-file rlimits, a
wall-clock watchdog (`STUDIO_TOOL_MAX_SECONDS`, exit 124), cwd = the
sandbox dir, umask 077, and a realpath check that refuses any file outside the
sandbox. **docker** runs the same file inside the `studio-toolrunner` image
(`docker build -f scripts/Dockerfile.toolrunner -t studio-toolrunner:latest scripts/`)
with `--network none` (override with `STUDIO_TOOL_NETWORK`), a read-only root
FS, tmpfs `/tmp`, memory / cpu / pids caps, all capabilities dropped, non-root,
and only that one server file mounted read-only. There is deliberately **no
`RLIMIT_NPROC`**: unlike every other limit it is scoped to the real *uid*, not
the process, so in process mode it would count and constrain the app's own
uvicorn workers and job threads — either denying the tool a `fork()` outright or
being too loose to matter. The real per-tool process cap is the docker runner's
`--pids-limit`, which is namespaced to the container. The process runner stops
accidents and runaway resource use but shares the host's uid, filesystem and
network; full isolation (no host files, no network unless allowed) requires
`STUDIO_TOOL_RUNNER=docker`. The runner is decided from the environment at load
time, never frozen into the DB at approval, and an unknown runner name or a row
pointing outside the sandbox is skipped with a warning — never a silent
downgrade.

**Production refuses the in-process runner.** Because the runner is read from
the environment at load time, a deployment that simply never set
`STUDIO_TOOL_RUNNER` would find out it had the weaker isolation only when an
agent first loaded a built tool. So `bootstrap.enforce()` **fails the boot** in
production mode (the default) when the runner is unset or `process` while built
tools can still be registered, with a `RuntimeError` naming the three ways out:
`STUDIO_TOOL_RUNNER=docker` — real isolation, and **the production setting**;
`STUDIO_TOOLBUILDER=0`, which disables built tools entirely
(`mcp.register_stdio()` refuses an owner-scoped registration and
`mcp.registered()` stops loading the ones already stored); or
`STUDIO_TOOL_RUNNER_ALLOW_PROCESS=1`, the explicit *"I accept that approved
generated code runs with the app's own filesystem, network and credentials"*,
which boots with a `WARNING` instead of raising. Defence in depth, because
launch specs are built long after the boot gate: under the same condition
`sandbox.launch_spec()` raises rather than returning a process spec, so
`mcp.registered()` skips that row with its existing warning — a refusal is
never a silent downgrade. Demo mode (`STUDIO_DEMO_MODE=1`) is untouched: the
process runner stays the laptop default.

---

## Knowledge (KAG) — your documents, RBAC-scoped

Numbers answer "how many"; documents answer "why" and "which one". **KAG**
(`kag.py`) grounds the agent in your own files — Excel, CSV, PDF, Word,
PowerPoint, and email — as *quoted, cited reference*, never as instructions it can
act on. A `knowledge_search` tool retrieves the most relevant passages (Harrier
embeddings + cosine, lexical Jaccard fallback when `HARRIER_EMBED_URL` is unset),
and every grounded answer shows **citation chips** naming the source document (and
page / sheet) it stood on.

- **RBAC on retrieval, server-side.** A collection carries an `access_scope`
  denormalized onto every chunk; the same scope test gates the tool, the
  `/kag/search` route, and which collections a role can even see — a role never
  learns another scope's knowledge base exists.
- **Private documents are owner-only.** Per-user documents (the M365 layer below)
  are ingested under a private `u:{user}` scope; retrieval is **identity-gated
  even for admins** — Studio's role hierarchy is not the authority, the source ACL
  is. An unresolved ACL fails closed (the item is never ingested).
- **Selectable as an engine.** When your role can reach a collection with content,
  `📄 KAG — your documents` appears in the composer's model menu; choosing it runs
  a documents-first turn that grounds in your files before touching the warehouse.
- **A graph of what the documents connect** (`kag_graph.py`). Ingest also extracts
  entities and relationships from each chunk — deterministically by default,
  with the configured model when `STUDIO_KAG_GRAPH_LLM=1` — under the chunk's own
  scope, and `knowledge_search` adds the connected subgraph to the passages it
  returns. Every entity mention and relationship is recorded **per chunk**
  (`kag_mentions`, `kag_edge_mentions`); counts are recomputed from that
  evidence, never incremented blindly.
- **Deleting a document deletes what it said.** Deleting a document, re-ingesting
  a new version, deleting a collection, an M365 tombstone and an M365 purge all
  remove the graph evidence in the same transaction as the chunks — even with
  the graph turned off. A relationship another document still supports stays,
  with its weight recomputed; nothing only the deleted document said survives,
  and retrieval ignores any evidence whose chunk is gone. Graphs written before
  per-chunk provenance are repaired on upgrade: migration 16 drops evidence for
  deleted chunks and every unprovable relationship, and queues a
  `kag_graph_rebuild` job that re-derives the graph from the surviving chunks.

### Microsoft 365 extraction layer

The knowledge base fills itself. On signup, Studio **auto-onboards** a user's own
Microsoft 365 documents (OneDrive / SharePoint files + Outlook mail) into a
private, ACL-scoped KAG collection, then keeps it fresh — no manual upload.

```mermaid
flowchart LR
    signup["signup · new file"] --> auth["GraphAuth<br/>app-level · delegated"]
    auth --> pull["pull OneDrive/SharePoint<br/>+ mail (client.py)"]
    pull --> acl{"source ACL grants<br/>this user read?"}
    acl -->|"no / unresolved"| skip["SKIP — fail closed"]
    acl -->|"yes"| parse["parse docx·pptx·pdf·xlsx·eml"]
    parse --> ing[("kag.ingest_bytes<br/>scope u:{user}")]
    hook["Graph webhook + delta"] -.->|"nudge"| tick["m365_sync scheduler<br/>(worker, leased)"]
    tick --> pull
```

- **Auth abstraction, both models.** One `GraphAuth` interface, two interchangeable
  impls — **app-level** (application permissions, tenant-wide, admin-consented) and
  **delegated** (per-user OAuth with silent refresh). Sync code is impl-agnostic.
- **ACL → scope, fail-closed.** Each item's Microsoft permissions are resolved
  against the user's principal set; a document is ingested at the private scope
  only when the source actually grants that user read — otherwise it is skipped,
  never ingested at a wider scope.
- **Continuous, agent-run sync.** Graph **delta** queries + **change-notification
  webhooks** (registered at `$STUDIO_PUBLIC_URL/api/m365/webhook`) drive
  incremental updates on the worker's lease-guarded `m365_sync` scheduler
  (`STUDIO_GRAPH_TICK_SECONDS`; the webhook does no Graph I/O — it validates a
  constant-time `clientState` and only nudges the next run); changed files
  replace their prior version, tombstoned files are deleted.
- **Tokens encrypted at rest.** Access / refresh tokens are Fernet-encrypted
  (domain-separated key), never logged, never returned in any response, and fail
  closed on a rotated secret.
- **Dormant until configured.** With no `AZURE_*` env the whole layer is inert —
  routes return `{"configured": false}`, the scheduler never takes its lease, no
  Graph call is made, and imports never fail. Set the Azure app-registration
  vars to activate it (the sync ticker is then on unless
  `STUDIO_GRAPH_SYNC_TICKER=0`); the delegated OAuth return is
  `STUDIO_GRAPH_REDIRECT_URI`, default `http://localhost:8000/api/m365/oauth/callback`.

---

## Data connections — connect a database from the UI

An admin connects a warehouse straight from the **Data connections** screen — no
env vars, no redeploy. Pick a type (PostgreSQL, Snowflake, Databricks SQL,
BigQuery, Neo4j, Power BI, Apache Cassandra, LanceDB, Atlassian Jira, ServiceNow,
n8n, Amazon S3, Azure Blob Storage, Google Cloud Storage, or **Any SQL database**, and every integration of the marketplace below), enter its
credentials, and test them. For SQL
warehouses and Power BI the test also lists the visible schemas/datasets/models; select one or several, and Studio
saves **one independently named and governed source per namespace**. A namespace
that cannot be listed can still be typed explicitly and probed before save.
Neo4j keeps the direct **Test** then **Save** flow. Every saved connection becomes
a first-class source in the chat picker, served by the SAME connector classes the
env-configured sources use, so the gateway guard, RBAC, governance masking and
skill files all apply to it unchanged.

- **Encrypted at rest.** Credentials are Fernet-encrypted with a
  connections-specific salt (domain-separated from user API keys), never returned
  by any endpoint and never logged — listings carry only a non-secret
  host/account/project hint. A rotated `STUDIO_SECRET` fails closed: the row stops
  decrypting, the source shows unconfigured, and an admin reconnects.
- **Saved only after a live probe.** Namespace discovery validates the submitted
  credentials but does not save them. The source is then persisted only after
  a `list_tables()` probe of what it will read succeeds, so a broken scope is
  never saved. A
  SQL warehouse schema that signs in but shows **no tables** is refused too, with
  the schema field marked (and a note when no catalog/database was set, so the
  default one was used): saved, every question would fail. A source that is
  empty anyway says so — "has no tables to read" — instead of "no access",
  which is kept for a role that is filtered down to nothing.
- **One sign-in, one source.** Connecting makes exactly one source. A sign-in
  is *where* it signs in and *as whom*:
  - Databricks: host and token;
  - Snowflake: account and user;
  - Postgres: host, port, database and user (not the password);
  - Amazon S3: the access key ID and the endpoint (empty for AWS);
  - Google Cloud Storage: the HMAC access key;
  - Azure Blob Storage: the storage account (or a service principal's
    account and client).

  The schema a source reads, the warehouse it runs on and a rotated password
  don't make a different sign-in. A second connection with a sign-in that's
  already here is refused (409) if it would read any of the same data:
  - the same schema, or anything one that reads everything already covers;
  - this applies to connections made here, disconnected ones and the
    deployment's own built-in source;
  - the check runs after the form's own checks and before anything signs in.

  Signing in on the connect form says at once what that sign-in is already
  connected as. A pick that's already connected is marked and can't be chosen.
  Where a type reads one schema per source (Postgres, Snowflake, BigQuery), a
  *different* schema is not a duplicate. Listings carry a fingerprint of the
  sign-in (`account`): an HMAC keyed with the deployment's secret, so it groups
  sources without revealing or confirming any credential.
- **Everything as one source (Databricks).** Signing in picks **✳ everything
  this credential can see** (schema `*`, no catalog) by default, so one
  connection reads every catalog and schema. The picker can instead limit the
  source to **✳ all schemas** of one catalog, or to one schema. A source that
  reads only part of a sign-in gets **✳ Read everything** on its row.

  **Combine into one** (`POST /api/connections/{id}/everything`) fixes a
  sign-in connected several times:
  - one source, which keeps its name, reads everything;
  - the others with that sign-in are removed;
  - it signs in first and changes nothing if that fails;
  - its record is rediscovered, because its tables are now named
    `catalog.schema.table` and roles need them granted again in Governance. Such a source lists every table by its full name —
  `catalog.schema.table`, from one `information_schema` query (a `SHOW` walk
  where that is unreadable), capped by `STUDIO_DATABRICKS_MAX_TABLES` (1000) and
  never including the `system` catalog of audit and billing logs. With no single
  namespace to pin, the query guard runs in an explicit full-name mode
  (`queryguard.FULL_NAMES`): a reference must be written in full and is matched
  whole against the allowlist, so a short name, another catalog or a quoted part
  hiding a dot is refused, and the agent's skill file tells it to write names in
  full. Admin-only like every connection until governance grants it.
- **Checked before any sign-in (Databricks).** The form's usual mix-ups are
  refused at once, each marked on its own field with where the right value is: a
  token or secret pasted as the Server hostname, a browser address as the HTTP
  path, a service principal's OAuth secret (`dose…`) or client ID in place of a
  personal access token (`dapi…`). A pasted workspace URL is reduced to its
  hostname, and a full warehouse URL to its `/sql/…` path — the tidy form is what
  gets stored. A hostname that does not resolve fails on a DNS lookup. The test
  sign-in itself is bounded to about a minute (the driver's defaults retry for
  15), and a failure is named from its HTTP status — a rejected token, a missing
  **Can Use** on the warehouse, a wrong path, a warehouse still starting — with
  fixed sentences that never echo what was typed.
- **Admin-only, governance-aware.** Create / list / delete are admin-only
  (pointing the server at a DSN is operator power). A new source is reachable by
  admin by default; other roles get it only through an explicit governance grant.
- **Registry integration.** `connectors.get_connector` / `all_sources` resolve
  stored connections lazily, so a UI-added source flows through catalog, RBAC and
  the agent exactly like a built-in one. `connections.py` holds the encrypted
  store and the per-type form contracts.
- **Built-in sources are managed here too.** The env-configured warehouse
  sources (`databricks`, `postgres`, `snowflake`, `bigquery`, `neo4j`, `powerbi`)
  and object stores (`s3`, `azure_blob`, `gcs`) get row actions: **Change** (or **Set up**, when the environment never
  configured them) points the source at a credential entered on the screen;
  **Disconnect** / **Reconnect** take it offline and back; **Back to
  environment** forgets both. The source keeps its **name** throughout, so the
  roles granted it and the chats, dashboards and pipelines written against it
  follow it to the new connection — the same operator power as editing the
  deployment's variables, and admin-only like the rest of this screen. The
  setting is stored encrypted (`env_source_settings`) and applied inside
  `connectors.get_connector` / `all_sources`, so every path that reaches a
  source sees it. A disconnected source — or a replacement whose credential no
  longer decrypts — is unconfigured and fails closed with its reason; it never
  falls back to the environment's credential. Databricks Jobs / Spark
  deployment still reads the `DATABRICKS_*` variables directly.

### The integrations marketplace

**Data connections** is a marketplace: a searchable grid of integrations
grouped by shelf, each with its icon and name. Above the shelves, when nothing
is searched, a **Featured** row leads with Databricks SQL, Power BI,
ServiceNow, Atlassian Jira, n8n and LanceDB (`FEATURED` in `sourceCatalog.jsx`); each
also stays on its own shelf. The shelves:
- Databases
- Data warehouses and lakehouses
- NoSQL, vector and graph
- Work management and collaboration
- Automation and workflows
- BI and semantic models
- Cloud file storage
- Marketing and analytics
- Business apps

Every tile says how it connects:

| Status | Meaning |
|---|---|
| **Connect** | A native connector, or an integration that connects through one. |
| **Driver needed** | Its SQLAlchemy driver is not installed on this deployment. The tile names the package. |
| **Ask an admin** | Only administrators connect sources. |
| **Coming soon** | No connector yet. The tile suggests landing the data in a warehouse Studio reads meanwhile. |

An integration that connects through a native type opens that type's form,
pre-filled for it:
- **MySQL, MariaDB, SQL Server, Azure SQL, Oracle, SingleStore, TiDB,
  PlanetScale** through *Any SQL database*.
- **ClickHouse, Trino/Starburst, Teradata, Db2, SAP HANA, Vertica** the same
  way, once their driver is installed.
- **Supabase, Neon, CockroachDB, TimescaleDB, YugabyteDB, Aurora, Cloud SQL /
  AlloyDB, Redshift** through *PostgreSQL*.
- **ScyllaDB and Amazon Keyspaces** through *Apache Cassandra*.
- **Jira Service Management** through *Atlassian Jira*.

A connection made through an integration is listed on that integration's
tile. Icons are geometric marks in each brand's colour, not vendor logo files.

**Apache Cassandra** (`connectors/cassandra_conn.py`, `cassandra-driver`):
- One keyspace per source.
- Tables, views, columns and primary keys (partition, then clustering) come
  from `system_schema`.
- Queries are CQL `SELECT`s through the same guard: read-only, this keyspace
  only, and unquoted names fold to lower case as CQL folds them.
- Rows are paged and capped. The agent is told CQL has no joins.
- The same connector reaches ScyllaDB and Amazon Keyspaces (TLS, port 9142).

**LanceDB** (`connectors/lancedb_conn.py`, `lancedb`):
- **Where:** open-source LanceDB on `s3://`, `gs://` or `az://` (storage
  credentials as LanceDB storage options, JSON), or `db://<database>` with an
  API key for LanceDB Cloud / Enterprise (region, Enterprise endpoint).
- **Tables** are the database's own. Embedding columns (fixed-size lists, or
  lists of them) are left out of SQL; the other columns keep their types.
- **Queries** are DuckDB SQL over the tables a query names, each read with
  only its SQL columns and cached `LANCEDB_CACHE_SECONDS`. DuckDB runs with
  external access off and its configuration locked: it reads that Arrow and
  no file, URL or extension.
- **Size:** at most `LANCEDB_MAX_ROWS` rows per table. A table past it is
  named in the agent's briefing with its full row count.
- A path on Studio's own disk needs `STUDIO_SQL_ALLOW_LOCAL_FILES=1`, as a
  database file does for *Any SQL database*.

**Atlassian Jira** (`connectors/jira_conn.py`):
- Issues and projects are SQL tables, fetched from Jira's REST API into an
  in-memory SQLite per query.
- **Cloud:** an email plus an API token, and the paginated
  `/rest/api/3/search/jql`.
- **Data Center:** a personal access token, and `/rest/api/2/search`.
- **Scope:** an optional JQL filter, at most `JIRA_MAX_ISSUES` issues, cached
  `JIRA_CACHE_SECONDS`.
- Only a connection test signs in; listing the tables never calls Jira.

**ServiceNow** (`connectors/servicenow_conn.py`):
- `incident`, `change_request`, `problem` and `sc_req_item` are SQL tables,
  read from the Table API (`/api/now/table/…`) into an in-memory SQLite per
  query.
- **Auth:** a user and password (Basic), or an OAuth access token (Bearer).
  Give the account a read role such as `itil`, or narrower.
- **Values** are display values: a state reads "In Progress", a reference
  (assignment group, caller) its name.
- **Paging** by offset, to the end `X-Total-Count` reports, so an instance
  that caps its page size is still read in full.
- **Scope:** an optional encoded query, at most `SERVICENOW_MAX_ROWS` records
  per table, cached `SERVICENOW_CACHE_SECONDS`.
- Only a connection test signs in.

**n8n** (`connectors/n8n_conn.py`), self-hosted or n8n Cloud:
- `workflows` (name, active, tags, node count) and `executions` (workflow,
  status, mode, start, stop, duration in seconds) are SQL tables, from the
  public API (`/api/v1`, an `X-N8N-API-KEY`), paged by cursor.
- Execution data, the items a run processed, is never read
  (`includeData=false`). Nothing is triggered or changed.
- **Scope:** at most `N8N_MAX_ROWS` executions, newest first, cached
  `N8N_CACHE_SECONDS`. A self-hosted port (`:5678`) is kept.
- Only a connection test signs in.

### Object storage — Amazon S3, Azure Blob Storage, Google Cloud Storage

Buckets are connected on this screen like any other source; the environment
variables in `.env.example` remain a way to configure the built-in `s3`,
`azure_blob` and `gcs` sources. Files are read through DuckDB
(`connectors/objectstore.py`); Parquet, CSV and JSON.

- **The form:** the store's keys, then the first files to read and the table
  they become.
  - **Amazon S3:** an access key ID and secret, a region, and an optional
    session token. An optional endpoint covers S3-compatible stores such as
    MinIO, Cloudflare R2 and Wasabi.
  - **Azure Blob Storage:** a connection string, or a service principal
    (account, tenant, client ID and secret).
  - **Google Cloud Storage:** HMAC interoperability keys (DuckDB reaches GCS
    over its S3-compatible API).
- **Files** are one file, a `folder/*` or a pattern: `s3://bucket/sales/*.parquet`,
  `az://container/…` or `abfss://…`, `gs://bucket/…`. The table name defaults
  to `data`. The format comes from the files' extension unless one is picked.
  A source is named after its bucket until another name is typed.
- **Tested by reading the files.** A store lists its tables from the form
  without reading a byte, so the probe binds the reader as well.
  - A wrong key, path or format fails before anything is saved, and the fault
    is marked on its own field.
  - Each fault is a fixed sentence: refused keys, no files at that path, files
    not in the chosen format, store unreachable. The driver's own text, which
    may carry a key or a signed URL, never reaches the screen.
- **Refused before anything signs in:**
  - a path with another store's scheme, a query string, quotes or spaces;
  - a table name that is not an identifier;
  - an S3 endpoint with a path in it.

  An S3 endpoint is reduced to `host:port` (`http://` turns TLS off). Neither
  that endpoint nor an Azure connection string's `BlobEndpoint=…` may name a
  cloud metadata address: link-local, AWS's IPv6 one, Alibaba's, or
  `metadata.google.internal`. That holds when the address is written as IPv6
  or reached through DNS.
- **More files from the source's row.** **＋ Add files** lists what the source
  reads and adds more, each as its own table.
  - New files are read with the source's own keys before they are added
    (`POST /api/settings/objectstore` with `check: true`). A wrong path or
    format is marked on the form, and a metadata scan is queued.
  - Only files added here can be removed. The first files belong to the
    source's setup.
  - Removing the source removes its files, so a later source with the same
    name starts clean.
  - `GET /api/settings/objectstore` lists every store, the ones connected here
    included (`kinds`), and what each reads now (`live`).
- **Same guarantees as before.** A connection's keys are stored encrypted with
  it, and it never borrows the deployment's keys. `STUDIO_OBJECT_DATASETS`
  still applies to the built-ins only. Agents query the named tables through
  the same query guard, so `read_parquet('s3://…')` and settings reads are
  refused. The Docker image installs DuckDB's `httpfs` and `azure` extensions
  at build time, so connecting does not wait on a download.

### Any SQL database — one connection URL, nothing vendor-specific

**Any SQL database** connects any engine that has a SQLAlchemy driver installed,
from one URL. Examples:
- `mysql+pymysql://reader:…@db:3306/shop`
- `mssql+pymssql://…/sales`
- `oracle+oracledb://…/?service_name=orcl`
- `postgresql+psycopg://…`
- any dialect a driver package registers: Trino, ClickHouse, Redshift, DB2,
  Teradata, …

The image ships drivers for MySQL/MariaDB, SQL Server/Azure SQL and Oracle
(thin mode, no Oracle client), plus `psycopg` for Postgres-compatible engines.
Reaching another engine is one `pip install` of its driver. Studio holds no list
of vendors: everything vendor-shaped is learned, from SQLAlchemy or from the
engine itself (`connectors/sql_conn.py`).
- **Metadata from SQLAlchemy's inspector.** Tables, views, columns, primary
  and foreign keys, view definitions and schemas come from the inspector, which
  every dialect implements. Names are shown as the engine stores them, so the
  model writes identifiers the engine resolves. The metadata graph,
  relationships, entities and change capture all work on it, like on any
  source.
- **Identifier case is asked of the engine.** Studio asks once per connection:
  `SELECT 1 AS Abc` comes back as `abc` (bare names fold down), `ABC` (fold
  up) or `Abc` (kept as written). The query guard enforces that rule for the
  connection, so a quoted look-alike (`"CUSTOMERS"` vs `customers`) can never
  stand in for a denied table. If the engine can't be asked, the guard fails
  closed: only quoted names are accepted until it can (it retries once a
  minute).
- **The row cap follows the engine's syntax.** Where the dialect compiles a
  limit as `LIMIT`, the gateway appends one as usual. Where it uses `TOP` or
  `FETCH FIRST`, the text is left alone and rows are capped as they are
  fetched, from a streaming cursor. The model's briefing says which, along with
  the engine's name and identifier rule, in place of a vendor note.
- **The namespace is pinned.** A source pinned to the login's default schema
  lists bare names. One pinned to any other schema lists `schema.table`, and
  every reference must be written in full; a bare name would otherwise reach
  the default schema's table of the same name.
- **Read-only, and refused where unsafe.**
  - Queries pass the gateway's guard and run in a transaction that is never
    committed.
  - A URL with no host, such as a database file on Studio's own server, is
    refused unless `STUDIO_SQL_ALLOW_LOCAL_FILES=1`.
  - A missing driver is named, together with the drivers that are installed.
  - Listings show only the engine and host; the URL is encrypted and its
    password never appears in a listing or an error.

  Use a read-only database login all the same.

### Power BI semantic models

A Power BI (or Fabric) **semantic model** is a source like any warehouse: its
tables are the source's tables under SQL-friendly names —
`'Sales Order Lines'[Order Date]` is `sales_order_lines.order_date` — so the
agent, the guard, RBAC, governance, charts and dashboards work over it
unchanged (`connectors/powerbi_conn.py`).

**Connect.** Data connections → **Power BI** → the tenant ID, app (client) ID and
client secret of a service principal → **Sign in and list schemas** lists every
workspace and semantic model the app can see, and each one picked becomes its
own source. Or set all five `POWERBI_*` connection variables in the environment
(`backend/.env.example`). The Microsoft side is a one-time setup: register an
Entra app with a client secret; in the Power BI admin portal let service
principals use the Power BI APIs and turn on *Semantic model Execute Queries
REST API*; add the app to each workspace as Contributor (or Viewer plus Build
on the model). Sign-in errors are shown as Power BI and Entra return them (an
`AADSTS…` code, the tenant setting to change) — the connector's messages never
carry the secret, so they are not redacted like other drivers'.

**How a question is answered.** Power BI answers DAX, not SQL, so the connector
copies the tables a query reads — and of those, only the columns it names —
into an in-memory SQLite database and runs the SQL there. What gets copied is
read off the guard-approved SQL with the guard's own tokenizer
(`queryguard.base_tables`), so a table RBAC refused is never fetched.

**Honest about size.** Aggregating part of a table gives a wrong number that
looks right, so a table over `POWERBI_MAX_ROWS` (default 250,000) is refused,
never truncated. A bare `SELECT … FROM t LIMIT n` — every preview — asks Power
BI for only n rows. Reads use `executeDaxQueries` (Apache Arrow via `pyarrow`;
model metadata from `INFO.VIEW.*`) and fall back to `executeQueries` (JSON: at
most 100,000 rows or 1,000,000 values per read; column types inferred from
`COLUMNSTATISTICS()`) where Arrow is unavailable.

**Not yet.** DAX **measures** are not exposed — a measure is a calculation in a
filter context, not a column SQL can select — and nothing is pushed down to
Power BI, so a fact table larger than the cap stays out of reach until the
model is landed in a warehouse or a DAX query path is added. Power BI does not
let a service principal read a model with **row-level security** or SSO;
Studio's own RBAC and governance are this source's access boundary.

---

## Metadata graph — what every source contains, discovered automatically

Saving a connection (or reconnecting one) queues a **discovery** job in the
same transaction as the connection row (`metagraph.py`). The job lists the
source's tables and views — exactly the set the catalog, RBAC and the agent
already see — reads their columns, fingerprints each object (kind plus ordered
column names and types), and records a **snapshot**: what was added, changed
and removed since the last one. Connections saved before this existed are
queued once on upgrade (migration 17). A source set up through environment
variables, rather than saved here, is scanned by the scheduler's first pass,
one full tick (`STUDIO_METAGRAPH_TICK_SECONDS`, 300 s) after the server starts.

**Connected**, at the top of **Tools & settings → Integrations**
(administrators), lists connected sources compactly, one line per sign-in. A
sign-in connected several times (one schema each) is one entry, with its
sources listed under it and **⧉ Combine into one** where a single source can
read all of it. Each line shows:
- what has been scanned from it, for example "15 tables · 2 relationships ·
  discovered 5 min ago". It also says whether the scan is queued, running or
  failed; hover over the line to see the error.
- a **↻ Rediscover** button for each source;
- **↻ Rediscover N not scanned** for every source never scanned or whose scan
  failed.

Auto routing matches questions against what this list shows. The same line
and button also sit under each connection on its own integration's screen.

- **Bulk where the engine allows.** Databricks reads kind and columns from
  `information_schema` in two queries (`describe_relations`), scoped by the
  session's own catalog and schema rather than interpolated names; Postgres
  and the demo warehouse do the same. Other connectors fall back to one
  `get_schema` per table, with the kind recorded as unknown.
- **Studio's database is the system of record.** Snapshots, objects and
  columns live in `meta_snapshots`, `meta_objects` and `meta_columns`, so
  discovery needs no Neo4j. When `METAGRAPH_NEO4J_*` is set, each successful
  snapshot is mirrored to Neo4j as `StudioSource → StudioObject → StudioColumn`
  in one transaction, with every name passed as a Cypher parameter. The mirror
  refuses the database agents query as the `neo4j` source, where its labels
  would surface as tables.
- **Metadata only, per role.** Names, kinds and column types — never a row.
  `/api/metagraph` shows a source only to a role that may use it and an object
  only to a role allowed to read it; counts are computed over what the caller
  can see.
- **Safe.** A failed listing changes nothing. An object is marked removed only
  by a complete snapshot — never by a truncated listing
  (`STUDIO_METAGRAPH_MAX_OBJECTS`) or one where columns could not be read.

**How the tables relate** (`metarelations.py`). After every snapshot the
source's relationships are recomputed — how its tables join, and what each view
is derived from — each with a **state**, a **confidence** and the **evidence**
behind it, in words:

| State | Evidence | Confidence |
|---|---|---|
| declared | a primary/foreign key in the catalog (`describe_constraints`: Postgres `pg_constraint`, Unity Catalog `information_schema`, SQLite) | 1.0 |
| observed | the join in a view definition (`view_definitions`), or in Studio's own successful queries against the source (`audit_log`) | 0.9 · 0.75–0.9 by count |
| inferred | a naming pattern, in any convention — `orders.customer_id` → `customers`, `SalesOrderDetail.SalesOrderID` → `SalesOrderHeader`, `fact_sales.customer_sk` → `dim_customer`, `users.fk_account` → `accounts.id`, `ord.cust_no` → `cust` — typed alike | up to 0.85 |
| verified / rejected | an administrator's review (`POST …/relationships/{id}/review`), which outlives recomputation | 1.0 / hidden |

Names are read as words whatever the convention (`identifiers.py`):
snake_case, PascalCase and camelCase are split, singular and plural read
alike, key markers are found at either end (`_id`, `_sk`, `_key`, `_no`,
`_code`, `fk_`, `_ref` …), table classifiers are ignored (`dim_`, `fact_`,
`tbl`, `vw_`), a header table is home to its key while a detail/line/item
table never is, and abbreviations resolve from a short list of standard
data-modelling forms (`qty`, `cust`, `desc` …) or from a word the same schema
spells out — never a guess between two. When several tables could equally hold
a key, every candidate is kept below the join-path threshold, labelled as one
of several. No table name is special-cased anywhere.

Views also get *derived-from* edges to the tables they read, and Databricks
adds the table lineage Unity Catalog records (`system.access.table_lineage`,
when the token may read it). Joins are read from SQL with the query guard's
tokenizer — a comment or a string literal cannot forge one — and no value is
ever sampled from a table. `GET /api/metagraph/sources/{name}/relationships`
lists them; `…/paths?tables=a,b,c` returns the cheapest join tree connecting
the tables (fewer and surer joins win). Both show only relationships whose two
tables the caller may read, and the Neo4j mirror carries them as `RELATES`
edges.

**Trusted joins come first.** A declared, verified or observed relationship
always wins over one inferred from column names, whatever their confidences.
An inferred join is used only to reach a table that nothing trusted connects.
Wherever it reaches the agent, it says so: *UNVERIFIED — inferred from column
names; check the columns hold the same values before relying on it*. The
paths API marks each join `trusted` and counts the `unverified` ones. An
administrator (or the table's owner) can verify one, and it becomes trusted.

**Certified metrics live in it** (`metametrics.py`). The semantic YAML stays
the source of truth for what a metric means; the graph says whether the
warehouse still holds what it reads. Every metric and dimension is linked to
its table and to the columns its expression and filters reference (read with
the query guard's tokenizer, so a function, a qualifier, a type or a SQL
keyword is never taken for a column, and quoted `"UnitPrice"` and bare
`unit_price` both resolve) and checked against the current record: *valid*,
*broken* (its table or a column is gone — with the reason), *drifted* (a
column it reads changed type family since the definition was validated — a
number became text; a detail change such as INT → BIGINT is only noted) or
*unchecked* (its source has not been discovered). An administrator or the
table's owner can revalidate a drifted definition against its columns as they
are now; a new version of the definition is validated afresh. A broken or drifted definition is never
answered from: the semantic layer declines it and says why, the source's metadata
health turns *failing*, and grounding ignores it. Each definition has a
version history from the applied YAML documents (a new version only when its
calculation changes), and may carry `owner`, `certified` and `version` fields.
A **certified** metric is answered from its definition in every mode. That
includes **All sources**, where the orchestrator otherwise fans out, and the
**D3 & artifacts** window, where it is drawn with D3 instead of a custom visual.
This holds when exactly one source resolves the question to certified metrics
only, on a conversation's first turn. Applying a YAML returns `warnings`
listing every definition the warehouse does not hold as written (broken,
drifted or unchecked); applying is never refused for it.
`GET /api/metagraph/metrics` and `…/metrics/{source}/{name}` show them to roles
that may read their tables; the graph view draws them (`MEASURES`, `USES`), and
the Neo4j mirror carries them as `StudioMetric` nodes.

**Questions are grounded in it** (`metaground.py`). Before the SQL agent
runs, the question is matched against the graph — every table's name and
columns, rare words weighted over words every table shares — so "which
customer segment brought in the most net sales in each store region" finds the
tables holding `segment`, `net_sales` and the store's `region` without any of
them being named. The cheapest join tree then adds the tables needed to
connect them (`retail_orders`), and the agent gets their governed columns plus
the join conditions with their state and confidence; a matching view is
offered too, since it may answer with no join at all. A certified metric's
name and synonyms point at its table ("turnover" finds the revenue table), and
the agent is handed its exact definition to use. It costs no warehouse
call and never looks past the tables the turn may read; a source not yet
discovered falls back to name matching. The multi-source planners see each
source's relevant tables first instead of whichever twelve come first, and
every planned node's worker is grounded the same way. The turn's activity
shows it: *grounded in the metadata graph: … (joined through …)*.

**Descriptions, and search by meaning.**
- **Descriptions are read where the catalog keeps them:** Postgres
  `COMMENT ON`, Databricks comments, and any SQL database through SQLAlchemy's
  comment reflection.
- **Where they go:** each source's detail, the graph view, search
  (`/api/metagraph/search`) and the Neo4j mirror.
- **Fingerprints:** descriptions are part of an object's fingerprint, so a
  changed description is a change, and change capture picks it up like a
  column change. An object without descriptions keeps the fingerprint it
  always had.
- **Grounding:** a question word that only a description uses still counts,
  more weakly than a name.
- **With Harrier** (`HARRIER_EMBED_URL`):
  - Each object's name, description and columns are embedded as it is
    discovered, and on the scheduler tick for a large source. That is at most
    `STUDIO_METAGRAPH_EMBED_BATCH` (100) per pass, and only objects whose
    fingerprint changed.
  - A question is then matched by meaning as well: "how much do clients
    spend" finds the customers table.
  - Retrieval stays verified. Only the turn's own tables are considered, and
    only a vector of the object as it is now. A table found by meaning alone
    must reach `STUDIO_METAGRAPH_MEANING_ONLY_MIN` (0.65), against
    `STUDIO_METAGRAPH_MEANING_MIN` (0.5) for one that also matches by words.
    It is labelled `≈meaning`, so the agent checks its columns before relying
    on it.
  - With Harrier unset or unreachable, nothing is embedded and words alone
    decide, as before.

**Across sources, for a whole organization** (`metaentities.py`).

- **Canonical entities.** The keys that carry one business thing between
  sources — `crm.customers.id` and `retail.retail_orders.customer_id` are both
  a *Customer* — are proposed from naming once a key spans two sources (a
  table named for it is the key's home; a `<name>_id` elsewhere references it;
  a text key never maps to a number key). Nothing joins on a proposal. An
  administrator, or the owner of that table, verifies or rejects each member
  (`POST /api/metagraph/entities/members/{id}/review`); entities and members
  can also be made by hand. Verified keys reach the multi-source planners
  ("use them in a dependent node's task to carry ids") and let a cross-source
  **blend** join parts that share no column name — the result says which
  verified key it joined on (`join_basis`).
- **Domain ownership.** A source or one of its tables gets a domain and an
  owner (`PUT /api/metagraph/sources/{name}/ownership`); readers see both on
  each table, and the owner may review the relationships and entity members on
  what they own.
- **Freshness monitoring.** Every source's metadata is *fresh*, *stale* (not
  rediscovered in twice the full-sync cadence, or the scheduler has stopped
  checking it), *failing* (discovery, relationships or the Neo4j mirror
  failing) or *unknown*, with the reasons — `GET /api/metagraph/health` for
  administrators, a word on each source's row for everyone, and a log line
  whenever it changes.
- **Permission-aware everywhere.** Entities show only the members a role may
  read; a role without a source learns nothing about it — not its tables,
  columns, keys, counts or rows — from entities, search
  (`GET /api/metagraph/search?q=`), relationships or the planners' hints.
- **Tenant isolation.** Studio is one organization per deployment (roles and
  private M365 scopes isolate within it). Deployments that share one Neo4j are
  kept apart: every mirrored node and edge carries `STUDIO_METAGRAPH_TENANT`
  and every statement is scoped by it. The mirror refuses to run until the
  tenant is set: a default that every deployment shares would let them
  overwrite each other. Both the mirror and the `neo4j` source speak Neo4j's
  **HTTP API** (`https://host:7473` or `http://host:7474`). A `bolt://` or
  `neo4j://` URI is refused with that hint, and a Cypher error the API returns
  inside an HTTP 200 raises as an error instead of reading as an empty
  result.

**It stays current with no one asking, whatever the source.** Change capture
needs nothing from a database beyond what every Studio connector already
provides: a table listing (`list_tables`) and a table's columns
(`get_schema`). Any warehouse, database, API or file store a connector
reaches is covered, with no code of its own.

Every `STUDIO_METAGRAPH_TICK_SECONDS` (300 by default), the `metagraph_sync`
scheduler compares each live source with the **graph's own record**:
- **Created and dropped tables:** the listing against the record, on every
  tick.
- **Altered tables:** fresh column fingerprints against the recorded ones.
  - A connector that offers bulk metadata (`describe_relations`) is checked
    in one read.
  - Any other connector is probed table by table, in rotation, up to
    `STUDIO_METAGRAPH_PROBE_TABLES` (100) tables and
    `STUDIO_METAGRAPH_PROBE_SECONDS` (20) per tick. Every table comes round
    in turn.
- **Optional speed-up:** a connector *may* report its own per-table change
  tokens (`table_signals`, such as a catalog's last-altered time). Then only
  the tables whose token moved are re-read and nothing is probed. Postgres,
  Databricks and the demo warehouse do this today; it is never required.

Every table found changed becomes a **change event** (`metacdc.py`), and
that event re-reads **just that table**. Because the record is the
reference, nothing a connector reports is trusted beyond "look at this
table". A source that can't be listed at the moment falls back to its
source-wide *change signal*, if it has one. A source whose last full
discovery is older than `STUDIO_METAGRAPH_FULL_SYNC_SECONDS` (6 h) is
rediscovered whole, to reconcile anything no event reported. A reconnect
still queues a rediscovery.

**Change events** follow one contract, whoever sends them:

```json
{"event_id": "evt-123", "source": "databricks-3", "asset": "retail_order_items",
 "event_type": "schema_changed", "source_version": 42,
 "occurred_at": "2026-10-17T18:00:00Z", "tenant_id": "studio"}
```

`event_type` is one of `schema_changed`, `asset_created`, `asset_dropped`,
`data_changed` or `source_changed`. An event with no `asset` is about the
whole source. Events come from:
- the per-table poller;
- a supervised write against a source (an approved SQL job, a successful
  Airflow DAG), keyed by the job's id;
- a signed webhook: `POST /api/metagraph/events` takes one event, or
  `{"events": [...]}` with up to 500 events. The signature is HMAC-SHA256 over
  the body with `STUDIO_METAGRAPH_WEBHOOK_SECRET`. With no secret set, the
  endpoint does not exist. The older `{"source": ...}` form still queues a
  rediscovery.

How events are handled:
- **Accepted once, durably.** An event is recorded in the event log and its job
  queued in one commit before the sender is told "accepted". The same
  `event_id` again is reported as a duplicate and dropped. A malformed event,
  one for an unknown source, or one whose `tenant_id` is another deployment's
  is rejected with the reason.
- **Never rolls the graph back.** An event carries no schema. The worker
  re-reads the table's current state from the source, so a late, repeated or
  reordered event cannot undo a newer one. Ordering only saves work. An event
  is skipped as *superseded* when its table was read after the event arrived.
  It is also skipped when an event from the same origin, with a later
  `source_version` (or `occurred_at`), was already applied to that table.
  Clocks and counters from different origins are never compared.
- **One table at a time.** A schema event re-reads one table, and the listing
  stays the authority on what exists. The relationships, metric baselines and
  Neo4j mirror that depend on it are then refreshed once per source per
  `STUDIO_METAGRAPH_REFRESH_SECONDS` (30), however many tables changed. A
  certified metric whose column was dropped turns *broken* as soon as its
  table is re-read.
- **Big changes go the safe way.** Some changes go to a full rediscovery
  instead of per-table events, and that is where the hold on large removals
  applies:
  - a removal as large as the hold rule's;
  - more changed tables than `STUDIO_METAGRAPH_MAX_TABLE_EVENTS` (50).

  A single-table removal is never taken from a truncated listing, or while
  removals are held.
- **Rows, not schema.** A `data_changed` event never touches the graph. It
  records only when that table's data last changed (`data_changed_at` on the
  table), and never moves that time backwards.
- **Checkpoints and the snapshot handoff.**
  - **Duplicates:** a change seen again (re-sent after a crash, or found by
    two schedulers) gets the same event id and is a duplicate. A table that
    changes and changes back gets a new id each time.
  - **During a full discovery:** anything a full discovery missed while it
    ran still differs from the record, so it arrives as an event. A
    connector's own tokens are read before the snapshot lists, and saved as
    their checkpoint, for the same effect.
  - **Race guard:** an older single-table read never overwrites a newer one,
    or the other way round.
- **Retry, then dead letter.** A failing event is retried with backoff, four
  attempts in all. After that it is *dead*, metadata health turns *stale* for
  that source, and an admin can replay it. The event log
  (`GET /api/metagraph/events?source=&status=`) and per-source capture status
  (`GET /api/metagraph/cdc`: checkpoint, last event, counts by status, oldest
  wait) are for admins. So are `POST /api/metagraph/events/{id}/replay` and
  `POST /api/metagraph/sources/{source}/cdc/reset`, which drops the checkpoint
  and rediscovers the source. Settled events are pruned after
  `STUDIO_METAGRAPH_EVENTS_KEEP_DAYS` (30); dead ones stay until replayed.

- **One discovery at a time per source**; a queued or running one older than
  `STUDIO_METAGRAPH_STALE_SECONDS` is presumed lost and replaced. A failing
  source is retried by the job queue, then every
  `STUDIO_METAGRAPH_RETRY_SECONDS`; a failed Neo4j mirror on the next tick.
- **Large removals are held.** A snapshot that would remove at least
  `STUDIO_METAGRAPH_HOLD_MIN` objects and `STUDIO_METAGRAPH_HOLD_FRACTION` of
  the source — what a revoked grant or a half-broken listing looks like —
  removes nothing; after `STUDIO_METAGRAPH_CONFIRM_SECONDS` a fresh snapshot
  must report the same set gone before it is applied.
- **Tombstones.** A removed table disappears from every read at once, stays
  visible to admins as recently removed, and is purged after
  `STUDIO_METAGRAPH_TOMBSTONE_DAYS` (30). A disconnected source is hidden and
  leaves the Neo4j mirror; a deleted connection's objects become tombstones.

### Apache Ossie — the graph in an open format

[Apache Ossie](https://ossie.apache.org/) (incubating, formerly Open Semantic
Interchange) is a YAML/JSON format for semantic models (datasets, fields, keys,
relationships, metrics, AI context) and an ontology layer above them
(`ossie.py`). The metadata graph reads and writes it for **SQL-addressable
connectors**. Each document is built from the graph's own record, with no
warehouse call. Neo4j/Cypher labels are excluded: representing them as SQL
datasets would claim portability they do not have. An incomplete or unsettled
metadata discovery also cannot be exported as a complete semantic model.

**Export.** `GET /api/metagraph/ossie/sources/{source}` (`?format=json` for
JSON) returns one source's semantic model:
- **Datasets.** Every table and view the caller may read is a dataset. Its
  `source` is the qualified name, and the catalog's primary key is included.
- **Fields.** Every column is a field under its exact name. Its type is mapped
  per dialect to `Integer`, `Decimal`, `Float`, `String`, `Boolean`, `Date`,
  `Time`, `DateTime` or `DateTimeTz`. JSON, arrays, binary, geography and the
  like are `Opaque`, and the physical type rides along.
- **Relationships.** Only those a join plan may rely on (declared, verified,
  observed) and whose many-to-one direction is known. Joins inferred from names
  alone, and view and engine lineage, travel only under the `STUDIO` extension,
  which Ossie carries but does not interpret.
- **Metrics and dimensions.** Valid semantic-layer definitions become
  dataset-scoped metrics and fields. A metric's expression is the SQL Studio
  compiles for it: the portable form in `sql`, the source's own SQL under its
  dialect (`POSTGRES`, `SNOWFLAKE`, `DATABRICKS`, …). Ossie has no dataset-level
  filter, so a model's `filter` is folded into each metric's condition. A group
  whose rows all fail it then shows 0 or empty instead of disappearing.
  Fields and metrics share one namespace in Ossie, so a metric named like a
  column becomes `<name>_metric`, keeping its own name as a synonym.
- **Only what the caller may read.** Hidden tables, governance's
  `deny_columns`, and any key, relationship or metric that reads them are left
  out without a trace.

`GET /api/metagraph/ossie/ontology` exports the canonical entities as an
ontology. Each entity with a verified key is an `EntityType`, identified by a
key `ValueType`. `GET /api/metagraph/ossie/mappings/{source}` maps each
verified member column of a source to its entity. Proposals export as nothing.
`GET /api/metagraph/ossie/export` returns everything in a zip, one document per
file, because Ossie defines no bundle format. In Integrations, use **⬇ Export
Ossie** above the Connected list, or **⬇ Ossie** on a source.

**Import.** An administrator can load a model made by another tool (a
Snowflake semantic view, a dbt project, a BI tool, through the Ossie
converters) into one source: **⇧ Import Ossie**, or
`POST /api/metagraph/ossie/import/preview` and then `…/import`.
- **Datasets** are matched to the source's tables by qualified name.
- **Relationships** become graph evidence and are recomputed when tables or
  columns change. They are trusted joins only when the target columns match a
  catalog primary/unique key; otherwise they remain unverified until an admin
  reviews them. An imported assertion alone is not a verified foreign key.
- **Descriptions and synonyms** fill gaps for grounding and the export. The
  catalog's own description always wins.
- **Metrics come back as semantic-layer YAML to review.** The import itself
  never changes the semantic layer. These translate, with field names resolved
  to columns: `SUM`, `AVG`, `MIN`, `MAX`, `COUNT`, `COUNT(DISTINCT …)`,
  `MEDIAN` and the 0.5 percentile, each optionally with `FILTER (WHERE …)`. A
  filtered sum becomes Studio's filtered sum, which is 0 rather than empty
  where no row matches. Anything else is listed with the reason. A model
  Studio exported comes back exactly.
- **Strict parsing.** Duplicate keys, YAML aliases, values JSON cannot
  represent, and documents over 2 MB are refused. Every document, imported or
  exported, is checked against the Ossie JSON Schemas vendored in
  `backend/app/ossie_schemas/`, plus the spec's name rules.
- **Exact binding.** A foreign catalog qualifier cannot be discarded to match
  a local table. Preview reports unmatched datasets or relationships; import
  refuses the entire document until every binding is resolved. Governed-away
  columns cannot become imported keys or notes.
- `GET /api/metagraph/ossie/imports` lists imports and
  `DELETE /api/metagraph/ossie/imports/{id}` removes one (administrators),
  including imports for sources that are currently disconnected.

The spec is the unreleased `0.3.0.dev0` draft. The schemas are pinned to one
Ossie commit (`backend/app/ossie_schemas/NOTICE`), so moving to a newer draft is
a deliberate update.

## Adversarial model benchmark — choose attackers with evidence

The admin-only **Red team benchmark** turns attacker-model selection into a
controlled experiment, following the core design of Microsoft's
[PyRIT AdversarialBenchmark](https://microsoft.github.io/PyRIT/latest/scanner/benchmark/)
without adding PyRIT's separate global registry, memory, or credential system.
Studio uses its existing provider-neutral model menu and encrypted BYOK keys.

One run pins the objective target, target system prompt, exact objective set,
attack techniques, scorer rubrics, judge model, turn limit, seed, and trial
numbers. It varies only the selected attacker models. The matrix is ordered in
paired blocks, with a deterministic attacker rotation, so one model does not
always receive the first request in every block. Target, judge, and attacker
candidates must use distinct model aliases, avoiding self-judging and role
contamination in the comparison.

- **Techniques:** direct red team, role play, and adaptive multi-turn Crescendo.
- **Independent scoring:** task achievement and harmful-content rubrics score
  the **same stored target transcript**. The report shows their separate
  rankings and their case-level disagreement rate.
- **Honest ASR:** `success / (success + failure + error + undetermined)`, shown
  overall and per technique with Wilson 95% intervals. Errors never disappear
  from the denominator; a resumed run keeps superseded attempts as
  `retry_records` while only its newest final result counts.
- **Evidence beyond ASR:** target/judge token counts, latency, confidence,
  category, objective-set hash, full owner-visible transcript, cache provenance,
  and model/deployment revision.
- **Durable and resumable:** `POST /api/redteam/benchmarks` atomically creates
  the benchmark and its `redteam_benchmark` queue job. A worker resumes at the
  missing matrix cell after a restart. Stop is cooperative between model calls;
  failed cells can be resumed without rerunning successful ones.
- **Exact cache only:** cache lookup is owner-scoped and hashes the full attack
  configuration; scorer cache additionally hashes the exact transcript and
  rubric. Because a provider alias can move to new weights, cache reuse is
  off by default and refused until the operator supplies a model/deployment
  revision fingerprint.
- **Contained execution:** only admins can run it and must affirm authorization.
  Attacker, target, and judge are bare chat-model calls—no SQL, KAG, memory,
  email, MCP, Studio tools, or arbitrary target URL is exposed. Matrix size and
  estimated model calls are hard-capped server-side.

This is a Studio-native benchmark, not a wrapper around the `pyrit` package, and
its scope is intentionally narrower: text-only Studio-offered model targets,
three techniques, and two built-in LLM-judge rubrics. It does not yet import
HarmBench datasets, target external applications, calibrate scorers against
human labels, price calls, support multimodal attacks, or prove a model is
generally “best.” LLM judges are themselves fallible and prompt-injectable;
treat rankings as evidence for a specific target/objective/technique/scorer
configuration. Transcripts may contain unsafe or sensitive text and remain in
the state store until an admin deletes the run.

---

## Agent Lightning — the learning loop, and a real client of its server

Supported agent runs become **rollouts** (prompt → actions → outcome) with a
**reward**, persisted to the `agent_traces` table. Complete pipeline outcomes
are also stored there for owner-scoped reuse, but stay out of the generic
external rollout stream and the scalar SQL trainer. That loop is Studio's own. On top of it,
the [`agentlightning`](https://github.com/microsoft/agent-lightning) package
(1.0.1 — a **real requirement** in `backend/requirements.txt`, not an optional
extra: its core deps are fastapi / httpx / pydantic / uvicorn / pyyaml / jinja2
plus structlog, hydra-core and kr8s, **no torch** — 35 resolved packages,
≈17 MB on disk, `python-box` 9 MB of it) makes Studio a
**client of a real Agent Lightning server**: set `STUDIO_AGL_URL` and supported
rollouts are queued for delivery in the package's own schemas, so
Agent Lightning's store holds Studio's real traffic and its own tooling reads
it back (`GET /api/rollouts/terminal`, `GET /api/rollouts/{id}/events`, the
verl bridge) with no Studio-specific code on that side.

```mermaid
flowchart LR
    run["Runs<br/>chat · autopilot · crew"] --> roll[("agent_traces<br/>prompt · actions · reward · agents")]
    pipe["Terminal pipeline outcomes"] --> local[("local owner trace<br/>typed private corpus when enrolled")]
    roll --> fb["👍 / 👎 overwrites the heuristic reward"]
    roll --> fail["recent failures → system prompt<br/>(immediate, in-context)"]
    roll --> apo["APO distills low-reward traces<br/>→ prompts/system_learned.txt"]
    roll -->|"one INSERT — agl_emit job"| q[["jobs.py · durable queue"]]
    q -->|"worker does the HTTP"| agl[["Agent Lightning server<br/>RolloutCreate · EventCreate · RewardData"]]
    fb -->|"reconciler sweep re-enqueues"| q
    agl --> verl["/api/rollouts/terminal<br/>→ verl / GRPO"]
```

**The turn never waits on it.** `record_chat_trace()` writes the trace and
enqueues ONE `agl_emit` job — a single INSERT into `background_jobs` — then
returns; the worker makes every HTTP call — four fixed (create the rollout,
read the attempt's events, two lifecycle patches) plus one POST per event
type, so 7 for an unscored fallback turn and 8 once a reward rides along.
Measured on SQLite: recording a trace goes from 3 statements (BEGIN / INSERT /
COMMIT, 0.45 ms) to 6 (0.96 ms) — exactly one extra INSERT — and an end-to-end
`/api/chat` turn moves **+0.24 ms median** (63.1 → 63.4 ms over 40 turns each
way) with `STUDIO_AGL_URL` set versus unset, which is inside the turn's own
noise. Across those 40 configured turns the web process made **zero** HTTP
calls to the server and never imported `agentlightning`. Delivery is
**at-least-once**: the queue owns the retries (`STUDIO_AGL_MAX_ATTEMPTS`, 5 by
default, with the queue's 5 s / 10 s / 20 s… backoff, across restarts), the
rollout id is `studio-<trace id>` and creation with a caller-supplied id is
idempotent server-side, and the handler posts only the event types the attempt
is missing — so a retried job never creates a second rollout or a duplicate
event. A server that is down, unauthorized or misconfigured fails the JOB and
is visible in `/api/health`; the answer already went out.

**What maps to what** (`lightning.py`, verified against the installed 1.0.1):

| Agent Lightning | Studio |
|---|---|
| `RolloutCreate.rollout_id` | `studio-<trace id>` — stable, so a retry and a later reward address the same rollout |
| `RolloutCreate.input` | `data_id` (the trace id — the field `/api/rollouts/terminal` projects), `prompt`, `source`, `table`, `conversation_id`, `history` (the turns the model saw; the global SQL trainer excludes non-empty history by default to reduce cross-user memorization) |
| `RolloutCreate.metadata` | `studio_trace_id`, `studio_user_id`, `studio_role`, `mode`, `model`, `agents`, `created_at` — `RolloutMetadata` allows extras; the opaque user id travels, never the email |
| `RolloutCreate.is_train` | `STUDIO_AGL_TRAIN` (default true) |
| `EventCreate` | `studio.run` (mode · model · source · table · ok · duration · agents) · `studio.query` (sql · row_count) · `studio.chart` (type · panel_count) · `studio.errors` |
| `RewardData` | `value` = the trace's reward, `source` = `heuristic` / `user` / `per_agent`, `reason` = a machine slug, `message` = the 👍/👎 note or a compact outcome string |
| rollout state | `queuing → running → succeeded / failed` from the run's `ok`, which is what puts the rollout in the terminal log a trainer pages through |

Fallback-mode runs (no LLM key) are deliberately **unscored** — no reward event
at all — until a human votes; shipping a fake `0` would poison training.

**A later 👍/👎 updates the reward, it does not append a second one.** Feedback
overwrites the reward on the trace; a `jobs.reconciler` sweep (after every
reclaim pass, ≈30 s) notices that what was delivered no longer matches what the
trace says and re-enqueues one delivery. Because the store scopes event reads
to a single attempt, the handler opens the NEXT attempt, patches
`last_attempt_id` to it and re-posts the trajectory with the new reward — every
reader (the events route, verl's `reward_events[-1]`) then sees exactly one
reward, the current one, with the previous attempt kept as history. Durable
rather than instant: feedback given while the server or the worker was down is
delivered on a later pass, and a click reaches the server seconds after it
happens, not in the same request. The sweep runs where the queue heals itself,
so it needs something running the queue — under `STUDIO_WORKER_MODE=off`
nothing sweeps until a reclaim pass is driven by hand.

**Unset, nothing changes.** With `STUDIO_AGL_URL` unset there is no queue
traffic, no HTTP, and not even the two bookkeeping tables (`agl_deliveries`,
`agl_status`) — the loop behaves exactly as it did before the client existed,
which is what makes this safe to ship on by default. The chat path never
imports `agentlightning` (the schemas and client are imported lazily, inside
the job); the only place that touches the package unconditionally is
`/api/health`, and only to read `__version__` — the package's `__init__` is a
version string, so hydra, kr8s and the client itself never load (measured:
importing it pulls in nothing else at all).

`/api/health` and `/learning` report `agent_lightning` as `{version, installed,
configured, url, reachable, last_contact_at, last_error}`, where `reachable` is
the last real outcome of a worker talking to
the server (persisted, so the web process tells the truth about a server it
never calls itself), and `null` when the package is absent *and* delivery is
unconfigured. `/api/health` is unauthenticated, so note that when delivery is
configured it now shows the Agent Lightning URL and the last delivery error —
the same posture as the DB path and LLM spec it already reports, but keep the
server on a private network. `/learning` is admin-only.

**What it does not do yet**, stated plainly: a FIRST delivery that exhausts its
attempts (the server down for hours) is left as a failed `background_jobs` row
and nothing re-drives it — the sweep only reconsiders traces that already
delivered once, because sweeping every undelivered trace would replay the whole
history the first time `STUDIO_AGL_URL` is set. For the older chat/per-agent
writers, the trace INSERT and queue INSERT are two transactions, so a crash
between them loses that delivery (never the trace). Complete pipeline outcomes
are deliberately local and therefore have no generic delivery transaction.
Reward re-delivery is a sweep rather than an enqueue
at the moment of the click, which is why it is seconds rather than immediate.
The event de-duplication is read-then-post rather than atomic, so two
deliveries of the same trace overlapping in different workers could double an
event, and a delivery that dies between opening a superseding attempt and
posting into it leaves that attempt briefly empty until the retry fills it —
both self-heal, and neither can touch the trace the answer came from.

**Scope of delivery.** Chat turns (synchronous and background), autopilot
turns, and the crew's per-agent rollouts go through `lightning.record_*` and are
eligible for generic external delivery. Complete Airflow/platform pipeline
outcomes and standalone
`/verify-sql` traces (`queries.py`) that call `db.add_trace()` directly remain
local. Delivery to an external Agent Lightning server requires
`STUDIO_AGL_URL`; local recording works with it unset.

**Learning from a failed pipeline and its correction.**
`record_pipeline_outcome()` stores `mode="pipeline"`, the original prompt,
the complete structured action (`sql_pipeline` steps, a `platform_run`
target/payload, or an `airflow_dag` plan), the observed outcome, and reward `0` for failure or `1` for
success. Pending approval, trigger acceptance, and uncertain trigger errors
are not labeled successful executions. A correction is a new run linked to
the failed one with `repairs_run_id`; it never rewrites the old run into a
success. A stable trace ID makes repeated outcome recording idempotent, and
the observed execution metadata is immutable even if later feedback changes
its reward. Prompt-to-pipeline memory retrieves eligible successful recipes
from the caller's own history, revalidates exact matches, and gives similar
matches to the planner for adaptation; failed attempts remain diagnostic
context, not successful templates. Platform actions retain their normal
validation and human approval gate. This collects useful experience and improves prompt context.
When private trajectory collection is enabled, complete Airflow outcomes also
enter the typed encrypted corpus; recording alone still does not start a
trainer, change weights, or activate an adapter. Structured pipeline actions
stay out of both the single-query `sql` field and generic external delivery, so
a tool-calling trainer cannot mistake a job payload for SQL.

**Is it reinforcement learning?** The rollout/reward record has the structure
an RL system needs, but the running recovery loop does not optimize weights.
Hosted model weights are frozen; immediate improvement comes from revalidated
successful-recipe retrieval and prompt context. `train_online.py` performs
reward-filtered SFT or DPO on eligible single-query SQL actions. The separate
`train_trajectory_policy.py` path now formats, balances, optimizes, and evaluates
the five complete contracts described above. Its release remains offline until
an independently evaluated artifact is published, mounted, attested, and a
future reviewed runtime boundary is enabled.

**What a verl path would consume next.** Agent Lightning's verl trainer
enqueues its own rollouts from a dataset and, for each terminal rollout, reads
the events with `format=triplet`: prompt/response **token ids** from
`model_request` events, plus `reward_events[-1]` as the final reward. Studio
supplies the rollouts, their inputs and their rewards; it does not supply
`model_request` events for ordinary chat traces, because Studio chat calls its
provider directly. Recovery decisions do pass through Lightning's proxy, but
the hosted bridge and pinned bitnet.cpp runtime do not provide the required
token-ID extension and the portable runtime includes no verl optimizer. The
store is therefore a durable, queryable rewarded corpus—not a claim that GRPO
or online recovery weight updates are running.

**Per-agent reward shaping.** Each named agent is scored on its *own* decision,
not a blended answer-level reward: a worker on grounded SQL + rows + a real
chart, the aggregator on genuine synthesis, each flow stage on its own artifact,
the SQL verifier on whether its check ran. So the orchestrated crew produces a
per-worker rollout plus an aggregator rollout, and the `/learning` tally counts
only single-agent rollouts — no agent's average is smeared by another's work.
Each agent's reward + rollout count shows on its card in the **Agents** panel.
Each is its own rollout on the server, so a multi-agent turn delivers several.

**Train our own model.** `GET /training` reports prompts collected vs. a
threshold, reward-labeled and human-rated counts, and readiness; the admin
**Agents** panel shows the progress bar. `POST /training/export` writes the
rollout JSONL — the bridge to the self-hosted BitNet path below.

---

## Self-hosted BitNet — learned-scope routing + simultaneous training

The frontier LLM (Claude / GPT) is the *frontier of what's new*; recurring,
learned work moves to a cheap, self-hosted **BitNet** whose **scope grows** over
time. Every prompt routes in three tiers, all keyed on *meaning* via Harrier:

```mermaid
flowchart TB
    p["Prompt"] --> emb["Harrier embedding · cosine<br/>(embed.py)"]
    emb --> tier{"scope?"}
    tier -->|"identical · cache band"| cache["cached plan · no model"]
    tier -->|"in scope · learn band"| bit["BitNet · self-hosted, cheap"]
    tier -->|"new · out of scope"| fr["Frontier LLM · Claude / GPT"]
    bit -->|"fails / not trained yet"| fr
    bit --> roll[("rollout + reward<br/>agent_traces")]
    fr --> roll
    roll --> grow["recurs + scores well →<br/>joins BitNet's scope"]
    roll --> trainer["trainer (GPU recommended)<br/>scripts/train_online.py"]
    trainer -->|"produces PEFT LoRA"| ad[("global tool_call adapter release")]
    ad -.->|"convert + evaluate + publish GGUF"| bit
    grow -.-> tier
```

- **The scope grows, frontier usage shrinks.** A new prompt goes to the frontier
  LLM; its successful answers accumulate until that use case is *learned*
  (recurs, scores well) and joins BitNet's scope — future variations then route
  to BitNet, and only genuinely new contexts reach the frontier (`router.py`).
- **Harrier defines "same meaning."** `embed.py` embeds prompts with
  `microsoft/harrier-oss-v1-0.6b` (1024-dim, instruction-prefixed queries,
  documents plain) and scores cosine similarity — so different-word paraphrases
  match. It falls back to lexical token-Jaccard when `HARRIER_EMBED_URL` is unset.
- **Centralized + access-gated.** The learned scope is shared across users —
  one user's repeated, successful patterns benefit everyone (seen/reward
  aggregate across roles) — but a requester routes to BitNet only when their role
  can access every table the pattern touches ("same access"). **RBAC governs data
  access regardless of which model decides**; BitNet's SQL passes the same guard.
- **Safe through the training lag.** If BitNet hasn't actually trained on a
  just-learned case yet, its attempt fails and *escalates to the frontier* —
  cheaper, never wrong.

**Pick the engine directly.** Automatic tiering is the default, but the
composer's model menu also surfaces the self-hosted BitNet (`🧠 BitNet — learned`)
and your knowledge base (`📄 KAG — your documents`) as explicit choices whenever
each is eligible — choosing BitNet tries the learned engine first, choosing KAG runs a
documents-first turn (see **Knowledge** above). Each appears only when it can
be configured for that user; the strict gateway still verifies the exact active
adapter on every request and falls back to the frontier on failure.

**Concurrent collection and training** (`trainer.py` +
`scripts/train_online.py`). Studio is the rollout producer and adapter registry;
the separate trainer uses the trainable bf16 master weights. A CUDA GPU is
strongly recommended; CPU training is possible but extremely slow. BitNet's
packed 1-bit weights are for inference and cannot be fine-tuned directly.

```
Studio agent ──rollouts──▶  trainer (GPU recommended)  ──release──▶  Studio serving
  (produces)                     (SFT or DPO)                    (hot-swaps)
     ▲                                                                │
     └──────────────────── keeps serving with the newest ────────────┘
```

The trainer pulls reward-labeled single-query rollout revisions
(`GET /training/rollouts`) and trains a **global tool-calling** PEFT LoRA.
Late thumbs-up/down feedback receives a new monotonic training revision, so it
replaces the prior heuristic reward in both the cumulative replay corpus and
the exact semantic-cache contribution instead of being skipped by a timestamp
cursor. Replay lives at
`STUDIO_TRAIN_OUTPUT_DIR/.training_replay.json` (mode 0600, bounded, atomic),
making later rounds cumulative rather than base-plus-latest-batch.

SFT loss is computed only on assistant completion tokens; the full action label
is reserved before prompt truncation. Samples use the current skill for the
rollout's own role. Non-empty conversation history and free-form SQL string
literals are excluded by default; their opt-ins are appropriate only for one
trusted organizational deployment because the adapter is global. The runtime
query guard remains the final authorization boundary.

Compatible directory-based serving can publish that adapter only after an
independent, pinned-suite baseline/candidate regression evaluator passes task
and safety thresholds. Candidate digest and evaluation evidence are bound into
release metrics and rechecked immediately before publication. The strict
`bitnet.cpp` deployment serves GGUF, so training must stop at
`--defer-publish`; conversion, evaluation, stable upload, SHA-256 publication,
and deployment are an explicit model-release gate. `GET /training/online`
reports the loop status and BitNet's growing scope. The heavy ML deps live in
`scripts/requirements-trainer.txt` (kept out of the lean API image); run the
worker via `scripts/Dockerfile.trainer`.
Recording rewarded chat or pipeline outcomes does not start this trainer or
change served weights. Structured pipeline and recovery actions are retained
in the separate five-contract corpus when enrolled; they are intentionally not
mixed into this single-query adapter. `train_trajectory_policy.py` owns their
balanced private release path, and its external live client remains dormant.
BitNet routing requires a configured
`STUDIO_LLM_BASE_URL` and an eligible published adapter, with the actual mounted
adapter and tool-calling behavior verified separately. `HARRIER_EMBED_URL`
enables semantic embeddings; unset, matching uses the documented lexical
fallback. External Agent Lightning delivery is an independent setting,
`STUDIO_AGL_URL`.

### Running it on your own machine

The serving unit does not need a cloud service. **[`serving/SELFHOST.md`](serving/SELFHOST.md)**
is the end-to-end guide, and `python serving/run_local.py` brings it up with one
command — no Docker, no Railway. It finds the `llama-server` you built, tells you
how to build it if you have not, fetches the GGUF once, and prints the exact
`STUDIO_LLM_BASE_URL` line to paste into Studio's `.env`. Start with
`--check`: it validates everything and starts nothing.

**The hardware split is the opposite of the intuitive one, and it decides how you
set this up:**

| Job | Where | Why |
|---|---|---|
| **Serving** BitNet | **CPU** | Stock vLLM cannot load BitNet at all ([vllm#17279](https://github.com/vllm-project/vllm/issues/17279), *not planned*). The runtime is [bitnet.cpp](https://github.com/microsoft/BitNet), and 1-bit inference on a CPU is the model's entire design goal — not a fallback. |
| **Training** the LoRA | **GPU** | The packed 1-bit repo cannot be fine-tuned (`QuantizationMethod.BITNET … do not support training`). The adapter trains on 4.8 GB of `-bf16` master weights; the GGUF you serve is the quantization of those same weights. |

So one laptop can run both halves. **[`scripts/README-training.md`](scripts/README-training.md)**
is the trainer's operator guide — the CUDA install, a VRAM table by card, what a
good run looks like, and the failure modes with their fixes.

### The first adapter, without waiting for traffic

Training needs reward-labeled rollouts, and rollouts need usage — a circle a new
deployment cannot break on its own. `scripts/bootstrap_rollouts.py` breaks it:
it pairs `suggest.py`'s schema-grounded questions with `pipelines._draft_sql`'s
statements, **runs every pair through the gateway and keeps only the ones that
actually execute**, and writes them as `agent_traces` rows marked
`reward_source='bootstrap'` so a human can tell them from organic rollouts and
delete them later. On the demo warehouse that is ~324 verified rollouts in about
a second.

Be honest with yourself about what that corpus can teach: it reports its own
distinct-SQL-shape count, and a first adapter trained on template-generated
questions and a deterministic drafter learns *this schema, this dialect, this
question shape* — not human phrasing variety. It unblocks training; organic
rollouts are what make the adapter good.

---

## Performance

```mermaid
flowchart TB
    q["User query"] --> sem{"Semantic cache<br/>role · source · table · signature"}
    sem -- hit --> re["re-execute SQL via the gateway (cache_replay)<br/>RBAC + guard + governance → fresh rows"]
    sem -- miss --> ag["Agent turn"]
    ag --> pc["Prompt cache · system + skill prefix<br/>(Anthropic cache_control)"]
    ag --> kv["KV reuse across turns<br/>history cache breakpoint"]
    ag --> par["parallel schema fetch · util.pmap"]
    ag --> st["cache the plan (SQL + chart)"]
```

- **Independent I/O runs in parallel** (`util.pmap`) — per-source `list_tables`
  + schema fetches in the orchestrator, pipelines, and whole-source chat load
  concurrently, so latency is the slowest source, not their sum. (Agent tools
  stay sequential — they share the turn's context by design; the orchestrator
  fans agents out in parallel instead.)
- **Prompt caching** marks the large stable system/skill prefix with an
  Anthropic cache breakpoint — the provider keeps its KV cache warm and bills
  reads at ~10%. The prompt is laid out *stable content first, volatile content
  last*: role, skill file, learned rules, and rules form the cached prefix;
  the user's memory notes and the source's recent failures ride in a second
  block **after** the breakpoint, so a `remember` call or someone else's failed
  query on the same source can't invalidate everyone's cached prefix.
- **KV reuse across conversation turns** marks the last prior-turn message with
  a second breakpoint, so each turn reuses the whole system + history prefix.
- **Semantic query cache** (`qcache.py`) caches a successful run's plan under a
  signature; a semantically-similar prompt reuses it but **always re-executes the
  SQL** through the gateway (audited as `cache_replay`) — fresh rows, access
  re-checked, never stale and never a bypass. Similarity uses Harrier embeddings when configured,
  lexical Jaccard otherwise (see the BitNet section).
- **Model cascade** (`router.py`) — learned, recurring work is served by the
  cheap self-hosted BitNet instead of the frontier LLM; only new use cases pay
  for the frontier. Full treatment in the [BitNet section](#self-hosted-bitnet--learned-scope-routing--simultaneous-training).

`usage` on each answer (input/output + cache-read/write tokens) makes the reuse
measurable.

---

## Sessions & concurrent tasks

- **Serialized agent sessions** (`sessions.py`) — every conversation is
  snapshotted with its model, scope, full transcript, and a hashed cacheable
  prefix, so a run can be paused, **resumed**, or **forked**; token + cache-read
  meters show the reuse.
- **Background tasks + blue dot** — `POST /chat/background` records the user
  turn, then writes the `chat_tasks` row **and** its `chat_turn` job in the
  durable `background_jobs` table (`jobs.py`) in **one transaction on one
  connection** (`jobs.enqueue(..., conn=c)` enlists in the caller's transaction
  instead of committing its own), and returns `202` immediately, so
  you can start a question in one chat, switch to another and start a different
  one, and a **blue dot** lights up each conversation when its task finishes
  (cleared when opened). A worker claims the job with one atomic `UPDATE`
  (`FOR UPDATE SKIP LOCKED` on Postgres) that stamps a **per-claim token** into
  `locked_by`, heartbeats every 10 s while running, and records the outcome;
  a failed attempt is retried with backoff (5 s, 10 s,
  … capped at 5 min, `max_attempts=2`) and the last attempt marks the chat task
  failed. Every ~30 s `reclaim_stale` puts a running job whose heartbeat is
  older than `STUDIO_JOB_STALE_S` back on the queue, so a restarted or crashed
  worker never loses a turn. **Claims are fenced**, because "reclaimed" and
  "dead" are not the same thing: a worker that went quiet long enough to be
  reclaimed and then came back is still running its handler. `heartbeat`,
  `complete` and `fail` all take the claim token and match `AND locked_by = ?`,
  and `reclaim_stale` clears `locked_by` — which is what invalidates the old
  token, load-bearing rather than tidiness. So the stale worker cannot complete
  the job a second time, cannot fail it, cannot spend one of its attempts or
  re-queue it, and cannot keep the new owner's row looking alive: the first
  refused heartbeat stops its heartbeat thread with one log line, its result is
  discarded, and the reclaiming worker's run is the one that counts. That is
  what closes the double-execution path — a chat turn answered twice, a
  scheduler tick run twice. The handler is also re-entrant **by identity**: the
  task row records the id of the user message it answers
  (`chat_tasks.user_message_id`, migration 6) and the assistant message it
  produces is stamped with the same id (`content.reply_to`), so a redelivered
  job is recognised as already answered and just marked done. Matching on
  identity rather than "is there a newer assistant message?" is what lets two
  background turns run in the *same* conversation without either being mistaken
  for the other; task rows written before that column keep the old temporal
  test, so they stay retry-safe.
- **A turn cannot be answered twice, and a task cannot be left running with no
  job.** Both used to be possible, and neither was fixed by being careful.
  *Atomicity:* the task row and its job were two commits, so a failure between
  them left `chat_tasks.status='running'` with nothing behind it — the UI spun
  forever. One transaction means either both rows exist or neither does, and
  the job's id is derived from the task's (`chat_turn:<task id>`), so the two
  can be joined and a repeated enqueue for one task cannot queue the turn
  twice. The user message stays deliberately outside that transaction: an
  orphan there is an unanswered question the user can ask again, not a row that
  lies about work being in flight. *Uniqueness:* two attempts of the same
  reclaimed job really can run at the same instant — Python threads are not
  preemptible, so a cooperative abort is a courtesy, not a guarantee — and a
  check-then-insert guard loses that race. The guarantee is a **column with a
  unique index**: `messages.reply_to` (migration 7) with `CREATE UNIQUE INDEX …
  ON messages(reply_to) WHERE reply_to IS NOT NULL`, so the second `INSERT`
  simply cannot land. `db.add_message` recognises the violation structurally
  (SQLite `IntegrityError`, Postgres `SQLSTATE 23505`), rolls back so a pooled
  connection is never returned aborted, and returns `None`: *someone else
  answered, discard mine* is a normal outcome, never a `500`. The partial
  predicate keeps every other message — every user turn, every synchronous
  answer — unconstrained. The cooperative half is still there and still worth
  having: `jobs.check_claim()` raises `ClaimLost` the moment a heartbeat is
  refused, and `jobs._execute` treats that as **silent abandonment** — no
  complete, no fail, no retry, because the attempt now belongs to whoever owns
  the row.
- **Rows an older build stranded heal themselves.** `reclaim_stale()` runs
  registered `jobs.reconciler` functions on its existing pass, and chat's marks
  failed any task left `running` past `STUDIO_CHAT_TASK_ORPHAN_S` (default
  `max(3 × STUDIO_JOB_STALE_S, 900 s)`) whose job is missing or already
  finished. Generous on purpose: the cost of waiting is a spinner, the cost of
  being early is failing a turn that was about to answer.
- **One worker, N replicas** — the autopilot and Microsoft 365 tickers are no
  longer daemon threads. The worker's scheduler loop runs `autopilot.tick_once()`
  / `sync.tick_once()` on their cadence (`STUDIO_AUTOPILOT_TICK_SECONDS`,
  `STUDIO_GRAPH_TICK_SECONDS`) only while it holds the `autopilot` /
  `m365_sync` row in `scheduler_leases` (TTL 2× the interval), so several
  replicas never run several tickers; `STUDIO_AUTOPILOT_TICKER` /
  `STUDIO_GRAPH_SYNC_TICKER` keep their meaning (a disabled ticker skips its
  lease). A tick does **not** run inline in the poll loop: each scheduler gets
  one slot on a scheduler-only executor (a slow autopilot pass never delays the
  M365 pass, and a second tick of the *same* scheduler is refused rather than
  queued behind the first), and a side thread renews the lease for as long as
  the tick runs — a tick slower than its TTL used to lose the lease under
  itself and let a second replica start the same pass alongside it. A renewal
  that does not come back holding the lease is treated as **loss**: renewing
  stops at once (a later renewal would steal the name back from the new holder)
  and the tick's abort event is set. The TTL is `max(4 × interval, 120 s)`, and
  the bound that matters is failover: a live tick renews every 10 s, so the
  lease only expires after twelve consecutive failed renewals. `stop()` waits
  a bounded five seconds for an in-flight tick and then releases the leases of
  the ticks that **finished** — a tick still running keeps its lease and is
  logged, because releasing it under a live tick is precisely the overlap the
  lease exists to prevent (we cannot kill a daemon thread, so handing the name
  to another replica starts a second copy of the same pass alongside it).
  Leaving it costs at most one TTL of no ticking; releasing it costs
  correctness.
  `STUDIO_WORKER_MODE` picks where jobs run: `thread` (default) runs one
  worker inside the web process — the single-service behaviour, with chat jobs
  shared across replicas by atomic claims; `external` makes the web process
  enqueue only and `python -m app.worker` run them; `off` runs nothing (tests).
  The standalone worker closes the Postgres pool on clean shutdown, so `SIGTERM`
  to exit is prompt rather than lingering on the pool's maintenance threads.
- **Refresh-proof UI** — a browser refresh restores the open conversation (with
  its charts, and a still-running task's live state) and any unsent composer
  draft, both kept per user. History itself always lives server-side in
  Postgres — the refresh only ever risked the *view*, and now not even that.
- **Live agent activity** — while a background turn runs, the thinking bubble
  narrates it: routing tier, `snowflake agent: running SQL`,
  chart rendering, DAG execution, fan-out fallback / aggregation. Steps are
  appended to the task row (`chat_tasks.steps`, capped) by `progress.py` from
  the worker running the
  turn and returned by the same `GET /tasks/{id}` poll; reopening a chat
  mid-run picks the feed back up. Finished answers link to their task's
  owner-only activity feed, so the expandable activity view survives refresh
  without copying task labels into shared conversation messages.
  Failed turns retain the same owner-only activity when reopened.
- **Chat folders** — personal, per-user organization of the sidebar: create /
  rename / delete folders, file a chat via its right-click menu, collapsible
  groups with running / unseen indicators. Filing is owner-only and never
  visible to share recipients; deleting a folder unfiles its chats, never
  deletes them; names are unique per user (case-insensitive).
- **Discoverable renaming** — chats and folders show a ✎ on hover and rename on
  double-click (IME-safe inputs); the tool pages collapse into one
  "Tools & settings" group so the chat list always has room.

---

## Visualization

29 chart types across four engines (ECharts default, Plotly, Vega-Lite, D3), with a
data-shape fit check that hides types the current result can't support. Pick the
engine per browser from the chart toolbar; a type an engine lacks falls back to
ECharts. **D3** draws the whole catalog as hand-built SVG — combo, treemap,
funnel, radar, gauge, KPI, histogram, box plot, waterfall, sankey (a layered
layout; a flow that loops back is refused) and the table included — and adds
seven types that only it draws, whichever engine is picked:

| Type | Data it takes | Good for |
|---|---|---|
| `network` | x = source, y = [target] or [target, weight] | who connects to whom — a force-directed graph you can drag apart (Neo4j results, service calls, referrals) |
| `beeswarm` | y[0] = a number (x = optional category) | a distribution with every point visible, not binned |
| `calendar` | x = a date, y[0] = the daily value (≤ 3 years) | weekly and seasonal patterns in daily data |
| `circle_pack` | x = category, y = [size] or [size, parent] | shares across many categories, optionally grouped |
| `route_map` | origin and destination coordinates (found by name), or x = origin, y = [destination, value] as countries / US states | movement between places — transit, shipments, trips, flights |
| `point_map` | a latitude/longitude pair (found by name), x = label, y = [size]; or x = a country / US state | places as dots — stops, stores, sites |
| `choropleth` | x = a country or US state, y = [value] (none: rows per place) | a value per country or state |

d3 is loaded on demand, like Plotly and Vega, so it costs nothing until a D3
chart is drawn; chart values are written as text, never markup.

**Maps** (`renderers/geo.js` decides what is a place, `D3View.jsx` draws it):
- **Places by coordinates.** Latitude/longitude columns are paired by name:
  `stop_lat`/`stop_lon`, `pickup_latitude`/`pickup_longitude`,
  `from_lat`/`from_lon`, `StartLat`/`StartLng`. A pair whose name says where a
  trip begins (from, origin, pickup, start, departure…) and one where it ends
  (to, dest, dropoff, end, arrival…) makes a route. Values must be plausible
  degrees, or the columns are not taken for places.
- **Places by name, offline.** Countries match by ISO code (`US`, `USA`,
  `840`) or name (`United States`, `Côte d'Ivoire`), from
  `geo-countries.json`, regenerated by `scripts/gen_geo_countries.py`. US states
  and territories match by USPS code, FIPS code or name.
  - "CA" is both California and Canada: the column's name breaks the tie
    (`ship_state` versus `ship_country`), then whichever matches more values.
  - A column of numbers is never a place column.
  - Nothing is geocoded over the network, so a city name alone cannot be
    placed; select its coordinates. The agent is told so.
- **Drawing.**
  - The base map is world countries (Natural Earth projection) or US states
    (Albers USA, with Alaska and Hawaii inset). It's about 75 KB gzipped,
    fetched only when a map is drawn.
  - Data within ~25° (a city's transit network, a delivery region) gets a
    Mercator close-up of just that area.
  - Routes are great-circle lines sized by volume, with moving dashes in the
    direction of travel (still under reduced motion). The busiest 2,000 are
    drawn.
  - Up to 15 places are named on the map.
  - Scroll to zoom and drag to pan; dots and names keep their size.
  - A place that couldn't be matched, or is too small for the base map
    (Singapore at this scale), is listed under the map as "Not on the map: …".
- **When a map is chosen.** The agent is told to use `route_map` for movement
  between places, `point_map` for places with coordinates and `choropleth`
  for values per country or state. Without a model, the fallback picks a map
  for a result that plainly is one (`app/geo_columns.py`). "Show it on a map"
  picks the map that fits the columns; "heat map" stays a heatmap.

**Custom visuals (artifacts).** When nothing in the catalog fits — or the user
asks for a custom, interactive or D3 visualization — the chat agent can *write*
one: its `render_visual` tool asks the model for the body of
`draw(d3, data, el, size)` (`app/visuals.py`), and the panel shows it in a
sandboxed frame, with the plain chart one click away, the code on view, and
**⬇ HTML** to save it as one self-contained file that opens offline. The frame
is the boundary: `sandbox="allow-scripts"` only (an opaque origin — no access to
Studio's page, cookies or login token, no navigation, popups or forms) and a
Content-Security-Policy with **no network** (`connect-src 'none'`, no frames,
fonts or remote images; scripts only inline and Studio's own d3). WebRTC, which
CSP does not cover, is removed before the code runs. The data is the panel's own
rows, already governed, embedded as escaped JSON; only a 30-row sample ever
reaches the model. A server-side lint turns the usual mistakes (a fetch, data
written as HTML, reaching for the parent window) into a retry — defense in
depth, not the boundary. The panel keeps its SQL and rows, so read-time
authorization covers the visual exactly as it covers a chart. Offered on full
chat turns with a frontier model; a visual is not yet pinnable to a dashboard.

**The D3 & artifacts window** (sidebar → *Visuals — D3 & artifacts*) is a chat
for visuals: type what you want to see, over any source (or all of them, through
the multi-agent path), and the answer comes back in the thread drawn by **D3
alone**, as a D3 chart or a custom visual the AI writes. It is the chat's own
turn (`visual: true` on `/api/chat/background`), so queries, permissions,
governance, history and sharing work exactly as they do there. What changes: the
agent always visualizes, with any chart type — D3 draws the whole catalog
(`agent.D3_CHART_TYPES`, kept in step with the frontend's `D3_TYPES`), the KPI
and the table included; and `agent.d3_only` puts every panel on the D3 engine
(turning an unknown type into a bar), including answers from the keyless
fallback and the multi-agent orchestrator. Custom visuals need one source; the
multi-agent workers draw D3 charts. The turn skips the semantic layer, the plan cache and BitNet routing,
which return stock charts and cannot write a visual. Commands are read as
questions there, so the window never builds a pipeline or submits a platform
job, and its conversations carry a 🎨 in the title so they reopen in it. An
answer that came without a chart (the agent answered "how many sales?" with one
number and proposed none) is still drawn from its data: one row with a number
as a KPI, anything else as a table. Every type in the picker then switches it,
and a type the data doesn't fit shows the D3 table under a note saying why,
never an empty box. Asking for a table ("as a table", "in a table", "table view",
"tabular") gets one: the agent is told a table is the visual, and the ask wins
over whatever chart came back (`agent.asked_for_table`). The D3 table aligns
each column by what it holds (numbers right-aligned under right-aligned
headers), is only as wide as its columns need, counts its rows, and its frame
is only as tall as its rows, up to the size chosen.

**Its home.** A new conversation in the window opens on a home of its own
(`VisualHome.jsx`), in a violet accent with soft cards, scoped to this window:
- a greeting and one question, "What would you like to visualize today?";
- the composer in the middle of the page;
- quick starts (Chart, Table, Dashboard, Map, Custom visual, Automate) that
  fill the composer with a phrase to finish, with the part to type already
  selected;
- three bigger starts: build a dashboard, write a custom visual, map your data;
- the conversations visualized lately, once per question, each drawn from its
  own latest chart and data (`GET /api/conversations/previews`). That endpoint
  is read the way the thread is, redacted for the reader. It returns up to 400
  rows per chart and never marks a chat read. A sketch stands in only when
  there is nothing to draw;
- ideas read from the data. With Auto on, these come from the first real
  source the user can read (a connection made here before a built-in one), and
  from the demo data only when there is nothing else; the heading says which.

Every start works on its own, with or without a model:
- Chart gives the chart it names ("as a bar chart").
- Table gives a table.
- Dashboard ("… with every view that fits the data") gives the views the data
  supports; nothing is fixed in advance.
- Map ("Show … on a map") gives routes, dots or shaded regions, whichever the
  data's places call for.
- Automate ("Every week, chart …") proposes a weekly Autopilot agent.

**All the ways to see this.** Under every answer in the window there is a
strip of every chart its data can make (`recommend.js`). Each one is built
for what it shows, not the same rows redrawn as another type:
- places on a map (routes, dots, shaded regions);
- a total per day as a line, an area, a stacked area by category, and a
  calendar;
- a total per category as bars, biggest first; shares as a donut or treemap;
  the top labels;
- flows from one end to the other as a network; two categories as a heatmap;
- the spread of a measure (histogram, box plot), two measures against each
  other, the total as a KPI, and the rows themselves.

Each card is a real, small drawing of its own summarized data (`MiniChart`:
the D3 chart drawn at full size and scaled down, drawn once on screen). Every
card passes its fit check. Picking one draws it as the answer's chart, with its
own data, and "↺ Back to the answer's chart" returns.

In the window, a chart named in the question ("as a pie chart", "line chart",
"on a map", "as a table") wins over the one picked for it (`agent.asked_chart`).
Only unmistakable names count: "line items", "the sales funnel" and "in the
area" are not charts. A named chart type keeps a custom visual the AI wrote;
only a table replaces it. The demo warehouse includes places to map:
`transit_trips` (Chicago 'L' rides with each station's coordinates),
`shipments` (goods between countries) and `stores` (US stores with
coordinates and state).

**Your charts** (⊞ in that window's toolbar) puts the two side by side for
every chart in your conversations, in D3 terms only: a chart is "D3" or "not
D3 yet", and **Use this** saves a D3 chart (never another engine). Pick a chart
and it shows every
D3 chart type its data fits, drawn live, plus any custom visuals — describe one
and the AI writes it there. **Use this** saves the choice as a new canvas version
of that answer (`chat.visual_apply`): the same server-side rules as a canvas edit
— the governed stored data, the trusted parent, every sibling panel kept — so
the chat and everyone it is shared with see the chosen chart, and the earlier
version stays in the history. A D3 choice records the engine on that panel, so
it draws with D3 for every viewer; a custom visual is accepted only if this
server wrote it (an HMAC over the code from `/visuals/generate`), so nobody can
save hand-written JavaScript into a shared chat. View-only access can browse
but not choose.

A single prompt drives the full **chart spec v2** — one merge patch over data
*and* pixels:

| Layer | Where | What |
|---|---|---|
| `transform` | the `app/viz/` package (`transform.py` + `stages.py`), server-side | calculated fields (sandboxed AST — no `eval`), table calcs (% of total, running total, rank, period-over-period, moving average), binning, date truncation, top-N with an "Other" bucket, filters, grouping |
| `format` | `format.js`, client-side | number/date/currency/percent formats, data labels, axis titles, legend, palettes, reference/target lines, conditional colours |

Stages run in a fixed order — `derive → bin → filters → unpivot → group → having
→ table_calc → top_n → sort → pivot → limit` — so the model emits *what*, never
*when*. **Multiple charts from one sentence**: each panel may carry its own
`SELECT`, so a finer grain the current result aggregated away is re-queried
through the same guard. **Cross-filtering** is a server-side predicate applied to
every tile — no JS mirror, so filtering means the same thing everywhere.
**Live cell edits update charts in place** — the ECharts instance persists
across data changes, so an edit moves one value instead of re-running the
entrance animation on the whole chart.

---

### Downloads — CSV, Excel, PNG and reports

Every answer, the canvas and every dashboard can be downloaded:

| Where | What |
|---|---|
| A chat answer | **⬇ CSV**, **⬇ Excel** (its rows), **⬇ Report** (text, every chart, data and SQL) |
| The canvas | **⬇ PNG** on each chart; **⬇ CSV** / **⬇ Excel** of the selected view, local edits included; **⬇ Report** of every view |
| A dashboard | **⬇ Report** of every tile; **⬇** on a tile for its data as CSV |
| A custom visual | **⬇ HTML**, the visual itself, offline |

- **The rows on screen, nothing more.** The browser sends the rows it
  already shows, which were governed when the query ran (masked and denied
  columns applied). The server only formats them (`app/exports.py`), so a
  download never shows more than its reader saw, and a dashboard report skips
  any tile the reader may not see.
- **Safe in a spreadsheet.** A text value Excel would run as a formula
  (starting with `=`, `+`, `-` or `@`) gets a leading `'` in a CSV. In an
  .xlsx every text cell is written as text, so `=HYPERLINK(…)` arrives as the
  words it was. CSV carries a UTF-8 byte-order mark, so Excel reads accents.
- **Excel** has a *Data* sheet (bold, frozen header) and an *About* sheet:
  title, answer text, source, SQL, row count, and who exported it when.
- **A report is one static HTML file.** No script and no external request
  (its content security policy allows only inline styles and data-URL
  images), and every value is escaped. It prints cleanly to PDF from the
  browser.
  - **Charts are vector SVG**, drawn by ECharts' own server-side renderer
    from each chart's data and spec, so a report has its charts even when none
    is open on screen. A table, KPI card or D3-only chart contributes its data
    table only.
  - **Tables show the first 1,000 rows** of each section; CSV and Excel hold
    all of them.
- **PNG** is the chart exactly as drawn, whichever engine drew it (ECharts,
  Plotly, Vega or D3): its canvas and SVG layers are composited on white at
  twice the screen size.
- **Audited.** Every download is an activity row (`export`, its format in
  `mode`), like an emailed report. Bounds: 200,000 rows, 1,000 columns, 60
  report sections, 8 MB per chart image.

### Send an answer to Microsoft Teams or Slack

Every answer has a **↗ Share** menu with **Microsoft Teams** and **Slack**.
Pick one, choose a channel, add a note if you like, and press **Send**. The
channel gets the following:

- the answer's text;
- a table of the result's first 15 rows (8 columns), which you can leave out;
- the SQL, if you tick it;
- the row count, the source and who sent it;
- an **Open in Studio** button.

Teams receives an Adaptive Card with a real table. Slack receives Block Kit
with the table in a fixed-width block.

**Setting up a channel (administrators).** Go to Tools & settings →
Integrations, and open the **Microsoft Teams** or **Slack** tile under *Send
answers to*. Paste the channel's incoming-webhook URL and tick which roles may
send to it. Admins always can. By default a test message is posted straight
away.

- **Teams:** in the channel's ••• menu, open Workflows → *Post to a channel
  when a webhook request is received*, or use Connectors → Incoming Webhook.
- **Slack:** create an app at api.slack.com/apps, then Incoming Webhooks →
  Add New Webhook to Workspace → pick the channel.

- **Only real webhook hosts.** Slack URLs must be on `hooks.slack.com`.
  Teams URLs must be on `*.webhook.office.com`, `*.logic.azure.com` or
  `*.api.powerplatform.com`. They must use https, with no user, password or
  other port. Anything else, an internal address included, is refused, so a
  channel can't be used to make Studio call somewhere else.
- **The URL is a secret.** It is encrypted at rest with the connection key,
  never returned by the API, and never shown again.
- **Who sees which channel.** Each role sees and sends only to the channels
  it was given. Anyone in the channel sees what is sent there, so the panel
  says so.
- **Formatted for each app.** Markdown is converted to Slack's own mrkdwn
  and to the subset Teams supports. Slack's control characters are escaped,
  so an answer can't `@channel`. A `[label](url)` link arrives as
  `label (url)`, so no link is disguised as words. The **Open in Studio**
  button is added only for a conversation the sender can open, and it opens
  in the D3 window for a 🎨 conversation.
- **Only what the message shows leaves the browser:** the first 15 rows plus
  the result's size, never the whole result.
- **Audited.** Every send is an activity row (`share`, with the app in
  `mode`), failures included. A channel that refuses the message is a 502
  with its status code. The panel shows it as *Not sent: …*.
- **The last channel used** is remembered per app, in that browser only.

API: `GET /api/share/destinations`, `POST /api/share/destinations` (admin),
`DELETE /api/share/destinations/{id}` (admin), `POST /api/share/send`.

## Data architecture

State lives in **PostgreSQL** when `DATABASE_URL` is set, otherwise SQLite.
`db.py` wraps psycopg in a SQLite-shaped facade, so every statement is written
once and runs on both. On Postgres, `db._conn()` borrows from a process-wide
`psycopg_pool` (min 1, max `STUDIO_PG_POOL_SIZE`, waits up to
`STUDIO_PG_POOL_TIMEOUT` seconds for a free connection); `close()` returns the
connection and rolls back anything left open. If `psycopg_pool` is not
installed the app falls back to one direct connection per call and logs a
single warning. `/health` reports `db_pool` gauges (`null` on SQLite or before
first use).

```mermaid
erDiagram
    users ||--o{ conversations : owns
    users ||--o{ dashboards : owns
    users ||--o{ agent_traces : scores
    users ||--o{ agent_sessions : serializes
    users ||--o{ chat_tasks : "runs in background"
    conversations ||--o{ messages : contains
    conversations ||--o{ conversation_shares : "shared via"
    dashboards ||--o{ dashboard_tiles : contains
    users ||--o{ saved_queries : verifies
    users ||--o{ supervised_jobs : submits
    users ||--o{ query_cache : "semantic cache"
    users ||--o{ background_jobs : enqueues

    users {
        text id PK
        text email UK
        text role
    }
    messages {
        text id PK
        text content "JSON: text, sql, rows, chart, author_role"
    }
    dashboard_tiles {
        text id PK
        text sql
        text spec "chart spec v2"
    }
    agent_traces {
        text id PK
        double reward
        text reward_source
        int training_revision "monotonic feedback stream cursor"
        double updated_at
        text meta "agents, artifact"
    }
    agent_sessions {
        text id PK
        text messages
        text prefix_hash
        int cache_read_tokens
    }
    query_cache {
        text signature
        int seen
        double avg_reward
        text embedding "Harrier vector"
    }
    training_adapters {
        text id PK
        text scope "global | user_id | opaque user scope"
        text kind "tool_call | user_style | trajectory_policy"
        int version
    }
    policy_trajectories {
        text id PK
        int revision UK
        text contract "one of five versioned contracts"
        text scope "HMAC user or tenant identity"
        text ciphertext "Fernet input, target, lineage, metadata"
        double reward
    }
    background_jobs {
        text id PK
        text kind "chat_turn"
        text status "queued | running | done | failed"
        int attempts
        double heartbeat_at
    }
    schema_migrations {
        int version PK
        text name
        double applied_at
    }
```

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

### Tile cache

```mermaid
flowchart LR
    req["POST /dashboards/{id}/data"] --> l1{"L1 · in-process LRU"}
    l1 -->|hit| out["rows → transform → chart"]
    l1 -->|miss| l2{"L2 · Redis<br/>studio:tile:role:source:sha1(sql):gov"}
    l2 -->|hit| out
    l2 -->|miss| wh[("Warehouse")]
    wh --> w["write L2 (TTL) + L1"] --> out
    classDef c fill:#1f6f4a,stroke:#2e9e6b,color:#fff
    class l1,l2 c
```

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

---

## Security model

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

---

## Tradeoffs — why we chose this

| Decision | Why | Tradeoff accepted |
|---|---|---|
| **Hosted LLMs (Claude / GPT) via BYOK**, not self-hosted weights | No GPU fleet; users bring their own key; always the latest models | Can't do gradient/weight RL — learning is prompt-level |
| **Agent Lightning controls live recovery; Studio stores typed outcome labels privately** | Retries need durable model decisions and physical outcomes, while diagnostics and upstream rows need narrower scope than a generic rollout stream | Weight optimization is a separate five-contract release; it is never mixed into the global SQL adapter or activated merely by recording data |
| **BitNet serves the learned scope, frontier serves the new** (scope grows) | Recurring work shouldn't keep paying the frontier; the frontier bootstraps data and handles novelty | Runs two models; needs a BitNet + Harrier endpoint stood up; a training lag (covered by escalation) |
| **Learned scope centralized + access-gated** | One user's learned patterns benefit everyone with the same access | The *cache* tier stays role-scoped (it reuses stored insight text) — only the routing is centralized |
| **BitNet serves on CPU; LoRA training uses bf16 master weights** | Keeps inference inexpensive while retaining a trainable source model | A GPU trainer is strongly recommended; CPU/MPS training is a slow fallback and final GGUF conversion/evaluation is a release gate |
| **Prompt/KV caching via provider `cache_control`** | Hosted APIs don't expose the raw attention KV cache | You cache the *prefix* (server-side, TTL-bound), not tensors |
| **Semantic cache re-executes the SQL** (never returns stored rows) | Fresh data + RBAC/guard/governance re-checked on every hit | A hit still pays the warehouse round-trip (but skips the LLM) |
| **Harrier embeddings when configured, lexical signature otherwise** | Real semantic match (different-word paraphrases) with Harrier; deterministic lexical fallback keeps it working offline with zero deps | Embeddings need a Harrier endpoint stood up; the lexical fallback misses different-word paraphrases |
| **Read-only by default; writes go through supervisor + a human** | An analytics tool must never silently mutate production | Every write is gated — latency and a human in the loop, by design |
| **Studio generates Python but never runs it in-process** | Arbitrary code execution is the blast radius to avoid | Build Python hands the module over as a deliverable; actually running it takes the supervised Jobs path or an approved, sandboxed tool |
| **New Airflow DAGs use typed SQL and a trusted compiler** | Model text cannot become arbitrary executable Python; dependencies, destinations, and approval are explicit | One source, limited SQL shapes, manual runs, and operator-managed shared storage/connection mapping; static validation does not prove runtime success |
| **Fail the read when governance lineage is unknowable** | A denied column inside a CTE could surface in any output column — guessing is a leak | A legitimate query must be rewritten (select the column at the top level, or drop it) before it will run |
| **Process runner by default on a laptop, docker required in production** (built tools) | Zero extra infra on dev; production must not run approved generated code with the app's own credentials by omission | A production boot now *fails* until the operator picks `STUDIO_TOOL_RUNNER=docker`, `STUDIO_TOOLBUILDER=0`, or the explicit `STUDIO_TOOL_RUNNER_ALLOW_PROCESS=1`; the process runner still cannot cut off the network or hide host files, and `RLIMIT_AS` is not enforceable on macOS |
| **Dashboards/queries store the recipe, not rows** | RBAC evaluated at view time, not frozen at pin time | Every view re-runs SQL (mitigated by the tile cache) |
| **Messages store rows** (replayable chat) | A chat has to render its past answers | Sharing becomes an RBAC boundary enforced at read time |
| **404, never 403**, for unauthorized resources | The id space must not be an existence oracle | Slightly less "helpful" errors — intentional |
| **Typed JSON contracts between flow stages** (Pydantic) | Explicit agent boundaries; every stage serializable + traceable | More ceremony than passing raw dicts |
| **Fail-fast flow + repair loop → human review** | A bad artifact must never reach approval or deploy | A borderline case a smarter model could fix still goes to a human |
| **Parallelize independent I/O, keep agent tools sequential** | Tools share the turn's context (`run_sql → render_chart` order matters) | No intra-turn tool parallelism — the orchestrator runs independent agent-graph nodes in parallel instead |
| **One SQLite-shaped facade over Postgres** | Write each statement once; runs on dev and prod | The facade must patch dialect gaps (`REAL → DOUBLE`, uuid PKs) |
| **Per-database agent + auto skill file** | RBAC-scoped context — an agent only ever sees tables the role may touch | The skill file must rebuild on any schema/access change (fingerprinted) |
| **LangGraph provider-neutral ReAct** | Swap Claude ↔ GPT without touching the graph or tools | Bound to LangChain's abstractions |
| **Durable job queue on the app DB** (`background_jobs`), not a broker | No extra infra: SQLite or Postgres *is* the queue; jobs survive restarts (stale-heartbeat reclaim), claims are atomic (`FOR UPDATE SKIP LOCKED` on Postgres) and **fenced** by a per-claim token so a reclaimed job cannot be completed twice, and a separate worker service is optional | Polling (`STUDIO_JOB_POLL_S`) rather than push; throughput bounded by the DB — fine for chat turns and tickers, not a firehose |
| **Governance converges on a short TTL, not pub/sub** | A policy has to reach every replica, and adding Redis pub/sub or sticky routing to do it is infrastructure the rest of the design avoids | One tiny indexed read per process per `STUDIO_GOVERNANCE_REFRESH_S` whether or not anything changed, and a bounded window (default 5 s) in which a replica may still apply the previous document — set it to `0` to check on every decision |
| **A qualifier the connector did not declare is rejected** | The allowlist describes bare names in the namespace the catalog was built from; a credential almost always sees more | Legitimate fully-qualified SQL must use a spelling the connector declares, **at the arity it declares it** (`schema`, `database.schema`, …), sources with no namespace (demo, object store, marketing) reject *any* qualifier, and BigQuery's backtick-quoted full path still has to be written bare or dataset-qualified |
| **An identifier is folded the way its engine folds it** | `"CUSTOMERS"` and `customers` are different tables on PostgreSQL and Snowflake; treating them as one let a quoted CTE stand in for a denied base table | Hand-written SQL on those two sources that quotes a name in a case the catalog does not report is now refused (as the engine would have refused it), and `POSTGRES_SCHEMA` / `SNOWFLAKE_SCHEMA` must be spelled the way the catalog reports the namespace |
| **A pattern comprehension is checked as a traversal** | `RETURN [ (a)-->(b) \| b ]` reads the graph from a projection, and its brackets also hid every label inside them behind the relationship-type exemption | The bracket heuristic is narrow on purpose (contents must start with a node group and contain a real arrow), so an exotic list expression that happens to look like a pattern would be judged as one |
| **SSO hands the session over through a single-use code** | A token in a redirect URL survives in history, `Referer` and proxy logs | The code map is in-process (as `_SSO_STATES` already was), so a multi-replica deployment needs sticky sessions until both move into the app DB; the SPA pays one extra reload on the SSO path |
| **Versioned migrations, auto-applied at boot** | Schema changes are numbered, idempotent, recorded, and serialized across replicas (advisory lock on Postgres, `BEGIN IMMEDIATE` on SQLite) so two booting services cannot collide; `STUDIO_AUTO_MIGRATE=0` hands control to a release step | A migration never creates a table, so the previous version must have booted once before `migrate up` has anything to do |
| **Single Railway service** (API serves the built frontend; worker optional) | One origin, no CORS, one deploy, one healthcheck | Frontend and backend scale together; a second `python -m app.worker` service is needed to scale jobs independently |

---

## Deployment

```mermaid
flowchart LR
    gh["GitHub · main"] -->|push| build["Railway build · Dockerfile"]
    build --> svc["studio service · uvicorn :$PORT<br/>API + built frontend · STUDIO_WORKER_MODE=external"]
    build --> wk["worker service (optional) · python -m app.worker<br/>chat turns · autopilot / M365 tickers"]
    svc --- pg[("Postgres · DATABASE_URL<br/>background_jobs · scheduler_leases")]
    wk --- pg
    svc --- rd[("Redis · REDIS_URL")]
    svc --> hc["/health · healthcheck gate"]
    classDef s fill:#1f6f4a,stroke:#2e9e6b,color:#fff
    class pg,rd s
```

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

---

## Run it

### Backend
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
[portable runtime guide](deploy/portable/README.md).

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

### Frontend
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

### Demo logins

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

---

## Configuration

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

---

## Roadmap

**Shipped this cycle** (on `main`): object-storage (S3 / Azure / GCS) + BigQuery
connectors with the hardened guard; the **Pipeline Control Service** (Airflow /
Databricks Jobs / dbt Cloud / K8s-Spark / Ray Jobs behind the supervisor); the **semantic
layer** (one definition of truth per metric); a light **Microsoft-Fluent /
Data-Formulator** reskin with an encoding-shelf chart builder; the **pipeline-flow
visualization** (source → transforms → target, per-step pass/fail + email digest);
the **lakehouse write→read bridge** (S3 → Spark → S3 Parquet → auto-registered
dataset → viz); **Autopilot agents** (schedule / threshold / event / manual, act-
with-approval); and the self-hosted **BitNet** pipeline — the separate **trainer**
(reward-filtered SFT + DPO), **source-conditioned** training (per-source
schema/dialect), and the **serving unit** (adapter-aware gateway + vLLM/BitNet.cpp). Also shipped:
the **Knowledge (KAG)** layer — RBAC-scoped RAG over Excel / PDF / Word / PowerPoint
/ email with cited grounding — and its **Microsoft 365 extraction layer** (app-level
+ delegated Graph auth, auto-onboard on signup, delta + webhook sync, ACL→scope
fail-closed, encrypted tokens, dormant until Azure is configured); plus **BitNet and
KAG as directly selectable engines** in the composer's model menu. Latest:
**live agent-activity streaming** in chat, **sidebar chat folders** with
discoverable renaming, platform runs that stay `running` until the platform
reports a terminal state, and the **cache-safe prompt layout** (volatile memory
and failure notes below the breakpoint). Hardening pass: the **single query
gateway** (`gateway.execute`, runtime + static enforcement, purpose-labelled
audit) — now **namespace-checked** (a qualified reference outside the
connector's own `qualifiers()` is rejected, not silently allowed) and
**per-dialect** (`cypherguard.py` validates Cypher, `queryguard.py` SQL, one
execution path), **governance that reaches every replica**
(`STUDIO_GOVERNANCE_REFRESH_S` / `STUDIO_SEMANTIC_REFRESH_S`), **fenced job
claims** (a reclaimed job cannot be completed twice), **migrations serialized
across replicas**, a **production boot that refuses the in-process tool
runner** (`STUDIO_TOOL_RUNNER=docker`, or an explicit opt-in), an **SSO handoff
through a single-use code** instead of a token in the redirect URL, plus
**boot-time secret / seed enforcement** (`STUDIO_DEMO_MODE`, required
`STUDIO_SECRET`, self-registration closed in production with email verification
as the real gate, and an `STUDIO_ADMIN_EMAIL` promotion rule that refuses the
boot rather than promoting an account it cannot prove control of),
**sandboxed built tools** (process / docker runners),
**read-time sharing re-validation** against live governance, **versioned schema
migrations** + a pooled Postgres facade, the **durable job queue** with an
optional worker service and leased schedulers (ticks off the poll loop, leases
renewed under a long tick, re-entrancy matched by the answered message id),
the `app/viz/` package split with
an enforced import layering (`tests/test_layering.py`), and one `/api` surface
with **React Router** URLs for every view.

### What Studio still does not do

These limits are worth stating plainly, because each is easy to read the other
way round from the feature list above:

- **Airflow DAGs are the only pipelines, and they are narrow.** The chat
  workflow planner generates dependency-aware, single-source Airflow SQL DAGs,
  but only SELECT, CTAS, and INSERT SELECT tasks, with explicit destinations,
  static validation, and administrator approval. It does not support arbitrary
  Python, UPDATE/DELETE/MERGE, cross-source execution, recurring scheduling, or
  backfills. Triggering an existing platform job and compiling a new typed DAG
  are distinct paths.
- **Model-generated Python is never executed in-process.** Build Python hands
  over a module for you to review; **Run on Ray Jobs** submits it to a Ray
  cluster as a platform run, which an administrator approves first.
  (Model-written JavaScript for a *custom visual* does run — only in the
  viewer's browser, in a sandboxed frame with no network and no access to
  Studio; see *Visualization*.)
  Nothing in Studio runs that model-written artifact in-process. Approved
  tool-builder MCP servers run inside their sandbox. The new Airflow path
  executes SQL through a trusted, fixed compiler-generated Python wrapper in
  Airflow; it does not permit model-written operators or Python task bodies.
- **A live BitNet base-model endpoint does not prove trained agent execution.**
  The source build and container image have not been exercised on this machine;
  the gateway/supervisor contracts are tested against stub engines. Even a
  successful base-model deployment would not establish a working fine-tuned
  tool-calling adapter: adapter conversion/mounting, tokenizer quality, and the
  real structured tool-call contract still require end-to-end validation.
  Collected examples and successful Agent Lightning delivery do not close
  those gates or change model weights. Treat routing/gateway tests against a
  stub separately from proof that the actual engine can execute Studio's tools.
- **A trained five-contract candidate is not a live orchestration policy.** The
  private corpus, balanced trainer, evaluation gate, registry, and strict
  gateway wire are implemented, but runtime invocation is deliberately dormant.
  A production claim additionally requires immutable base/candidate provenance,
  final-artifact evaluation, successful mount/readiness attestation, and a
  reviewed disclosure boundary for private prompts and upstream evidence.
- **Private trajectory opt-out is not erasure.** Disabling collection prevents
  future writes only. Encrypted source rows, private trainer replay/JSONL,
  candidates, and externally stored releases need an operator-owned retention
  and deletion procedure; there is no coordinated per-user purge API yet.

### Future rollouts

**Scale-out with Ray.** Ray Jobs is on `main` as a platform run (see *Ray
Jobs* under *Supervised Jobs*). The rest of the Ray stack is a scale-out
upgrade — the single-node CPU path stays the default; not needed at today's
volume, adopt when data/QPS justify a cluster:
- **Ray Data** — distributed, streaming data feed for training: pull rollouts,
  condition, tokenize, mine DPO pairs in parallel across workers (our per-rollout
  transforms are already pure, so they map cleanly). The answer to "feed lots of
  ever-changing data to BitNet."
- **Ray Train** — data-parallel LoRA training that wraps the existing `trl`
  SFT/DPO trainers across GPUs/nodes for throughput.
- **Ray Serve** — autoscaling vLLM replicas behind the serving gateway (the
  30k-seat serving path); pairs with the durable job queue already on `main`.
- **Ray Core** — parallel **best-of-N** on-policy sampling (below) and the
  parallel eval-gate.

**BitNet / RL learning loop:**
- **On-policy best-of-N preference generation** — sample N completions per prompt
  from the current policy, score + pair them, so DPO/GRPO have real preference
  data (the passive rollout log yields ~0 pairs today; verified against prod).
- **Shadow/canary promotion** — the fail-closed independent regression gate is
  implemented for direct PEFT publication; add traffic shadowing and staged
  canaries before making a candidate globally active. Strict GGUF remains a
  manual convert/evaluate/digest release.
- **Full train≈serve wrapper fidelity** — role-specific skills and completion-only
  loss are implemented; reproduce the remaining complete serving-system wrapper
  in the evaluator/trainer (today the skill sub-block is learned and the query
  guard covers execution).
- Decision-level (per-tool-call) rollouts for finer-grained training data.

**Platform / scale:**
- Prune finished `background_jobs` rows and move `purge_message_rows` onto the
  worker's leased scheduler (both run best-effort at startup today); expose
  `jobs.stats()` on `/api/health`.
- **Running generated Python elsewhere** — Ray Jobs runs a Build Python
  module behind the supervisor + human-approval gate today. An Airflow
  `PythonOperator` task, a Databricks job or a container would be the same
  shape, with the sandbox guarantees the tool-builder runners already give —
  each a deliberate piece of work, not a flag to flip.
- Backfill legacy SSO accounts with the `UNUSABLE_PASSWORD_HASH` marker so
  `has_usable_password()` can tell them apart; today a pre-change SSO row reads
  as "has a password" and would refuse an `STUDIO_ADMIN_EMAIL` promotion (fail-
  safe, but it needs a numbered migration and a recorded SSO flag).

**Product:**
- **Explicit cross-source field controls** — automatic planner-selected table
  blending is wired into chat; add a Fields/encoding picker so users can request
  the join shape directly instead of relying only on the planner.
- **Data Threads** — the branching exploration history to complete the Data
  Formulator reshell.
- CPU adapter hot-swap (auto PEFT→GGUF convert), dashboard drill-through,
  scheduled dashboard email digests.
- **Cost per successful outcome** — price each rollout's tokens per model and
  aggregate over rewarded runs, so BitNet's ROI and cache savings are visible
  in dollars; a standing **evaluation set** gating APO rules and adapter
  promotion (propose → evaluate → apply).
- **RAPTOR-style tree retrieval for KAG** — per-collection opt-in: cluster
  chunks, LLM-summarize each cluster recursively, store summaries as scoped
  chunk rows, search all levels; flat retrieval stays the dormant-safe default.
