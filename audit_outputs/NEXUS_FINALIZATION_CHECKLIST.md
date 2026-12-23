# NEXUS Finalization Checklist (Phase K)

_Generated 2026-10-22. Branch `nexus-tool-import`, baseline commit `bd4842b`
(uncommitted P0 work in tree). PASS requires executable/inspectable evidence, not
documentation alone. HSDES writes DISABLED throughout._

Legend — BLOCKS: SHADOW_PILOT / PRODUCTION / WRITE_ENABLE / NONE.

| # | Item | Status | Evidence | Acceptance criteria | Blocks |
|---|---|---|---|---|---|
| 1 | Source Control | NEEDS_REVIEW | `git status` 215 tracked + 629 untracked; P0 = 20 new files + 6 entangled edits | Clean P0-only commit isolatable | PRODUCTION |
| 2 | Test Health | PASS | `pytest` 390 passed +95 subtests; `unittest` 385 OK | All tests green | NONE |
| 3 | Evidence Integrity | PASS | `tests/test_evidence_isolation.py`, `test_zero_evidence_confidence.py` (85 safety tests pass) | Ticket/machine/claim/history separated | NONE |
| 4 | Confidence Safety | PASS | `_presentation_evidence_blocked`/`_relevant_evidence_present`; zero-evidence probe → N/A, no % | No numeric confidence with zero evidence | NONE |
| 5 | Decoder Accuracy | NEEDS_REVIEW | Ledger: MCACOD 1 decode mismatch (literal format); banks 2/2 | MCACOD/MSCOD/bank decode correct | PRODUCTION |
| 6 | Owner Accuracy | FAIL | Benchmark normalized 71.4% / strict 28.6%; 7 WRONG_OWNER_FAMILY (1 normalizer defect + 6 label questions) | ≥85% owning-IP accuracy | PRODUCTION |
| 7 | First-Error Accuracy | FAIL (evidence-limited) | 2.4%; 44/47 have no captured first-error → NEXUS emits N/A (correct) | ≥90% on evidence-complete cases | PRODUCTION |
| 8 | KB Integrity | PASS | `tests/test_historical_guidance_isolation.py`, `test_kb_adapter.py` | KB history is guidance only; no RCA/confidence | NONE |
| 9 | MCP Safety | PASS | `tests/test_mcp_routing.py` (10); all MCPs IMPLEMENTED_NOT_CONFIGURED, fail closed | MCP guidance only; fail closed | NONE |
| 10 | Log Extractor Reliability | PASS | `tests/test_log_extractor_resilience.py` (7); bounded retry + alt-window preview | Retry retryable-only; record attempts | NONE |
| 11 | Cluster Routing | PASS | `tests/test_system_routing.py` (10); `/api/routing/preview` | Cluster→extractor, no auto SSH | NONE |
| 12 | Benchtop Routing | PASS | Same suite; benchtop no-auto-collection; unknown→classification | No auto SSH; explicit manual+authorized | NONE |
| 13 | Batch Analysis | PASS | `tests/test_batch_analysis.py`; `api_batch_analyze` dry_run=True | Preview/read-only; never posts | NONE |
| 14 | UI | PASS | `/api/health` 200; `/api/routing/preview` 200 (last session) | App serves; endpoints respond | NONE |
| 15 | SharePoint | IMPLEMENTED_NOT_CONFIGURED | `ApprovedSharePointSyncAdapter.status()` = NOT_CONFIGURED; `test_kb_adapter.py` | Fail closed; sanitized dry-run export only | PRODUCTION |
| 16 | HSDES Posting | PASS | `tests/test_posting_safety.py` (9); writes disabled; actor+reason+evidence+audit required | No auto-post; all preconditions enforced | WRITE_ENABLE |
| 17 | Auditability | PASS | `app/post_audit.py` durable jsonl; report_hash; no secrets | Every post attempt audited | NONE |
| 18 | Security / Secrets | PASS | SECRET_SCAN = CLEAN (matches were var names / getenv / session params) | No literal secrets in repo/output | NONE |
| 19 | Deployment | NOT_IMPLEMENTED | Loopback uvicorn via `run.ps1`; no VM path | Controlled shared deployment | PRODUCTION |
| 20 | Shadow Pilot | NEEDS_REVIEW | `audit_outputs/shadow_pilot_plan.md` prepared | Executable read-only plan + ground truth | NONE |
| 21 | Organizational Sign-Off | BLOCKED | Reviewers, canaries, KPIs, Log-Extractor owner pending | Named approvals | PRODUCTION |
| 22 | Rollback / Kill Switch | NEEDS_REVIEW | Writes default off; `HSDES_WRITE_ENABLED`/`AUTOHSD_ALLOW_SSH_COLLECTION` env gates act as kill switches | Documented, tested disable path | PRODUCTION |

## Summary

- **Shadow-pilot blockers:** none at the safety level — items 1–18 either PASS or
  are NEEDS_REVIEW without blocking shadow pilot. Owner/first-error accuracy are
  FAIL for **production** but do not block a **read-only shadow pilot** (whose
  purpose is to measure them).
- **Production blockers:** owner accuracy (6), first-error (7), decoder review (5),
  deployment (19), SharePoint (15), org sign-off (21), source-control isolation (1).
- **Write-enable blockers:** HSDES posting gate (16) + org sign-off — remain closed.

**Finalization verdict: READY_FOR_SHADOW_PILOT** (read-only), **NOT production-ready.**

## Metric reconciliation attempt — 2026-10-23

A request to compute pilot accuracy metrics (owner-family, exact-owner, mechanism,
first-failure, verdict, RCA-blocked, provenance, next-step) was received. It was
**not performed**: `audit_outputs/shadow_pilot_review_template.csv` has **0 of 15**
rows with completed independent review (`review_completed = REVIEW_PENDING`, every
`reviewer_*` field `REVIEW_PENDING`). Per the standing rule, metrics are never
computed from `REVIEW_PENDING` rows and NEXUS output is never used as its own
ground truth. All accuracy metrics therefore remain **N/A (denominator = 0)**.

- Independently reviewed comparable cases: **0**.
- Reviewer-accepted: 0 · Reviewer-rejected: 0.
- False Confirmed RCA (objective, pilot): **0** (all completed cases were
  WORKING HYPOTHESIS / EVIDENCE_REQUIRED; none CONFIRMED).
- No accuracy defects were added to `shadow_pilot_defects.csv` (none can be proven
  without review).

**Verdict unchanged: NOT production-ready; independent review still pending.**
