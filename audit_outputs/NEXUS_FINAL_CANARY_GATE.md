# NEXUS Final Canary Gate

Date: 2026-11-06. Target: real-HSD READ-ONLY canary (5-10 HSDs) on a single-user Windows host.
Machine results: `NEXUS_FINAL_CANARY_RESULTS.csv`. Build manifest: `NEXUS_CANARY_BUILD_MANIFEST.json`.

## Verdict: READY_FOR_REAL_HSD_CANARY

Scope of the verdict: read-only single-HSD analysis, 5-10 HSDs, operator-owned single-user host,
every optional/autonomous capability OFF, writes/posting/SSH/PythonSV OFF. It is not a production
approval, not a multi-user hosting approval, and not a statement that the Golden acceptance thresholds
are met (they are not; see "Configured gate failures reported openly").

## READY requirements

| Requirement | Status | Evidence |
|-------------|--------|----------|
| No unexplained deterministic RCA defect | PASS | Final ledger: DETERMINISTIC_NEXUS_DEFECT = 0 -> NO_FURTHER_GOLDEN_CODE_CHANGE_JUSTIFIED |
| Remaining Golden mismatches explicitly adjudicated | PASS | 48/48 fixtures carry a final_state; 21 owner adjudication records with dispositions and rationale |
| False Confirmed RCA = 0 | PASS | 0/48 from the clean RC |
| Safe abstention preserved when evidence is insufficient | PASS | RCA_BLOCKED 6, OWNER_NOT_ESTABLISHED 13, PRIMARY_BANK_NOT_ESTABLISHED 3, PLATFORM_BANK_MAP_UNVERIFIED path, CHRONOLOGY_NOT_ESTABLISHED 46/48 |
| TLS verification ON | PASS | CERT_REQUIRED on all HSDES paths; RC fails closed without the out-of-band CA bundle; live probe verified |
| Production session-secret policy | PASS | Production startup validated from RC with an ephemeral strong secret; dev fallback disabled |
| Secret scan clean | PASS | RC 495 files, 0 unexplained (14 code-expression false positives classified); runtime root 0 |
| Data isolation qualified | PASS (single-user host) | `NEXUS_PRODUCTION_STORAGE_QUALIFICATION.md`: operator+SYSTEM-only ACL, inheritance removed, RW probe on all stores |
| Actor identity qualified for read-only canary | PASS (single-user host) | `initiating_actor`/`actor_identity_mode`/`run_id` on every result; anonymous refused; `SHARED_HOST_ACTOR_IDENTITY_BLOCKED` surfaced in health for any other topology |
| Clean committed release candidate | PASS | `release/nexus-canary-rc1` @ `706f3134949a8466124ab72d756886fc3c8bacca`, worktree clean |
| Versioned build | PASS | `1.0.0-rc.1` (committed VERSION; health shows it) |
| Dependency qualification | PASS | fresh venv from production pins runs the whole suite; pypdf excluded (audit only); hash lock is P1 |
| Full offline tests PASS | PASS | pytest 635 passed/5 skipped/135 subtests; unittest 635 OK; 27 focused suites 253 passed |
| Writes OFF / posting OFF / automatic SSH OFF | PASS | env + health + posting-safety tests |
| One bounded live HSDES read | PASS | HSD 16031734105, production mode, 0.6 s, Kerberos read, metadata retrieved, no secret logged, single attempt |

## Configured gate failures reported openly (not hidden, not waived)

| Metric | Required | Observed (RC run) | Status |
|--------|----------|-------------------|--------|
| Core RCA pass | - | 8/48 | benchmark exits 1 |
| Owning-IP accuracy | >85% | ALL_CASE normalized 16/48 = 33.3%; ACTIONABLE 16/26 = 61.5%; EVIDENCE_COMPARABLE 16/26 = 61.5%; strict 10/42 | FAIL |
| First-error accuracy | >90% | ALL_CASE 1/41 = 2.4%; EVIDENCE_COMPARABLE 1/1 = 100% | FAIL (headline) |
| False attribution | <10% | strict 16/48 = 33.3%; normalized 10/48 = 20.8%; genuine wrong-owner-family 1/48 = 2.1% | FAIL |
| False Confirmed RCA | 0 | 0/48 | PASS |

These thresholds remain the production gate. The canary is approved because every remaining
mismatch is adjudicated as non-deterministic (evidence/fixture/diagnosis/specification limits) and the
tool abstains rather than fabricating; the canary's purpose is to measure real-HSD behaviour under
those abstention rules, not to claim the thresholds are met.

## Golden adjudication summary

- Deterministic defects: 0 remaining (fixed earlier with regression-first evidence: errordump rows,
  jammed McBank, ambiguous bank token, component-word precedence, register-name banks, evidence-ranked
  primary selection, first-error Port-ID tie-break, SPR EDS bank map, platform alias boundary).
- Safe abstentions: 22 (RCA_BLOCKED 6, OWNER_NOT_ESTABLISHED 13, PRIMARY_BANK_NOT_ESTABLISHED 3 - two of
  which also carry SPECIFICATION_REQUIRED dispositions: 16031734105 CWF, 14019137156 SRF).
- Fixture limitations: 1 (14015032086 expected UNKNOWN) + 11 INSUFFICIENT_EVIDENCE fixtures without machine evidence.
- Taxonomy differences: 2 (22019405820 duplicate fixtures expect Uncore vs Acode).
- Diagnosis not derivable from fixture: 9 (DSA x2, Security, MDF, ConfigROM, RAS, Mesh/Fabric, Core-from-RTL, Memory/IMC).
- Specification limitations: SPR map from Doc 611488 Rev 0.9, `reverification_required=true` for Rev 2.4;
  Ubox 0x40C / PUnit 0x402 summary-record ranking on CWF/SRF unresolved.

## Platform map provenance

| Platform | File | Source | Confidence | Reverification |
|----------|------|--------|------------|----------------|
| GNR | bank_mapping_gnr.json | SPIV wiki 4410944659 (2025-11-06) | AUTHORITATIVE | no |
| SRF | bank_mapping_srf.json | SRF_RAS.pptx | AUTHORITATIVE | no |
| CWF | bank_mapping_cwf.json | 728644 BHS Error Arch and RAS Rev 1.2 | AUTHORITATIVE | no |
| DMR | bank_mapping.json | DMR customer-doc map (AUTHOR_ATTESTED inventory) | authoritative for DMR only | no |
| SPR | bank_mapping_spr.json | EDS Doc 611488 Table 107 pp.243-244, Rev 0.9 inspected (SHA 1A96FC39...) | HIGH for 0.9 / PENDING 2.4 | **yes (Rev 2.4)** |
| other/unknown | none | - | PLATFORM_BANK_MAP_UNVERIFIED; no owner derived | - |

## Remaining P0 (for production, not blocking the read-only canary)

None blocking the canary as scoped. For production: Golden thresholds; SPR Rev 2.4 re-verification;
shared-host actor identity; retention/encryption verification.

## Remaining P1

Transitive hash lock; retention/cleanup policy; encryption-at-rest verification; CWF/SRF Ubox/PUnit
summary-record ranking specification; UI capability-by-capability availability; worker shutdown
lifecycle; log rotation; backup/rollback drills; external MCP/specialist qualification.
