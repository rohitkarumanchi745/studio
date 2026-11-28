[← Studio](../README.md) · [All docs](README.md)

# Semantic layer

Without it, the AI writes new SQL for every question, so "revenue" could be
calculated two different ways. The semantic layer fixes that.

## How it works

- An administrator defines each metric once, in a YAML file. For example,
  revenue is the sum of the revenue column.
- When a question matches a metric, Studio builds the SQL from its
  definition. The same question always gives the same number.
- No AI model is involved, so it works even without an API key.
- Questions it can't match go to the AI agents as usual.
- Metrics can be marked certified, with an owner and a version.

![The semantic layer answers first](images/semantic-layer-flow.png)

[Full technical reference](reference/semantic-layer.md)
