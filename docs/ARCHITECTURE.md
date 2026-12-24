# NEXUS Architecture

HSDES NEXUS is a deterministic root-cause analysis pipeline. It uses optional
evidence-enrichment services when configured; it is not a runtime multi-agent
swarm.

## System Pipeline

```mermaid
flowchart TD
    UI["HSDES NEXUS UI"] --> API["app/main.py API"]
    API --> A["app/analyzer.py\nPrimary RCA orchestrator"]
    API --> R["tools/evidence_reviewer.py\nIndependent read-only review"]
    API --> B["tools/bulk_query_analysis.py\nBulk analysis"]
    A --> HSD["HSDES ticket, comments, attachments"]
    A --> LOG["Log and boot-flow analysis"]
    A --> TRIAGE["MCA, BIOS, POST triage"]
    A --> COMMENT["Comment-thread analysis"]
    A --> INJECT["Injection and cross-run correlation"]
    A --> KB["Knowledge-base recall"]
    A --> AXON["Optional Axon evidence"]
    A --> MCP["Optional MCP enrichment"]
    TRIAGE --> DEC["Product bank maps and decoder databases"]
    INJECT --> RULES["Injection and falsification registries"]
    A --> REPORT["Markdown RCA report"]
    REPORT --> HTML["Structured HTML report"]
    REPORT --> DRAFT["Executive or nine-heading HSD draft"]
    REPORT --> R
```

## Agents and Components

| Agent / component | Responsibility | Writes to HSDES? |
|---|---|---|
| `app/analyzer.py` | Collects evidence and generates the RCA report. | Never directly. |
| `tools/evidence_reviewer.py` | Independently audits completed Markdown reports. | Never. |
| `tools/bulk_query_analysis.py` | Runs saved-query analysis and review-queue generation. | Never. |
| `app/node_triage.py` | Collects node evidence and invokes the controlled ticket-update workflow when explicitly requested. | Only through the shared guarded writer. |
| `app/hsdes_client.py` | HSDES REST reader and explicit comment-post client. | Yes, only when called by an authorized update workflow. |
| `app/mcp_enrich.py` | Optional read-only external evidence enrichment. | Never. |
| `agents/bugscout.agent.md` | Optional interactive debugging workflow definition. | No autonomous write behavior. |

## Skills and Reasoning Layers

```mermaid
flowchart LR
    INPUT["HSD, logs, CSV, Axon"] --> DECODE["Decode evidence"]
    DECODE --> REASON["Reason over evidence"]
    REASON --> VALIDATE["Challenge conclusion"]
    VALIDATE --> OUTPUT["Report, HSD draft, review"]
    DECODE --> MCA["MCA bank and MCi_STATUS"]
    DECODE --> BIOS["EWL, RC-Fatal, MCHECK, POST"]
    DECODE --> BOOT["Boot-flow classification"]
    DECODE --> COMMENTS["Comment timeline"]
    REASON --> OWN["Ownership evidence ladder"]
    REASON --> INJECTION["Injection awareness"]
    REASON --> CROSSRUN["Cross-run correlation"]
    REASON --> HISTORY["Historical KB recall"]
    VALIDATE --> CONTRADICTION["Contradiction detector"]
    VALIDATE --> FALSIFICATION["Falsification test"]
    VALIDATE --> REVIEW["Independent evidence reviewer"]
    VALIDATE --> GATE["Posting validation gate"]
```

| Reasoning capability | Primary implementation |
|---|---|
| HSDES ingestion | `app/hsdes_client.py` |
| CSV saved-query parsing | `app/hsdes_csv.py` |
| MCA, BIOS, POST decode | `app/log_triage.py`, `app/decoders/` |
| Bank-to-IP ownership | `bank_mapping_gnr.json`, `bank_mapping_srf.json`, `bank_mapping_cwf.json` |
| Injection / recovery / cross-run reasoning | `app/error_injection.py`, `injection_frameworks.json` |
| Falsification testing | `app/falsification.py`, `falsification_rules.json` |
| Independent review | `tools/evidence_reviewer.py` |
| HSD draft and post gate | `build_hsd_comment`, `update_hsd_report`, `_post_gate` |

## MCP Enrichment

```mermaid
flowchart TD
    A["NEXUS analyzer"] --> ENABLED{"MCP enrichment configured?"}
    ENABLED -- No --> LOCAL["Local ticket, logs, decoders, KB"]
    ENABLED -- Yes --> M["app/mcp_enrich.py"]
    M --> GENI["Geni HSDES / Axon sources"]
    M --> CODESIGN["Co-Design HSDES and wiki sources"]
    M --> SPECS["Intel Specs MCP\nEDS-R, RAS, BWG"]
    GENI --> MERGE["Source-labeled evidence"]
    CODESIGN --> MERGE
    SPECS --> MERGE
    MERGE --> A
```

MCP enrichment is disabled unless its environment configuration is supplied.
Enabling Intel Specs MCP is the identified path for resolving the seven
`UNVERIFIED` decoder-provenance entries that currently cap confidence at 60%.

## Trust Boundary

```mermaid
flowchart LR
    A["1. Analyzer\ncreates evidence-backed report"] --> B["2. Falsification\nasks what disproves it"]
    B --> C["3. Contradiction detector\nfinds internal conflicts"]
    C --> D["4. Posting gate\nholds weak conclusions"]
    D --> E["5. Independent reviewer\nreassesses report evidence"]
```

The independent reviewer reads completed report text only. It does not import
analyzer scoring logic and may disagree with the analyzer's confidence.

## Data Flow Safety

- `app/analyzer.py` never writes to HSDES. It produces analysis results and
  report content only.
- `tools/evidence_reviewer.py` never writes to HSDES or the workspace and never
  imports `app.analyzer`.
- `tools/bulk_query_analysis.py` is structurally read-only. It cannot post to
  HSDES, including when `HSDES_WRITE_ENABLED=true`.
- `app/node_triage.py` can request an HSD update only through
  `update_hsd_report`, after an explicit `post` request and the shared write
  controls.
- The shared writer is `app.analyzer.update_hsd_report`, which is also reachable
  through the explicit `/api/hsd/update` UI/API post action. A write requires
  `HSDES_WRITE_ENABLED=true`; `_post_gate` must allow the report unless the user
  explicitly supplies `force`. This means `node_triage.py` is not the sole
  technical write path in the current implementation. Both paths require an
  explicit user action; there is no automatic ticket posting.