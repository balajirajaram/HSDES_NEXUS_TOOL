"""Builds the Batch-2 qualification manifest (Batch-1 rows carried forward, Batch-2 rows added) and the descriptive row updates."""
import csv, json, os
from pathlib import Path

DEV = Path(os.environ["PL_DEV_ROOT"])
B1 = DEV / "audit_outputs" / "production" / "batch1" / "NEXUS_QUALIFICATION_MANIFEST.csv"
OUT = DEV / "audit_outputs" / "production" / "batch2"
rows = {r["capability_id"]: r for r in csv.DictReader(open(B1, encoding="utf-8"))}
HEAD = list(next(iter(rows.values())).keys())


def put(cap, name, module, required, ou="", istub="", live="", real="", ops="", timeout="600", extra_ou=None):
    prev = rows.get(cap, {})
    rows[cap] = {"capability_id": cap, "capability_name": name, "source_repository": "nexus", "source_commit": "", "implementation_module": module,
                 "required_profiles": required, "profile_offline_unit": ou or prev.get("profile_offline_unit", ""), "profile_integration_stub": istub,
                 "profile_live_read_only": live, "profile_real_hsd": real, "profile_operations": ops, "timeout_s": timeout}


put("AGT-006", "Iterative re-routing when evidence is missing", "app/agentic_router.py", "offline_unit;integration_stub;real_hsd",
    ou="tests/test_batch2_agentic_router.py::TestRouter", istub="tests/test_batch2_agentic_router.py::TestMcpRouter")
put("AGT-007", "Cross-capability contradiction check after merge", "app/contradiction.py;app/verdict_gate.py", "offline_unit;integration_stub;real_hsd",
    ou="tests/test_batch2_retrieval_contradiction.py",
    istub="tests/test_batch2_agentic_router.py::TestRouter::test_hard_contradiction_after_a_merge_stops_routing_and_caps_the_verdict")
put("KNW-006", "Historical retrieval ranked by mechanism (not title)", "app/historical_retrieval.py", "offline_unit;real_hsd",
    ou="tests/test_batch2_retrieval_contradiction.py")
put("OPS-005", "Retention cleanup of data and run artifacts", "app/retention.py", "offline_unit;integration_stub;operations", ou="tests/test_batch2_retention.py")
put("OPS-006", "Log rotation", "app/log_rotation.py;app/redaction.py", "offline_unit;integration_stub;operations",
    ou="tests/test_batch2_log_rotation.py tests/test_batch2_redaction_keys.py")
for cap, name in (("MCP-001", "HSDES MCP (official hsdes server)"), ("MCP-007", "Redfish/iDRAC MCP")):
    put(cap, name, "app/mcp_router.py;app/mcp_client", "offline_unit;live_read_only;real_hsd", ou="tests/test_batch2_agentic_router.py::TestMcpRouter")
put("MCP-010", "MCP client foundation and router adapters", "app/mcp_client;app/mcp_router.py", "offline_unit;integration_stub;live_read_only;real_hsd",
    ou="tests/test_batch1_mcp_client.py tests/test_batch2_mcp_reconnect.py", istub="tests/test_batch2_agentic_router.py::TestMcpRouter")
put("CORE-026", "Saved query retrieval with strict and keyset paging", "app/query_pager.py;app/keyset_paging.py;app/hsdes_client.py", "offline_unit;real_hsd",
    ou="tests/test_batch1_query_contract.py tests/test_batch1_query_export_import.py tests/test_batch2_keyset_paging.py")
