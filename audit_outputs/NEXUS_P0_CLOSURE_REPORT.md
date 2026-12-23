# NEXUS P0 Closure Report

Audit date: 2026-11-04 (initial) / 2026-11-06 (owner-bank adjudication closure). Scope:
close only the P0 release blockers; no Skills, MCPs, UI redesign, writes, posting, SSH,
per-HSD runtime rules or Golden-label edits. No live HSDES request was made. The
2026-11-04 version is archived as `NEXUS_P0_CLOSURE_REPORT_20261104.md`.

## 1. P0 Closure Verdict

**NOT_READY_FOR_CANARY**

TLS and session-secret controls are hardened, data roots are configurable and enforced
in production mode, report access is actor-partitioned, the release identity is visible,
the password-shaped report findings are resolved (0 unexplained), the McBank parser and
primary-record selection are deterministic and evidence-ranked, SPR banks now resolve
from the SPR EDS (Doc 611488) instead of the DMR fallback, every remaining owner-related
Golden mismatch carries an adjudication record, and the Golden failure ledger is
complete. Canary approval remains blocked by: Golden acceptance thresholds that still
fail, two non-SPR cases that require a reporting-vs-originating bank specification,
the requested EDS revision (2.4) not being available for re-verification, unverified
Windows ACL/retention, Kerberos process-identity ambiguity, a dirty/unreleased source
tree, and no live HSDES TLS/retrieval qualification.

## 2. TLS

All HSDES Requests calls use the configured CA path; all HSDES httpx calls use a verified
SSL context. Verification is mandatory; missing trust fails `TLS_TRUST_NOT_CONFIGURED`,
invalid trust fails `TLS_TRUST_INVALID`; TLS exceptions are replaced with a credential-free
`TLS_VERIFICATION_FAILED`. `intel_chain.pem` SHA-256
`bfb098121f9361858ec4f3059ebdf941cae72484c4bdff231cb6841b60d7471c`. **9 TLS tests passed**;
no live HSDES handshake was run.

## 3. Session Security

The development fallback exists only when `NEXUS_RUNTIME_MODE=development` is explicit.
Production-like modes require an externally supplied secret (>=32 chars, >=12 distinct, no
placeholder). The secret is absent from health/UI, logs and worker environments.
**8 session tests passed**.

## 4. Data Isolation and Security Findings

Stores and behavior are inventoried in [NEXUS_DATA_ISOLATION_REPORT.md](audit_outputs/NEXUS_DATA_ISOLATION_REPORT.md).
Production startup requires a pre-provisioned `NEXUS_DATA_ROOT`, distinct absolute paths
for every store, plus `NEXUS_DATA_ACL_VERIFIED=true`. Report files are written under a
SHA-256 actor directory; downloads require the same actor. Under Kerberos the actor is the
process OS user, not a proven delegated principal. **4 data-isolation tests passed**.

Password-shaped report findings (two files, `output/hsd_16030507337_20260817_141805.md`
and `output/hsd_16030507337_20260817_144749.md`): classified **SENSITIVE_LOG_CONTENT /
REAL_SECRET** - an HSD comment containing system login credentials had been copied
verbatim into the report comment timeline. Fix: general report-redaction path
`app/retrieval_resilience.redact_ticket_text` applied at target resolution in
`app/analyzer.analyze` (title, description, full text, executive summary, comments,
structured comments); regression `tests/test_credential_redaction.py` (3 tests); the two
historical reports were sanitized in place with `[REDACTED]`; bounded rescan
(`audit_outputs/nexus_p0_security_scan.py`) over output/kb/autohsd_runs/audit_outputs:
**1,315 files scanned, 0 candidate files, UNEXPLAINED_PASSWORD_SHAPED_REPORT_FINDINGS = 0**.
Values were never printed or stored.

Remaining blockers: the ACL flag is an operator attestation, not a Windows ACL inspection;
encryption, retention, backup/restore and crash cleanup were not verified; Kerberos
multi-user identity is not established.

## 5. Golden Failure Ledger

