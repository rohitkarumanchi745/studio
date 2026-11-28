[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../roadmap.md)

# Roadmap

**Shipped this cycle** (on `main`): object-storage (S3 / Azure / GCS) + BigQuery
connectors with the hardened guard; the **Pipeline Control Service** (Airflow /
Databricks Jobs / dbt Cloud / K8s-Spark / Ray Jobs behind the supervisor); the **semantic
layer** (one definition of truth per metric); a light **Microsoft-Fluent /
Data-Formulator** reskin with an encoding-shelf chart builder; the **pipeline-flow
visualization** (source → transforms → target, per-step pass/fail + email digest);
the **lakehouse write→read bridge** (S3 → Spark → S3 Parquet → auto-registered
dataset → viz); **Autopilot agents** (schedule / threshold / event / manual, act-
with-approval); and the self-hosted **BitNet** pipeline — the separate **trainer**
(reward-filtered SFT + DPO), **source-conditioned** training (per-source
schema/dialect), and the **serving unit** (adapter-aware gateway + vLLM/BitNet.cpp). Also shipped:
the **Knowledge (KAG)** layer — RBAC-scoped RAG over Excel / PDF / Word / PowerPoint
/ email with cited grounding — and its **Microsoft 365 extraction layer** (app-level
+ delegated Graph auth, auto-onboard on signup, delta + webhook sync, ACL→scope
fail-closed, encrypted tokens, dormant until Azure is configured); plus **BitNet and
KAG as directly selectable engines** in the composer's model menu. Latest:
**live agent-activity streaming** in chat, **sidebar chat folders** with
discoverable renaming, platform runs that stay `running` until the platform
reports a terminal state, and the **cache-safe prompt layout** (volatile memory
and failure notes below the breakpoint). Hardening pass: the **single query
gateway** (`gateway.execute`, runtime + static enforcement, purpose-labelled
audit) — now **namespace-checked** (a qualified reference outside the
connector's own `qualifiers()` is rejected, not silently allowed) and
**per-dialect** (`cypherguard.py` validates Cypher, `queryguard.py` SQL, one
execution path), **governance that reaches every replica**
(`STUDIO_GOVERNANCE_REFRESH_S` / `STUDIO_SEMANTIC_REFRESH_S`), **fenced job
claims** (a reclaimed job cannot be completed twice), **migrations serialized
across replicas**, a **production boot that refuses the in-process tool
runner** (`STUDIO_TOOL_RUNNER=docker`, or an explicit opt-in), an **SSO handoff
through a single-use code** instead of a token in the redirect URL, plus
**boot-time secret / seed enforcement** (`STUDIO_DEMO_MODE`, required
`STUDIO_SECRET`, self-registration closed in production with email verification
as the real gate, and an `STUDIO_ADMIN_EMAIL` promotion rule that refuses the
boot rather than promoting an account it cannot prove control of),
**sandboxed built tools** (process / docker runners),
**read-time sharing re-validation** against live governance, **versioned schema
migrations** + a pooled Postgres facade, the **durable job queue** with an
optional worker service and leased schedulers (ticks off the poll loop, leases
renewed under a long tick, re-entrancy matched by the answered message id),
the `app/viz/` package split with
an enforced import layering (`tests/test_layering.py`), and one `/api` surface
with **React Router** URLs for every view.

## What Studio still does not do

These limits are worth stating plainly, because each is easy to read the other
way round from the feature list above:

- **Airflow DAGs are the only pipelines, and they are narrow.** The chat
  workflow planner generates dependency-aware, single-source Airflow SQL DAGs,
  but only SELECT, CTAS, and INSERT SELECT tasks, with explicit destinations,
  static validation, and administrator approval. It does not support arbitrary
  Python, UPDATE/DELETE/MERGE, cross-source execution, recurring scheduling, or
  backfills. Triggering an existing platform job and compiling a new typed DAG
  are distinct paths.
- **Model-generated Python is never executed in-process.** Build Python hands
  over a module for you to review; **Run on Ray Jobs** submits it to a Ray
  cluster as a platform run, which an administrator approves first.
  (Model-written JavaScript for a *custom visual* does run — only in the
  viewer's browser, in a sandboxed frame with no network and no access to
  Studio; see *Visualization*.)
  Nothing in Studio runs that model-written artifact in-process. Approved
  tool-builder MCP servers run inside their sandbox. The new Airflow path
  executes SQL through a trusted, fixed compiler-generated Python wrapper in
  Airflow; it does not permit model-written operators or Python task bodies.
- **A live BitNet base-model endpoint does not prove trained agent execution.**
  The source build and container image have not been exercised on this machine;
  the gateway/supervisor contracts are tested against stub engines. Even a
  successful base-model deployment would not establish a working fine-tuned
  tool-calling adapter: adapter conversion/mounting, tokenizer quality, and the
  real structured tool-call contract still require end-to-end validation.
  Collected examples and successful Agent Lightning delivery do not close
  those gates or change model weights. Treat routing/gateway tests against a
  stub separately from proof that the actual engine can execute Studio's tools.
- **A trained five-contract candidate is not a live orchestration policy.** The
  private corpus, balanced trainer, evaluation gate, registry, and strict
  gateway wire are implemented, but runtime invocation is deliberately dormant.
  A production claim additionally requires immutable base/candidate provenance,
  final-artifact evaluation, successful mount/readiness attestation, and a
  reviewed disclosure boundary for private prompts and upstream evidence.
- **Private trajectory opt-out is not erasure.** Disabling collection prevents
  future writes only. Encrypted source rows, private trainer replay/JSONL,
  candidates, and externally stored releases need an operator-owned retention
  and deletion procedure; there is no coordinated per-user purge API yet.

## Future rollouts

**Scale-out with Ray.** Ray Jobs is on `main` as a platform run (see *Ray
Jobs* under *Supervised Jobs*). The rest of the Ray stack is a scale-out
upgrade — the single-node CPU path stays the default; not needed at today's
volume, adopt when data/QPS justify a cluster:
- **Ray Data** — distributed, streaming data feed for training: pull rollouts,
  condition, tokenize, mine DPO pairs in parallel across workers (our per-rollout
  transforms are already pure, so they map cleanly). The answer to "feed lots of
  ever-changing data to BitNet."
- **Ray Train** — data-parallel LoRA training that wraps the existing `trl`
  SFT/DPO trainers across GPUs/nodes for throughput.
- **Ray Serve** — autoscaling vLLM replicas behind the serving gateway (the
  30k-seat serving path); pairs with the durable job queue already on `main`.
- **Ray Core** — parallel **best-of-N** on-policy sampling (below) and the
  parallel eval-gate.

**BitNet / RL learning loop:**
- **On-policy best-of-N preference generation** — sample N completions per prompt
  from the current policy, score + pair them, so DPO/GRPO have real preference
  data (the passive rollout log yields ~0 pairs today; verified against prod).
- **Shadow/canary promotion** — the fail-closed independent regression gate is
  implemented for direct PEFT publication; add traffic shadowing and staged
  canaries before making a candidate globally active. Strict GGUF remains a
  manual convert/evaluate/digest release.
- **Full train≈serve wrapper fidelity** — role-specific skills and completion-only
  loss are implemented; reproduce the remaining complete serving-system wrapper
  in the evaluator/trainer (today the skill sub-block is learned and the query
  guard covers execution).
- Decision-level (per-tool-call) rollouts for finer-grained training data.

**Platform / scale:**
- Prune finished `background_jobs` rows and move `purge_message_rows` onto the
  worker's leased scheduler (both run best-effort at startup today); expose
  `jobs.stats()` on `/api/health`.
- **Running generated Python elsewhere** — Ray Jobs runs a Build Python
  module behind the supervisor + human-approval gate today. An Airflow
  `PythonOperator` task, a Databricks job or a container would be the same
  shape, with the sandbox guarantees the tool-builder runners already give —
  each a deliberate piece of work, not a flag to flip.
- Backfill legacy SSO accounts with the `UNUSABLE_PASSWORD_HASH` marker so
  `has_usable_password()` can tell them apart; today a pre-change SSO row reads
  as "has a password" and would refuse an `STUDIO_ADMIN_EMAIL` promotion (fail-
  safe, but it needs a numbered migration and a recorded SSO flag).

**Product:**
- **Explicit cross-source field controls** — automatic planner-selected table
  blending is wired into chat; add a Fields/encoding picker so users can request
  the join shape directly instead of relying only on the planner.
- **Data Threads** — the branching exploration history to complete the Data
  Formulator reshell.
- CPU adapter hot-swap (auto PEFT→GGUF convert), dashboard drill-through,
  scheduled dashboard email digests.
- **Cost per successful outcome** — price each rollout's tokens per model and
  aggregate over rewarded runs, so BitNet's ROI and cache savings are visible
  in dollars; a standing **evaluation set** gating APO rules and adapter
  promotion (propose → evaluate → apply).
- **RAPTOR-style tree retrieval for KAG** — per-collection opt-in: cluster
  chunks, LLM-summarize each cluster recursively, store summaries as scoped
  chunk rows, search all levels; flat retrieval stays the dormant-safe default.
