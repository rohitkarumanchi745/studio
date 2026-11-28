# Studio

Ask your data questions in plain English and get answers with charts.

Studio's AI agents write the query, run it safely and draw the chart. They
only read data. Anything that changes data waits for an administrator's
approval.

**Live demo:** https://studio-production-ac35.up.railway.app

![How Studio answers a question](docs/images/overview.png)

## Features

- [**Ask in plain English.**](docs/overview.md) Get an answer and a chart.
- [**Same question, same number.**](docs/semantic-layer.md) Key metrics are
  defined once.
- [**Many sources, one answer.**](docs/agents.md) One agent per source,
  sharing what they find.
- [**Connect from the app.**](docs/data-connections.md) Postgres, Snowflake,
  Databricks, BigQuery and more.
- [**Knows your data.**](docs/metadata-graph.md) Tables, joins and metrics,
  mapped automatically.
- [**Reads your documents.**](docs/knowledge.md) Answers cite the files they
  used.
- [**Dashboards.**](docs/visualization.md) Pin, filter and share charts.
- [**Safe by design.**](docs/security.md) Each person sees only what they're
  allowed to.
- [**Improves with use.**](docs/agent-lightning.md) Runs are scored to make
  the agents better.

## Try it locally

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
export STUDIO_DEMO_MODE=1
uvicorn app.main:app --port 8000
```

Then, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and sign in as `admin@studio.local` with password
`admin123`. Add an `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` to `.env` for the
AI agents. See [Running Studio](docs/running.md).

## Deploy

Railway builds and deploys every push to `main`, with Postgres and Redis.
See [Deployment](docs/deployment.md) and
[Configuration](docs/configuration.md).

## Learn more

[All documentation](docs/README.md)
