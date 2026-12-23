# NEXUS Full Skill Integration Report (Superclass Finalization)

Historical 2026-10-26 snapshot. Its claim that routing was not wired into `analyze()`
predates later integration work; current qualification evidence is in
`NEXUS_AGENTIC_QUALIFICATION.md` and `NEXUS_PRODUCTION_GATE.md`.

Date: 2026-10-26 · Branch: nexus-tool-import · Mode: read-only implementation + validation

## 1. Source acquisition (honest access results)

| Source | URL | Access result |
|--------|-----|---------------|
| DAIV_SKILLS | github.com/intel-sandbox/DAIV_SKILLS/tree/main | **ACCESS_UNAVAILABLE** — HTTP 404 (private/auth-gated; cannot clone or enumerate) |
| Intel SkillSearch | skillsearch.intel.com | **ACCESS_UNAVAILABLE** — Azure AD sign-in wall; cannot authenticate from this environment |
| PSE Skills Submission | intel.sharepoint.com/sites/DCGPSE | **ACCESS_UNAVAILABLE** — same Intel SSO wall |
| BugScout (local) | option-d-copilot/src | **ACCESS_AVAILABLE** — inspected and bridged read-only |

No external repository contents were invented. A single access attempt was made per source;
no credential brute-forcing or repeated retry loops were performed.

## 2. What was implemented

A read-only autonomous orchestration layer, entirely behind feature flags (default OFF),
not wired into the legacy `analyze()` path:

- `app/skill_adapters.py` — uniform `SkillResult` contract, 8-value execution-status enum,
  8 evidence classes, secret scrubbing, and adapters: targeted_log_search, external_crash_parser,
  mca_specialist (native-stronger), bios_post_decoder (held), acpi/axon/cpld/security/
  manageability specialists (ACCESS_UNAVAILABLE), pythonsv_readonly (runtime-auth gated),
  handbook_guidance (DOMAIN_GUIDANCE).
- `app/capability_registry.py` — unified registry (11 capabilities) with full metadata, JSON export.
- `app/intent_router.py` — evidence-based intent detection + deterministic router with
  disabled/unavailable/unsafe filtering, per-skill failure isolation, and an RCA-eligibility
  evidence gate (only DIRECT/DERIVED/CONFIGURATION classes may merge).
- `app/config.py` — master flag `NEXUS_ENABLE_AUTONOMOUS_ROUTING` + 11 capability flags, all default OFF.

## 3. Classification of every discovered capability

See `audit_outputs/all_skill_inventory.csv`. Summary:

| Classification | Count | Examples |
|----------------|-------|----------|
| CORE_INTEGRATION | 1 | targeted_log_search |
| SPECIALIST_INTEGRATION | 1 | external_crash_parser (corroboration) |
| GUIDANCE_INTEGRATION | 1 | handbook_guidance |
| DUPLICATE_NEXUS_STRONGER | 1 | mca_specialist (native decoder) |
| PATTERN_REUSE | 4 | perceptor quality, repo-as-memory, hsd2skill, github-actions triage |
| HOLD_SECURITY_REVIEW | 2 | pythonsv_readonly, bugscout write paths |
| ACCESS_UNAVAILABLE | 7 | DAIV BIOS/ACPI/Axon, SkillSearch, PSE CPLD/security/manageability, Sift-Sense, Silicon-Handbook |

## 4. Autonomous routing

Intents are derived from the **actual evidence text and artifacts**, not the ticket title
(test `test_not_routed_by_title_only`). The router prefers deterministic local evidence,
then bounded parser/search, then guidance; it removes disabled, unavailable and unsafe
capabilities with an explicit recorded reason. See `NEXUS_AUTONOMOUS_ROUTING_TEST_RESULTS.md`
and `NEXUS_FEATURE_MATRIX_RESULTS.csv`.

## 5. Safety posture (unchanged)

HSDES writes disabled, automatic SSH disabled, posting disabled, zero-evidence→N/A,
guidance isolated from RCA confidence, partial attachments marked, enumeration failure
distinct from zero attachments, bounded retrieval (4 / 8 MB / 12 MB). Write-capable and
SSH-capable functionality (BugScout write paths, PythonSV) is inspected but isolated and
fail-closed. No imported capability can override these controls.

## 6. Why not wired into the live RCA path

Wiring adapter/router output into the live RCA decision creates a new evidence path that
must be re-qualified against the full golden-case suite under load. Within this phase the
defensible choice is: ship the registry + router + flags + isolation + tests, prove the
existing path is unchanged (flags OFF), and defer live wiring to the read-only qualification
run. `grep` confirms `app/analyzer.py` has zero references to the new modules.
