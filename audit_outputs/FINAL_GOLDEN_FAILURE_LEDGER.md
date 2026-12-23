# Final Golden Failure Ledger

Generated from the current 48 benchmark-qualified cases with the offline fixture path.
Golden JSON files were read-only. Predicted fields are from the current analyzer; no expected
truth was passed into analysis. `first_error_metric_status` annotations are used to distinguish
comparable literal chronology from diagnosed-owner labels and missing attachment chronology.

## Final State (one per fixture)

| Final state | Fixtures |
|-------------|----------|
| CORRECT | 16 |
| EVIDENCE_BLOCKED | 6 |
| PRIMARY_BANK_NOT_ESTABLISHED | 3 |
| CHRONOLOGY_NOT_ESTABLISHED | 0 |
| INSUFFICIENT_EVIDENCE | 11 |
| FIXTURE_LIMITATION | 1 |
| TAXONOMY_DIFFERENCE | 2 |
| DIAGNOSIS_NOT_DERIVABLE_FROM_FIXTURE | 9 |
| SPECIFICATION_REQUIRED | 0 |
| DETERMINISTIC_NEXUS_DEFECT | 0 |

- DETERMINISTIC_NEXUS_DEFECT remaining: 0 -> NO_FURTHER_GOLDEN_CODE_CHANGE_JUSTIFIED
- Safe abstentions: 22/48 (RCA_BLOCKED=6, OWNER_NOT_ESTABLISHED=13, PRIMARY_BANK_NOT_ESTABLISHED=3); CHRONOLOGY_NOT_ESTABLISHED=46/48. An abstention is not a false RCA.

## Metrics by denominator

| Metric | ALL_CASE (48) | ACTIONABLE (named owner) | EVIDENCE_COMPARABLE |
|--------|---------------|--------------------------|---------------------|
| Strict owner | 10/48 | 10/26 | 10/26 |
| Normalized owner family | 16/48 | 16/26 | 16/26 |
| Strict false attribution | 16/48 | 16/26 | - |
| Normalized false attribution | 10/48 | 10/26 | - |

## First Error

- Expected first-error labels: 47/48.
- ALL_CASE_HEADLINE: 1/41 = 2.4% (labeled cases with analyzable fixture input; six cases are excluded from the benchmark denominator).
- EVIDENCE_COMPARABLE_FIRST_ERROR_ACCURACY: 1/1 = 100.0% (only explicitly comparable literal-source chronology).
- Expected first-error labels: 47/48; missing/diagnosed/ambiguous chronology: 46/47.
- NEXUS first-error emitted: 4/48; chronology not established by fixture provenance: 47/48.
- Genuine wrong first-error selections: 0. Missing/diagnosed/ambiguous source data is not counted as a wrong selection.

## False Attribution

- Strict false attribution: 16/48 = 33.3%.
- Normalized false attribution: 10/48 = 20.8% (10/26 actionable predictions = 38.5%).
- Evidence-adjudicated wrong-owner mapping rate: 0/48 = 0.0%.
- Candidate wrong-owner-family cases including two Core/Uncore substring collisions with limited chronology: 1/48 = 2.1%; two remain evidence-limited.
- Expected reporting-IP labels are populated on 47 cases; independent of expected owner on 0. Reporting-IP accuracy is therefore not separately measurable from this corpus.
- Strict mismatch categories: diagnosed owner not derivable=1, fixture limitation=1, insufficient evidence=5, owner-family normalization=7, taxonomy mismatch=2
- Normalized mismatch categories: diagnosed owner not derivable=1, fixture limitation=1, insufficient evidence=5, real wrong-owner family=1, taxonomy mismatch=2

## Owner Family (ALL_CASE vs EVIDENCE_COMPARABLE)

- ALL_CASE owner-family accuracy: 16/48 = 33.3% (every owner-labeled fixture, abstentions and missing evidence count as misses).
- EVIDENCE_COMPARABLE owner-family accuracy: 16/26 = 61.5% (fixtures with machine evidence and an established bank/owner identity).
- Abstained (PRIMARY_BANK_NOT_ESTABLISHED): 3/48; NOT_COMPARABLE_MISSING_FIXTURE_EVIDENCE: 19/48.
- Genuine wrong-owner-family rate (real wrong-owner family + wrong ownership mapping, normalized): 1/48 = 2.1%.
- PRIMARY_BANK_NOT_ESTABLISHED emitted: 3/48 (16031734105, 14015143476, 14019137156)

## First Broken Stage Counts

| Primary category | Cases |
|------------------|-------|
| BANK_DECODE | 0 |
| EVENT_CLASSIFICATION | 0 |
| FIRST_ERROR_MISSING_EVIDENCE | 20 |
| FIRST_ERROR_TIMELINE | 0 |
| FIXTURE_LIMITATION | 7 |
| INSUFFICIENT_EVIDENCE | 0 |
| MCACOD_DECODE | 0 |
| MSCOD_DECODE | 0 |
| OTHER | 2 |
| OWNER_MAPPING | 7 |
| OWNER_NORMALIZATION | 7 |
| PARSER | 0 |
| PRIMARY_BANK_NOT_ESTABLISHED | 3 |
| REPORTING_IP | 0 |
| RETRIEVAL | 0 |
| TAXONOMY | 2 |

## Comparable Timeline Failures

| Case | Expected first error | Predicted first error | Secondary observation |
|------|----------------------|-----------------------|-----------------------|
| None | | | No genuine mismatch among cases with comparable literal chronology. |

## Interpretation Limits

The benchmark labels expected_first_error with owner diagnoses for most cases. Corpus notes
mark 43 as missing raw UBOX/PythonSV source data, two as diagnosed-owner-not-literal, one as
ambiguous literal sources, and one as a literal reporting-source comparison. The 2.4% headline
therefore measures agreement with labels on 41 analyzable fixtures, not timeline ordering accuracy
across 41 independently comparable event chronologies. Only one case has explicit comparable
literal-source annotation, and NEXUS matches it. Reporting-IP labels are not independent from
owner labels in these fixtures, so reporting-IP mismatch counts are not independently validated.

CSV: `FINAL_GOLDEN_FAILURE_LEDGER.csv` (48 rows).

## Structural Verification

- Rows: 48; unique fixture keys: 48; unique HSD ids: 36 (HSDs with two validated fixtures: 14014613214, 14015800984, 14028507593, 15019342741, 15019357856, 15019358385, 15019382716, 15019383400, 21044871638, 22010039282, 22014056631, 22019405820).
- One primary category per row: True; category totals sum to 48.
