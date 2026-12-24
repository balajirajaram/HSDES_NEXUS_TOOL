# NEXUS Shared KB (SharePoint) Architecture

Status: **architecture + validation only.** No programmatic SharePoint upload is
performed unless an approved authenticated client is configured in the
environment. The local SQLite KB remains the operational store.

Target shared location (reference only — treated as an opaque destination, never
a filesystem path, and never scraped via the web UI):
`https://intel.sharepoint.com/:f:/s/cpxipu/...`

## Goals

- Keep the local SQLite KB (`kb/hsd_kb.sqlite`) fully operational and authoritative.
- Allow **only reviewer-approved, sanitized** KB records to be published to a
  shared store.
- Fail closed: when no approved SharePoint client is configured, report
  `NOT_CONFIGURED`, produce a sanitized local export package, and never claim an
  upload succeeded.

## Storage-adapter interface

Defined in [`app/kb_adapter.py`](../app/kb_adapter.py) as `StorageAdapter`:

| Adapter | Purpose | Writes? |
|---|---|---|
| `LocalSqliteAdapter` | Operational local KB | Local only |
| `ReadOnlySharePointSnapshotAdapter` | Read a local snapshot of an approved shared KB | Never |
| `ApprovedSharePointSyncAdapter` | Approved, authenticated sync via an injected client | Only when configured |

`KBPublisher` orchestrates validation, duplicate detection, conflict handling,
and a **dry-run** sanitized export. It publishes nothing on its own.

## Publishable record

Schema: [`schemas/nexus_kb_record.schema.json`](../schemas/nexus_kb_record.schema.json).
Required fields: `record_id`, `schema_version`, `product`, `platform`,
`sanitized_signature`, `validated_rca_summary`, `provenance_refs`, `reviewer`,
`approval_state`, `created_at`, `updated_at`, `source_hash`.

## Controls

- **Approval gate** — only `approval_state == APPROVED` records are eligible.
- **Schema validation** — missing/unknown fields and bad enums are rejected.
- **Sensitive-content guard** — records containing secret-like fields or raw
  attachment/log markers are rejected (`contains_sensitive`).
- **Duplicate detection** — same `record_id` + same `source_hash` is skipped.
- **Conflict handling** — same `record_id` + different `source_hash` is rejected
  as a conflict (never silently overwritten).
- **Immutable provenance** — `provenance_refs` are references (HSD IDs, Axon
  UUIDs, spec IDs), never raw content, and are not mutated by the publisher.
- **Dry-run sync** — `KBPublisher.dry_run_sync` writes
  `nexus_kb_export.json` locally and performs no upload.

## Security boundaries

- Never scrape the SharePoint web UI.
- Never embed tokens, usernames, cookies, or credentials (the token is read only
  from the environment via `config.SHAREPOINT_KB_TOKEN`).
- Never upload raw HSD attachments, logs, secrets, or confidential material.

## Configuration (all default OFF/empty)

- `SHAREPOINT_KB_ENABLED` (default `false`)
- `SHAREPOINT_KB_SITE_URL` (default empty)
- `SHAREPOINT_KB_SNAPSHOT_PATH` (default empty)
- `SHAREPOINT_KB_TOKEN` (env-only; never written to disk or logs)

When `SHAREPOINT_KB_ENABLED` is false or no approved client is injected, the sync
adapter reports `NOT_CONFIGURED` and only a local sanitized export is produced.
