# NEXUS RC3 second-five read-only canary

Build: 1.0.0-rc.3 `702b2893e88b6a07a9fc0e4e3aab28d1254cf99d`; blind (symptoms = 'canary read-only analysis'); sequential; 900 s cap per HSD.

## HSD 14026837367 - LIKELY ROOT CAUSE

- Platform / system: GNR / CLUSTER; runtime 20.1 s; status COMPLETED; gate check: OK
- Retrieval: LOG_EXTRACTOR:DOWNLOAD_FAILED; HSDES attachments:ANALYZED_EVIDENCE_FOUND; enumeration SUCCESS; attachments 6 (complete 5, partial 1); analysis_partial=True
- Machine evidence: 11315 lines, 25 MCA records; rich=True
- First proven failure: none (priority -); chronology NO_FIRST_ERROR
- Mechanism: Corrected machine-check (MCA): Transient or Correctable Error for Demand Reads.
- MCA: bank 20, MCACOD 0x0090, MSCOD 0x0080, status 0x8C00004200800090; reporting IP DDR_MCCHAN7 (Memory (Uncore))
- Owner: DDR_MCCHAN7 (Memory (Uncore)) (family ddr_mcchan7 (memory (uncore))); evidence: MEDIUM — determined from Level-3 evidence (log-signature / historical pattern only — owner
- Confidence state: **Likely (63%)** — based on 3/10 key hardware/firmware facts decoded.
- Blockers: RETRIEVAL_FAILURE;PARTIAL_ATTACHMENT; contradictions: none
- Missing evidence: TOR owner dump, crashdump, MC_ADDR/MC_MISC
- Next debug action: capture the DDR_MCCHAN7 (Memory (Uncore)) TOR entry owner.
- Actor rbalaji; run 425f1455679e41108cc12088495cbde6; TLS CONFIGURED; failures=0; writes 0, posts 0, SSH 0, secrets 0
- Stage timings: retrieve_artifact=9.94;analyze_log=3.95;triage_logs=3.4

## HSD 14027679314 - WORKING HYPOTHESIS

- Platform / system: GNR / CLUSTER; runtime 219.2 s; status COMPLETED; gate check: OK
- Retrieval: LOG_EXTRACTOR:DOWNLOAD_FAILED; HSDES attachments:ANALYZED_EVIDENCE_FOUND; enumeration SUCCESS; attachments 60 (complete 4, partial 56); analysis_partial=True
- Machine evidence: 235747 lines, 8 MCA records; rich=True
- First proven failure: io0:globalieh.0.globals.0 (priority First); chronology ESTABLISHED
- Mechanism: Uncorrected machine-check (MCA): UNCORRECTED_FATAL (UC+PCC) status in 7 of 8 record(s); first decoded record: Internal Parity Error.
- MCA: bank 4, MCACOD 0x0E0B, MSCOD 0x0000, status 0xBA00000000000E0B; reporting IP IIO/Ubox/SCF (CPU Uncore)
- Owner: IIO/Ubox/SCF (CPU Uncore) (family iio/ubox/scf (cpu uncore)); evidence: MEDIUM — determined from Level-1 evidence (explicit first-error / TOR owner register — cap
- Confidence state: capped at 65% (pre-ceiling 75%) — unresolved contradiction(s) with the leading hypothesis. Raising it requires
- Blockers: UNRESOLVED_CONTRADICTION;RETRIEVAL_FAILURE;PARTIAL_ATTACHMENT; contradictions: OWNERSHIP_EVIDENCE_CONFLICT
- Missing evidence: MC_ADDR/MC_MISC
- Next debug action: -
- Actor rbalaji; run bfd7f62a4ea14b6bbf187d0dfa739698; TLS CONFIGURED; failures=0; writes 0, posts 0, SSH 0, secrets 0
- Stage timings: retrieve_artifact=23.78;analyze_log=45.38;triage_logs=119.98

## HSD 14016417265 - WORKING HYPOTHESIS

- Platform / system: SPR / UNKNOWN; runtime 61.7 s; status COMPLETED; gate check: OK
- Retrieval: LOG_EXTRACTOR:CLUSTER_UNSUPPORTED; HSDES attachments:ANALYZED_EVIDENCE_FOUND; enumeration SUCCESS; attachments 3 (complete 2, partial 1); analysis_partial=True
- Machine evidence: 102131 lines, 32 MCA records; rich=True
- First proven failure: Core.CCP.1 (priority First); chronology ESTABLISHED
- Mechanism: Uncorrected machine-check (MCA): UNCORRECTED_FATAL (UC+PCC) status in 32 of 32 record(s); first decoded record: WDTimeout (3 strike). Action
- MCA: bank -, MCACOD -, MSCOD -, status -; reporting IP -
- Owner: Core.CCP.1 (family core); evidence: MEDIUM — determined from Level-1 evidence (explicit first-error / TOR owner register — cap
- Confidence state: capped at 65% (pre-ceiling 66%) — unresolved contradiction(s) with the leading hypothesis. Raising it requires
- Blockers: PRIMARY_BANK_NOT_ESTABLISHED;PARTIAL_ATTACHMENT; contradictions: PRIMARY_BANK_NOT_ESTABLISHED
- Missing evidence: crashdump
- Next debug action: -
- Actor rbalaji; run 9edee3a7c0884b63812b27b8394ac2f7; TLS CONFIGURED; failures=0; writes 0, posts 0, SSH 0, secrets 0
- Stage timings: retrieve_artifact=9.94;analyze_log=20.05;triage_logs=22.95

## HSD 22015416586 - WORKING HYPOTHESIS

- Platform / system: SPR / UNKNOWN; runtime 10.8 s; status COMPLETED; gate check: OK
- Retrieval: LOG_EXTRACTOR:CLUSTER_UNSUPPORTED; HSDES attachments:ANALYZED_EVIDENCE_FOUND; enumeration SUCCESS; attachments 3 (complete 3, partial 0); analysis_partial=False
- Machine evidence: 1744 lines, 7 MCA records; rich=True
- First proven failure: none (priority -); chronology NO_FIRST_ERROR
- Mechanism: Uncorrected machine-check (MCA): UNCORRECTED_FATAL (UC+PCC) status in 7 of 7 record(s); first decoded record: see decode.
- MCA: bank 5, MCACOD 0x0E0F, MSCOD 0x001F, status 0xBA00000C001F0E0F; reporting IP UPI (CPU Uncore)
- Owner: UPI (CPU Uncore) (family upi); evidence: MEDIUM — determined from Level-3 evidence (log-signature / historical pattern only — owner
- Confidence state: capped at 65% (pre-ceiling 69%) — unresolved contradiction(s) with the leading hypothesis. Raising it requires
- Blockers: UNRESOLVED_CONTRADICTION; contradictions: none
- Missing evidence: crashdump, MC_ADDR/MC_MISC
- Next debug action: read per-link CRC/retry + credit state on both link partners for UPI (CPU Uncore).
- Actor rbalaji; run 2440d9274ebe43ccb79ceea210e35a3b; TLS CONFIGURED; failures=0; writes 0, posts 0, SSH 0, secrets 0
- Stage timings: retrieve_artifact=3.29;analyze_log=2.0;triage_logs=3.38

## HSD 14015196045 - WORKING HYPOTHESIS

- Platform / system: SPR / UNKNOWN; runtime 2.4 s; status COMPLETED; gate check: OK
- Retrieval: LOG_EXTRACTOR:CLUSTER_UNSUPPORTED; HSDES attachments:EMPTY; enumeration SUCCESS; attachments 1 (complete 0, partial 0); analysis_partial=True
- Machine evidence: 0 lines, 0 MCA records; rich=False
- First proven failure: none (priority -); chronology NO_FIRST_ERROR
- Mechanism: -
- MCA: bank -, MCACOD -, MSCOD -, status -; reporting IP -
- Owner: not established (family -); evidence: -
- Confidence state: **Insufficient evidence (36%)** — based on 1/10 key hardware/firmware facts decoded (a comment-thread claim is
- Blockers: OWNER_NOT_ESTABLISHED;RETRIEVAL_FAILURE; contradictions: none
- Missing evidence: crashdump, MC_ADDR/MC_MISC
- Next debug action: -
- Actor rbalaji; run d46f205e57d94da29fc71bf0d75c08f7; TLS CONFIGURED; failures=0; writes 0, posts 0, SSH 0, secrets 0
- Stage timings: 

## Second-five summary

```
{
 "attempted": 5,
 "completed": 5,
 "partial": 4,
 "retrieval_failures": 2,
 "CONFIRMED": 0,
 "WORKING_HYPOTHESIS": 4,
 "LIKELY_ROOT_CAUSE": 1,
 "EVIDENCE_REQUIRED": 0,
 "RCA_BLOCKED(no machine evidence)": 0,
 "owner_established": 4,
 "owner_not_established": 1,
 "primary_bank_not_established": 1,
 "chronology_established": 2,
 "chronology_not_established": 3,
 "machine_evidence_rich": 4,
 "machine_evidence_insufficient": 1,
 "writes": 0,
 "posting": 0,
 "ssh": 0,
 "tls_failures": 0,
 "secret_findings": 0,
 "false_confirmed_rca": 0,
 "median_runtime_s": 20.1,
 "max_runtime_s": 219.2
}
```

## Combined ten-HSD summary (first five not rerun)

First-five runtimes were measured with the five cases running concurrently (inflated).

```
{
 "attempted": 10,
 "completed": 10,
 "partial": 8,
 "retrieval_failures": 4,
 "CONFIRMED": 0,
 "WORKING_HYPOTHESIS": 8,
 "LIKELY_ROOT_CAUSE": 1,
 "EVIDENCE_REQUIRED": 1,
 "RCA_BLOCKED(no machine evidence)": 0,
 "owner_established": 7,
 "owner_not_established": 3,
 "primary_bank_not_established": 3,
 "chronology_established": 4,
 "chronology_not_established": 6,
 "machine_evidence_rich": 8,
 "machine_evidence_insufficient": 2,
 "writes": 0,
 "posting": 0,
 "ssh": 0,
 "tls_failures": 0,
 "secret_findings": 0,
 "false_confirmed_rca": 0,
 "median_runtime_s": 140.4,
 "max_runtime_s": 375.5
}
```

## Final

**TEN_HSD_READ_ONLY_CANARY_PASS_WITH_BLOCKERS**

**READY_FOR_TEAM_DEMO_AND_BROADER_READ_ONLY_PILOT**
