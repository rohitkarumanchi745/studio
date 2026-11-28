[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../sessions.md)

# Sessions & concurrent tasks

- **Serialized agent sessions** (`sessions.py`) — every conversation is
  snapshotted with its model, scope, full transcript, and a hashed cacheable
  prefix, so a run can be paused, **resumed**, or **forked**; token + cache-read
  meters show the reuse.
- **Background tasks + blue dot** — `POST /chat/background` records the user
  turn, then writes the `chat_tasks` row **and** its `chat_turn` job in the
  durable `background_jobs` table (`jobs.py`) in **one transaction on one
  connection** (`jobs.enqueue(..., conn=c)` enlists in the caller's transaction
  instead of committing its own), and returns `202` immediately, so
  you can start a question in one chat, switch to another and start a different
  one, and a **blue dot** lights up each conversation when its task finishes
  (cleared when opened). A worker claims the job with one atomic `UPDATE`
  (`FOR UPDATE SKIP LOCKED` on Postgres) that stamps a **per-claim token** into
  `locked_by`, heartbeats every 10 s while running, and records the outcome;
  a failed attempt is retried with backoff (5 s, 10 s,
  … capped at 5 min, `max_attempts=2`) and the last attempt marks the chat task
  failed. Every ~30 s `reclaim_stale` puts a running job whose heartbeat is
  older than `STUDIO_JOB_STALE_S` back on the queue, so a restarted or crashed
  worker never loses a turn. **Claims are fenced**, because "reclaimed" and
  "dead" are not the same thing: a worker that went quiet long enough to be
  reclaimed and then came back is still running its handler. `heartbeat`,
  `complete` and `fail` all take the claim token and match `AND locked_by = ?`,
  and `reclaim_stale` clears `locked_by` — which is what invalidates the old
  token, load-bearing rather than tidiness. So the stale worker cannot complete
  the job a second time, cannot fail it, cannot spend one of its attempts or
  re-queue it, and cannot keep the new owner's row looking alive: the first
  refused heartbeat stops its heartbeat thread with one log line, its result is
  discarded, and the reclaiming worker's run is the one that counts. That is
  what closes the double-execution path — a chat turn answered twice, a
  scheduler tick run twice. The handler is also re-entrant **by identity**: the
  task row records the id of the user message it answers
  (`chat_tasks.user_message_id`, migration 6) and the assistant message it
  produces is stamped with the same id (`content.reply_to`), so a redelivered
  job is recognised as already answered and just marked done. Matching on
  identity rather than "is there a newer assistant message?" is what lets two
  background turns run in the *same* conversation without either being mistaken
  for the other; task rows written before that column keep the old temporal
  test, so they stay retry-safe.
- **A turn cannot be answered twice, and a task cannot be left running with no
  job.** Both used to be possible, and neither was fixed by being careful.
  *Atomicity:* the task row and its job were two commits, so a failure between
  them left `chat_tasks.status='running'` with nothing behind it — the UI spun
  forever. One transaction means either both rows exist or neither does, and
  the job's id is derived from the task's (`chat_turn:<task id>`), so the two
  can be joined and a repeated enqueue for one task cannot queue the turn
  twice. The user message stays deliberately outside that transaction: an
  orphan there is an unanswered question the user can ask again, not a row that
  lies about work being in flight. *Uniqueness:* two attempts of the same
  reclaimed job really can run at the same instant — Python threads are not
  preemptible, so a cooperative abort is a courtesy, not a guarantee — and a
  check-then-insert guard loses that race. The guarantee is a **column with a
  unique index**: `messages.reply_to` (migration 7) with `CREATE UNIQUE INDEX …
  ON messages(reply_to) WHERE reply_to IS NOT NULL`, so the second `INSERT`
  simply cannot land. `db.add_message` recognises the violation structurally
  (SQLite `IntegrityError`, Postgres `SQLSTATE 23505`), rolls back so a pooled
  connection is never returned aborted, and returns `None`: *someone else
  answered, discard mine* is a normal outcome, never a `500`. The partial
  predicate keeps every other message — every user turn, every synchronous
  answer — unconstrained. The cooperative half is still there and still worth
  having: `jobs.check_claim()` raises `ClaimLost` the moment a heartbeat is
  refused, and `jobs._execute` treats that as **silent abandonment** — no
  complete, no fail, no retry, because the attempt now belongs to whoever owns
  the row.
