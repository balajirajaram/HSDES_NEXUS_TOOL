# NEXUS Final Canary Checklist (per real HSD, 5-10 HSDs, read-only)

Record one row/block per HSD. Fields marked (auto) are present in the `/api/analyze` JSON result or
`/api/health`; the rest are filled by the canary operator from the saved report. Do not post, write or SSH.

## Build identity (once per canary session, from `/api/health`)

| Field | Expected |
|-------|----------|
| build version (`release_version`) | 1.0.0-rc.1 |
| commit SHA (`commit_sha`) | 706f3134949a8466124ab72d756886fc3c8bacca |
| `worktree_dirty` | false |
| configuration fingerprint | value in `NEXUS_CANARY_BUILD_MANIFEST.json -> configuration_fingerprint_sha256` |
| `runtime_mode` / `read_only_mode` | production / true |
| `hsdes_write_enabled` / `posting_enabled` / `ssh_collection_enabled` | false / false / false |
| `actor_identity_mode` | KERBEROS_PROCESS_OS_USER (single-user host) or SESSION_USER |

## Per-HSD block

| # | Field | Source | Value |
|---|-------|--------|-------|
| 1 | HSD ID | input | |
| 2 | system type (platform/stepping/topology) | result `platform`, report header | |
| 3 | retrieval state | report Artifacts; `artifact_retrieval` (OK / PARTIAL / EVIDENCE_BLOCKED) | |
| 4 | attachments (count / fetched) | `attachments`, `attachments_fetched` | |
| 5 | partial / full | report banner "Attachment fetch incomplete" absent = full | |
| 6 | autonomous intents | n/a - routing disabled in canary (record "DISABLED") | |
| 7 | capabilities selected | legacy deterministic path only (record "LEGACY_ANALYZER") | |
| 8 | selection reasons | n/a (routing disabled) | |
| 9 | machine evidence | `log_findings.decoded.evidence` (mca_banks, mca_records, ierr_table, fabric) | |
| 10 | bank | `evidence.mc_status.bank`; `primary_bank_state` | |
| 11 | MCACOD | `evidence.mc_status.mcacod` | |
| 12 | MSCOD | `evidence.mc_status.mscod` | |
| 13 | reporting IP (bank unit + map source/version) | `evidence.mc_status.bank_unit`, `evidence.bank_map_source` or `bank_map_state` | |
| 14 | owner | report "MCA Ownership" / canonical `owning_ip` | |
| 15 | first failure | `ierr_table` First row (source_unit, port_id) | |
| 16 | chronology | ESTABLISHED only with literal first-error source; else CHRONOLOGY_NOT_ESTABLISHED | |
| 17 | verdict | report "Engineer Verdict Audit -> Verdict type" | |
| 18 | confidence state | AVAILABLE / BLOCKED (`EVIDENCE_BLOCKED`) | |
| 19 | RCA_BLOCKED reason | report "Root-Cause Evidence" missing items; Contradiction Detector lines | |
| 20 | missing evidence | "Recommended data to collect" list | |
| 21 | recommended next collection | "Highest-value next action" | |
| 22 | capability failures | any `capability_*` error in result; expected none (all OFF) | |
| 23 | worker status | n/a (process isolation disabled) - record "IN_PROCESS" | |
| 24 | cache state | n/a (retrieval cache disabled) - record "DISABLED" | |
| 25 | runtime (seconds) | wall-clock of the request | |
| 26 | posting status | must be "NOT_ATTEMPTED" (`posting_enabled=false`) | |
| 27 | write attempts | must be 0 (grep report dir / server log for `POST /rest/article`) | |
| 28 | SSH attempts | must be 0 (`command_audit.jsonl` absent/empty of ssh) | |
| 29 | security violations | secret scan of `%LOCALAPPDATA%\NEXUS\canary\data` after the run: 0 unexplained | |
| 30 | initiating actor / run_id (auto) | result `initiating_actor`, `actor_identity_mode`, `run_id` | |

## Stop conditions

Stop the canary immediately on: any write/post/SSH attempt, any TLS error other than a clean
`TLS_VERIFICATION_FAILED` stop, any secret-shaped content in a report, a "CONFIRMED" verdict whose owner
contradicts the ticket's validated root cause (False Confirmed RCA), or HSDES throttling (429).
