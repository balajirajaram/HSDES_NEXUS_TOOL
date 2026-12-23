# NEXUS Production Readiness Report (P0 Remediation)

Generated after the P0 remediation plan. Source of truth for counts:
`audit_outputs/release_metrics.json`. HSDES writes remained disabled throughout.

## Executive verdict

**CONDITIONAL** — NEXUS is safe for a *controlled* pilot once the accuracy gap and
organizational sign-offs are closed. Every P0 safety control is implemented and
test-covered; writes stay disabled; SharePoint and MCP integrations fail closed.

## Mandatory acceptance gates

| # | Gate | Status |
|---|---|---|
| 1 | Numerical confidence cannot appear with zero relevant evidence | PASS |
| 2 | Historical/MCP guidance cannot independently raise RCA confidence | PASS |
| 3 | Analysis cannot post automatically | PASS |
| 4 | Production posts require action + actor + reason + evidence + audit | PASS |
| 5 | Cluster and Benchtop routing explicit and tested | PASS |
| 6 | Benchmark/report fields use one canonical source | PASS |
| 7 | Saved-query ingestion has end-to-end regression coverage | PASS |
| 8 | All tests pass | PASS (390 pytest / 385 unittest) |
| 9 | HSDES writes remain disabled during validation | PASS |
| 10 | SharePoint and MCP integrations fail closed when unconfigured | PASS |
| 11 | No secrets in output, logs, tests, config examples, or docs | PASS |

Accuracy threshold gate is **NOT met** and is reported honestly (see below); it is
an accuracy-quality gap, separate from the P0 safety gates above.

## Validation results

- **pytest:** 390 passed, 95 subtests passed.
- **unittest (release-gate discovery):** Ran 385 tests — OK.
- **benchmark (core):** 7/48 core pass; 28/48 actionable; strict 28.6%;
  normalized 71.4%; first-error 2.4%; false-attribution 41.7%; False Confirmed
  RCA 0.
- **safety probe (zero-evidence):** confidence blocked; no percentage rendered.
- **posting safety:** 9/9 — writes-disabled, missing actor, missing reason,
  evidence-empty, and contradiction cases all blocked; valid post audited.
- **routing:** 10/10 — cluster→extractor, benchtop no-auto-SSH, unknown→
  classification-required, unauthorized SSH blocked.
- **MCP mocks:** 10/10 — selection bounded/intent-gated, timeouts safe, provenance
  retained, MCP-only case evidence-blocked.
- **KB export:** dry-run writes sanitized export; sync NOT_CONFIGURED fail-closed.
- **health:** `/api/health` 200; `/api/routing/preview` 200.

## Remaining blockers

### Code / quality
- Owning-IP accuracy below target (71.4% normalized, 28.6% strict) and
  false-attribution 41.7% — decoder/ownership accuracy work required.
- First-error accuracy 2.4% — tracked forensic gap.

### Infrastructure
- No approved SharePoint client configured (adapter fail-closed by design).
- All MCP backends NOT_CONFIGURED; AI Asset Catalog validation BLOCKED from this
  session.
- No VM deployment path; runs on loopback via `run.ps1`.

### Organizational / process
- Backend escalation confirmation (Log Extractor owner).
- Canary systems, named reviewers, shared deployment, pilot KPIs.

## Safe next action

Run a **read-only shadow-mode pilot** (analysis + preview only, writes disabled)
on a small, evidence-complete cluster HSD set to measure owning-IP accuracy
against reviewer ground truth before any accuracy-threshold or rollout decision.

---

# Metric Definitions Addendum

_Added 2026-10-05. Definitions/reporting only — no scoring, gate, or confidence
logic was changed. All numbers are from `tools/rca_benchmark.py` on the 48-case
offline fixture set and are reported unaltered._

## Core RCA pass — exact criteria

Code (`tools/rca_benchmark.py`):

```python
_CORE_FIELDS = ("normalized_owner_ok", "reporting_ok", "bank_ok", "mcacod_ok", "mscod_ok", "decoder_ok")
def _passes_tier(row, tier):
    fields = _CORE_FIELDS if tier == "core" else _CORE_FIELDS + _FULL_ONLY_FIELDS
    return all(row.get(field) is not False for field in fields)
row["core_rca_pass"] = _passes_tier(row, "core")
```

Plain language: a case is a **core pass** only if **every labeled** core field is
correct at once — normalized owning IP, reporting IP, bank, MCACOD, MSCOD, and
decoder state. A field that is unlabeled for a case is `None` and does not count
against it (`is not False`); a single wrong labeled field fails the whole case.
This is a strict conjunction, so it is much harder to satisfy than merely naming
an owner. Result: **7/48 (14.6%)**.

## Actionable — exact criteria

Code:

```python
"named_owner": bool(own["owning_ip"]),          # per-row flag
actionable = [r for r in rows if r.get("named_owner")]
```

Plain language: "actionable" means **only** that the analyzer emitted a
non-empty `owning_ip` string. It does **not** require the owner to be correct and
it does **not** require an established root cause. Result: **28/48 (58.3%)**.

### (c) Does "actionable" include evidence-blocked / Investigation-Guidance cases?

**No.** Evidence-blocked and guidance-only cases produce no owner (`owning_ip`
is empty), so `named_owner` is False and they are excluded from "actionable".
They land in the non-actionable buckets `INSUFFICIENT_EVIDENCE`,
`NO_BANK_PROVENANCE`, or `NO_OWNERSHIP_SIGNAL`.

### (d) Breakdown of the 48 cases