**48 rows**, 48 unique fixture keys, **36 unique HSD ids** (12 HSDs have a validated base
fixture and a `_bugeco` fixture), one mutually exclusive primary category per row, totals
equal to the CSV. Golden JSON truth is unchanged.

| Category | Cases |
|----------|-------|
| FIRST_ERROR_MISSING_EVIDENCE | 20 |
| OWNER_MAPPING | 7 |
| OWNER_NORMALIZATION | 7 |
| FIXTURE_LIMITATION | 7 |
| PRIMARY_BANK_NOT_ESTABLISHED | 3 |
| TAXONOMY | 2 |
| OTHER | 2 |
| RETRIEVAL / PARSER / EVENT_CLASSIFICATION / BANK_DECODE / MCACOD_DECODE / MSCOD_DECODE / REPORTING_IP / FIRST_ERROR_TIMELINE / INSUFFICIENT_EVIDENCE | 0 |

Artifacts: [FINAL_GOLDEN_FAILURE_LEDGER.csv](audit_outputs/FINAL_GOLDEN_FAILURE_LEDGER.csv),
[FINAL_GOLDEN_FAILURE_LEDGER.md](audit_outputs/FINAL_GOLDEN_FAILURE_LEDGER.md),
frozen pre-change baseline [GOLDEN_OWNER_CLOSURE_BASELINE.csv](audit_outputs/GOLDEN_OWNER_CLOSURE_BASELINE.csv),
owner adjudication [GOLDEN_OWNER_ADJUDICATION.csv](audit_outputs/GOLDEN_OWNER_ADJUDICATION.csv)
(21 records; dispositions in `golden_owner_dispositions.json`; columns include parsed bank
records, candidate primary records, selection reason, bank-mapping source and first-error
Port-ID evidence). Fields without fixture truth are marked
`NOT_COMPARABLE_MISSING_FIXTURE_EVIDENCE` in `not_comparable_fields` and are never
counted as decoder errors.

## 6. McBank Parser and Primary-Record Selection

Parser (`app/decoders/mca_decoder.py`; `tests/test_mcbank_jammed_status.py`, 9 tests;
fail-before 2 + 2, pass-after 9):
- `McBank = 0x10xBD80000000100134` -> bank 1 + status `0xBD80000000100134`; `McBank = 0x10, State` -> 16.
- Ambiguous malformed token (`McBank = 0x10xBD800001`) -> no bank, no status, explicit
  `AMBIGUOUS_BANK_TOKEN` via `parse_limitations()` / `last_parse_limitations`.
- Explicit `Bank N` / `BANK5` outranks component-word inference; component words imply a
  bank only inside register paths (`uncore.ncu.`), never prose (`Root-Cause`, `MLC stress`).
- PythonSV register names `dtlb_cr_mc2_status` / `ml2_cr_mc3_status` give the bank explicitly.
- Benchmark fixture synthesizer (`tools/rca_benchmark._BANK_TOKEN_PATTERN`,
  `_nearby_bank_token`) no longer merges jammed tokens.

Primary selection (`app/log_triage._extract_evidence`; `tests/test_primary_bank_selection.py`,
6 tests; fail-before 5, pass-after 6): records ranked by (bank present, nonzero MCACOD/MSCOD,
VAL, severity UC+PCC > UC > corrected). Record order, repetition count and database coverage
never break a tie between distinct banks. Equally ranked distinct banks are separated only
by an explicit first-error source whose unit/category matches exactly one candidate;
otherwise the analyzer emits `PRIMARY_BANK_NOT_ESTABLISHED` (evidence field, Contradiction
Detector line, benchmark outcome bucket) and asserts no owner from bank identity.

Golden changes, every case (baseline -> final):
- 14020056414 DDR_MCCHAN3 -> DCU (Core) (jammed token; expected Security, INSUFFICIENT_EVIDENCE).
- 22011493992 MLC (Module) -> none (bank 3 had been fabricated from the prose word "MLC";
  the status is a UPI `kti_mc_st` register with no bank).
