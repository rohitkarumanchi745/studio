[← Studio](../README.md) · [All docs](README.md)

# Architecture

Studio is one web app: a React frontend and a Python (FastAPI) backend, with
Postgres for its own data and Redis as a cache.

## How a question is answered

1. If the question matches a defined metric, the semantic layer builds the
   query. No AI model is needed.
2. Otherwise Studio checks its cache, then asks an AI agent.
3. The agent writes SQL for its data source.
4. Every query passes one checkpoint: who may see what, a read-only check,
   a row limit, masking and an audit log.
5. The answer and chart come back, and the run is recorded so Studio can
   learn from it.

![How one question is answered](images/request-flow.png)

## Auto routing

Studio picks the source and tables for each question by matching it against
what each source contains. You can also pick a source yourself.

[Full technical reference, with the complete architecture diagram](reference/architecture.md)
