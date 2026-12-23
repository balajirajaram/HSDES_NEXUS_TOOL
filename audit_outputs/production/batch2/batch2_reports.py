"""Batch-2 preflight/verification JSON and the external-blocker register (Batch-1 rows carried forward and updated)."""
import csv, json, os, subprocess
from pathlib import Path

DEV = Path(os.environ["PL_DEV_ROOT"]); RC = Path(os.environ["LOCALAPPDATA"]) / "NEXUS" / "rc"
OUT = DEV / "audit_outputs" / "production" / "batch2"; B1OUT = DEV / "audit_outputs" / "production" / "batch1"; RAW = DEV / "audit_outputs" / "batch2"


def git(wt, *a):
    return subprocess.run(["git", "-C", str(wt), *a], capture_output=True, text=True).stdout.strip()


def state(name):
    wt = RC / name
    return {"worktree": name, "head": git(wt, "rev-parse", "HEAD"), "dirty_files": len([l for l in git(wt, "status", "--porcelain").splitlines() if l.strip()]),
            "dirty_ignoring_line_endings": len([l for l in git(wt, "diff", "--ignore-space-at-eol", "--ignore-cr-at-eol", "--stat").splitlines() if l.strip()])}


B1 = "71711e3af15a8a032bbc9ad5a0f0fc3b500f3915"
pre = {"batch1_commit_expected": B1, "batch1": state("nexus-full-closure-batch1"), "rc3": state("nexus-canary-rc3"), "rc4": state("nexus-canary-rc4"),
       "batch2": state("nexus-full-closure-batch2"), "batch2_branch": git(RC / "nexus-full-closure-batch2", "rev-parse", "--abbrev-ref", "HEAD"),
       "batch2_parent_is_batch1": git(RC / "nexus-full-closure-batch2", "merge-base", "--is-ancestor", B1, "HEAD") == "" and
       subprocess.run(["git", "-C", str(RC / "nexus-full-closure-batch2"), "merge-base", "--is-ancestor", B1, "HEAD"]).returncode == 0,
       "pse_csv_present": (DEV / "inputs" / "PSE Skills Submission.csv").is_file(),
       "safety": {"hsdes_writes": "OFF", "posting": "OFF", "automatic_ssh": "OFF", "unsafe_pythonsv": "OFF", "tls": "ON", "redaction": "ON", "answer_key_isolation": "ON",
                  "mcp_routing_flag_default": "OFF", "false_confirmed_rca_target": 0}}
(OUT / "NEXUS_BATCH2_PREFLIGHT.json").write_text(json.dumps(pre, indent=2), encoding="utf-8")

EB_H = ["blocker_id", "capability_id", "capability_name", "current_status", "exact_missing_item", "source_url_or_config_location", "observed_failure", "redacted_error",
        "evidence_artifact", "operator_action", "safe_command", "owner_or_support", "dependent_capabilities", "retest_command"]
