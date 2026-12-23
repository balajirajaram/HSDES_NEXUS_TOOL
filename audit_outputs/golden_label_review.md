# Golden Label Review Package (Phase 2C)

_Generated 2026-10-22. **No Golden label was changed.** This is a review package
for an independent domain reviewer. Machine-readable rows:
`golden_label_review.csv`._

## Why these 6 cases are flagged

In each case NEXUS decoded a valid MCA **bank owner** (a hardware taxonomy),
while the Golden `expected_owner` is a **validation-area / component** label
(DSA, Security, Acode, ConfigROM, MDF). The benchmark compares these two
different taxonomies, so the "wrong owner family" is a taxonomy mismatch, not a
proven decode error. None of these should be edited without direct, inspectable
proof.

## Cases

| case_id | platform | val. level | expected (area) | predicted (hardware) | bank | MCACOD | recommended decision |
|---|---|---|---|---|---|---|---|
| 14026093607 | DMR | L3 | DSA | Punit (CPU Uncore) | 6 | 0x1136 | ADD_SEPARATE_VALIDATION_OWNER |
| 14020056414 | GNR | L3 | Security | DDR_MCCHAN3 (Memory) | 16 | 0x0134 | ADD_SEPARATE_VALIDATION_OWNER |
| 22019405820 | GNR | L4-FV | Acode | MLC (Core) | 3 | 0x040E | ADD_SEPARATE_VALIDATION_OWNER |
| 14012462331 | SPR | L3 | ConfigROM | HA/MVF | 12 | 0x1146 | INSUFFICIENT_EVIDENCE_TO_DECIDE |
| 14015143476 | SPR | L3 | MDF | MLC (Module) | 3 | 0x0405 | ADD_SEPARATE_VALIDATION_OWNER |
| 14015263050 | SPR | L3 | DSA | MLC (Module) | 3 | 0x0400 | ADD_SEPARATE_VALIDATION_OWNER |

## Decision options (allowed)

- `KEEP_EXISTING_LABEL`
- `ADD_SEPARATE_VALIDATION_OWNER` — keep the validation-area label **and** record
  the decoded hardware bank-owner on a separate axis, scored independently. This
  is the recommended default: the two labels measure different things.
- `ADD_SEPARATE_HARDWARE_OWNER`
- `CORRECT_LABEL_AFTER_INDEPENDENT_PROOF` — **not recommended for any case here**;
  the repository does not contain direct, inspectable proof that the validation
  label is wrong.
- `INSUFFICIENT_EVIDENCE_TO_DECIDE` — used for `14012462331` (ConfigROM), where
  the reconstructed fixture lacks enough raw evidence to adjudicate.

## Guardrails

- No label was changed in this phase.
- `CORRECT_LABEL_AFTER_INDEPENDENT_PROOF` was not selected for any case (no direct
  evidence in-repo).
- The benchmark denominators and definitions were not altered; these cases remain
  counted exactly as the benchmark counts them until a reviewer decides.
