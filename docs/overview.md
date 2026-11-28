[← Studio](../README.md) · [All docs](README.md)

# What Studio does

Studio lets you ask questions about your data in plain English and get
answers with charts.

## The main parts

- **Chat.** Ask a question. Studio finds the right data, writes the query,
  runs it and shows a chart.
- **Many sources at once.** A question can span several databases. Each gets
  its own agent, and their answers are combined.
- **Safe by default.** Studio only reads data. Anything that changes data
  needs an administrator's approval first.
- **More than your data.** Chat also answers general questions, can search
  the web if you turn it on, and can read files from a shared folder.
- **Pipelines.** Describe an Airflow pipeline. Studio drafts the steps, asks
  about anything missing, and sends it for approval.
- **Platform runs.** Ask Studio to start a job on Airflow, Databricks, dbt
  Cloud, Spark or Ray. An administrator approves each run.

[Full technical reference](reference/overview.md)
