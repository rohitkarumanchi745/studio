[← Studio](../README.md) · [All docs](README.md)

# Agent Lightning

Studio records how each agent run went, so the agents can improve over time.

## How it works

- Each supported run is saved with what was asked, what the agent did, and a
  score.
- Your 👍 or 👎 on an answer replaces the automatic score.
- Recent failures are shown to the agents right away, so they avoid
  repeating them.
- Runs can be sent to an Agent Lightning server for training. They wait in a
  queue, so answers never slow down.

![The learning loop](images/learning-loop.png)

[Full technical reference](reference/agent-lightning.md)
