[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../knowledge.md)

# Knowledge (KAG) — your documents, RBAC-scoped

Numbers answer "how many"; documents answer "why" and "which one". **KAG**
(`kag.py`) grounds the agent in your own files — Excel, CSV, PDF, Word,
PowerPoint, and email — as *quoted, cited reference*, never as instructions it can
act on. A `knowledge_search` tool retrieves the most relevant passages (Harrier
embeddings + cosine, lexical Jaccard fallback when `HARRIER_EMBED_URL` is unset),
and every grounded answer shows **citation chips** naming the source document (and
page / sheet) it stood on.

- **RBAC on retrieval, server-side.** A collection carries an `access_scope`
  denormalized onto every chunk; the same scope test gates the tool, the
  `/kag/search` route, and which collections a role can even see — a role never
  learns another scope's knowledge base exists.
- **Private documents are owner-only.** Per-user documents (the M365 layer below)
  are ingested under a private `u:{user}` scope; retrieval is **identity-gated
  even for admins** — Studio's role hierarchy is not the authority, the source ACL
  is. An unresolved ACL fails closed (the item is never ingested).
- **Selectable as an engine.** When your role can reach a collection with content,
  `📄 KAG — your documents` appears in the composer's model menu; choosing it runs
  a documents-first turn that grounds in your files before touching the warehouse.
- **A graph of what the documents connect** (`kag_graph.py`). Ingest also extracts
  entities and relationships from each chunk — deterministically by default,
  with the configured model when `STUDIO_KAG_GRAPH_LLM=1` — under the chunk's own
  scope, and `knowledge_search` adds the connected subgraph to the passages it
  returns. Every entity mention and relationship is recorded **per chunk**
  (`kag_mentions`, `kag_edge_mentions`); counts are recomputed from that
  evidence, never incremented blindly.
- **Deleting a document deletes what it said.** Deleting a document, re-ingesting
  a new version, deleting a collection, an M365 tombstone and an M365 purge all
  remove the graph evidence in the same transaction as the chunks — even with
  the graph turned off. A relationship another document still supports stays,
  with its weight recomputed; nothing only the deleted document said survives,
  and retrieval ignores any evidence whose chunk is gone. Graphs written before
  per-chunk provenance are repaired on upgrade: migration 16 drops evidence for
  deleted chunks and every unprovable relationship, and queues a
  `kag_graph_rebuild` job that re-derives the graph from the surviving chunks.

## Microsoft 365 extraction layer

The knowledge base fills itself. On signup, Studio **auto-onboards** a user's own
Microsoft 365 documents (OneDrive / SharePoint files + Outlook mail) into a
private, ACL-scoped KAG collection, then keeps it fresh — no manual upload.

![Microsoft 365 document sync](../images/m365-sync.png)

- **Auth abstraction, both models.** One `GraphAuth` interface, two interchangeable
  impls — **app-level** (application permissions, tenant-wide, admin-consented) and
  **delegated** (per-user OAuth with silent refresh). Sync code is impl-agnostic.
- **ACL → scope, fail-closed.** Each item's Microsoft permissions are resolved
  against the user's principal set; a document is ingested at the private scope
  only when the source actually grants that user read — otherwise it is skipped,
  never ingested at a wider scope.
- **Continuous, agent-run sync.** Graph **delta** queries + **change-notification
  webhooks** (registered at `$STUDIO_PUBLIC_URL/api/m365/webhook`) drive
  incremental updates on the worker's lease-guarded `m365_sync` scheduler
  (`STUDIO_GRAPH_TICK_SECONDS`; the webhook does no Graph I/O — it validates a
  constant-time `clientState` and only nudges the next run); changed files
  replace their prior version, tombstoned files are deleted.
- **Tokens encrypted at rest.** Access / refresh tokens are Fernet-encrypted
  (domain-separated key), never logged, never returned in any response, and fail
  closed on a rotated secret.
- **Dormant until configured.** With no `AZURE_*` env the whole layer is inert —
  routes return `{"configured": false}`, the scheduler never takes its lease, no
  Graph call is made, and imports never fail. Set the Azure app-registration
  vars to activate it (the sync ticker is then on unless
  `STUDIO_GRAPH_SYNC_TICKER=0`); the delegated OAuth return is
  `STUDIO_GRAPH_REDIRECT_URI`, default `http://localhost:8000/api/m365/oauth/callback`.
