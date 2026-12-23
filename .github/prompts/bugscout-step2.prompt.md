---
name: "BugScout Manual Step 2"
description: "Manual Copilot-assisted processing of prepared BugScout prompts through Intel MCP tools; writes schema-validated responses.jsonl without HSDES writes"
argument-hint: "Run folder containing triage_prompts.jsonl"
agent: "agent"
---

Execute the manual Copilot-assisted BugScout Step 2 workflow for the supplied
run folder. This is not the automated Batch Analysis path and must not be
described as unattended batch analysis.

## Safety

- This is read-only against HSDES, NGA, Axon, GENI, Specs, and Co-Design.
- Never create/update an HSD or publish a comment.
- Never use `write_batch_responses.py`, `write_single_response.py`, `_write_hsd.py`, or canned response data.
- Never invent unavailable MCP results. Use the empty value required by the schema and add a phase error.
- Process at most 5 prompt records in one invocation.
- Do not expose credentials, tokens, environment variables, or unrelated ticket content.

## Input

The run folder must contain `triage_prompts.jsonl` produced by BugScout Prepare. Read it and verify:

- 1-5 JSONL records
- unique `hsd_id`
- each record has `parsed` and `prompts`
- prompt phases are limited to `phase0_hsd`, `phase2_nga`, `phase3_verify`, `phase4_recommend`, `phase5_validate`, and `phase_acd_verify`

Stop without writing `responses.jsonl` if the input is malformed.

## Execution

Process each HSD sequentially. Execute real MCP calls for each phase:

1. `phase0_hsd`: use Co-Design HSD/HSDES MCP to retrieve the ticket and return the requested fields.
2. `phase2_nga`: use NGA/Axon MCP only when an NGA test-result UUID or unambiguous test reference exists. If unavailable, return empty fields and record `NGA_REFERENCE_UNAVAILABLE`; do not infer test details from the title.
3. `phase3_verify`: use GENI Debug Assistant and Co-Design/Specs MCP. Treat ticket comments as unverified claims. Preserve decoded register values exactly.
4. `phase_acd_verify`: use GENI Debug Assistant plus Specs/Wiki MCP. Do not claim ACD coverage without a source.
5. `phase4_recommend`: use GENI Debug Assistant. Recommendations must be tied to the observed symptom and must not claim root cause.
6. `phase5_validate`: use Co-Design MCP to compare test domain, verified mechanism, and recommended evidence. If earlier phases are unavailable, lower `recommendation_accuracy` and say why.

Phase 3 may use the Phase 0 root-cause field, but only as a human/ticket claim to verify. Phase 5 must use the actual results from Phases 2-4, not the placeholder text inside its prepared prompt.

## Output Schema

Write exactly one JSON object per input HSD to `<run-folder>/responses.jsonl`:

```json
{
  "hsd_id": "...",
  "parsed": {},
  "phase0_hsd": {
    "hsd_component": "",
    "hsd_root_cause": "",
    "hsd_fix": "",
    "hsd_actual_logs": "",
    "hsd_status": "",
    "hsd_conclusion": ""
  },
  "phase2_nga": {
    "testcase_name": "",
    "testcase_command": "",
    "testcase_parameters": "",
    "testcase_domain_focus": "",
    "nga_testline_id": "",
    "nga_testline_name": "",
    "nga_testsuite_name": "",
    "nga_testgroup_name": "",
    "nga_config": "",
    "nga_os": "",
    "nga_run_result": "",
    "nga_run_submitted_by": "",
    "nga_header_steps": "",
    "nga_test_steps": "",
    "nga_footer_steps": ""
  },
  "phase3_verify": {
    "verified_problem_statement": "",
    "verified_root_cause": "",
    "verified_fix": "",
    "architectural_element": "",
    "failure_registers": [],
    "adjacent_subsystems": []
  },
  "phase_acd_verify": {
    "acd_coverage": "covered|partial|not-covered|unknown",
    "acd_mca_bank_range": "",
    "acd_subsystem": "",
    "handbook_match": "exact|partial|none",
    "matched_pattern": "",
    "handbook_confidence": 0.0,
    "acd_verification_summary": "",
    "recommended_acd_registers": [],
    "known_workaround": ""
  },
  "phase4_recommend": {
    "tier1": [],
    "tier2": [],
    "tier3": [],
    "beyond_sme": []
  },
  "phase5_validate": {
    "how_testcase_encounters_defect": "",
    "root_cause_domain": "",
    "domain_relationship": "same-domain|adjacent|cross-domain|unknown",
    "recommendation_accuracy": "high|medium|low — explanation",
    "recommendation_rationale": "",
    "iteration_savings": ""
  },
  "phase_errors": []
}
```

Copy `parsed` unchanged from the prepared record.

## Validation Before Write

Before creating the output, verify:

- output count equals input count
- each input HSD appears exactly once
- no extra HSD IDs
- every phase key exists
- list/object/string types match the schema
- no credential-like fields (`password`, `token`, `api_key`, `authorization`, `secret`)
- no phase text contains claims not grounded in tool output or the prepared record

Create `responses.jsonl` only after all records pass validation. Also create `<run-folder>/step2_audit.json` containing:

- input/output counts
- HSD IDs
- phase success/error status
- elapsed seconds per HSD
- tool names used per phase
- response file SHA-256
- `hsdes_write_attempted: false`

At completion, report the response path, audit path, record count, elapsed time, and every phase error. Do not run Finalize automatically.
