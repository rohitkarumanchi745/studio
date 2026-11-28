[← Studio](../README.md) · [All docs](README.md)

# Metadata graph

Studio keeps a map of every connected source: its tables, its columns, how
the tables join, and the metrics built on them. It maps the structure only,
never the data itself.

## How it works

- When a source is connected, Studio scans it and records what it finds.
- It works out how tables join, from declared keys, views, past queries and
  column names, and marks how sure it is about each join.
- It checks every few minutes for added, changed or removed tables.
- It links the same thing across sources, such as a customer ID in two
  databases, once a person confirms the match.
- The agents use the map to pick the right tables for each question.

## Apache Ossie

Any source's map can be downloaded as an
[Apache Ossie](https://ossie.apache.org/) semantic model, an open format
other analytics tools read. Models from other tools can be imported too.

[Full technical reference](reference/metadata-graph.md)
