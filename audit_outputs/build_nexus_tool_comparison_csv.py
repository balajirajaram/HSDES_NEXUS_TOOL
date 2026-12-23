"""Reproducibly generate the Phoenix/Option-D/NEXUS comparison CSV."""
import csv
from pathlib import Path

rows = [
("HSD retrieval","Phoenix deck lists telemetry/NGA/iConsole; source unavailable","Option-D prompt/manual; no confirmed retrieval runtime","NEXUS HSDES REST read path; auth/cache/retry not release-qualified","NEXUS_STRONGER","Local source inspected; Phoenix deck claim only","Keep bounded read-only HSD client"),
("Saved queries","No explicit contract in deck","Manual input CSV workflow","NEXUS saved-query client and preview resolver","NEXUS_STRONGER","Local client and tests","Keep query read-only and throttle-safe"),
("EQL","No explicit claim","No EQL workflow verified","NEXUS EQL attachments and read-only query helper","NEXUS_STRONGER","Local code and mock tests","Keep SELECT-only server guard"),
("CSV inputs","NGA/test metadata source claimed","parse_and_triage prepare uses CSV","NEXUS CSV parser plus bulk preview","EQUIVALENT","Both local interfaces inspected","Reuse NEXUS parser for bulk job"),
("Plain HSD list","Not stated","Prompt/manual workflow","NEXUS list input preview and job","NEXUS_STRONGER","Local tests","Keep dedup and malformed-ID report"),
("Attachments","Telemetry/BMC/NGA collection claimed","Local files/manual artifacts","NEXUS bounded attachments 4 concurrency / 8MB / 12MB","NEXUS_STRONGER","NEXUS code and tests","Retain bounds; qualify cache partiality"),
("Large logs","TB/day screening claimed","BugScout cached local index/search","NEXUS full log analyzer and in-memory targeted search","OTHER_TOOL_STRONGER","Phoenix metric is unverified; local indexer inspected","Reuse read-only index locators; no index writes by default"),
("Crash parsing","LogIQ crash integration is roadmap","BugScout crashdump_router local pure parser","NEXUS structural wrapper and native decoders","COMPLEMENTARY","Local parser tested; Phoenix roadmap only","Reuse parser in allowlisted worker"),
("MCA decoding","Hard Hang register decode claim","Prompt analyses and crash structural parser","NEXUS deterministic MCA decoder tables and tests","NEXUS_STRONGER","Local tables/tests; Phoenix field outputs absent","Keep native decoder authoritative"),
("Bank identification","Generic register decode claim","No full bank contract verified","NEXUS bank maps; Golden denominator only 2","UNKNOWN","Insufficient comparative denominator","Expand fixtures before broad claim"),
("MCACOD","No field-level output contract","No deterministic output contract verified","NEXUS parser emits MCACOD; labeled Golden denominator 2","UNKNOWN","Insufficient denominator","Use validated decoder fixtures"),
("MSCOD","No field-level output contract","No deterministic output contract verified","NEXUS parser emits MSCOD; labeled Golden denominator 1","UNKNOWN","Insufficient denominator","Use validated decoder fixtures"),
("Reporting IP","Root cause/advisor narrative","Prompt-generated team guidance","NEXUS canonical RCA reporting IP and provenance","COMPLEMENTARY","NEXUS source and benchmark","Address false attribution before canary"),
("Owner mapping","Failure labeling claim","Manual prompt recommendation","NEXUS owner groups and evidence ladder; 75% normalized accuracy","NEXUS_STRONGER","Golden benchmark","Never use assignee as RCA owner"),
("First-error detection","Same-host/fleet cascade cause-effect claims","Manual chronology prompts","NEXUS IERR/MCA chronology; 2.4% benchmark accuracy","OTHER_TOOL_STRONGER","Phoenix claim unverified; NEXUS measured result","Improve only with fixtures and source locators"),
("Similar-HSD search","DKA vector match claim","Manual prior-ticket references","NEXUS local KB/similar and optional MCP","COMPLEMENTARY","Phoenix vector implementation unavailable","Keep historical guidance isolated"),
("Knowledge retrieval","DKA plus GENI summary","Handbook and prompt knowledge","NEXUS SQLite KB and optional sources","COMPLEMENTARY","Local code; external gateway unconfigured","Separate current evidence from history"),
("RAG","Known issue vector lookup","HandbookRAG local","NEXUS handbook adapter/KB","OTHER_TOOL_STRONGER","Option-D implementation inspectable; router does not select handbook","Reuse as DOMAIN_GUIDANCE only"),
("MCP usage","GENI/CoDesign cited","Prompt tools configured by user environment","NEXUS GENI/CoDesign/Specs adapters optional; app gateways unconfigured","COMPLEMENTARY","Configuration snapshot","Do not claim integration absent URLs/auth"),
("Skills","Deterministic skills claimed","Local BugScout scripts and prompt skills","NEXUS 11-capability registry, some no-op/unavailable entries","COMPLEMENTARY","Local registry/source inspection","Registry entry is not successful capability"),
("Spec retrieval","GENI architecture recommendations","Handbook/spec references in prompts","NEXUS spec corpus and optional specs MCP","COMPLEMENTARY","Local documents/config; gateway unconfigured","Guidance only"),
("PythonSV","iConsole live platform values","BugScout NUC bridge can execute commands","NEXUS runtime auth false and no automatic route","OTHER_TOOL_STRONGER","Local bridge includes live capability; unsafe to reuse as-is","Require separately authorized read-only sandbox"),
("Axon","Axon decode claimed; MCP roadmap","NEXUS/Option-D local Axon paths","NEXUS metadata/log adapter; gateway optional","COMPLEMENTARY","Local partial implementation","Reuse parse-only recorded artifacts"),
("BIOS POST","iConsole live BIOS/CPLD code claim","Local POST decoder data","NEXUS native POST/MRC decode; DAIV unavailable","EQUIVALENT","Local NEXUS fixtures; Phoenix source unavailable","Use NEXUS decoder"),
("Firmware/CPLD","iConsole firmware metadata","Handbook/debug prompt advice","NEXUS specialist slots, no end-to-end CPLD qualification","COMPLEMENTARY","Partial local evidence","Do not implement speculative specialist"),
("UPI/coherency","Hard Hang and fleet debug scope","Local fabric/UPI guidance","NEXUS UPI/TOR and fabric decoding","COMPLEMENTARY","Local tests; Phoenix code unavailable","Reuse NEXUS deterministic evidence"),
("CXL/PCIe","No explicit CXL scope in supplied slides","Some PCIe prompt content","NEXUS intent signature, no qualified specialist","NOT_COMPARABLE","No executable Phoenix CXL implementation or dedicated NEXUS specialist","No speculative work"),
("Memory/MRC","General telemetry/register sources","Memory and BIOS prompt guidance","NEXUS MCA/MRC/POST decode","COMPLEMENTARY","Partial platform fixtures","Extend only from reviewed gap evidence"),
("RAS","Hard Hang triage and register decode claims","MCA/RAS prompt guidance","NEXUS deterministic RAS/MCA evidence gates","COMPLEMENTARY","NEXUS tests; Phoenix no field-level contract","Keep source evidence first"),
("Security/TDX","Not stated","No complete security specialist verified","NEXUS intent regex/stub only","NOT_COMPARABLE","No source proof on either side","Leave specialist disabled"),
("Manageability/BMC","BMC journal and out-of-band logs as inputs","Local BMC log handling via prompts","NEXUS BMC artifacts; Redfish gateway unconfigured","COMPLEMENTARY","Partial local path","Do not enable live collection"),
("Next-debug guidance","GENI recommendations roadmap","Handbook and command-library guidance","NEXUS missing evidence and next-action report; handbook intent gap","OTHER_TOOL_STRONGER","Phoenix recommendation is roadmap; BugScout guidance is local","Reuse HandbookRAG with provenance and isolation"),
("Batch analysis","67K/year AutoHSD/AutoMerge deck claim","Manual prompt prepare/finalize","NEXUS batch analyze API","NEXUS_STRONGER","Option-D README describes manual response path","Keep read-only NEXUS batch; no ticket creation"),
("Bulk learning","Recurrence corpus is roadmap","Manual responses/knowledge artifacts","NEXUS bulk manager/checkpoint and namespace work","NEXUS_STRONGER","NEXUS offline tests; no live sweep","Fix source and qualification defects first"),
("Checkpoint/resume","Pipeline reliability implied, no contract","Persisted session outputs; manual resume","NEXUS per-HSD checkpoint/resume manager","NEXUS_STRONGER","Local tests","Retain content-hash invalidation"),
("Autonomous routing","AutoTriage/AI Advisors on bugs; Hard Hang playbook","User/prompt-directed workflow","NEXUS intent router wired; some selectors not firing","COMPLEMENTARY","NEXUS tests and source","Fix general detection/selection defects"),
("Tool selection","Deterministic rules do 80-90% claim","Human supplies prompt and tools","NEXUS registry/router with incomplete execution/ordering","COMPLEMENTARY","Deck claim unverified; NEXUS local tests","Do not copy uninspected rules"),
("Confidence","Recurrence confidence-scored verdict roadmap","Prompt qualitative confidence","NEXUS evidence/confidence gate and 0 false-confirmed benchmark","NEXUS_STRONGER","Local benchmark; no Phoenix calibration data","Keep evidence block; improve false-attribution"),
("Evidence provenance","Full logs-to-registers claimed","Prompt report evidence sources","NEXUS source/line/provenance framework; adapter locator defects","NEXUS_STRONGER","Inspectably richer local contract","Close locator gaps"),
("Safety","Secure-by-design deck claim","Write/post scripts exist in source","NEXUS explicit HSDES write and SSH gates; worker isolation failed","COMPLEMENTARY","NEXUS tests plus reproduced worker issue","Keep all writes/SSH disabled; isolate worker"),
("UI","Fleet/program/node/failure drilldown claimed","Local report browser and tools UI","NEXUS single HSD, batch, toolbox UI","OTHER_TOOL_STRONGER","Deck-only fleet claim","Fleet dashboards out of scope without source/data contract"),
("Deployment","Enterprise cloud shared framework claim","Local Windows setup docs","NEXUS FastAPI local app; deployment gates incomplete","OTHER_TOOL_STRONGER","Deck-only claim and local deployment docs","No safe implementation reuse identified"),
("Logging/observability","Hourly screening/telemetry implied","Local session files","NEXUS logs and release metrics, limited runtime telemetry","UNKNOWN","No comparable Phoenix observability source","Specify before production ops"),
("Audit trail","Enriched tickets and advisors claimed","Local response JSONL and output folders","NEXUS audit ledger, checkpoint and evidence provenance","COMPLEMENTARY","Local code inspection","Retain immutable per-HSD audit record"),
("Performance","1TB/day, 150 SUTs, hours saved claim","No comparable benchmark","NEXUS 48-case offline RCA benchmark; not fleet-scale","NOT_COMPARABLE","Different workloads and no Phoenix harness","Never compare these denominators"),
("Failure recovery","Infra/reliability and always-on claimed","Manual retry/re-auth workflows documented","NEXUS circuit/cache/worker/checkpoint; several probes fail","OTHER_TOOL_STRONGER","Phoenix deck claim only; NEXUS failures reproduced","Fix NEXUS reliability before canary"),
]
with open("audit_outputs/NEXUS_VS_EXISTING_TOOL.csv", "w", newline="", encoding="utf-8") as handle:
    writer = csv.writer(handle)
    writer.writerow(["capability", "phoenix_deck_claim", "phoenix_executable_evidence", "local_optiond_bugscout_evidence", "nexus_evidence", "classification", "evidence_quality", "safe_reuse_or_action"])
    writer.writerows(rows)
print(f"wrote {len(rows)} comparison rows")