- 14026464067 none -> MLC (Module) (`ml2_cr_mc3_status`; normalized Core match).
- 14013775827 DTLB bank 2 retained, now from `dtlb_cr_mc2_status` instead of prose.
- 14015196045 CCF -> none; 14015143476 MLC -> none; 14019137156 MLC (Core) -> none (PASS->FAIL);
  16031734105 Punit -> none (PASS->FAIL): all four PRIMARY_BANK_NOT_ESTABLISHED. The two lost
  passes were produced by database-coverage tie-breaks on lower-ranked or equally ranked
  records, not by hardware evidence; the stronger general model is retained.
- 14015263050 MLC (Module) -> Core.CCP.27 (literal UBOX first-error source; expected DSA is a
  diagnosed owner, not derivable).
- 16022337351 IFU (Core) retained via `first_error_source_matches_bank_unit`
  (`compute0:core_coregp.0.cpucore.54` is a core path; bank 0 is the only Core candidate),
  replacing the former record-order tie-break.

## 7. Taxonomy

`OWNER_SYNONYM_GROUPS` lists proven containment only: Punit/PCU/Pcode; Core/IFU/DCU/DTLB/
MLC/BPU (bank 0-3 core-private units carry category Core on every repository bank map; BPU
sits in the IFU front end); UPI single-token family ("UPI" == "UPI Initialization").
Removed as unproven: UPI~NCU/Fabric/Mesh (the DMR database decodes NCU bank 5 as
SEMP/SUNPASS/DRNG errors, not a UPI link), RAS~CCF (team vs unit), MSE/HAM~Core. Effect:
normalized owner 17/42 -> 14/42; no Golden truth changed. Per-pair hardware meaning,
equivalence, platform dependency, source and generalization risk are in
`GOLDEN_OWNER_ADJUDICATION.csv` (`disposition_rationale`).

## 8. Platform Bank-Mapping Sources

| Platform | Source in repository | Status |
|----------|----------------------|--------|
| GNR | `app/decoders/bank_mapping_gnr.json` - Intel wiki SPIV/GNR MCA Bank Assignments (page 4410944659, updated 2025-11-06) | Authoritative, inspectable |
| SRF | `app/decoders/bank_mapping_srf.json` - SRF_RAS.pptx (Intel SharePoint, cpxipu) | Authoritative, inspectable |
| CWF | `app/decoders/bank_mapping_cwf.json` - 728644-BHS_Error_Arch_and_RAS_Rev_1_2.pdf | Authoritative, inspectable |
| DMR | `app/decoders/bank_mapping.json` - DMR customer-doc map | Authoritative for DMR only |
| **SPR** | **`app/decoders/bank_mapping_spr.json`** - Sapphire Rapids Processor EDS Vol 1, **Doc. No. 611488**, Table 107 "Processor Error Reporting Banks And MSR Addresses" (printed pp. 243-244), Table 108 (p. 246), Table 109 (p. 247), Table 110 (p. 248), section 13.1.7.2 / Table 114 (pp. 253-254). Banks 0-30 transcribed verbatim with MSR addresses, merged flags and footnotes 1-5. | Authoritative, inspectable. **Revision inspected: 0.9 (March 2021)**, SHA-256 `1A96FC39…9BE8`. The requested **Rev 2.4 (611488_SPR_EDS-A_Rev_2_4.pdf) was not found** in the workspace, the user's local document stores, any GENI workspace, the co-design user documents, or the DebugAssistant spec index; the requested printed pages 284/288/293 belong to that revision. Re-verify Table 107 against Rev 2.4 when it is supplied. |
| EMR / ICX | none - `bank_map.py` falls back to the DMR map | CROSS_PLATFORM_FALLBACK flagged in evidence/report sources; SPECIFICATION_REQUIRED |

