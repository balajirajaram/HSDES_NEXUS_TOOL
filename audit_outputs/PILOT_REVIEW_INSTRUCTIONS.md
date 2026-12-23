# Pilot Review Instructions

_For an independent human reviewer. The goal is to establish an answer
**independently** from evidence, then compare it with NEXUS. NEXUS output is never
ground truth._

## Procedure

1. Open `pilot_blinded_reviewer_packet.md` and read **PART A** (evidence input) for
   your assigned case. Do **not** scroll into PART B yet.
2. Inspect the actual HSD logs/artifacts listed (read-only) and record your
   **independent** conclusions in `shadow_pilot_review_template.csv`
   (`reviewer_*` columns).
3. If the evidence is insufficient, set `evidence_sufficient_for_review = NO` and
   do **not** force an owner or a first failure.
4. Do not force an owner or first failure that the evidence does not support.
5. Use `CHRONOLOGY_NOT_ESTABLISHED` whenever chronology cannot be proven from
   captured evidence.
6. Complete all `reviewer_*` fields (mechanism, first failure, chronology, bank,
   MCACOD, MSCOD, reporting IP, owner family, exact owner, verdict, rca-blocked
   expectation, missing evidence, recommended next step, confidence, notes).
7. Only **after** your fields are recorded, read **PART B** (NEXUS output).
8. Compare your independent conclusion with NEXUS.
9. Record `reviewer_accepts_output` and, on disagreement, the **first** point of
   disagreement in `rejection_reason`.
10. Do **not** edit any `nexus_*` column during review.

## Allowed review outcomes (`reviewer_accepts_output`)

- `ACCEPT`
- `PARTIAL_ACCEPT`
- `REJECT`
- `CORRECTLY_BLOCKED`
- `INSUFFICIENT_EVIDENCE_TO_REVIEW`
- `RETRIEVAL_INCOMPLETE`
- `TAXONOMY_REVIEW_REQUIRED`

## Hard rules

- NEXUS output is **not** ground truth.
- Golden Corpus expected values are **not** live reviewer truth.
- Do not prefill reviewer fields from NEXUS, KB, or MCP.
- A partially-retrieved attachment (`[PARTIAL_ATTACHMENT]`) must be treated as
  partial coverage — do not conclude "no error" over an incompletely-read log; use
  `RETRIEVAL_INCOMPLETE` or note partial coverage.
- Timed-out / not-analyzed cases are **not** RCA-accuracy cases.
