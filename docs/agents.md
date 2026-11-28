[← Studio](../README.md) · [All docs](README.md)

# Agents

Each connected data source gets its own AI agent. An agent only sees the
tables your role may read.

## One question, many sources

- Three planners each propose a plan. Studio checks them and picks one.
- The agents run in parallel. They share what they find on a common board,
  so one agent can use another's results.
- An agent can ask for a helper agent on another source. Studio checks each
  request against your access and a budget.
- The results are combined into one answer or one table.

![Planners, the election, and the agents](images/agent-graph.png)

## Other things agents do

- **Verified SQL.** Save a query once it has been checked and run. Matching
  questions reuse it.
- **Data freshness.** Ask "how current is this data?" and Studio checks the
  newest dates in the tables.
- **Autopilot.** An agent with a goal and a trigger, such as a daily summary
  that flags anything unusual.
- **Pipelines.** Chat drafts Airflow pipelines from a description, for an
  administrator to approve.
- **Governance.** One YAML file sets who can see which sources and tables,
  and which columns are hidden or masked.
- **Extensions.** Add your own tools through MCP servers.

## Settings

- `STUDIO_AGENT_SWARM`: `open` (the default), or `closed` to turn off the
  shared board.
- `STUDIO_SWARM_MAX_AGENTS`: the most agents one answer may use (24).

[Full technical reference](reference/agents.md)
