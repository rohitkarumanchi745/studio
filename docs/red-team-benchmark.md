[← Studio](../README.md) · [All docs](README.md)

# Red team benchmark

An admin-only tool that tests which AI model is best at attacking your setup,
so you can choose one to probe your defenses with evidence.

## How it works

- You choose the target, the attack techniques and the candidate models.
- Every candidate runs the same attacks under the same conditions.
- Each attempt is scored on two separate rubrics, and the report shows the
  success rate with confidence ranges.
- Runs can stop and resume, and every transcript is kept for review.

[Full technical reference](reference/red-team-benchmark.md)
