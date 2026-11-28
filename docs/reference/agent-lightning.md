[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../agent-lightning.md)

# Agent Lightning — the learning loop, and a real client of its server

Supported agent runs become **rollouts** (prompt → actions → outcome) with a
**reward**, persisted to the `agent_traces` table. Complete pipeline outcomes
are also stored there for owner-scoped reuse, but stay out of the generic
external rollout stream and the scalar SQL trainer. That loop is Studio's own. On top of it,
the [`agentlightning`](https://github.com/microsoft/agent-lightning) package
(1.0.1 — a **real requirement** in `backend/requirements.txt`, not an optional
extra: its core deps are fastapi / httpx / pydantic / uvicorn / pyyaml / jinja2
plus structlog, hydra-core and kr8s, **no torch** — 35 resolved packages,
≈17 MB on disk, `python-box` 9 MB of it) makes Studio a
**client of a real Agent Lightning server**: set `STUDIO_AGL_URL` and supported
rollouts are queued for delivery in the package's own schemas, so
Agent Lightning's store holds Studio's real traffic and its own tooling reads
it back (`GET /api/rollouts/terminal`, `GET /api/rollouts/{id}/events`, the
verl bridge) with no Studio-specific code on that side.

![The Agent Lightning learning loop](../images/learning-loop.png)

**The turn never waits on it.** `record_chat_trace()` writes the trace and
enqueues ONE `agl_emit` job — a single INSERT into `background_jobs` — then
returns; the worker makes every HTTP call — four fixed (create the rollout,
read the attempt's events, two lifecycle patches) plus one POST per event
type, so 7 for an unscored fallback turn and 8 once a reward rides along.
Measured on SQLite: recording a trace goes from 3 statements (BEGIN / INSERT /
COMMIT, 0.45 ms) to 6 (0.96 ms) — exactly one extra INSERT — and an end-to-end
`/api/chat` turn moves **+0.24 ms median** (63.1 → 63.4 ms over 40 turns each
way) with `STUDIO_AGL_URL` set versus unset, which is inside the turn's own
noise. Across those 40 configured turns the web process made **zero** HTTP
calls to the server and never imported `agentlightning`. Delivery is
**at-least-once**: the queue owns the retries (`STUDIO_AGL_MAX_ATTEMPTS`, 5 by
default, with the queue's 5 s / 10 s / 20 s… backoff, across restarts), the
rollout id is `studio-<trace id>` and creation with a caller-supplied id is
idempotent server-side, and the handler posts only the event types the attempt
is missing — so a retried job never creates a second rollout or a duplicate
event. A server that is down, unauthorized or misconfigured fails the JOB and
is visible in `/api/health`; the answer already went out.

**What maps to what** (`lightning.py`, verified against the installed 1.0.1):

| Agent Lightning | Studio |
|---|---|
| `RolloutCreate.rollout_id` | `studio-<trace id>` — stable, so a retry and a later reward address the same rollout |
| `RolloutCreate.input` | `data_id` (the trace id — the field `/api/rollouts/terminal` projects), `prompt`, `source`, `table`, `conversation_id`, `history` (the turns the model saw; the global SQL trainer excludes non-empty history by default to reduce cross-user memorization) |
| `RolloutCreate.metadata` | `studio_trace_id`, `studio_user_id`, `studio_role`, `mode`, `model`, `agents`, `created_at` — `RolloutMetadata` allows extras; the opaque user id travels, never the email |
| `RolloutCreate.is_train` | `STUDIO_AGL_TRAIN` (default true) |
| `EventCreate` | `studio.run` (mode · model · source · table · ok · duration · agents) · `studio.query` (sql · row_count) · `studio.chart` (type · panel_count) · `studio.errors` |
| `RewardData` | `value` = the trace's reward, `source` = `heuristic` / `user` / `per_agent`, `reason` = a machine slug, `message` = the 👍/👎 note or a compact outcome string |
| rollout state | `queuing → running → succeeded / failed` from the run's `ok`, which is what puts the rollout in the terminal log a trainer pages through |

Fallback-mode runs (no LLM key) are deliberately **unscored** — no reward event
at all — until a human votes; shipping a fake `0` would poison training.

**A later 👍/👎 updates the reward, it does not append a second one.** Feedback
overwrites the reward on the trace; a `jobs.reconciler` sweep (after every
reclaim pass, ≈30 s) notices that what was delivered no longer matches what the
trace says and re-enqueues one delivery. Because the store scopes event reads
to a single attempt, the handler opens the NEXT attempt, patches
`last_attempt_id` to it and re-posts the trajectory with the new reward — every
reader (the events route, verl's `reward_events[-1]`) then sees exactly one
reward, the current one, with the previous attempt kept as history. Durable
rather than instant: feedback given while the server or the worker was down is
delivered on a later pass, and a click reaches the server seconds after it
happens, not in the same request. The sweep runs where the queue heals itself,
so it needs something running the queue — under `STUDIO_WORKER_MODE=off`
nothing sweeps until a reclaim pass is driven by hand.

**Unset, nothing changes.** With `STUDIO_AGL_URL` unset there is no queue
traffic, no HTTP, and not even the two bookkeeping tables (`agl_deliveries`,
`agl_status`) — the loop behaves exactly as it did before the client existed,
which is what makes this safe to ship on by default. The chat path never
imports `agentlightning` (the schemas and client are imported lazily, inside
the job); the only place that touches the package unconditionally is
`/api/health`, and only to read `__version__` — the package's `__init__` is a
version string, so hydra, kr8s and the client itself never load (measured:
importing it pulls in nothing else at all).

`/api/health` and `/learning` report `agent_lightning` as `{version, installed,
configured, url, reachable, last_contact_at, last_error}`, where `reachable` is
the last real outcome of a worker talking to
the server (persisted, so the web process tells the truth about a server it
never calls itself), and `null` when the package is absent *and* delivery is
unconfigured. `/api/health` is unauthenticated, so note that when delivery is
configured it now shows the Agent Lightning URL and the last delivery error —
the same posture as the DB path and LLM spec it already reports, but keep the
server on a private network. `/learning` is admin-only.

**What it does not do yet**, stated plainly: a FIRST delivery that exhausts its
attempts (the server down for hours) is left as a failed `background_jobs` row
and nothing re-drives it — the sweep only reconsiders traces that already
delivered once, because sweeping every undelivered trace would replay the whole
history the first time `STUDIO_AGL_URL` is set. For the older chat/per-agent
writers, the trace INSERT and queue INSERT are two transactions, so a crash
between them loses that delivery (never the trace). Complete pipeline outcomes
are deliberately local and therefore have no generic delivery transaction.
Reward re-delivery is a sweep rather than an enqueue
at the moment of the click, which is why it is seconds rather than immediate.
The event de-duplication is read-then-post rather than atomic, so two
deliveries of the same trace overlapping in different workers could double an
event, and a delivery that dies between opening a superseding attempt and
posting into it leaves that attempt briefly empty until the retry fills it —
both self-heal, and neither can touch the trace the answer came from.

**Scope of delivery.** Chat turns (synchronous and background), autopilot
turns, and the crew's per-agent rollouts go through `lightning.record_*` and are
eligible for generic external delivery. Complete Airflow/platform pipeline
outcomes and standalone
`/verify-sql` traces (`queries.py`) that call `db.add_trace()` directly remain
local. Delivery to an external Agent Lightning server requires
`STUDIO_AGL_URL`; local recording works with it unset.

**Learning from a failed pipeline and its correction.**
`record_pipeline_outcome()` stores `mode="pipeline"`, the original prompt,
the complete structured action (`sql_pipeline` steps, a `platform_run`
target/payload, or an `airflow_dag` plan), the observed outcome, and reward `0` for failure or `1` for
success. Pending approval, trigger acceptance, and uncertain trigger errors
are not labeled successful executions. A correction is a new run linked to
the failed one with `repairs_run_id`; it never rewrites the old run into a
success. A stable trace ID makes repeated outcome recording idempotent, and
the observed execution metadata is immutable even if later feedback changes
its reward. Prompt-to-pipeline memory retrieves eligible successful recipes
from the caller's own history, revalidates exact matches, and gives similar
matches to the planner for adaptation; failed attempts remain diagnostic
context, not successful templates. Platform actions retain their normal
validation and human approval gate. This collects useful experience and improves prompt context.
When private trajectory collection is enabled, complete Airflow outcomes also
enter the typed encrypted corpus; recording alone still does not start a
trainer, change weights, or activate an adapter. Structured pipeline actions
stay out of both the single-query `sql` field and generic external delivery, so
a tool-calling trainer cannot mistake a job payload for SQL.

**Is it reinforcement learning?** The rollout/reward record has the structure
an RL system needs, but the running recovery loop does not optimize weights.
Hosted model weights are frozen; immediate improvement comes from revalidated
successful-recipe retrieval and prompt context. `train_online.py` performs
reward-filtered SFT or DPO on eligible single-query SQL actions. The separate
`train_trajectory_policy.py` path now formats, balances, optimizes, and evaluates
the five complete contracts described above. Its release remains offline until
an independently evaluated artifact is published, mounted, attested, and a
future reviewed runtime boundary is enabled.

**What a verl path would consume next.** Agent Lightning's verl trainer
enqueues its own rollouts from a dataset and, for each terminal rollout, reads
the events with `format=triplet`: prompt/response **token ids** from
`model_request` events, plus `reward_events[-1]` as the final reward. Studio
supplies the rollouts, their inputs and their rewards; it does not supply
`model_request` events for ordinary chat traces, because Studio chat calls its
provider directly. Recovery decisions do pass through Lightning's proxy, but
the hosted bridge and pinned bitnet.cpp runtime do not provide the required
token-ID extension and the portable runtime includes no verl optimizer. The
store is therefore a durable, queryable rewarded corpus—not a claim that GRPO
or online recovery weight updates are running.

**Per-agent reward shaping.** Each named agent is scored on its *own* decision,
not a blended answer-level reward: a worker on grounded SQL + rows + a real
chart, the aggregator on genuine synthesis, each flow stage on its own artifact,
the SQL verifier on whether its check ran. So the orchestrated crew produces a
per-worker rollout plus an aggregator rollout, and the `/learning` tally counts
only single-agent rollouts — no agent's average is smeared by another's work.
Each agent's reward + rollout count shows on its card in the **Agents** panel.
Each is its own rollout on the server, so a multi-agent turn delivers several.

**Train our own model.** `GET /training` reports prompts collected vs. a
threshold, reward-labeled and human-rated counts, and readiness; the admin
**Agents** panel shows the progress bar. `POST /training/export` writes the
rollout JSONL — the bridge to the self-hosted BitNet path below.
