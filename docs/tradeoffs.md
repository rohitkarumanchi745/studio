[← Studio](../README.md) · [All docs](README.md)

# Tradeoffs

The main design choices, and what they cost.

- **Hosted AI models, with your own key.** No GPUs to run. The cost: learning
  happens through prompts, not by changing the model itself.
- **Read-only by default.** Studio can't change production data by accident.
  The cost: every write waits for a person.
- **Generated code never runs inside Studio.** It is handed over, or run as
  an approved job. The cost: an extra step.
- **Cached queries rerun on fresh data.** Answers stay current and access is
  checked again. The cost: a repeat still queries the database, though it
  skips the AI model.
- **A small self-hosted model for familiar work.** Repeat questions stop
  paying for the large model. The cost: running and training a second model.

[Every tradeoff, in full](reference/tradeoffs.md)
