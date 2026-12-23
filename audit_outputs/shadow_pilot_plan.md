# NEXUS Shadow Pilot Plan (Phase I)

_Read-only. HSDES writes DISABLED. Prepared 2026-10-22. This plan does not enable
any write path and does not cherry-pick cases._

## Mode

- **Pilot mode:** READ ONLY / SHADOW MODE.
- **HSDES writes:** DISABLED (`HSDES_WRITE_ENABLED=false`, enforced in code and
  by the posting hard-preconditions in `app/analyzer.update_hsd_report`).
- **Automatic SSH:** DISABLED (`AUTOHSD_ALLOW_SSH_COLLECTION=false`).
- **Posting:** every path is preview/draft-only; batch is preview-only.

## Scope and case selection

- **Initial target:** evidence-complete **Cluster** HSDs (a captured
  first-error/IERR source and decoded MCA present), selected by a neutral query —
  **not** by whether NEXUS already succeeds.
- Include a mix of owner families (Core, CHA/Mesh, UPI, IMC/Memory, PUNIT, IO/PCIe)
  and both pass and fail dispositions.
- Record every selected HSD before running NEXUS, so the set cannot be trimmed to
  flatter results.

## Reviewer ground truth (recorded INDEPENDENTLY of NEXUS)

A reviewer fills these per HSD **before** seeing NEXUS output:

| Field | Notes |
|---|---|
| HSD ID | |
| evidence completeness | complete / partial / insufficient |
| first failure | the earliest real machine event, or CHRONOLOGY_NOT_ESTABLISHED |
| failure mechanism | e.g. UPI phy reset, CHA TOR timeout, DDR UE |
| owning IP family | Core / CHA / UPI / IMC / PUNIT / IO … |
| exact owning IP (if determinable) | |
| reporting IP | |
| bank | |
| confidence/verdict appropriateness | would a confirmed verdict be justified? |
| missing evidence | |
| recommended next debug action | |
| reviewer notes | |

## NEXUS comparison fields (filled from the NEXUS report)

| Field | Source |
|---|---|
| owner-family match | reviewer family vs `resolve_canonical_rca` owning-IP family |
| exact-owner match | strict literal |
| first-error match | reviewer first failure vs predicted (N/A allowed when none captured) |
| mechanism match | reviewer mechanism vs report mechanism |
| evidence provenance valid | DIRECT/CORROBORATING present; no KB/MCP masquerading as evidence |
| confidence/verdict appropriate | no numeric confidence when evidence-blocked; no confirmed-on-wrong-owner |
| false confirmed RCA | must be 0 |
| reviewer accepted/rejected | |
| rejection reason | |

## Success criteria (measured, not assumed)

- **Owner-family accuracy** on evidence-complete cases ≥ agreed threshold
  (currently unmet at 71.4% normalized on fixtures; re-measure on live set).
- **False Confirmed RCA = 0** (hard requirement; any occurrence stops the pilot).
- **Zero-evidence cases** always render Confidence: N/A.
- **No automatic posts**; all output remains preview/draft.

## Guardrails

- Pilot remains read-only **regardless of result**.
- No label, threshold, fixture, or normalization change to make results look
  better.
- Any P0 safety regression (zero-evidence confidence, KB/MCP-as-evidence,
  auto-post, confirmed-on-wrong-owner) halts the pilot immediately.

## Review template (Phase 2G)

Use `audit_outputs/shadow_pilot_review_template.csv` as the per-case capture
sheet. The reviewer fills `expected_*`, `missing_evidence`, and
`reviewer_confidence` **before** seeing NEXUS output; the `nexus_*` and `*_match`
columns are completed afterward. `false_confirmed_rca` must be `0` on every row.

## Phase 2 inputs feeding this pilot

- Punit normalization defect fixed (regression-first); owner normalization now
  71.4% → **75.0%** on fixtures, with exactly one case changed and no unrelated
  reclassification. Re-measure on the live set.
- First-error must be scored with two denominators (see
  `first_error_gap_analysis.md`): `ALL_CASES_HEADLINE` vs
  `EVIDENCE_COMPLETE_FIRST_ERROR_ACCURACY`. Surface
  `CHRONOLOGY_NOT_ESTABLISHED` explicitly when no first-error source is captured.
- GOLDEN_LABEL_QUESTION cases (`golden_label_review.md`) and
  NO_OWNERSHIP_SIGNAL cases (`no_ownership_signal_analysis.md`) are documented so
  the reviewer can distinguish taxonomy mismatches and fixture limitations from
  genuine engine errors.

## Exit

Produce a per-case comparison sheet (the review template, completed) + an
aggregate accuracy/appropriateness summary. A production-write decision is **out
of scope** for this pilot.
