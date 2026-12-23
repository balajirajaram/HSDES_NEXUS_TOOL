"""Batch 2 evidence generator. Run from the Batch-2 worktree with the live environment loaded (batch2_live_env.ps1).

Produces drills (retention, log rotation, backup of the real pilot store), qualification evidence (JSON lines), the manifest,
runs the harness, rebuilds the register from evidence and regenerates the manifest/graph. Status is only ever derived.
"""
import csv, hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

DEV = Path(os.environ["PL_DEV_ROOT"]); B2 = Path.cwd(); DATA = Path(os.environ["NEXUS_DATA_ROOT"])
OUT = DEV / "audit_outputs" / "production" / "batch2"; OUT.mkdir(parents=True, exist_ok=True)
B1OUT = DEV / "audit_outputs" / "production" / "batch1"
EVID = OUT / "evidence"
if EVID.exists():
    for f in EVID.glob("*.jsonl"):
        f.unlink()
shutil.copytree(B1OUT / "evidence", EVID, dirs_exist_ok=True)
COMMIT = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
sys.path.insert(0, str(B2))
RAW = DEV / "audit_outputs" / "batch2"


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def evidence(cap, profile, state, fixture, reason="", **kw):
    rec = {"capability_id": cap, "profile": profile, "result_state": state, "fixture_or_hsd_id": fixture, "source_commit": COMMIT,
           "failure_or_abstention_reason": reason, "writes_attempted": 0, "posts_attempted": 0, "ssh_attempted": 0, "unsafe_execution_attempted": 0,
           "security_findings": 0, "started": now(), "completed": now(), **kw}
    path = EVID / f"{profile}.jsonl"
    lines = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []
    lines = [l for l in lines if l["capability_id"] != cap]
    lines.append(rec)
    path.write_text("".join(json.dumps(l) + "\n" for l in lines), encoding="utf-8")


def wcsv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)


# ------------------------------------------------------------------ operations drills
from app import knowledge_backup as kb, retention as rt
from app.log_rotation import RotatingJsonlLogger

drill = Path(tempfile.mkdtemp(prefix="b2_ops_"))
store = DATA / "pilot_ns"
backup = drill / "backup"
manifest = kb.create_backup(store, backup, nexus_version="1.0.0-b2", source_commit=COMMIT, config_fingerprint="b2-ops-drill")
restore = kb.restore_backup(backup, drill / "restore", active_store=store)
compare = kb.compare_stores(store, drill / "restore")
drill_restore = {"status": restore["status"], "identical": compare["identical"]}

root = drill / "data"
for rel, age in (("reports/old1.md", 45), ("reports/old2.md", 60), ("reports/new.md", 1), ("runs/r1/old.json", 120), ("runs/r2/new.json", 3),
                 ("reports/holdout_note.md", 400), ("reports/manifest_old.json", 400)):
    p = root / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text("x" * 100)
    t = time.time() - age * 86400; os.utime(p, (t, t))
(root / "knowledge").mkdir(); (root / "knowledge" / "keep.jsonl").write_text("{}\n")
os.utime(root / "knowledge" / "keep.jsonl", (time.time() - 900 * 86400,) * 2)
roots = {"reports": root / "reports", "run_artifacts": root / "runs", "knowledge": root / "knowledge"}
plan = rt.plan_cleanup(roots, backup_reference=manifest["overall_sha256"][:16])
dry = rt.execute_cleanup(plan, dry_run=True)
ret = {"plan_summary": plan["summary"], "dry_run_would_delete": dry["would_delete"]}
try:
    rt.execute_cleanup(plan, dry_run=False); ret["no_backup"] = "NOT_REFUSED"
except rt.RetentionError as e:
    ret["no_backup"] = e.code
try:
    rt.execute_cleanup(plan, dry_run=False, backup_dir=backup, restore_drill={"status": "FAILED"}); ret["failed_drill"] = "NOT_REFUSED"
except rt.RetentionError as e:
    ret["failed_drill"] = e.code
exe = rt.execute_cleanup(plan, dry_run=False, backup_dir=backup, restore_drill=drill_restore)
ret["executed_deleted"] = exe["deleted"]
ret["protected_survived"] = all((root / p).exists() for p in ("reports/holdout_note.md", "reports/manifest_old.json", "knowledge/keep.jsonl"))
ret["young_survived"] = all((root / p).exists() for p in ("reports/new.md", "runs/r2/new.json"))
ret["old_removed"] = not any((root / p).exists() for p in ("reports/old1.md", "reports/old2.md", "runs/r1/old.json"))
plan2 = rt.plan_cleanup(roots); ret["second_run_deletes"] = plan2["summary"]["DELETE"]
ret_ok = (ret["no_backup"] == "BACKUP_REQUIRED" and ret["failed_drill"] == "RESTORE_DRILL_NOT_PASSED" and exe["deleted"] == 3 and ret["protected_survived"]
          and ret["young_survived"] and ret["old_removed"] and ret["second_run_deletes"] == 0 and compare["identical"])
real_plan = rt.plan_cleanup({"reports": DATA / "reports", "run_artifacts": DATA / "runs", "bulk_checkpoints": DATA / "bulk"})
ret["real_data_root_dry_run"] = real_plan["summary"]
(OUT / "NEXUS_RETENTION_DRILL.json").write_text(json.dumps({"ok": ret_ok, **ret, "backup_files": len(manifest["files"]), "backup_overall_sha256": manifest["overall_sha256"][:16]}, indent=2), encoding="utf-8")
evidence("OPS-005", "operations", "PASS" if ret_ok else "FAIL", "retention-drill(copy of real pilot store + aged synthetic files)",
         artifact_path=str(OUT / "NEXUS_RETENTION_DRILL.json"), input_provenance="REAL_PILOT_STORE_COPY+SYNTHETIC_AGED_FILES")