- **Rows an older build stranded heal themselves.** `reclaim_stale()` runs
  registered `jobs.reconciler` functions on its existing pass, and chat's marks
  failed any task left `running` past `STUDIO_CHAT_TASK_ORPHAN_S` (default
  `max(3 × STUDIO_JOB_STALE_S, 900 s)`) whose job is missing or already
  finished. Generous on purpose: the cost of waiting is a spinner, the cost of
  being early is failing a turn that was about to answer.
- **One worker, N replicas** — the autopilot and Microsoft 365 tickers are no
  longer daemon threads. The worker's scheduler loop runs `autopilot.tick_once()`
  / `sync.tick_once()` on their cadence (`STUDIO_AUTOPILOT_TICK_SECONDS`,
  `STUDIO_GRAPH_TICK_SECONDS`) only while it holds the `autopilot` /
  `m365_sync` row in `scheduler_leases` (TTL 2× the interval), so several
  replicas never run several tickers; `STUDIO_AUTOPILOT_TICKER` /
  `STUDIO_GRAPH_SYNC_TICKER` keep their meaning (a disabled ticker skips its
  lease). A tick does **not** run inline in the poll loop: each scheduler gets
  one slot on a scheduler-only executor (a slow autopilot pass never delays the
  M365 pass, and a second tick of the *same* scheduler is refused rather than
  queued behind the first), and a side thread renews the lease for as long as
  the tick runs — a tick slower than its TTL used to lose the lease under
  itself and let a second replica start the same pass alongside it. A renewal
  that does not come back holding the lease is treated as **loss**: renewing
  stops at once (a later renewal would steal the name back from the new holder)
  and the tick's abort event is set. The TTL is `max(4 × interval, 120 s)`, and
  the bound that matters is failover: a live tick renews every 10 s, so the
  lease only expires after twelve consecutive failed renewals. `stop()` waits
  a bounded five seconds for an in-flight tick and then releases the leases of
  the ticks that **finished** — a tick still running keeps its lease and is
  logged, because releasing it under a live tick is precisely the overlap the
  lease exists to prevent (we cannot kill a daemon thread, so handing the name
  to another replica starts a second copy of the same pass alongside it).
  Leaving it costs at most one TTL of no ticking; releasing it costs
  correctness.
  `STUDIO_WORKER_MODE` picks where jobs run: `thread` (default) runs one
  worker inside the web process — the single-service behaviour, with chat jobs
  shared across replicas by atomic claims; `external` makes the web process
  enqueue only and `python -m app.worker` run them; `off` runs nothing (tests).
  The standalone worker closes the Postgres pool on clean shutdown, so `SIGTERM`
  to exit is prompt rather than lingering on the pool's maintenance threads.
- **Refresh-proof UI** — a browser refresh restores the open conversation (with
  its charts, and a still-running task's live state) and any unsent composer
  draft, both kept per user. History itself always lives server-side in
  Postgres — the refresh only ever risked the *view*, and now not even that.
- **Live agent activity** — while a background turn runs, the thinking bubble
  narrates it: routing tier, `snowflake agent: running SQL`,
  chart rendering, DAG execution, fan-out fallback / aggregation. Steps are
  appended to the task row (`chat_tasks.steps`, capped) by `progress.py` from
  the worker running the
  turn and returned by the same `GET /tasks/{id}` poll; reopening a chat
  mid-run picks the feed back up. Finished answers link to their task's
  owner-only activity feed, so the expandable activity view survives refresh
  without copying task labels into shared conversation messages.
  Failed turns retain the same owner-only activity when reopened.
- **Chat folders** — personal, per-user organization of the sidebar: create /
  rename / delete folders, file a chat via its right-click menu, collapsible
  groups with running / unseen indicators. Filing is owner-only and never
  visible to share recipients; deleting a folder unfiles its chats, never
  deletes them; names are unique per user (case-insensitive).
- **Discoverable renaming** — chats and folders show a ✎ on hover and rename on
  double-click (IME-safe inputs); the tool pages collapse into one
  "Tools & settings" group so the chat list always has room.
