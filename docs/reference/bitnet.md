[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../bitnet.md)

# Self-hosted BitNet — learned-scope routing + simultaneous training

The frontier LLM (Claude / GPT) is the *frontier of what's new*; recurring,
learned work moves to a cheap, self-hosted **BitNet** whose **scope grows** over
time. Every prompt routes in three tiers, all keyed on *meaning* via Harrier:

![Learned-scope routing: cache, BitNet, frontier](../images/learned-scope-routing.png)

- **The scope grows, frontier usage shrinks.** A new prompt goes to the frontier
  LLM; its successful answers accumulate until that use case is *learned*
  (recurs, scores well) and joins BitNet's scope — future variations then route
  to BitNet, and only genuinely new contexts reach the frontier (`router.py`).
- **Harrier defines "same meaning."** `embed.py` embeds prompts with
  `microsoft/harrier-oss-v1-0.6b` (1024-dim, instruction-prefixed queries,
  documents plain) and scores cosine similarity — so different-word paraphrases
  match. It falls back to lexical token-Jaccard when `HARRIER_EMBED_URL` is unset.
- **Centralized + access-gated.** The learned scope is shared across users —
  one user's repeated, successful patterns benefit everyone (seen/reward
  aggregate across roles) — but a requester routes to BitNet only when their role
  can access every table the pattern touches ("same access"). **RBAC governs data
  access regardless of which model decides**; BitNet's SQL passes the same guard.
- **Safe through the training lag.** If BitNet hasn't actually trained on a
  just-learned case yet, its attempt fails and *escalates to the frontier* —
  cheaper, never wrong.

**Pick the engine directly.** Automatic tiering is the default, but the
composer's model menu also surfaces the self-hosted BitNet (`🧠 BitNet — learned`)
and your knowledge base (`📄 KAG — your documents`) as explicit choices whenever
each is eligible — choosing BitNet tries the learned engine first, choosing KAG runs a
documents-first turn (see **Knowledge** above). Each appears only when it can
be configured for that user; the strict gateway still verifies the exact active
adapter on every request and falls back to the frontier on failure.

**Concurrent collection and training** (`trainer.py` +
`scripts/train_online.py`). Studio is the rollout producer and adapter registry;
the separate trainer uses the trainable bf16 master weights. A CUDA GPU is
strongly recommended; CPU training is possible but extremely slow. BitNet's
packed 1-bit weights are for inference and cannot be fine-tuned directly.

```
Studio agent ──rollouts──▶  trainer (GPU recommended)  ──release──▶  Studio serving
  (produces)                     (SFT or DPO)                    (hot-swaps)
     ▲                                                                │
     └──────────────────── keeps serving with the newest ────────────┘
```

The trainer pulls reward-labeled single-query rollout revisions
(`GET /training/rollouts`) and trains a **global tool-calling** PEFT LoRA.
Late thumbs-up/down feedback receives a new monotonic training revision, so it
replaces the prior heuristic reward in both the cumulative replay corpus and
the exact semantic-cache contribution instead of being skipped by a timestamp
cursor. Replay lives at
`STUDIO_TRAIN_OUTPUT_DIR/.training_replay.json` (mode 0600, bounded, atomic),
making later rounds cumulative rather than base-plus-latest-batch.

SFT loss is computed only on assistant completion tokens; the full action label
is reserved before prompt truncation. Samples use the current skill for the
rollout's own role. Non-empty conversation history and free-form SQL string
literals are excluded by default; their opt-ins are appropriate only for one
trusted organizational deployment because the adapter is global. The runtime
query guard remains the final authorization boundary.

Compatible directory-based serving can publish that adapter only after an
independent, pinned-suite baseline/candidate regression evaluator passes task
and safety thresholds. Candidate digest and evaluation evidence are bound into
release metrics and rechecked immediately before publication. The strict
`bitnet.cpp` deployment serves GGUF, so training must stop at
`--defer-publish`; conversion, evaluation, stable upload, SHA-256 publication,
and deployment are an explicit model-release gate. `GET /training/online`
reports the loop status and BitNet's growing scope. The heavy ML deps live in
`scripts/requirements-trainer.txt` (kept out of the lean API image); run the
worker via `scripts/Dockerfile.trainer`.
Recording rewarded chat or pipeline outcomes does not start this trainer or
change served weights. Structured pipeline and recovery actions are retained
in the separate five-contract corpus when enrolled; they are intentionally not
mixed into this single-query adapter. `train_trajectory_policy.py` owns their
balanced private release path, and its external live client remains dormant.
BitNet routing requires a configured
`STUDIO_LLM_BASE_URL` and an eligible published adapter, with the actual mounted
adapter and tool-calling behavior verified separately. `HARRIER_EMBED_URL`
enables semantic embeddings; unset, matching uses the documented lexical
fallback. External Agent Lightning delivery is an independent setting,
`STUDIO_AGL_URL`.

## Running it on your own machine

The serving unit does not need a cloud service. **[`serving/SELFHOST.md`](../../serving/SELFHOST.md)**
is the end-to-end guide, and `python serving/run_local.py` brings it up with one
command — no Docker, no Railway. It finds the `llama-server` you built, tells you
how to build it if you have not, fetches the GGUF once, and prints the exact
`STUDIO_LLM_BASE_URL` line to paste into Studio's `.env`. Start with
`--check`: it validates everything and starts nothing.

**The hardware split is the opposite of the intuitive one, and it decides how you
set this up:**

| Job | Where | Why |
|---|---|---|
| **Serving** BitNet | **CPU** | Stock vLLM cannot load BitNet at all ([vllm#17279](https://github.com/vllm-project/vllm/issues/17279), *not planned*). The runtime is [bitnet.cpp](https://github.com/microsoft/BitNet), and 1-bit inference on a CPU is the model's entire design goal — not a fallback. |
| **Training** the LoRA | **GPU** | The packed 1-bit repo cannot be fine-tuned (`QuantizationMethod.BITNET … do not support training`). The adapter trains on 4.8 GB of `-bf16` master weights; the GGUF you serve is the quantization of those same weights. |

So one laptop can run both halves. **[`scripts/README-training.md`](../../scripts/README-training.md)**
is the trainer's operator guide — the CUDA install, a VRAM table by card, what a
good run looks like, and the failure modes with their fixes.

## The first adapter, without waiting for traffic

Training needs reward-labeled rollouts, and rollouts need usage — a circle a new
deployment cannot break on its own. `scripts/bootstrap_rollouts.py` breaks it:
it pairs `suggest.py`'s schema-grounded questions with `pipelines._draft_sql`'s
statements, **runs every pair through the gateway and keeps only the ones that
actually execute**, and writes them as `agent_traces` rows marked
`reward_source='bootstrap'` so a human can tell them from organic rollouts and
delete them later. On the demo warehouse that is ~324 verified rollouts in about
a second.

Be honest with yourself about what that corpus can teach: it reports its own
distinct-SQL-shape count, and a first adapter trained on template-generated
questions and a deterministic drafter learns *this schema, this dialect, this
question shape* — not human phrasing variety. It unblocks training; organic
rollouts are what make the adapter good.
