# NEXUS MCP Capability Matrix

Current environment inventory (measured via `app.mcp_enrich.source_statuses` and
`config`). All MCP backends are **NOT_CONFIGURED** in this environment — none has
both a URL and a token set. MCPs are registered through configuration (see
`config/mcp_registry.example.yaml`), not hardcoded.

| MCP | Category | Availability (now) | Auth state | Allowed operations | Data classification | Expected NEXUS use | Failure behavior |
|---|---|---|---|---|---|---|---|
| Geni HSDES | general | NOT_CONFIGURED | none | read/query | HSD-internal | HSDES ticket Q&A / cross-ref | skip; local analysis continues |
| Co-Design HSDES | general | NOT_CONFIGURED | none | read/query | HSD-internal | Co-Design agent corroboration | skip |
| Intel Specs (HAS/SOC guide) | specs | NOT_CONFIGURED | none | read/search | spec-internal | MCA/RAS/register spec validation | skip |
| Wiki KB | general | NOT_CONFIGURED | none | read/search | wiki-internal | architecture / handbook retrieval | skip |
| BIOS/S3M expert | bios | NOT_CONFIGURED | none | read/query | internal | boot/POST/S3M guidance | skip |
| Linux kernel crash | kernel | NOT_CONFIGURED | none | read/query | internal | panic/call-trace/driver decode | skip |
| Redfish/iDRAC | redfish | NOT_CONFIGURED | none | read/query | internal | out-of-band BMC SEL/power | skip |
| AxonTool MCP | general | NOT_CONFIGURED | none | read | internal | Axon SVTools signatures | skip |

## AI Asset Catalog (https://aiassetcatalog.intel.com/)

**Validation status: BLOCKED — not accessible from the current GHCP session.**
This session has no confirmed authenticated access to the catalog, so catalog
entries are not enumerated here. No asset names or capabilities are invented. When
the catalog is reachable from an authorized session, record the exact catalog
entry/reference for each relevant asset (HSDES, Specs, Wiki, Geni, Co-Design,
Axon, logs, crashdump, knowledge retrieval) and update this matrix.

## Governance (enforced in code)

- Every MCP response is tagged `MCP_GUIDANCE` with explicit provenance.
- MCP output is supporting guidance until corroborated by case-specific machine
  evidence. It never:
  - raises RCA confidence,
  - passes the Posting Gate,
  - becomes a validated KB record without human review,
  - triggers an HSDES write.
- MCP failure (error/timeout/unavailable) never blocks deterministic local
  analysis.
- An MCP-only case (no machine evidence) remains **evidence-blocked**.
