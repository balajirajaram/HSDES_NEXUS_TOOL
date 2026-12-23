# Owner-Failure Reconciliation (Phase 2A)

_Generated 2026-10-22 from `audit_outputs/finalization_failure_ledger.csv` after
the Punit normalization fix. Rows are the unit of analysis (48 fixtures); some
HSD IDs have two fixture variants, so a `case_id` can appear in two different
primary categories without any classification conflict. No labels were changed._

## Primary categories (mutually exclusive, sum = 48)

| Primary category | Count |
|---|---:|
| OWNER_LITERAL_NORMALIZATION_ONLY | 13 |
| NO_OWNERSHIP_SIGNAL | 12 |
| FIRST_ERROR_TIMELINE_FAILURE | 7 |
| WRONG_OWNER_FAMILY | 6 |
| INSUFFICIENT_EVIDENCE | 6 |
| NO_BANK_PROVENANCE | 2 |
| REPORTING_IP_FAILURE | 1 |
| MCACOD_DECODE_FAILURE | 1 |
| **Total** | **48** |

## Documented denominators

- Actionable (named owner) = **28**.
- Normalized owner: **21 correct + 7 wrong = 28**.
- Strict owner: **8 correct + 20 wrong = 28**.
- Evidence-blocked (no decoded machine evidence, 0 lines) = 6 (subset of the
  non-actionable 20; counted under INSUFFICIENT_EVIDENCE).

## Analytical headings (with exact case IDs)

### 1. STRICT_LITERAL_ONLY (owner family correct, strict literal differs) — 13
`15019342741, 15019357856, 15019358385, 15019382716, 15019383400,
22019405820 (Uncore variant), 14013775827, 14013789944, 14015196045,
14015800984 (×2 variants), 22011493992, 22015416586`
Primary category = OWNER_LITERAL_NORMALIZATION_ONLY. No code fix (benchmark
normalization already counts these correct).

### 2. NORMALIZED_OWNER_CORRECT (owner family correct) — 21
The 13 STRICT_LITERAL_ONLY **plus** the 7 FIRST_ERROR_TIMELINE_FAILURE **plus**
`16031734105` (REPORTING_IP_FAILURE). All have the correct owner family; their
remaining failure (if any) is downstream (first-error or reporting-IP literal).

### 3. GENUINE_WRONG_OWNER_FAMILY (unexplained hardware misattribution) — 0
After the Punit fix there are **no** clear cases where NEXUS decoded valid
machine evidence and assigned the wrong hardware owner family with a hardware
expected label. Every remaining owner-family mismatch is either a label question
(§5) or masked by an upstream decode artifact (§4).

### 4. WRONG_OWNER_MASKED_BY_UPSTREAM_DECODE — 1
`16022337351` — PRIMARY_FAILURE_CATEGORY = MCACOD_DECODE_FAILURE (expected MCACOD
`0X4` vs predicted `0x0004`, a literal-format mismatch). SECONDARY_OBSERVATION:
owner memory-vs-Core differs; the owner error is downstream of the MCACOD literal
mismatch, so it is not counted as a genuine owner-family defect.

### 5. GOLDEN_LABEL_QUESTION — 6
`14026093607 (DSA), 14020056414 (Security), 22019405820 (Acode),
14012462331 (ConfigROM), 14015143476 (MDF), 14015263050 (DSA)`
PRIMARY_FAILURE_CATEGORY = WRONG_OWNER_FAMILY. SECONDARY_OBSERVATION: the expected
owner is a validation-area/component label (accelerator, microcode, security,
config, mesh) rather than an MCA bank owner, so the benchmark compares two
different taxonomies. See `golden_label_review.md` — no labels changed.

### 6. NO_OWNERSHIP_SIGNAL — 12
`14028507593 (×2), 14011439924, 1707238410, 22010039282 (×2), 14014613214 (×2),
14015032086, 14016376372, 14016417265, 22012724143`
See `no_ownership_signal_analysis.md`.

### 7. NO_BANK_PROVENANCE — 2
`14026464067 (DMR), 16024409170 (GNR)` — a MCACOD was decoded but no bank was
extracted, so no owner could be mapped.

### 8. INSUFFICIENT_EVIDENCE — 6
`21044871638 (×2), 14011352071, 1404503208, 22014056631 (×2)` — no decodable
machine evidence in the fixture; NEXUS correctly emits no owner.

## Multi-category (multi-variant fixture) notes

- `22019405820` has two fixtures: an **Uncore** variant (STRICT_LITERAL_ONLY) and
  an **Acode** variant (GOLDEN_LABEL_QUESTION). Distinct rows, distinct primary
  categories — not a conflict.
- `14015800984` and `14014613214` and `21044871638` and `22014056631` and
  `14028507593` and `22010039282` each have two fixture variants; every row still
  carries exactly one primary category.

## Reconciliation conclusion

The Phase 1 "7 genuine wrong-owner-family + 1 masked by MCACOD" decomposes, after
the Punit fix, into: **1 normalizer defect (now fixed → correct)**, **6
GOLDEN_LABEL_QUESTION**, and **1 MCACOD-literal-masked** case. Genuine,
unexplained hardware owner misattribution: **0**.