carried = [r for r in csv.DictReader(open(B1OUT / "NEXUS_BATCH1_EXTERNAL_BLOCKERS.csv", encoding="utf-8"))]
superseded = ("EB-Q", "EB-MCP-hsdes", "EB-MCP-wiki", "EB-MCP-redfish")
rows = [r for r in carried if not r["blocker_id"].startswith(superseded)]
new = [
    ["B2-EB-01", "CORE-026;BLK-001", "Saved query Q1 16026853717 (99,048 rows) and Q4 14012297882", "INTEGRATED_VALIDATION_FAILED",
     "A backend that answers a keyset page for these two scope definitions", "HSDES backend (official MCP search / REST EQL)", "Keyset page 1 times out at 100 and at 10 rows (120 s budget, 2 retries); REST saved-query offset page 1 returns 5 rows",
     "TimeoutError", "NEXUS_QUERY_KEYSET_PROGRESS.csv", "Ask the HSDES backend owner to index/serve `tag CONTAINS` + id order, or narrow the saved query with a status/date predicate, or provide an off-peak window",
     "python -m tools.batch2_keyset_live --defs <definitions.json> --dir <checkpoint dir> --query Q1 --page-size 10 --max-pages 3", "HSDES backend owner", "CORE-026, BLK-001, learning waves",
     "python -m tools.batch2_keyset_live --defs <definitions.json> --dir <checkpoint dir> --query Q1"],
    ["B2-EB-02", "CORE-026;BLK-001", "Saved query Q2 16027811005 ids", "IMPLEMENTED_NOT_QUALIFIED", "Remaining ~53,259 ids (300 of 53,559 read)", "same checkpoint", "Resumable job paused at the page limit; total resolved to 53,559 (Geni's zero was wrong)",
     "PAUSED_MAX_PAGES", "NEXUS_QUERY_KEYSET_PROGRESS.csv", "Authorize a long-running resumable job (about 535 pages at 100 rows)", "python -m tools.batch2_keyset_live --defs <definitions.json> --dir <checkpoint dir> --query Q2",
     "NEXUS operator", "CORE-026, BLK-001", "python -m tools.batch2_keyset_live --defs <definitions.json> --dir <checkpoint dir> --query Q2"],
    ["B2-EB-03", "MCP-004", "Wiki MCP (wiki-jira-mcp)", "NOT_CONFIGURED", "CONFLUENCE_PERSONAL_TOKEN supplied through the VS Code input prompt", "user mcp.json (`${input:confluence_pat}`)",
     "Server starts (Intel Wiki 2.14.5) but exposes 0 tools without the token; NEXUS never resolves ${input:...} references", "AUTH_INPUT_REQUIRED", "NEXUS_MCP_LIVE_PROBE_RESULTS.csv",
     "Provide the token as an environment variable reference `${env:...}` set in the operator shell (never in a file), then re-probe", "n/a", "wiki owner / operator", "MCP-004", "python -m tools.batch2_mcp_live_probe --out <dir> --args-file <args.json>"],
    ["B2-EB-04", "MCP-007", "Redfish MCP plugin server", "INTEGRATED_VALIDATION_FAILED", "A server whose stdout carries only MCP frames", "plugin dcg/xve/redfish-mcp mcp_server.py",
     "Server runs pip install at startup and writes the pip output to stdout; the NEXUS client refuses the stream (NOT_JSON). The start-up also mutates the user Python environment", "MALFORMED_RESPONSE:NOT_JSON",
     "NEXUS_MCP_LIVE_PROBE_RESULTS.csv", "Plugin owner: pre-install dependencies, no install at start, stdout protocol-only", "n/a", "redfish plugin owner", "MCP-007", "python -m tools.batch2_mcp_live_probe --out <dir>"],
    ["B2-EB-05", "MCP-INLINE-SECRET", "iconsole-mcp, vallog-agent-mcp, ECDW_apigee_sso (HTTP plugin servers)", "ACCESS_BLOCKED", "Auth by reference (env/input), not an inline value", "plugin .mcp.json files",
     "Inline secret detected by configuration discovery (names only recorded); servers were not contacted", "MCP_INLINE_SECRET_BLOCKER", "NEXUS_MCP_INLINE_SECRET_BLOCKERS.json",
     "Rotate the exposed credentials and move them to env/input references", "n/a", "plugin owners", "HTTP MCP live qualification", "python -m tools.batch2_mcp_live_probe --out <dir>"],
    ["B2-EB-06", "MCP-001", "hsdes MCP tools classified UNKNOWN (config, auth, scope, attachments, comments, raw)", "IMPLEMENTED_NOT_QUALIFIED", "Owner review to allow clearly read-only tools",
     "hsdes MCP v3.3.0 tool list", "NEXUS classifies fail-closed: `scope`, `comments`, `attachments`, `config` are probably read-only but have no READ verb; `raw` and `auth` stay blocked",
     "UNKNOWN classification", "NEXUS_MCP_TOOL_CLASSIFICATION.json", "Security owner decides a reviewed per-tool allow override", "n/a", "NEXUS security owner", "MCP-001", "python -m tools.batch2_mcp_live_probe --out <dir>"],
    ["B2-EB-07", "KNW-006;BLK-003;BLK-005;BLK-004", "Historical learning data", "DEPENDENCY_BLOCKED", "HSDs with machine logs and recorded outcomes",
     "Q2 sample (200 metadata rows; 8 closed HSDs analysed)", "Pilot: 8 of 8 analysed HSDs became RCA_BLOCKED_LEARNING (no machine evidence), 3 more went to holdout with no recorded outcome; nothing retrievable yet",
     "NO_MACHINE_EVIDENCE", "NEXUS_LEARNING_PILOT_SUMMARY.json", "Select learning HSDs from populations with logs (for example Q3 EMR open set) and authorize the learning wave", "n/a", "NEXUS operator", "KNW-006, BLK-004, BLK-005, holdout scoring",
     "python -m tools.batch2_learning_pilot ..."],
]
rows_out = [[r[h] for h in EB_H] for r in rows] + new
with open(OUT / "NEXUS_BATCH2_EXTERNAL_BLOCKERS.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(EB_H); w.writerows(rows_out)
print("preflight written; blockers", len(rows_out))
for k in ("batch1", "rc3", "rc4", "batch2"):
    print(k, pre[k]["head"][:8], "dirty", pre[k]["dirty_files"], "dirty_nonEOL", pre[k]["dirty_ignoring_line_endings"])