SPR mapping established (bank -> EDS unit, merged, MSR_STATUS): 5 -> Intel UPI0 (non-merged,
0x415); 6 -> UBOX (non-merged, 0x419); 7 -> MDF0 to MDF9 (merged, 0x41D); 8 -> MDF0 to MDF9
(merged, 0x421); 9/10/11 -> CHA_A/B/C (merged per footnote 5, 0x425/0x429/0x42D); 12 ->
M2Mem(0-3) (merged, 0x431); 0-3 IFU/DCU/DTLB/MLC (Core per Table 108); 4 PCU; 13-20 IMC;
21-28 HBM; 29 Not used; 30 HBM-M2m. SPR is now a recognised platform in the taxonomy
(aliases Sapphire Rapids / Eagle Stream / SPR / EGS). Alias matching no longer treats
underscore-joined register fields (e.g. `bios_kti_err_misc__COR_ERR`) as platform names and
resolves equal-length ties to the earliest mention; this corrected two SPR fixtures that
had resolved to COR and one DMR fixture that had resolved to GNR.

Bank_ID / Bank_Index: the EDS gives Bank_IDs only. For merged banks (7/8 MDF0-9, 9-11 CHA,
12 M2Mem, 30) the physical instance (Bank_Index) is not recoverable from the Bank_ID and is
not asserted. The 10nm MCA HAS 0p8 / MCA HAS 0p3 / 10nm RAS BIOS Spec 1.06 documents were
not available for inspection; no architectural claim beyond the EDS text is made.

First reporter vs originator: NEXUS now distinguishes REPORTING_BANK (the MCA bank holding
the status), FIRST_REPORTED_PORT (UBOX `mcerrloggingreg`/`ierrloggingreg` `first*srcid`
Port ID, used only when `first*srcvalid = 1`), ORIGINATING_IP (the unit named by that Port
ID or by the pysvtools UBOX IERR/MCerr table) and CAUSAL_IP (never asserted from these
registers). Equally ranked banks are separated only by the first-error Port-ID evidence;
conflicting valid first-source dumps are recorded as `FIRST_SOURCE_AMBIGUOUS` and not used.

## 8a. Re-adjudication of the SPR blocked cases

| Case | Raw evidence | Candidates | SPR bank map (EDS 611488 T107) | First error / Port ID | Reporting bank | Originating IP | Selected | Owner | Class |
|------|--------------|------------|--------------------------------|-----------------------|----------------|----------------|----------|-------|-------|
| 14015800984 (x2) | BIOS/BERT `Machine Check Bank 5: Status 0xEA00000800130E0F`; title "UPI Bank5"; MCACOD 0x0E0F MSCOD 0x0013 | bank 5 only | 5 = Intel UPI0 (non-merged) | none needed | 5 | UPI link layer (EDS 13.1.7.2 item 7: "UC LL Rx Parameter Exception (MSCOD 0x0013)") | 5 | UPI (CPU Uncore) = expected UPI | **RESOLVED_FROM_SPEC** |
| 22015416586 | `Machine Check Bank 5 Status 0xFA00000C001F0E0F`, `McBank = 0x5`; MSCOD 0x001F | bank 5 only | 5 = Intel UPI0 | none | 5 | EDS 13.1.7.2 item 8: "UC LL Detected Control Error from M3UPI (MSCOD 0x001F)" | 5 | UPI (CPU Uncore); expected Mesh/Fabric - M3UPI~Mesh/Fabric equivalence not defined by the EDS | **INSUFFICIENT_EVIDENCE** (bank resolved from spec) |
| 14015196045 | `Skt 0x1 McBank = 0x6` 0xB200000080000407 (kernel Bank 6); `Skt 0x0 McBank = 0x1` 0xFB80000000110134 (DCU load poison); `ubox.ncevents.mcerrloggingreg.show()` socket-1 block `firstmcerrsrcvalid=1`, `firstmcerrsrcid=0x1cd NCEVENTS.SCF_UBOX.0` | banks 6, 1 | 6 = UBOX, 1 = DCU | Port ID 0x1cd NCEVENTS.SCF_UBOX.0 (valid) | 6 | UBOX | 6 | UBOX (CPU Uncore); expected "RAS" is a team label | **RESOLVED_FROM_SPEC** |
| 14015143476 | kernel `Bank 3: b200000000400405` + `Bank 8: ba00000000400405` same ms; `Bank 7` on other systems; `McBank = 0x3`; MCACOD 0x0405 MSCOD 0x0040 on all | banks 3, 7, 8 | 3 = MLC (Core); 7, 8 = MDF0 to MDF9 (merged; Bank_Index unknown) | none in fixture | 3, 7, 8 | not provable | none | none (abstain) | **PRIMARY_BANK_NOT_ESTABLISHED** |
| 14015263050 | `ml2_cr_mc3_status 0xBE000000E1C40400` (MLC 3-strike), `uncore.cha` 0xFE200000000C110A; pysvtools UBOX table First IERR/MCERR `Core.CCP.27`; .show() dumps disagree (Core.CCP.27, SCF_CHA.2/7/10/12, SCF_UBOX.0 -> FIRST_SOURCE_AMBIGUOUS, unused) | banks 3, 10 | 3 = MLC (Core); 10 = CHA_B (merged) | table First source Core.CCP.27 (core) | 3 | core (Core.CCP.27) | 3 | MLC (Core); expected DSA is a diagnosed owner | **INSUFFICIENT_EVIDENCE** |
| 14012462331 (newly affected) | bank 12 record | bank 12 | 12 = M2Mem(0-3) (merged) | none | 12 | not provable | 12 | M2Mem (CPU Uncore); expected ConfigROM is a firmware diagnosis | **INSUFFICIENT_EVIDENCE** |
| 14013789944 (newly affected) | `mc3_status`/`MC3_ADDR`, MCACOD 0x0400 MSCOD 0x0080 | bank 3 | 3 = MLC (Core) | none | 3 | - | 3 | MLC (Core) = expected Core | **RESOLVED_FROM_SPEC** (PASS) |
| 16031734105 (CWF), 14019137156 (SRF) | errordump rows banks 0/4/6 equally ranked, no first-error row | 0, 4, 6 | not SPR | none | 0, 4, 6 | not provable | none | none | **SPECIFICATION_REQUIRED** (Ubox 0x40C / PUnit 0x402 summary-record ranking) |

