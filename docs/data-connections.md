[← Studio](../README.md) · [All docs](README.md)

# Data connections

Administrators connect data sources from the Integrations screen. No config
files, no redeploy.

## Supported sources

- **Databases and warehouses:** PostgreSQL, Snowflake, Databricks SQL,
  BigQuery, Neo4j, Cassandra, LanceDB, and any SQL database with a
  SQLAlchemy driver.
- **Business tools:** Power BI, Jira, ServiceNow, n8n.
- **File storage:** Amazon S3, Azure Blob Storage, Google Cloud Storage.

## How it works

- Pick a source, enter its credentials, and test them before saving.
- Credentials are stored encrypted.
- Each new source is scanned automatically, so the agents know its tables.
- Every source is read through the same read-only checkpoint.

[Full technical reference](reference/data-connections.md)
