# NO_OWNERSHIP_SIGNAL Analysis (Phase 2D)

_Generated 2026-10-22. Covers all 12 `NO_OWNERSHIP_SIGNAL` ledger rows. Machine
rows: `no_ownership_signal_analysis.csv`. No code was changed in this phase; this
is a classification + safe-fix-candidate inventory._

## Summary

| Group | Meaning | Count |
|---|---|---:|
| A_CORRECTLY_BLOCKED | No decodable machine evidence; NEXUS correctly emits no owner | 3 |
| C_MISSING_EVIDENCE | Reconstructed fixture lacks raw MCA (live path would retrieve attachments) | 8 |
| D_DOMAIN_REVIEW | Evidence present but no bank identity to map to an owner | 1 |
| **Total** | | **12** |

(Groups A and C are both "machine_evidence_present = no" with
`machine_evidence_count = 0`; they are split only to flag which are a genuine
fixture artifact vs. an inherently unlabelable case such as the `UNKNOWN` golden.)

## Key findings

1. **11 of 12** rows have **zero decoded machine evidence** (`mec = 0`). These
   fixtures were reconstructed from HSD title/description text and do **not**
   contain raw MCA registers. NEXUS correctly refuses to emit an owner — this is
   the zero-evidence→N/A safety invariant working as designed, not a defect. In
   the live path these HSDs have SOL/MCA attachments that would be decoded.

2. **1 of 12** (`14016376372`, SPR, UPI) has `mec = 1` — a status was decoded but
   no bank identity was recovered, so no owner could be mapped
   (`BANK_EXTRACTED_NOT_MAPPED`). This is the single candidate in this category
   for a deterministic mapping improvement and is routed to **D_DOMAIN_REVIEW**.

3. `14015032086` has golden `expected_owner = UNKNOWN`; even with evidence there is
   no owner to validate against. Correctly blocked.

## Highest-value *safe* fix (not applied this phase)

The clearest deterministic improvement is **bank-provenance recovery**, and it is
most visible in the adjacent `NO_BANK_PROVENANCE` category (outside these 12):
`14026464067` (DMR) and `16024409170` (GNR) both decode a MCACOD but extract no
bank, so no owner is mapped. Together with `14016376372` these form a small,
well-scoped, regression-testable target: _when a MCACOD is decoded but no bank is
present, attempt deterministic bank recovery from the status/MCACOD context._ This
is deferred to a future phase and must be written regression-first.

## Guardrails

- No ownership was fabricated; every mec=0 case remains N/A.
- No safety threshold, confidence rule, or evidence gate was changed.
- The fixture limitation is documented, not masked — these cases stay counted as
  non-actionable in the benchmark.