Regression-first evidence: `tests/test_spr_bank_map.py` (5 tests, fail-before 23 subtests:
SPR banks 5/6/7/12 returned DMR labels NCU/CCF/D2D/HA-MVF) and
`tests/test_ubox_show_dump_first_error.py` (4 tests, fail-before 2). Pass-after: all.
DMR/GNR/SRF/CWF map files are unchanged (`test_other_platform_maps_unchanged`).

Golden changes from the SPR work (vs. `nexus_final_golden_after_taxonomy.txt`): 14015800984
NCU -> UPI (CPU Uncore) (FAIL -> PASS); 14013789944 MLC (Module) -> MLC (Core) (FAIL -> PASS);
14013775827 DTLB -> DTLB (Core) (FAIL -> PASS); 22015416586 NCU -> UPI (CPU Uncore);
14015196045 abstain -> UBOX (CPU Uncore); 14012462331 HA/MVF -> M2Mem (CPU Uncore);
14015263050 Core.CCP.27 -> MLC (Core); 14026093607 Punit (CPU Uncore) -> CCF (DMR fixture
previously mis-routed to GNR by the alias tie). No case regressed from PASS to FAIL.

## 9. First Error

- ALL_CASE_HEADLINE: **1/41 = 2.4%**.
- EVIDENCE_COMPARABLE_FIRST_ERROR_ACCURACY: **1/1 = 100%**.
- `nexus_chronology_not_established=YES` on 47/48; no timeline fix is supported by this corpus.

## 10. False Attribution

- Strict false attribution: **16/48 = 33.3%** (16/26 actionable).
- Normalized false attribution: **10/48 = 20.8%** (10/26 actionable = 38.5%).
- Strict mismatch categories: owner-family normalization 7, insufficient evidence 5,
  taxonomy mismatch 2, diagnosed owner not derivable 1, fixture limitation 1.
- Normalized mismatch categories: insufficient evidence 5, taxonomy mismatch 2, real
  wrong-owner family 1 (15016126803: bank 7 -> CHA is correct per the SRF map; expected Core
  is the transferred RTL root cause), diagnosed owner not derivable 1, fixture limitation 1.
