[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../performance.md)

# Performance

![Caching layers for a query](../images/caching.png)

- **Independent I/O runs in parallel** (`util.pmap`) — per-source `list_tables`
  + schema fetches in the orchestrator, pipelines, and whole-source chat load
  concurrently, so latency is the slowest source, not their sum. (Agent tools
  stay sequential — they share the turn's context by design; the orchestrator
  fans agents out in parallel instead.)
- **Prompt caching** marks the large stable system/skill prefix with an
  Anthropic cache breakpoint — the provider keeps its KV cache warm and bills
  reads at ~10%. The prompt is laid out *stable content first, volatile content
  last*: role, skill file, learned rules, and rules form the cached prefix;
  the user's memory notes and the source's recent failures ride in a second
  block **after** the breakpoint, so a `remember` call or someone else's failed
  query on the same source can't invalidate everyone's cached prefix.
- **KV reuse across conversation turns** marks the last prior-turn message with
  a second breakpoint, so each turn reuses the whole system + history prefix.
- **Semantic query cache** (`qcache.py`) caches a successful run's plan under a
  signature; a semantically-similar prompt reuses it but **always re-executes the
  SQL** through the gateway (audited as `cache_replay`) — fresh rows, access
  re-checked, never stale and never a bypass. Similarity uses Harrier embeddings when configured,
  lexical Jaccard otherwise (see the BitNet section).
- **Model cascade** (`router.py`) — learned, recurring work is served by the
  cheap self-hosted BitNet instead of the frontier LLM; only new use cases pay
  for the frontier. Full treatment in the [BitNet section](bitnet.md#self-hosted-bitnet--learned-scope-routing--simultaneous-training).

`usage` on each answer (input/output + cache-read/write tokens) makes the reuse
measurable.