with open(OUT / "NEXUS_QUALIFICATION_MANIFEST.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=HEAD)
    w.writeheader()
    w.writerows(rows.values())

updates = {
    "AGT-006": {"repository_or_module": "app/agentic_router.py", "implementation_present": "YES", "available": "YES", "configured": "YES", "integrated": "NO",
                "feature_flag": "NEXUS_ENABLE_AUTONOMOUS_ROUTING", "default_state": "OFF", "tests_present": "YES(21 router tests)", "offline_validation": "YES",
                "blocker": "Bounded iterative router implemented and tested offline and against a real stdio MCP; not wired into analyze() and no real-HSD route evidence yet",
                "next_action": "Wire run_iterative into the analyzer path behind the flag and run on the real-HSD canary"},
    "AGT-007": {"repository_or_module": "app/contradiction.py;app/verdict_gate.py", "implementation_present": "YES", "available": "YES", "configured": "YES", "integrated": "PARTIAL",
                "tests_present": "YES(22 tests)", "offline_validation": "YES",
                "blocker": "Contradiction checker runs after every router merge and feeds verdict_gate blockers; analyze() does not yet call it on merged routed evidence",
                "next_action": "Call check_contradictions in the analyzer merge step and exercise it on a real HSD with a deliberate conflict"},
    "KNW-006": {"repository_or_module": "app/historical_retrieval.py", "implementation_present": "YES", "available": "YES", "configured": "NO", "integrated": "NO", "tests_present": "YES(22 tests)",
                "offline_validation": "YES", "evidence_class": "HISTORICAL_GUIDANCE",
                "blocker": "Mechanism-ranked retrieval implemented and tested; the real learning pilot (8 HSDs) produced no AUTO_VERIFIED knowledge, so there is nothing to retrieve yet",
                "next_action": "Complete learning waves on HSDs with machine logs; wire rank_matches into analyze()"},
    "OPS-005": {"repository_or_module": "app/retention.py", "implementation_present": "YES", "available": "YES", "configured": "NO", "integrated": "NO", "tests_present": "YES(9 tests)",
                "offline_validation": "YES", "live_validation": "YES(drill on a copy of the real pilot store)",
                "blocker": "Dry-run-first retention with backup+restore-drill gate and protected namespaces implemented and drilled; not wired to a scheduler or the live data root",
                "next_action": "Schedule dry-run reports on the production data root; enable execute only after operator approval"},
    "OPS-006": {"repository_or_module": "app/log_rotation.py", "implementation_present": "YES", "available": "YES", "configured": "NO", "integrated": "NO", "tests_present": "YES(14 tests)",
                "offline_validation": "YES", "live_validation": "YES(4-process concurrent drill)",
                "blocker": "Rotating redacting JSONL logger implemented and drilled (1,600 concurrent events, no loss, no leak); application loggers do not use it yet",
                "next_action": "Route the audit and run logs through RotatingJsonlLogger"},
    "MCP-001": {"repository_or_module": "app/mcp_router.py;app/mcp_client", "implementation_present": "YES", "available": "YES", "configured": "YES", "integrated": "PARTIAL",
                "router_registered": "YES", "autonomously_selectable": "YES", "tests_present": "YES", "offline_validation": "YES",
                "live_validation": "YES(official hsdes MCP v3.3.0: 17 tools, 11 READ allowlistable, 6 blocked; read-only router selection live)",
                "blocker": "Live read-only validated for the official hsdes server only; the Co-Design HSDES agent is not configured; no real-HSD agentic run yet",
                "next_action": "Real-HSD canary with MCP routing flag on"},
    "MCP-007": {"repository_or_module": "app/mcp_router.py;app/mcp_client", "implementation_present": "YES", "available": "NO", "configured": "YES", "integrated": "NO", "tests_present": "YES",
                "offline_validation": "YES", "live_validation": "NO(server stdout is polluted by a pip install at startup, so no valid MCP stream)",
                "blocker": "redfish plugin server prints pip output to stdout before the MCP handshake and installs packages at start; the NEXUS client correctly refuses the stream",
                "next_action": "Plugin owner: pre-install dependencies and keep stdout protocol-only; then re-run the live probe"},
    "MCP-010": {"repository_or_module": "app/mcp_client;app/mcp_router.py", "implementation_present": "YES", "available": "YES", "configured": "YES", "integrated": "PARTIAL",
                "tests_present": "YES(39 tests)", "offline_validation": "YES", "live_validation": "YES(stdio live on hsdes; HTTP live-blocked: the 3 HTTP servers carry inline secrets)",
                "blocker": "No real-HSD analysis run through the MCP router; HTTP transport not live-run",
                "next_action": "Real-HSD canary; remove inline secrets from the 3 HTTP plugin servers and probe them"},
    "CORE-026": {"repository_or_module": "app/query_pager.py;app/keyset_paging.py;app/hsdes_client.py", "tests_present": "YES(batch1+19 keyset tests)",
                 "blocker": "Q3 complete (31, two transports); Q2 total resolved to 53,559 but ids only partially read; Q1 (99,048) and Q4 keyset page 1 times out on the HSDES backend even at 10 rows",
                 "next_action": "HSDES backend owner: narrow Q1/Q4 server-side (status/date filter) or run off-peak; resume the checkpointed keyset"},
}
(OUT / "NEXUS_ROW_UPDATES.json").write_text(json.dumps(updates, indent=2), encoding="utf-8")
print("manifest rows", len(rows))
