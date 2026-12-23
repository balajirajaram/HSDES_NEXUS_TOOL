# NEXUS Agent-Quality Review (Phase 10A-F)

_Generated 2026-10-26. Review only — no code changed, no instructions deleted.
Grounded in observed behavior across Phases 1–10 and local source inspection._

## Scaffolding comparison (vs the local Perceptor-style `loop_*` harness)

The local `option-d-copilot/src/loop_{orchestrator,planner,generator,evaluator}.py`
implements a plan→generate→evaluate agent loop. NEXUS has **no equivalent
self-evaluation loop** — it is a single deterministic pipeline. That is largely a
strength (auditable, bounded), but it means NEXUS has no built-in mechanism to
detect its own drift; regression is caught only by the offline suite.

## Findings

| Area | Finding | Severity |
|---|---|---|
| Instruction/logic growth | `app/analyzer.py` is a very large central module (RCA, ownership, confidence, report, posting gate, canonical resolver all co-located). Hard to review; every change touches a hot file. | MEDIUM |
| Duplicate safety rules | Evidence-isolation / zero-evidence rules are asserted in several places (`_relevant_evidence_present`, `_presentation_evidence_blocked`, posting gate). Consistent today, but duplicated intent → drift risk. | LOW-MED |
| Conflicting rules | None observed — safety invariants are consistent and test-locked. | NONE |
| Unused instructions | Not materially — the Punit-ordering comment is now redundant after the Phase 9 word-boundary fix (cosmetic only). | LOW |
| Test coverage | Strong: 418 pytest + 95 subtests, 413 unittest, dedicated safety suites. | GOOD |
| Approval hooks | Posting hard-gated (actor+reason+evidence+audit); writes/SSH env-gated. Solid. | GOOD |
| Memory design | Layered `/memories` + per-HSD checkpointing (`trusted_hsd_progress.csv`) + append-only. Good; survived a crash/kill. | GOOD |
| Repeated lookups | **Real weakness.** `get_article` is re-issued per HSD with no caching; sustained runs triggered HSDES auth-throttling (Phases 8/10). No backoff/Retry-After handling. | HIGH |
| Token/context consumption | The monolithic `analyze()` decodes the full combined log (289K lines seen) — CPU-bound; defeated a soft async timeout (D2). | HIGH |
| Tool-routing complexity | All domain decoders (Memory/RAS/UPI/CXL/firmware) live in the central analyzer; no specialist delegation. | MEDIUM |
| Failure recovery | Good at the orchestration layer (checkpointing, partial-attachment marking, enumeration-failure state) but **weak at the decode layer** (no hard bound). | MIXED |

## Highest-leverage, lowest-risk improvements (no implementation here)

1. **Bounded, cached retrieval + explicit throttle handling** — eliminate repeated
   `get_article` hits and handle `429/Retry-After`. Directly addresses the dominant
   operational failure (auth throttling) seen in Phases 8/10.
2. **Hard process-level decode bound** — the Phase 10 driver already demonstrates
   the pattern (subprocess + hard wall-clock kill); the production decode should get
   the same so one pathological log can't stall analysis (D2).
3. **Targeted log search before full-scan decode** — reuse BugScout's already-local
   `cache_log_search` indexer/searcher to find MCA/first-error regions instead of
   scanning the whole log, behind the existing retrieval/ingestion bounds.

None require deleting instructions or weakening any safety gate.
