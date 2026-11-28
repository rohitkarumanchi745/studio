[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../metadata-graph.md)

# Metadata graph — what every source contains, discovered automatically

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

## Apache Ossie — the graph in an open format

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