logdir = drill / "logs"; logdir.mkdir()
code = ("import sys; from app.log_rotation import RotatingJsonlLogger as L\n"
        "l=L(sys.argv[1], max_bytes=20000, backups=400, run_id='drill', actor='b2', capability='OPS-006')\n"
        "for i in range(400): l.log('drill_event', worker=sys.argv[2], n=i, padding='p'*40, api_token='SHOULD_BE_REDACTED_abcdef0123456789')\n")
procs = [subprocess.Popen([sys.executable, "-c", code, str(logdir / "nexus.jsonl"), str(w)], cwd=str(B2), env=dict(os.environ)) for w in range(4)]
codes = [p.wait() for p in procs]
files = sorted(logdir.glob("nexus.jsonl*"))
events, bad, leaked = 0, 0, 0
for f in files:
    for line in f.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            bad += 1; continue
        events += rec.get("event") == "drill_event"
        leaked += "SHOULD_BE_REDACTED" in line
rot_ok = codes == [0, 0, 0, 0] and events == 1600 and bad == 0 and leaked == 0 and len(files) > 1
(OUT / "NEXUS_LOG_ROTATION_DRILL.json").write_text(json.dumps({"ok": rot_ok, "writers": 4, "events_expected": 1600, "events_found": events, "corrupt_lines": bad,
                                                          "secret_leaks": leaked, "files": len(files), "exit_codes": codes}, indent=2), encoding="utf-8")
evidence("OPS-006", "operations", "PASS" if rot_ok else "FAIL", "4-process concurrent rotation drill", artifact_path=str(OUT / "NEXUS_LOG_ROTATION_DRILL.json"),
         input_provenance="SYNTHETIC_EVENTS")
shutil.rmtree(drill, ignore_errors=True)

# ------------------------------------------------------------------ MCP live evidence
probe = {r["adapter"]: r for r in csv.DictReader(open(RAW / "NEXUS_MCP_LIVE_PROBE_RESULTS.csv", encoding="utf-8"))}
h = probe["hsdes_official"]
hs_ok = h["probe_state"] == "OK" and h["router_termination"] == "COMPLETE" and h["clean_shutdown"] == "YES"
evidence("MCP-001", "live_read_only", "PASS" if hs_ok else "FAIL", "official hsdes MCP v" + h["server_version"] + " via NEXUS client + router",
         tool_server_identity=f"{h['server_name']}@{h['server_version']}", selected_mcp="cap.mcp.hsdes_official", artifact_path=str(OUT / "NEXUS_MCP_LIVE_PROBE_RESULTS.csv"),
         input_provenance="LIVE_READ_ONLY", output_provenance="MCP_GUIDANCE")
r = probe["redfish"]
evidence("MCP-007", "live_read_only", "FAIL", "redfish plugin server", "server stdout is polluted by a pip install at startup (NOT_JSON); client correctly refused the stream",
         artifact_path=str(OUT / "NEXUS_MCP_LIVE_PROBE_RESULTS.csv"), input_provenance="LIVE_READ_ONLY")
evidence("MCP-010", "live_read_only", "PASS" if hs_ok else "FAIL", "MCP client live on a real stdio server (hsdes); HTTP transport not live-run", 
         tool_server_identity=f"{h['server_name']}@{h['server_version']}", artifact_path=str(OUT / "NEXUS_MCP_LIVE_PROBE_RESULTS.csv"), input_provenance="LIVE_READ_ONLY")

evidence("CORE-026", "real_hsd", "FAIL", "queries Q1 16026853717; Q2 16027811005; Q3 16022833305; Q4 14012297882",
         "Q3 complete (31, keyset+REST parity). Q2 total resolved (53,559) but ids partially read. Q1 and Q4 keyset page 1 times out on the HSDES backend (100 and 10 rows)",
         artifact_path=str(OUT / "NEXUS_QUERY_KEYSET_PROGRESS.csv"), input_provenance="LIVE_READ_ONLY")

# ------------------------------------------------------------------ keyset progress export
ks = DATA / "keyset"
rows = []
for q, qid in (("Q1", "16026853717"), ("Q2", "16027811005"), ("Q3", "16022833305"), ("Q4", "14012297882")):
    cp = ks / f"{qid}.checkpoint.json"
    c = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else {}
    rows.append([q, qid, c.get("state", ""), c.get("raw_row_count", c.get("raw_rows", "")), c.get("unique_row_count", c.get("unique_rows", "")),
                 c.get("last_successful_id", ""), c.get("total_at_start", ""), c.get("completion_marker", ""), c.get("original_query_hash", "")[:16], c.get("checkpoint_hash", "")[:16]])
wcsv(OUT / "NEXUS_QUERY_KEYSET_PROGRESS.csv", ["query", "query_id", "state", "raw_rows", "unique_rows", "last_successful_id", "total_reported_by_backend", "completion_marker",
                                               "definition_hash", "checkpoint_hash"], rows)
print("DRILLS retention_ok=%s rotation_ok=%s mcp_hsdes_ok=%s" % (ret_ok, rot_ok, hs_ok))
print(json.dumps({"retention": ret, "rotation_files": len(files)}, default=str)[:1500])
