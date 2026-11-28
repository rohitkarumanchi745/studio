[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../agents.md)

# The agent platform

## A named crew, not one model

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

![Planners, the server's election, and the agents that run](../images/agent-graph.png)

The skill file carries a fingerprint of `(dialect, allowed tables, schemas)` and
rebuilds itself the moment a schema or a role's access changes — the **Skill
files** view shows exactly what each agent knows.

## Open swarm — agents that talk to each other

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

## Verified SQL library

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

## Data freshness — "as of when"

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

## Autopilot — agents that act on a trigger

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

## Planning context for DAG drafts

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

## Natural prompts → reusable Airflow SQL DAGs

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
[portable runtime guide](../../deploy/portable/README.md), Microsoft's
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
checks](../../deploy/portable/README.md) make those requirements explicit. Nothing in
these tests deploys a service or proves that the live demo has this configuration.

## Training the whole prompt-to-pipeline policy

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

![The trajectory-policy training path](../images/trajectory-policy.png)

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
can advance. See [the trainer guide](../../scripts/README-training.md) and the
[cloud-neutral portable deployment](../../deploy/portable/README.md).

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

## Spark job submissions

A supervised `spark_job` (submitted from Jobs or proposed by an autopilot
agent) posts a Databricks Jobs 2.1 run-submit body. `validate_submission()`
runs at the top of `submit_spark_job()`, before any HTTP call: unique task
keys, exactly one recognized task type per task, compute present
(`warehouse_id` inside a `sql_task`, `existing_cluster_id` / `new_cluster` /
`job_cluster_key` otherwise). Studio's private `output` key is stripped from
what is posted (`api_body()`) while the stored script keeps it for the
lakehouse bridge.

## Supervised execution + human-in-the-loop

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
  (`clusters.py`; setup in [deploy/spark-k8s](../../deploy/spark-k8s/README.md)).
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

## Governance-as-code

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

## Extending the agent — MCP, Build Python, graph DBs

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
