# Qualification checkpoint, not a production candidate

`IMPLEMENTATION_STOPPED_SAFETY_P0` / `OFFLINE_WORKER_ISOLATION_BLOCKED`.

Release `1.0.0-rc.4`, `release/nexus-overnight`, SHA `ec6041376b8c4eb7e6d28faf8f988082d04b1d5a`, tree `18f886a802fd6a36fab278a258f9c15d50e981ab`. Clean at recording. Do not attach the older production manifest to this SHA.

## Verified changes

Unsigned operations, Skill, real-HSD and live-read success claims cannot qualify a capability. Duplicate JSONL records cannot silently overwrite a safety finding. A replay containing a nonzero safety counter exits 9, not success. Pure decision checks used synthetic metadata; no profile or upstream implementation ran. The MCP classifier no longer grants unknown tool names READ because a server says `readOnlyHint=true`. Six standalone classifier cases were checked without loading a transport. Provider-specific routing and safety are not thereby qualified.

The new supervisor report checker accepts a matching synthetic RSA signature for review only; altered bytes, signer, image and challenge were rejected. No supervisor ran and no signature from a real worker was obtained. Every network, credential, process-escape and peer-exception observation remains unmeasured. See `OPERATOR_ACTION_REQUIRED.md` in this directory (copied from the release tree).

## Selector review

All three new mappings are `integration_stub`, statically resolved, `NOT_RUN`. They cover distinct assertions, not complete qualification of their parent capability:

| ID | Fixture and selected method | Positive / negative / safety assertion |
|---|---|---|
| BLK-007 | Scratch knowledge store; `TestBackupRestore.test_leaked_holdout_id_in_an_active_namespace_blocks_restore_and_cleans_up` | Injected holdout ID produces `ANSWER_KEY_ISOLATION_VIOLATION`; staging does not survive. Negative restore path only; not analysis-time isolation proof. |
| OPS-005 | Aged scratch files and verified synthetic backup; `TestRetention.test_synthetic_cleanup_drill_deletes_only_unprotected_expired_files_and_audits_each_action` | Expired eligible files removed; recent files, protected records, audit records and answers remain; audit delete count matches. Not production deletion authority. |
| OPS-007 | Populated scratch store with synthetic holdouts; `TestBackupRestore.test_roundtrip_is_semantically_identical_and_keeps_the_answer_key_separate` | Staged restore equals source; private answer file is separate and absent from knowledge. Damaged backups and nonempty-target refusals are distinct tests, not results of this selector. |

## Inventory and missing evidence

142 required capabilities, all `NOT_EVALUATED`; 500 unique profile slots, all `NOT_RUN`. 97 selectors refused, 193 selectors missing, 210 evidence receipts missing. Of those missing receipts, 18 are internal (7 Skill, 11 operations); 60 live and 132 real-HSD require external validation. The CSV ledger identifies each slot. Neither the missing selector review nor the internal implementation is complete.

607 tracked file hashes and a static configuration-default fingerprint are recorded. The SBOM lists 39 installed distributions in the release interpreter only. The source pattern scan ran against a Git archive of this SHA: 588 eligible files, 22 classified findings, zero unclassified. This is not an independent runtime secret scan. No full regression, Golden metrics, positive/negative owner counts, provider peer counts, real service reads, or live operational drills are reported for this commit. Historical evidence remains historical. The seven pinned Skills remain unexecuted and duplicate comparisons blocked.

## Commands and boundaries

First production-validation command: **none authorized**. There is no deployable candidate. The operator report-check command in the provisioning note is offline and cannot open admission. Enabling Hyper-V, Sandbox or a firewall rule is not itself proof of isolation.

No deployment, service update, or production-data rollback occurred. For detached source recovery only:

```powershell
$repo = Join-Path $env:LOCALAPPDATA 'NEXUS/rc/nexus-overnight'
$dest = Join-Path $env:TEMP ('nexus-baseline-' + [guid]::NewGuid().ToString('N'))
git -C $repo worktree add --detach $dest a3c053dcd5f1b6e0f03a18fb1cf0f2113b51098e
```