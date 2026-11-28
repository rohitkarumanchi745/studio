# Studio

Ask your data anything in plain English. A crew of agents writes the SQL,
runs it read-only through one governed gate, and draws the chart. Anything
that writes, such as a script, a Spark job or an Airflow DAG, waits for an
administrator's approval.

**Live demo:** https://studio-production-ac35.up.railway.app

![How Studio answers a question](docs/images/overview.png)

## What it does

- **Chat with your data.** Data answers come from SQL run read-only through
  one gate: role-based access, a query guard, masking and an audit log.
  [Overview](docs/overview.md)
- **One definition of truth.** Certified metrics compile to the same SQL
  every time, with no model involved.
  [Semantic layer](docs/semantic-layer.md)
- **Many agents, one answer.** Each source gets its own agent. For a
  question that spans sources, planners map out the work and the agents
  share their findings as they go. [Agents](docs/agents.md)
- **Connect from the UI.** Postgres, Snowflake, Databricks, BigQuery, Neo4j,
  Power BI, object stores, Jira, ServiceNow and any SQL database.
  [Data connections](docs/data-connections.md)
- **Knows what every source holds.** Tables, joins, metrics and business
  entities are discovered and kept current, and export as Apache Ossie.
  [Metadata graph](docs/metadata-graph.md)
- **Reads your documents too.** Excel, PDF, Word, PowerPoint and email, with
  citations, scoped to what each user may read.
  [Knowledge](docs/knowledge.md)
- **Charts and dashboards.** 29 chart types on four engines. Pin answers,
  cross-filter and share. [Visualization](docs/visualization.md)
- **Pipelines and platform runs.** Chat drafts Airflow DAGs and starts runs
  on Airflow, Databricks, dbt Cloud, Spark and Ray, each after approval.
  [Overview](docs/overview.md)
- **Learns from use.** Agent runs are scored, and recurring work can move
  to a cheap self-hosted BitNet model once one is trained and served.
  [Agent Lightning](docs/agent-lightning.md) ·
  [BitNet](docs/bitnet.md)

## Run it locally

Backend (Python 3.12):

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
export STUDIO_DEMO_MODE=1
uvicorn app.main:app --port 8000
```

Add `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` to `.env` for the agents. Without
a key, Studio still answers with a basic preview.

Frontend, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Demo mode creates three logins:

- `admin@studio.local` / `admin123`:
  everything, including governance and jobs
- `analyst@studio.local` / `analyst123`:
  everything except admin screens
- `viewer@studio.local` / `viewer123`:
  two demo tables only

These exist only with `STUDIO_DEMO_MODE=1`. More in
[Running Studio](docs/running.md).

## Deploy

Railway builds the `Dockerfile` on every push to `main`. Studio keeps its
state in Postgres and its tile cache in Redis, and falls back to SQLite and
memory when they are not set. See [Deployment](docs/deployment.md).

## Configure

The settings most deployments need:

- `STUDIO_SECRET`: signs logins. Required outside demo mode.
- `STUDIO_LLM`: the model, such as `anthropic:claude-sonnet-5`.
- `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`: the key for that model.
- `DATABASE_URL`: Postgres for Studio's own state.
- `REDIS_URL`: the shared tile cache.

Every setting is in [Configuration](docs/configuration.md) and
`backend/.env.example`.

## Documentation

**Using Studio**

- [Overview](docs/overview.md)
- [Agents](docs/agents.md)
- [Semantic layer](docs/semantic-layer.md)
- [Visualization](docs/visualization.md)
- [Knowledge (documents)](docs/knowledge.md)
- [Sessions and background tasks](docs/sessions.md)

**Data and governance**

- [Data connections](docs/data-connections.md)
- [Metadata graph and Apache Ossie](docs/metadata-graph.md)
- [Security model](docs/security.md)
- [Data architecture](docs/data-architecture.md)

**Learning**

- [Agent Lightning](docs/agent-lightning.md)
- [Self-hosted BitNet](docs/bitnet.md)
- [Red team benchmark](docs/red-team-benchmark.md)

**Operating Studio**

- [Architecture](docs/architecture.md)
- [Running Studio](docs/running.md)
- [Deployment](docs/deployment.md)
- [Configuration](docs/configuration.md)
- [Performance](docs/performance.md)
- [Tradeoffs](docs/tradeoffs.md)
- [Roadmap and limits](docs/roadmap.md)