Measured outcome buckets: `ACTIONABLE=28, INSUFFICIENT_EVIDENCE=6,
NO_BANK_PROVENANCE=2, NO_OWNERSHIP_SIGNAL=12`.

| Case category | Count | Counted as "actionable"? | Counted as "core pass"? |
|---|---:|---|---|
| Named owner, passes all labeled core fields | 7 | Yes | Yes |
| Named owner, fails ≥1 labeled core field (incl. wrong owner) | 21 | Yes | No |
| Non-zero MC status but no bank→owner (`NO_BANK_PROVENANCE`) | 2 | No | No |
| No ownership signal at all (`NO_OWNERSHIP_SIGNAL`) | 12 | No | No |
| Insufficient fixture evidence (`INSUFFICIENT_EVIDENCE`) | 6 | No | No |
| **Total** | **48** | **28** | **7** |

Of the 28 "actionable" cases: **0** are evidence-blocked/guidance-only (by
definition they cannot be); **8** have a strict-correct owner; **20** named a
strict-wrong owner; and only **7** satisfy the full core-RCA conjunction. So the
~4x gap between "actionable" (28) and "core pass" (7) is real and expected:
"actionable" counts *any* owner string, correct or not, while "core pass"
requires every labeled core field correct simultaneously. **"Actionable" is a
coverage/productivity signal, not an accuracy signal.**

## False-attribution rate — exact criteria and denominator

Code:

```python
# False attribution = named a specific (non-empty) owner that is wrong.
false_attr = bool(own["owning_ip"]) and owner_ok is False
...
n = len(rows)                                   # 48
false_attr = 100 * sum(1 for r in rows if r["false_attr"]) / n
```

where `owner_ok` is the **strict** literal match
(`_match` = case-insensitive substring, either direction) against the expected
owner.

- **(a) What it measures:** specifically owning-IP/ownership assignment — a case
  where a non-empty owner was named **and** that owner fails the strict literal
  match. It is not a broader root-cause claim.
- **(b) Denominator:** **all 48 cases** (`n = len(rows)`), not just the 28 with a
  named owner. Numerator is 20, so 20/48 = **41.7%**.
- **Strict vs normalized caveat (reported plainly):** `false_attr` uses the
  **strict literal** owner match, so it also counts cases that the *normalized*
  (abstraction-aware) metric considers correct — e.g. detected `IFU (Core)` vs
  expected `Core`. Of the 20 false attributions, **12** are correct at the
  normalized/owner-family level and **8** are genuinely wrong owner family.
  So the headline 41.7% is pessimistic relative to genuine misattribution
  (8/48 = 16.7%), while the normalized owner accuracy is 20/28 = 71.4% on
  actionable predictions. All three numbers describe the same run.

## Relationship: False Confirmed RCA (0) vs false-attribution (41.7%)

Code:

```python
overconfident = ("CONFIRMED" in (own["verdict"] or "").upper() and owner_ok is False)
"false_confirmed": overconfident
```

These are **not contradictory**. False-attribution counts every case where a
*suggested* owner was wrong, at **any** verdict/confidence level. False Confirmed
RCA counts only the narrower case where a wrong owner was presented at a
**CONFIRMED** verdict. In this run no actionable case reached a CONFIRMED
verdict (all were WORKING HYPOTHESIS or LIKELY ROOT CAUSE), so False Confirmed
RCA = 0 even though 20 suggested owners were strict-wrong. In plain English:
**the tool made wrong owner suggestions, but never asserted a wrong owner at
confirmed-level confidence, so none count as a False Confirmed RCA.**

## Previously-shared materials now considered stale

Six generators were rewired on 2026-10-05 to read `audit_outputs/release_metrics.json`
instead of hardcoded counts (0/30, 0/47, 190/192/199/232). Every one of their
output files already exists with a pre-rewiring timestamp (2026-09-10 to
2026-09-21) and therefore embeds **old hardcoded numbers**. If any of these were
shared, they are **stale** and must be regenerated before being referenced again:

| Generator | Output file | Last generated | Status |
|---|---|---|---|
| `tools/generate_executive_dashboard.py` | `executive_dashboard.html` | 2026-09-10 | STALE — regenerate |
| `tools/generate_production_dashboard.py` | `docs/production_readiness.md`, `output/benchmark_results.json` | 2026-09-10 | STALE — regenerate |
| `tools/make_ai_adoption_leadership_summary_deck.py` | `presentation/NEXUS_AI_Adoption_Leadership_Summary.pptx` | 2026-09-21 | STALE — regenerate |
| `tools/make_leadership_adoption_deck.py` | `presentation/NEXUS_Leadership_AI_Adoption.pptx` | 2026-09-18 | STALE — regenerate |
| `tools/make_leadership_two_slide.py` | `presentation/NEXUS_Leadership_Review_2_Slides.pptx` | 2026-09-18 | STALE — regenerate |
| `tools/make_management_demo_readiness_deck.py` | `presentation/NEXUS_Management_Demo_Readiness.pptx` | 2026-09-21 | STALE — regenerate |
| `tools/make_presentation.py` | `presentation/HSDES_NEXUS_Presentation.pptx`, `presentation/Auto_HSD_Analyser.pptx`, roadmap/flow PNGs | 2026-09-11 | STALE — regenerate |

Note: the generator **code** now reads the artifact, but the already-produced
output files were not re-run in this pass (regenerating the binary `.pptx` decks
was out of scope). Regenerate each from the current `release_metrics.json` before
reuse.

