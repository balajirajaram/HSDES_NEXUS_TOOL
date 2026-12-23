# NEXUS Skill-Reuse Recommendation (Phase 10A-I)

_Generated 2026-10-26. Architecture/reuse decision only — no production code
changed, no skills installed, no repositories copied, no HSDES calls, no trusted
corpus / threshold / ownership changes. Grounded in local source (`option-d-copilot`,
`app/bugscout_bridge.py`) and the Phase 1–10 record. External `intel-sandbox` /
marketplace repos were **not accessible** from this environment → `UNKNOWN`._

## Key fact

BugScout is **already present locally** (`option-d-copilot/src`) and already bridged
read-only (`app/bugscout_bridge.py`: crashdump, handbook-rag, cached log-search,
live-debug). So the decision is not "integrate BugScout" — it is "use more of what
is already local, safely," while keeping its **write paths** (`_write_hsd.py`,
`write_*_response*.py`) out of NEXUS entirely.

## Priorities

### P0 — correctness / safety
- **Keep BugScout write paths out of the read-only analysis path.**
  - NEXUS limitation: none (not wired) — this is a *guardrail to preserve*.
  - What to reuse: nothing from `_write_hsd.py` / `write_*`.
  - What NOT to reuse: any mutation/HSD-write function.
  - Benefit: preserves the zero-write invariant.
  - Risk if ignored: HIGH (uncontrolled HSD writes).
  - Regression test: assert the analysis path never imports/calls BugScout write functions.
  - Proof before adoption: n/a (do-not-adopt).

### P1 — evidence / RCA quality
- **Targeted cached log search before full-scan decode** (reuse local
  `cache_log_search` indexer/searcher).
  - NEXUS limitation: `analyze()` full-scans the combined log (289K lines →
    CPU stall D2, Phase 4/10).
  - Reuse: the indexer/searcher to locate MCA / first-error / bank regions, then
    decode only the targeted window.
  - Do NOT reuse: anything that bypasses the 12 MB total / 8 MB per-file ingestion
    bounds or the partial-attachment marking.
  - Benefit: bounds decode cost without dropping evidence (expected to remove the
    stall) — **magnitude unverified; no measured savings claimed**.
  - Risk: MEDIUM (targeting could miss evidence) → must preserve `RCA_BLOCKED`
    and `PARTIAL_ATTACHMENT` semantics.
  - Regression test: on golden cases, targeted-search decode must yield the **same**
    owner/bank/MCACOD and the **same** False-Confirmed-RCA=0; partial/blocked
    behavior unchanged.
  - Proof before adoption: benchmark Core/normalized/strict and False Confirmed RCA
    identical before/after on all 48 golden cases.

- **Hard process-level decode bound** (D2).
  - NEXUS limitation: soft async timeout is defeated by a GIL-bound decode.
  - Reuse: the Phase 10 subprocess hard-kill pattern (already proven in
    `tools/run_phase10_recovery.py`).
  - Benefit: one pathological log can no longer stall analysis.
  - Risk: LOW. Regression: a synthetic oversized log must produce TIMEOUT/partial,
    never NO_EVIDENCE.

### P2 — efficiency / usability
- **Bounded cached retrieval + explicit throttle (429/Retry-After) handling.**
  - NEXUS limitation: repeated `get_article` → HSDES auth-throttling (Phases 8/10).
  - Reuse: a small request cache + backoff pattern (BugScout log-cache shows the
    caching approach).
  - Benefit: fewer backend hits; avoids the throttling that blocked Phase 10.
  - Risk: LOW (read-only cache). Regression: cache must never serve stale evidence
    across runs without invalidation; no write side effects.

- **Handbook-RAG as an explicit GUIDANCE-ONLY layer.**
  - NEXUS limitation: `handbook_rag` is available but not surfaced as guidance in the
    RCA report.
  - Reuse: handbook retrieval **as guidance**, isolated exactly like KB/MCP (never
    evidence, never raises confidence).
  - Risk: MEDIUM (trust) → must pass the same isolation tests as KB/MCP.

### P3 — optional capability
- **Specialist-skill delegation architecture** (study only): NEXUS orchestrator →
  Memory/RAS/UPI/CXL/firmware/security/manageability specialists. Study the local
  `loop_*` harness and CPLD/Sift patterns (external, UNKNOWN). No implementation.
- **GH Actions log triage / codesign coverage skills:** `NOT_RELEVANT` to HSD RCA.

## REUSE / ADAPT / HOLD summary

| Action | Items |
|---|---|
| REUSE (already local, read-only) | BugScout crashdump router (already bridged) |
| ADAPT (behind existing bounds + isolation tests) | cached log-search targeting; handbook-RAG as guidance-only; cached retrieval + throttle handling |
| STUDY_PATTERN_ONLY | Perceptor `loop_*` harness; Silicon Handbook; CPLD; Vet-skill vetting checklist |
| NEXUS_ALREADY_STRONGER | hsd-triage/routing; live-debug playbook; repo-as-memory |
| HOLD_SECURITY_REVIEW | BugScout write paths (`_write_hsd`, `write_*`) — never auto-wire |
| NOT_RELEVANT / UNKNOWN | GH-Actions triage, codesign skills / Sift-Sense, external sandbox repos |

## EXACT NEXT NEXUS ACTION (one)

**Adopt BugScout's already-local `cache_log_search` indexer/searcher to target
MCA / first-error regions in large logs before full-scan decode** — implemented
behind the existing 8 MB/12 MB ingestion bounds and partial/blocked semantics,
regression-first, with the hard proof that all 48 golden cases produce identical
owner/bank/MCACOD and False Confirmed RCA = 0. This is the single highest-value,
lowest-risk step: it reuses a capability already in the repo, directly attacks the
decode-stall that blocked real cases, and cannot weaken any safety gate.

_No code changed in this phase._
