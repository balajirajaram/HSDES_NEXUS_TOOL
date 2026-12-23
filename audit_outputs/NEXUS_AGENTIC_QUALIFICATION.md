# NEXUS Agentic Autonomy Qualification

Date: 2026-11-03. Offline fixtures only. The router received only HSD-like input,
artifact names, artifact text and a query derived from the case. It was not passed
an expected capability selection. The fixture file contains only `case_id`,
`hsd_like_input`, and `artifacts`.

## Results

- Cases: **17** across MCA, Memory, MRC/POST, UPI/coherency, TOR, CXL/PCIe,
  kernel panic, soft lockup, watchdog, power/reset, security, manageability,
  large log, crashdump, missing evidence, contradictions, and multiple evidence classes.
- Primary intent detection: **17/17**.
- Router determinism: **PASS**, repeated intents and capability selections matched.
- User tool selection required: **NO**.
- Unnecessary targeted-search selections: **0** after introducing the general large-log threshold.
- Failure fallback: **PASS**; synthetic crash-parser timeout was isolated and later search evidence remained.
- Guidance merged into RCA evidence: **0**; handbook results remained separate.
- Writes / SSH: **OFF / OFF**.

## Per-case summary

| Fixture | Intent observed | Selected capability | Outcome |
|---------|-----------------|----------------------|---------|
| 01 MCA/MCE | DECODE_MCA | native MCA; handbook guidance | MCA decode SUCCESS |
| 02 Memory/RAS | FIND_SPEC_CONTEXT | handbook guidance | guidance SUCCESS; no memory specialist |
| 03 MRC/POST | DECODE_POST_CODE + ANALYZE_MEMORY_TRAINING | handbook; BIOS decoder unavailable | ACCESS_UNAVAILABLE skipped |
| 04 UPI/coherency | ANALYZE_UPI_COHERENCY + FIND_SPEC_CONTEXT | handbook guidance | no UPI specialist |
| 05 TOR | ANALYZE_UPI_COHERENCY + FIND_SPEC_CONTEXT | handbook guidance | no dedicated TOR specialist |
| 06 CXL/PCIe | ANALYZE_CXL_PCIE + FIND_SPEC_CONTEXT | handbook guidance | no CXL specialist |
| 07 kernel panic | FIND_FIRST_FAILURE + FIND_SPEC_CONTEXT | handbook guidance | no kernel-specific capability |
| 08 soft lockup | FIND_FIRST_FAILURE + FIND_SPEC_CONTEXT | handbook guidance | no kernel-specific capability |
| 09 watchdog | FIND_FIRST_FAILURE + FIND_SPEC_CONTEXT | handbook guidance | no watchdog-specific capability |
| 10 reset/power | ANALYZE_POWER_RESET + FIND_SPEC_CONTEXT | handbook; ACPI specialist unavailable | ACCESS_UNAVAILABLE skipped |
| 11 security/TDX | ANALYZE_SECURITY_TDX + FIND_SPEC_CONTEXT | handbook; security specialist unavailable | ACCESS_UNAVAILABLE skipped |
| 12 manageability/BMC | ANALYZE_MANAGEABILITY_BMC + FIND_SPEC_CONTEXT | handbook; BMC specialist unavailable | ACCESS_UNAVAILABLE skipped |
| 13 large log | SEARCH_LARGE_LOG | targeted log search | SUCCESS; line provenance retained |
| 14 crashdump | PARSE_CRASHDUMP + DECODE_MCA + guidance | MCA; crash parser; handbook | MCA PARTIAL on fixture; parser PARTIAL; guidance isolated |
| 15 missing evidence | IDENTIFY_MISSING_EVIDENCE + RECOMMEND_NEXT_COLLECTION + guidance | handbook guidance | intent detected; no direct machine evidence |
| 16 conflicting evidence | DECODE_MCA + CHECK_CONTRADICTIONS + guidance | MCA PARTIAL; handbook guidance | contradiction intent detected; router has no contradiction engine |
| 17 simultaneous evidence | MCA + UPI/coherency + BMC reset + guidance | MCA PARTIAL; handbook guidance | multiple intents detected; no UPI/PWR specialist |

## Autonomous selection assessment

**Routing success:** all primary input signatures were recognized, deterministic local
MCA was selected for an MCA input, targeted search was selected only for the large
fixture, and local HandbookRAG was selected autonomously as a guidance fallback for
debug-domain inputs. Selection entries include matched-intent reasons.

**Unavailable handling:** BIOS POST, ACPI/power, security/TDX and manageability
specialists were represented by unavailable skips rather than executed.

**Fallback and partial results:** a synthetic crash-parser timeout did not remove the
next adapter's search result. Structural MCA/crash fixtures were intentionally not
upgraded from PARTIAL to a successful RCA claim. The actual decoder result exposes its
execution status and provenance in `NEXUS_AGENTIC_QUALIFICATION_RESULTS.json`.

**Remaining routing gaps:** router does not itself execute a contradiction checker;
UPI/TOR, CXL/PCIe, kernel, power, security and manageability have no dedicated local
specialist and rely on guidance plus the normal analyzer path. The current report does
not equate handbook guidance with specialist evidence. Network MCPs are not configured.

## Reproduction

Run `python tools/qualify_nexus_agentic.py`. Inputs:
`audit_outputs/nexus_agentic_qualification_inputs.json`. Machine output:
`audit_outputs/NEXUS_AGENTIC_QUALIFICATION_RESULTS.json`. No live HSDES, write, SSH,
or external MCP request is made.
