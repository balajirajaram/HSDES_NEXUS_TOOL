# NEXUS P0 Remediation — Post-Fix Results

Branch `nexus-tool-import` · baseline commit `bd4842b2e45a329c2460b3d56d966d670954aee3`.
HSDES writes remained **disabled** throughout. No production write, no automatic
SSH, no credential/token output.

## 1. Files changed

### New modules / code
- `app/post_audit.py` — durable, append-only post-audit log (no secrets).
- `app/system_routing.py` — Cluster vs Benchtop routing decision + dry-run preview.
- `app/kb_adapter.py` — KB storage-adapter boundary + fail-closed SharePoint sync.
- `app/mcp_routing.py` — config-driven MCP selection/query with provenance.
- `tools/release_metrics.py` — single machine-generated metrics artifact + loader.

### Modified code
- `app/analyzer.py` — zero-evidence invariant (`_relevant_evidence_present`,
  `_has_decoded_machine_evidence`, strict `_presentation_evidence_blocked`);
  historical KB excluded from confidence numerator (`_scoring_evidence`,
  provenance tiers); hardened `update_hsd_report` (actor/reason/evidence/audit,
  force restrictions); Benchtop routing gate; canonical `resolve_canonical_rca`
  (benchmark/report parity); suppressed ceiling-% leak when evidence-blocked.
- `app/config.py` — Log Extractor retry knobs; SharePoint KB config (all off).
- `app/cluster_log_extractor.py` — bounded retry + alternative-window preview.
- `app/main.py` — `_actor()`, `HsdUpdateRequest.reason`, actor/reason threaded to
  posting, batch forced preview-only, `/api/routing/preview` endpoint.
- Dashboards/decks: `tools/generate_executive_dashboard.py`,
  `tools/make_ai_adoption_leadership_summary_deck.py`,
  `tools/make_leadership_adoption_deck.py`, `tools/make_leadership_two_slide.py`,
  `tools/make_management_demo_readiness_deck.py`, `tools/make_presentation.py`,
  `docs/AI_ADOPTION_LEADERSHIP_SUMMARY.md` — consume the metrics artifact; stale
  counts (0/30, 0/47, 190/192/199/232) removed or marked.
- `tests/test_autohsd_integration.py` — write-enabled post test updated to the
  hardened contract (actor + reason + evidence + audit event).

### New docs / schema / config
- `schemas/nexus_kb_record.schema.json`
- `config/mcp_registry.example.yaml` (env names only; no secrets)
- `docs/SHAREPOINT_KB_ARCHITECTURE.md`, `docs/KB_DATA_CLASSIFICATION.md`
- `docs/MCP_CAPABILITY_MATRIX.md`, `docs/MCP_ROUTING_POLICY.md`
- `audit_outputs/p0_baseline.md`, `audit_outputs/release_metrics.json`

## 2. Tests added

| File | Tests | Covers |
|---|---:|---|
| `tests/test_zero_evidence_confidence.py` | 10 | P1 zero-evidence invariant |
| `tests/test_historical_guidance_isolation.py` | 5 | P2 historical KB not confidence |
| `tests/test_posting_safety.py` | 9 | P3 posting hardening + audit |
| `tests/test_system_routing.py` | 10 | P4 Cluster/Benchtop routing |
| `tests/test_log_extractor_resilience.py` | 7 | P5 bounded retry + alt window |
| `tests/test_canonical_rca_parity.py` | 5 | P6 benchmark/report parity |
| `tests/test_saved_query_e2e.py` | 3 | P7 saved-query end-to-end |
| `tests/test_release_metrics.py` | 4 | P8 metrics artifact + dashboard |
| `tests/test_kb_adapter.py` | 15 | P9 KB boundary / fail-closed |
| `tests/test_mcp_routing.py` | 10 | P10 MCP routing mocks |

## 3. Exact commands run

```
python -m pytest tests/ -q --no-header -p no:cacheprovider
python -m unittest discover -s tests -p "test_*.py"
python -m tools.rca_benchmark --dir golden_cases --no-attachments --gate-tier core
python -m tools.release_metrics
# direct zero-evidence confidence probe (inline script)
# KB export dry-run (inline script)
# GET /api/health ; POST /api/routing/preview
```

## 4. Exact outputs / results

- **pytest:** `390 passed, 95 subtests passed`
- **unittest:** `Ran 385 tests … OK`
- **benchmark (core gate):** Core RCA pass 7/48; actionable 28/48; strict 28.6%;
  normalized 71.4%; first-error 2.4%; false-attribution 41.7%; **False Confirmed
  RCA = 0**; exit code 1 (core gate not met — accuracy below target, reported
  honestly).
- **zero-evidence probe:** `evidence_blocked=True, confidence_section_empty=True,
  has_percent=False`.
- **KB export dry-run:** `published=False, adapter_state=NOT_CONFIGURED,
  approved=1` (sanitized local export only).
- **health:** `GET /api/health` → 200; `POST /api/routing/preview` → 200.

## 5. Benchmark before vs after

| Metric | Before (baseline) | After |
|---|---|---|
| Core RCA pass | 7/48 | 7/48 |
| Actionable owner preds | 28/48 | 28/48 |
| Owning-IP strict | 28.6% | 28.6% |
| Owning-IP normalized | 71.4% | 71.4% |
| False-attribution rate | 41.7% | 41.7% |
| False Confirmed RCA | 0 | 0 |

The canonical-model refactor (P6) did not shift any benchmark value — parity was
preserved deliberately. Accuracy remains below the production threshold and is
reported unaltered; no thresholds, labels, normalization, fixtures, expected
owners, or denominators were changed to make metrics pass.

## 6. Remaining failures

- No test failures. Benchmark exits non-zero only because owning-IP accuracy is
  below the production target — this is a tracked accuracy gap, not a regression.

## 7. Remaining human/process blockers

- Owning-IP accuracy (71.4% normalized / 28.6% strict) and false-attribution
  (41.7%) are below production thresholds; decoder/ownership accuracy work is
  required before full rollout.
- Backend escalation confirmation (Log Extractor owner) — process item.
- Canary systems, named reviewers, shared deployment, pilot KPIs — organizational.

## 8. SharePoint adapter status

**NOT_CONFIGURED (fail-closed).** No approved authenticated client is configured;
sync uploads nothing and produces only a sanitized local export. Architecture,
schema, and data-classification docs are in place.

## 9. MCP status

All MCP backends **NOT_CONFIGURED** in this environment. Routing selects only
configured + authorized MCPs; output is `MCP_GUIDANCE` with provenance and never
raises confidence, passes the Posting Gate, or triggers writes. **AI Asset
Catalog validation: BLOCKED** (not accessible from this session; no assets
invented).

## 10. Production verdict

**CONDITIONAL** — all P0 safety gates (zero-evidence confidence, historical-guidance
isolation, posting hardening, routing separation, canonical parity, saved-query
coverage, fail-closed SharePoint/MCP, no secrets) are implemented and green, and
HSDES writes remain disabled. A controlled pilot is gated on closing the
owning-IP accuracy / false-attribution gap and the organizational sign-offs.
