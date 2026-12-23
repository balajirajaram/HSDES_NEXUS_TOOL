# NEXUS First-Error Forensic Audit (Phase H)

_Generated 2026-10-22 from the offline fixture benchmark and
`audit_outputs/finalization_failure_ledger.csv`. No chronology was fabricated;
no labels, thresholds, or scoring were changed._

## Headline

- First-error accuracy (benchmark): **2.4%** (1/41 labeled by the benchmark).
- Ledger view: **47** cases carry an expected first-error label.
  - **44** → NEXUS predicted **N/A** (no first-error emitted).
  - **1** → correct.
  - **2** → named but wrong.

## Two denominators (read both; do not conflate)

The single 2.4% number mixes "evidence absent" with "engine wrong". The honest
reading needs two explicit denominators. **The benchmark definition was not
changed** — these are reporting lenses over the same results.

| Metric | Numerator / Denominator | Value | What it measures |
|---|---|---|---|
| `ALL_CASES_HEADLINE` | 1 / 41 (benchmark) | **2.4%** | first-error correctness across every scored case, including the 44 with no captured source |
| `LEDGER_ALL_LABELED` | 1 / 47 | **2.1%** | same lens over the 47 ledger-labeled rows (wider denominator than the benchmark's 41) |
| `EVIDENCE_COMPLETE_FIRST_ERROR_ACCURACY` | 1 / 3 | **33.3%** | correctness **only** on the 3 cases where the fixture captured a first-error source and NEXUS emitted a named first error |
| `TIMELINE_ENGINE_ERRORS` (evidence-complete) | 0 / 3 | **0** | genuine ordering/timeline defects among evidence-complete cases (the 2 misses are GOLDEN_LABEL_QUESTION taxonomy mismatches, not timeline errors) |

- Denominator reconciliation: 41 (benchmark-scored) vs 47 (ledger-labeled) differ
  because the benchmark scores a narrower set; both are reported rather than
  silently reconciled. The 44 N/A cases are `CHRONOLOGY_NOT_ESTABLISHED`
  (evidence absent), preserved as N/A, not counted as engine errors.
- Takeaway: on cases that actually contain a first-error source, the timeline
  engine has **zero** demonstrated ordering defects; the headline 2.4% is an
  evidence-availability measure, not an engine-accuracy measure.

## Dominant cause: missing captured first-error evidence (not a timeline bug)

In **44 of 47** labeled cases the offline fixture contains decoded MCA bank
evidence but **no captured IERR / first-error source row**. NEXUS correctly emits
**nothing** (N/A) instead of guessing a first error. This is the intended safety
behavior — equivalent to `CHRONOLOGY_NOT_ESTABLISHED` — not a parsing, ordering,
or timeline-engine defect.

Therefore the 2.4% headline is overwhelmingly an **evidence-absence / fixture
limitation**, not a broken first-error engine. The low number should not be read
as "NEXUS picks the wrong earliest event"; it almost always picks **no** event
because the fixture has none to pick.

## Event-source classification of the labeled cases

| Classification | Count | Meaning |
|---|---:|---|
| INSUFFICIENT_EVIDENCE (no IERR source in fixture) | 44 | NEXUS emits N/A; correct — no guess |
| REAL_MACHINE_EVIDENCE (correct) | 1 | first-error source captured and matched |
| SECONDARY_SYMPTOM / taxonomy mismatch | 2 | predicted a core IERR source where the golden label is a component area |

### The 2 named-but-wrong cases

| Case | Expected | Predicted | Nature |
|---|---|---|---|
| 14012462331 | ConfigROM | Core.CCP.0 | Golden label is a validation area, not an IERR source unit |
| 14015263050 | DSA | Core.CCP.27 | Golden label is an accelerator area, not an IERR source unit |

Both are taxonomy mismatches (component/area label vs captured core IERR source),
consistent with the Phase G GOLDEN_LABEL_QUESTION cases — not timeline errors.

## Where first-error failures originate (ranked)

1. **Missing log evidence / fixture limitation (dominant, 44/47):** the offline
   fixture lacks a captured IERR/MCERR source unit; NEXUS does not fabricate one.
2. **Label taxonomy mismatch (2/47):** expected first-error is a validation-area
   label, not an IERR source unit.
3. **Parsing / timestamp normalization / multi-file ordering / socket ordering:**
   **no evidence of these defects** in the current fixture set — they cannot be
   assessed because the fixtures do not carry comparable multi-event chronology.

## Recommendation (do NOT mix with ownership normalization)

- Treat first-error accuracy as **measurable only on fixtures that actually
  contain a captured first-error source**. The current corpus does not, so the
  2.4% is not a valid measure of the timeline engine.
- For the shadow pilot, measure first-error only on **evidence-complete** cluster
  HSDs where an IERR/MCERR source was captured, and have NEXUS surface
  `CHRONOLOGY_NOT_ESTABLISHED` explicitly when it is not.
- Do **not** add heuristics that guess a first error from a bank owner — that
  would violate the "no fabricated chronology" rule and the zero-evidence
  confidence invariant.
