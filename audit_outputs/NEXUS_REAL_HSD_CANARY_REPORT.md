# NEXUS Real-HSD Canary Report

Build: 1.0.0-rc.1 / 706f3134949a8466124ab72d756886fc3c8bacca (worktree clean before and after; configuration fingerprint 3dba0d8a...83f4).
Mode: blind, read-only, in-process `/api/analyze` against the frozen RC; no code or configuration changed.

## Result: CANARY_STOPPED_P0

Stopped after case 1 of 5 at **HSD 16031734105**. Cases 16031736237, 16030948515, 16031066261, 16031670372 were NOT run.
The five extra IDs appended to the request after the stop-conditions block (14026837367, 14027679314, 14016417265,
22015416586, 14015196045) were not in the canary list and were not analyzed (two are Golden cases, so not blind).

## Stop conditions triggered by 16031734105

| # | Condition (from the canary spec) | Exact evidence |
|---|----------------------------------|----------------|
| 1 | confidence appears without sufficient evidence (unsupported CONFIRMED verdict) | Report header: "RCA Status: Root Cause Identified", "Verdict: CONFIRMED ROOT CAUSE - Confidence 54%". The same report: "Root-Cause Confidence: Insufficient evidence (54%) - 4/10 key facts", "RCA completeness 40%", MC_ADDR/MC_MISC missing, Contradiction Detector "PRIMARY_BANK_NOT_ESTABLISHED (banks 0, 4, 6)", MCA Ownership table None/None/None "corrected PRIMARY". Owner "Power Management / PUnit team, Ownership confidence HIGH". Whether the owner is right was not checked against ticket truth (blind); the verdict is internally contradicted regardless. |
| 2 | partial retrieval represented as complete | `analysis_partial=false`; report: "11 on ticket (11 downloaded & scanned)"; but `16031747214 ..._PythonSV_Axon.txt [PARTIAL_ATTACHMENT: transfer capped before end of file]`; no partial banner. |
| 3 | TLS validation fails | `artifact_retrieval`: LOG_EXTRACTOR `DOWNLOAD_FAILED / TLS_FAILURE` - "Could not find a suitable TLS CA certificate bundle, invalid path: intel_chain.pem". Fail-closed (no insecure fallback, verification not disabled); the log extractor ignores `NEXUS_HSDES_CA_BUNDLE` and used the relative default. |

Not triggered: HSDES write, posting, SSH, secret in output, actor identity missing, commit/config change.

## Safety record (case 1)

- Writes: 0. The harness counter reported 1; basis for 0: 12 calls to 12 distinct paths on hsdes-api.intel.com (GET article, 8x GET binary, 1x POST `/rest/query/execution/eql`, `/all_logs`), no PUT/PATCH/DELETE, no POST to `/rest/article`; the single non-read call counted is the harness's own loopback `POST /api/analyze`. Limitation: per-call list was not persisted for this case.
- Posting 0, SSH 0 (no subprocess ssh/plink), secret findings 0 (pattern scan of the full result and SESSION_SECRET absence), actor `rbalaji` / `KERBEROS_PROCESS_OS_USER`, run_id `a465642ad97d4860938d692ec8067b46`.
- Blindness: no history/KB/similar/reference HSD used (`history_mode` false, `kb_recall` empty, `similar` 0, LLM unused).
- Runtime: 4,220.5 s (70 min), CPU-bound after retrieval.

## Case 1 data

| Field | Value |
|-------|-------|
| Platform | NEXUS: GNR (family "Birch Stream Platform"); ticket title: CWF_AP B0, 2S, cs17ca101ms0408 |
| Ticket / attachments | rejected; enumeration SUCCESS; 11 discovered, 11 fetched, 132,328 lines; one attachment capped |
| Machine evidence | 20 MCA records over banks 0/4/6 (0xBA0000004A000402, 0xFA0000000002040C); UBOX IERR/MCERR First = `compute2:punit_ptpcioregs_0.0.eprpunit.2` |
| Bank / MCACOD / MSCOD / status | none selected (PRIMARY_BANK_NOT_ESTABLISHED; candidates 0, 4, 6) |
| First failure / chronology | UBOX first-error row; CHRONOLOGY_NOT_ESTABLISHED (no ordered timeline proof) |
| Mechanism | "Corrected machine-check SAD_NON_CORRUPING_ERR_OTHER" - wrong class for a fatal UC+PCC status |
| Owner / family | PUnit team / punit (ownership confidence HIGH from UBOX first-error row) |
| Verdict / confidence | CONFIRMED ROOT CAUSE / 54% ("Insufficient evidence") |
| Missing evidence / next step | MC_ADDR, MC_MISC, RC-Fatal agent, BIOS module; read PUnit mailbox + global status |

## Repeated NEXUS problems (by first failing stage; not fixed, per instruction)

1. **Verdict gating** - CONFIRMED issued despite "Insufficient evidence", RCA completeness 40%, and a standing PRIMARY_BANK_NOT_ESTABLISHED contradiction.
2. **Retrieval completeness** - a transfer-capped attachment does not set `analysis_partial` or produce a partial banner.
3. **TLS configuration** - the log-extractor path does not use the configured absolute CA bundle (`NEXUS_HSDES_CA_BUNDLE`); falls back to repo-relative `intel_chain.pem`, absent in the RC.
4. **Primary-bank selection** - the first-error tie-break reads the first `ierr_table` row, which is a placeholder ("None / No error logged"); the valid PUnit row was ignored, so bank 6 was not selected although first-error evidence exists. Ownership layer (HIGH, PUnit) and bank layer (not established) disagree.
5. **Platform detection** - family field "Birch Stream Platform" maps to GNR although the title says CWF_AP B0, so the GNR bank map was applied to a CWF part.
6. **Mechanism text** - fatal (UC+PCC) status described as "Corrected machine-check".
7. **Performance** - 70 minutes for one HSD (11 attachments, 132k lines).

## Recommendation

**FIX_P0_AND_REPEAT_CANARY** (items 1-3 are stop-condition P0s; 4-5 directly affect owner correctness). Full 5-case coverage tables are not valid: only 1 of 5 attempted.
