[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../data-connections.md)

# Data connections — connect a database from the UI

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

## The integrations marketplace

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

## Object storage — Amazon S3, Azure Blob Storage, Google Cloud Storage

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

## Any SQL database — one connection URL, nothing vendor-specific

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

## Power BI semantic models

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