- Genuine wrong-owner-family rate: **1/48 = 2.1%**, adjudicated INSUFFICIENT_EVIDENCE.
- Owner-family accuracy: ALL_CASE **16/48 = 33.3%**; EVIDENCE_COMPARABLE **16/26 = 61.5%**;
  abstained (PRIMARY_BANK_NOT_ESTABLISHED) 3/48; NOT_COMPARABLE_MISSING_FIXTURE_EVIDENCE 19/48.

## 11. Source Control and Release Identity

- Branch/HEAD: `nexus-tool-import` / `bd4842b2e45a329c2460b3d56d966d670954aee3`.
- Working tree at closure: **272 dirty entries** (0 staged); Golden fixtures
  remain user-modified. No reset, stash, broad revert or commit was performed.
- Health/UI expose `0.0.0+unreleased`, commit SHA and `read_only_mode`; `worktree_dirty` is true.
- Clean release-candidate plan: [NEXUS_P0_SOURCE_CONTROL_PLAN.md](audit_outputs/NEXUS_P0_SOURCE_CONTROL_PLAN.md)
  (separate worktree with only the listed app/tests/tools/audit files; Golden user edits
  excluded). Not executed: it requires an owner decision on the dirty Golden fixtures.

## 12. Test Counts

- pytest: **629 passed + 126 subtests**, one Starlette/httpx deprecation warning, exit 0
  (`audit_outputs/nexus_final_pytest.txt`).
- unittest: **624 tests OK**, exit 0 (`audit_outputs/nexus_final_unittest.txt`).
- `python -m tools.release_metrics`: exit 0; pytest 629 / unittest 624 OK / benchmark exit 1
  (`audit_outputs/nexus_final_release_metrics.txt`).
- Bounded security scan: 1,469 files, 0 candidates, UNEXPLAINED_PASSWORD_SHAPED_REPORT_FINDINGS = 0.

## 13. Golden Results

Final run (`audit_outputs/nexus_final_golden_after_spr_eds.txt`): Core RCA **8/48**;
actual predictions **42/48** analyzable (6 evidence-blocked); actionable **26/48**; strict
owner **10/42 = 23.8%** (10/26 actionable = 38.5%); normalized owner **16/42 = 38.1%** (16/26
actionable = 61.5%); evidence-comparable owner family **16/26 = 61.5%**; first-error
**2.4%** (1/41); false attribution **33.3%**; False Confirmed RCA **0**; analyzer errors
0/48; benchmark exits 1.

## 14. Safety

HSDES writes OFF; posting OFF; automatic SSH OFF; TLS verification required; production
session fallback disabled; zero-evidence confidence blocked (`EVIDENCE_BLOCKED`, 6/48). No
live HSDES read, write, post, SSH or external MCP request was made.

## 15. Remaining P0

1. Golden acceptance thresholds fail: 8/48 core, 38.1% normalized owner (16/42), 2.4% first-error, 33.3% false attribution; thresholds are not waived.
2. SPECIFICATION_REQUIRED on 2 non-SPR cases (16031734105 CWF, 14019137156 SRF: reporting-vs-originating ranking for Ubox 0x40C / PUnit 0x402 summary records); 1 SPR case abstains (14015143476 PRIMARY_BANK_NOT_ESTABLISHED, banks 3 vs 7/8 with no first-error evidence).
3. SPR bank map is transcribed from Doc 611488 **Rev 0.9**; the requested Rev 2.4 was not available anywhere inspectable and must be used to re-verify Table 107 before the map is treated as final.
4. Windows ACL, encryption, retention, backup/restore and crash-cleanup behavior are unverified.
5. Kerberos process-user identity does not establish a per-human report partition for shared hosting (SHARED_HOST_ACTOR_IDENTITY_BLOCKED).
6. Source tree is dirty, no release version/commit exists; the clean RC plan is not executed.
7. No live HSDES TLS handshake or single-HSD retrieval has been qualified.

## 16. Final Decision

**NOT_READY_FOR_CANARY**. Writes, posting and SSH stay disabled.
