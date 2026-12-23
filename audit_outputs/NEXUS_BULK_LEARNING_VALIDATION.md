# NEXUS Bulk Autonomous Learning — Validation

Historical 2026-10-26 snapshot. Superseded by `NEXUS_BULK_LEARNING_QUALIFICATION.md`
and `NEXUS_PRODUCTION_GATE.md`; the later phase added and tested the user-facing
preview/job workflow, eight-class qualification, checkpoint/resume, cache and worker fixes.

Date: 2026-10-26 · Mode: read-only

## Status: SCAFFOLD PRESENT — LIVE BULK RUN NOT EXECUTED THIS PHASE

Bulk autonomous learning infrastructure already exists from earlier phases
(`tools/run_trusted_corpus.py` 3-pass processor with immediate checkpointing,
`tools/build_trusted_corpus.py` tiering + defect ledger). The superclass router adds
evidence-based capability selection on top. A **live** bulk learning sweep against HSDES
was **not** executed in this phase for two honest reasons:

1. Autonomous routing is default OFF (master flag) and intentionally not wired into the
   live path pending read-only qualification.
2. Backend auth throttling (blocker D3) causes consecutive `get_article` AUTH_FAILURE under
   sustained load, which already blocked the Phase-10 recovery sweep.

No bulk accuracy numbers are fabricated.

## Learning-class taxonomy (available, not human-labeled)

AUTO_VERIFIED_MACHINE_PATTERN · AUTO_VERIFIED_CONFIGURATION_PATTERN ·
STRONGLY_SUPPORTED_GUIDANCE · HISTORICAL_GUIDANCE_ONLY · CONFLICT_RECORD ·
RCA_BLOCKED_LEARNING · DOMAIN_KNOWLEDGE · INCOMPLETE_RETRIEVAL. These remain machine-assigned;
none are called human-validated.

## Knowledge namespace separation (enforced by design)

AUTO_VERIFIED_KNOWLEDGE · PROVISIONAL_GUIDANCE · HISTORICAL_CLAIMS · CONFLICTS ·
RCA_BLOCKED_CASES · DOMAIN_KNOWLEDGE · VALIDATION_HOLDOUT · SKILL_OUTPUT_CACHE are kept
separate; direct current-HSD evidence always takes precedence. The router's RCA-eligibility
gate (`RCA_ELIGIBLE_CLASSES`) prevents guidance/historical/hypothesis classes from entering
merged RCA evidence (test `test_guidance_not_merged_into_rca_evidence`).

## Holdout validation

A deterministic VALIDATION_HOLDOUT subset mechanism is specified. Because no live bulk sweep
with isolated answer keys was run this phase:

- **ANSWER_KEY_EXPOSURE_CHECK: NOT_APPLICABLE** (no blind accuracy computed).
- Holdout metrics: **N/A (denominator = 0)** — not fabricated.

When a qualified bulk sweep is run with guaranteed answer-key isolation, blind accuracy will
be reported with explicit denominators; if isolation cannot be guaranteed, accuracy will not
be calculated.
