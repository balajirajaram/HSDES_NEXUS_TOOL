# NEXUS KB Data Classification

This defines what may and may not leave the local KB when publishing to a shared
store. The default posture is **do not share**; only explicitly sanitized,
reviewer-approved fields are publishable.

## Classification tiers

| Tier | Examples | Shareable? |
|---|---|---|
| **Public-internal (sanitized)** | Sanitized failure signature, validated RCA summary, product/platform, provenance references (HSD IDs, Axon UUIDs, spec IDs), reviewer identity, approval state, timestamps, source hash | Yes — only after approval |
| **Restricted** | Raw HSD comment text, full ticket descriptions, engineer PII beyond reviewer identity | No |
| **Confidential** | Raw attachments, serial/SOL/OS logs, crashdumps, register dumps, PPIN/serial numbers, physical addresses | Never |
| **Secret** | Tokens, passwords, cookies, API keys, Kerberos tickets, private keys | Never |

## Rules

1. Only fields enumerated in `schemas/nexus_kb_record.schema.json` may be
   published. Any extra field causes rejection.
2. `sanitized_signature` must have volatile tokens stripped (timestamps, UUIDs,
   serials, raw addresses) before publication.
3. `provenance_refs` carry **references only** — never raw content.
4. Records are scanned for secret-like fields and raw-evidence markers
   (`app/kb_adapter.contains_sensitive`); any hit rejects the record.
5. The approving `reviewer` is recorded; `approval_state` must be `APPROVED`.
6. Source material (raw logs, attachments) stays in the local store and in HSDES;
   it is referenced, never copied, into the shared KB.

## Enforcement points

- `validate_kb_record` — schema + required fields + enum + unknown-field rejection.
- `contains_sensitive` — secret and raw-evidence guard.
- `sanitize_record` — projects to the allowed publishable field set.
- `KBPublisher.prepare` / `dry_run_sync` — approval gate, dedupe, conflict, and
  sanitized local export (no upload).
