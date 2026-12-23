# NEXUS MCP Routing Policy

Implemented in [`app/mcp_routing.py`](../app/mcp_routing.py) and the existing
category gates in [`app/mcp_enrich.py`](../app/mcp_enrich.py).

## Registration

MCPs are registered through configuration only. `descriptors_from_config()`
builds the registry from environment-backed `config` values. An MCP is
**available** only when it is both **configured** (URL set) and **authorized**
(token set). There are no hardcoded endpoints.

## Selection (`select_mcp`)

1. Compute the ticket intent categories from the symptom/ticket text
   (`_relevant_categories`).
2. Keep only MCPs that are available (configured + authorized).
3. Keep an MCP if its category is always-on (`general`, `specs`) or matches a
   relevant intent category (`bios`, `kernel`, `redfish`).
4. Bound the selection to `max_sources` (default 3).

Irrelevant MCPs are not called. Unavailable MCPs are skipped.

## Querying (`query_mcps`)

- Each MCP is queried with a per-source timeout (default 5s).
- A timeout or error for one MCP is captured as an error entry and never raises
  or blocks; deterministic local analysis always proceeds.
- Every result carries `source`, `provenance` (`MCP:<name>`), and
  `classification: MCP_GUIDANCE`.

## Governance invariants (must always hold)

- MCP content is **guidance**, never direct evidence.
- MCP content cannot raise RCA confidence (confidence is computed only from
  direct/corroborating machine evidence — see `app/analyzer._scoring_evidence`).
- MCP content cannot pass the Posting Gate on its own (an MCP-only case has no
  machine evidence and is evidence-blocked; posting also requires actor, reason,
  and relevant evidence).
- MCP content cannot become a validated KB record without human review
  (see `app/kb_adapter` approval gate).
- MCP content never triggers an HSDES write.

## Catalog

AI Asset Catalog validation is **BLOCKED** until reachable from an authorized
session; see `docs/MCP_CAPABILITY_MATRIX.md`. Do not enable MCPs blindly — enable
only configured, authorized, reviewed MCPs.
