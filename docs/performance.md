[← Studio](../README.md) · [All docs](README.md)

# Performance

## What keeps Studio fast

- Sources are queried in parallel, so a question is only as slow as its
  slowest source.
- The model's instructions are cached between questions, which makes each
  call cheaper and faster.
- Successful query plans are cached. A repeat question reruns the saved
  query on fresh data without asking the model again.
- Dashboard tiles are cached in memory and in Redis.

![Caching layers](images/caching.png)

[Full technical reference](reference/performance.md)
