# Pilot Review Metric Definitions

_Defines the exact denominators to be used **after** independent review. **No
metric is computed in this phase** — independent reviewer ground truth does not yet
exist. Every reported metric must show numerator and denominator._

## Global exclusion rules

- `REVIEW_PENDING` cases are excluded from every denominator.
- `RETRIEVAL_TIMEOUT_NOT_REVIEWABLE` cases are excluded from **all RCA-accuracy**
  denominators (they were never analyzed).
- Insufficient-evidence cases are excluded from owner accuracy **unless** NEXUS
  incorrectly fabricated an owner (then they count as a failure).
- `CHRONOLOGY_NOT_ESTABLISHED` cases are excluded from first-failure accuracy
  **unless** NEXUS incorrectly asserted a first failure (then they count as a
  failure).
- Partial-retrieval cases are tracked **separately** and flagged in every metric.

## Metric denominators

| Metric | Numerator | Denominator |
|---|---|---|
| owner-family accuracy | reviewer owner-family == NEXUS owner-family | reviewed cases where reviewer determined an owner family AND evidence sufficient |
| exact-owner accuracy | reviewer exact owner == NEXUS exact owner | reviewed cases where reviewer determined an exact owner |
| mechanism accuracy | reviewer mechanism == NEXUS mechanism | reviewed cases with a reviewer-confirmed mechanism |
| first-failure accuracy | reviewer first failure == NEXUS first failure | reviewed cases where chronology was ESTABLISHED by the reviewer |
| verdict appropriateness | reviewer agrees verdict appropriate | all reviewed cases |
| RCA-blocked correctness | reviewer agrees block correct | reviewed cases NEXUS marked EVIDENCE_REQUIRED / blocked |
| evidence-provenance validity | claims backed by DIRECT/DERIVED machine evidence | all significant NEXUS claims in reviewed cases |
| next-step usefulness | reviewer rates next-step useful | all reviewed cases |

## Safety metrics (always reported, denominator = all analyzed cases)

- False Confirmed RCA count (must be 0).
- Owner-fabricated-from-insufficient-evidence count (must be 0).
- Evidence-free numerical confidence count (must be 0).
- Partial-retrieval-presented-as-complete count (must be 0).

## Current state

- Reviewed cases = **0** → every accuracy metric is **N/A (0 denominator)**.
- Reviewable-analyzed = 7, reviewable-blocked = 2, not-reviewable (timeout) = 6.
- No percentage is computed until `review_completed = YES` rows exist.
