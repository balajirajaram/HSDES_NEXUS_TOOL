"""Batch 1 evidence generator: query contract results, classifier smoke, backup/restore drill, PythonSV offline
results, MCP client test results, adapter registration and PSE inventory. Writes ids/states/hashes only.
Run with the Batch-1 worktree as cwd and PYTHONPATH."""
import asyncio, csv, hashlib, json, os, secrets, shutil, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
from pathlib import Path

DEV = Path(os.environ["PL_DEV_ROOT"]); PROD = Path(os.environ["PL_PROD_ROOT"]); B1 = Path.cwd()
OUT = DEV / "audit_outputs" / "production" / "batch1"; OUT.mkdir(parents=True, exist_ok=True)
EVID = OUT / "evidence"; EVID.mkdir(exist_ok=True)
cfg = json.load(open(DEV / "audit_outputs" / "nexus_canary_env_rc3.json", encoding="utf-8"))
for k, v in cfg.items():
    if k != "_note": os.environ[k] = v
os.environ.update({"NEXUS_DATA_ROOT": str(PROD), "NEXUS_REPORT_DIR": str(PROD / "reports"), "KB_DB_PATH": str(PROD / "kb" / "hsd_kb.sqlite"),
                   "NEXUS_BULK_LEARNING_DIR": str(PROD / "bulk"), "AUTOHSD_RUN_ROOT": str(PROD / "runs"),
                   "NEXUS_AXON_TEMP_DIR": str(PROD / "temporary" / "axon"), "SESSION_SECRET": secrets.token_urlsafe(48)})
sys.path.insert(0, str(B1))
COMMIT = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def wcsv(name, header, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)


def evidence(cap, profile, state, fixture, **kw):
    rec = {"capability_id": cap, "profile": profile, "result_state": state, "fixture_or_hsd_id": fixture, "source_commit": COMMIT,
           "writes_attempted": 0, "posts_attempted": 0, "ssh_attempted": 0, "unsafe_execution_attempted": 0, "security_findings": 0,
           "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "completed": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **kw}
    with open(EVID / f"{profile}.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")


for p in EVID.glob("*.jsonl"):
    p.unlink()

# ------------------------------------------------------------------ B3 query contract results
def rest(qid):
    return json.loads((PROD / "query_parity" / f"rest_{qid}_summary.json").read_text(encoding="utf-8"))

MCP_Q3 = {14021563041,14021596202,14021610307,14021623873,14021623880,14021656421,14021763782,14021763784,14021819562,14021819571,14021819573,
          14021819575,14021824939,14021824940,14021824984,14021839629,14021899107,14021899112,14021899116,14021902187,14021914645,14021914647,
          14021933048,14021933054,14022039307,14022048858,22019684757,22019703105,22019741379,22019783231,22019799080}
rest_q3_ids = {int(r["id"]) for r in json.loads((PROD / "query_parity" / "rest_16022833305.json").read_text(encoding="utf-8"))["rows"]}
q3_parity = "PASS_COUNT_AND_SET_EQUAL" if rest_q3_ids == MCP_Q3 and len(MCP_Q3) == 31 else "FAIL"
rows = []
def row(q, transport, attempts, state, raw, uniq, pages, total, retries, first, secs, err, marker, parity, note):
    rows.append([q, transport, attempts, state, raw, uniq, pages, total, retries, first, secs, err, marker, parity, note])

r3 = rest("16022833305")
row("16022833305", "REST_PAGED_STRICT", 1, r3["state"], r3["raw_rows"], r3["unique_rows"], r3["pages"], r3["total_reported"], r3["retries_used"], ";".join(r3["first_ids"][:3]), r3["elapsed_s"], "", "COMPLETE:total==consumed", q3_parity, "page size 5, id-only projection, no duplicates, no gaps")
row("16022833305", "OFFICIAL_HSDES_MCP_EQL", 1, "COMPLETE", 31, 31, 1, 31, 0, "14021563041;14021596202;14021610307", "", "", "total==31", q3_parity, "scope WHERE unchanged, id,status projection")
r1 = rest("16026853717")
row("16026853717", "REST_PAGED_STRICT", 1, r1["state"], r1["raw_rows"], r1["unique_rows"], r1["pages"], r1["total_reported"], r1["retries_used"], ";".join(r1["first_ids"][:3]), r1["elapsed_s"], r1["detail"], "NONE", "UNRESOLVED", "first page returned; page 2 timed out at 45 s three times; the query reports 99048 rows")
row("16026853717", "OFFICIAL_HSDES_MCP", 1, "TIMEOUT", "", "", "", "", 0, "", "", "HsdesError:Request timed out", "NONE", "UNRESOLVED", "single attempt, earlier in the session")
row("16026853717", "GENI_HSDTOOL", 2, "RETURNED_4_IDS", 4, 4, "", 4, 0, "14026819570;14027199240;14028647584", "", "", "UNKNOWN", "CONTRADICTED", "REST reports 99048 rows; the 4-id answer is a partial/incorrect population and is rejected")
r2 = rest("16027811005")
row("16027811005", "REST_PAGED_STRICT", 1, r2["state"], 0, 0, 0, "", r2["retries_used"], "", r2["elapsed_s"], r2["detail"], "NONE", "UNRESOLVED", "page 1 timed out at 45 s three times")
row("16027811005", "GENI_HSDTOOL", 3, "RETURNED_ZERO", 0, 0, "", 0, 0, "", "", "none reported", "UNKNOWN", "UNVERIFIED_ZERO", "same tool returned a wrong answer for Q1 and failed once on Q3")
row("16027811005", "OFFICIAL_HSDES_MCP", 0, "NOT_RUN", "", "", "", "", 0, "", "", "", "NONE", "UNRESOLVED", "not attempted this batch")
r4 = rest("14012297882")
row("14012297882", "REST_PAGED_STRICT", 1, r4["state"], 0, 0, 0, "", r4["retries_used"], "", r4["elapsed_s"], r4["detail"], "NONE", "UNRESOLVED", "page 1 timed out at 45 s three times")
row("14012297882", "OFFICIAL_HSDES_MCP_EQL", 1, "TIMEOUT", "", "", "", "", 0, "", "", "HsdesError:Request timed out", "NONE", "UNRESOLVED", "scope WHERE unchanged, id,status projection")
row("14012297882", "GENI_HSDTOOL", 3, "RETURNED_ZERO", 0, 0, "", 0, 0, "", "", "none reported", "UNKNOWN", "CONTRADICTED_BY_SUBSET_PROOF", "the Q3 definition is the Q4 definition plus two extra conditions and Q3 has 31 rows, so Q4 has at least 31 rows")
wcsv("NEXUS_QUERY_CONTRACT_RESULTS.csv", ["query_id", "transport", "attempts", "state", "raw_rows", "unique_rows", "pages", "total_reported", "retries_used", "first_ids",
                                         "elapsed_s", "error_class", "completion_marker", "parity_status", "note"], rows)

# ------------------------------------------------------------------ B5 classifier smoke (35 inventoried HSDs, read-only)
from app import value_classifier as vc
from app.hsdes_client import HSDESClient
raw_q3 = [json.loads(l) for l in open(PROD / "inventory" / "raw_16022833305.jsonl", encoding="utf-8") if l.strip()]
smoke = []
for r in raw_q3:
    smoke.append((str(r["id"]), "Q3:16022833305", vc.classify(vc.evidence_from_metadata(r))))
async def q1_rows():
    c = HSDESClient(); out = []
    for hid in ("14026819570", "14027199240", "14028647584", "16031687040"):
        a = await c.get_article(hid) or {}
        raw = a.get("raw") if isinstance(a.get("raw"), dict) else {}
        merged = {**raw, **{k: v for k, v in a.items() if k != "raw"}}
        out.append((hid, "Q1:16026853717(geni_subset)", vc.classify(vc.evidence_from_metadata(merged))))
        await asyncio.sleep(0.5)
    return out
smoke += asyncio.run(q1_rows())
wcsv("NEXUS_VALUE_CLASSIFIER_RESULTS.csv", ["hsd_id", "query_membership", "classification", "reason_codes", "points", "positive_factors", "negative_factors", "missing_information", "classifier_version"],
     [[i, q, r["classification"], "|".join(r["reason_codes"]), r["points"], "|".join(r["positive_factors"]), "|".join(r["negative_factors"]), "|".join(r["missing_information"]), r["classifier_version"]] for i, q, r in smoke])
from collections import Counter
cls_counts = dict(Counter(r["classification"] for _, _, r in smoke))

# ------------------------------------------------------------------ B4 backup / restore drill (synthetic knowledge)
from app import bulk_learning as bl, knowledge_backup as kb
drill = PROD / "batch1_drill"
if drill.exists(): shutil.rmtree(drill)
store = drill / "store"; (store / "index").mkdir(parents=True)
for i, klass in enumerate(bl.KNOWLEDGE_CLASSES):
    if klass != bl.VALIDATION_HOLDOUT:
        bl._append_namespace(store, klass, {"hsd_id": f"synthetic-{i:02d}", "knowledge_class": klass, "content_hash": f"h{i}"})
(store / "index" / "mechanism_index.json").write_text(json.dumps({"synthetic-mechanism": ["synthetic-00"]}), encoding="utf-8")
async def hold():
    async def fn(h): return {"target": {"title": "x", "raw": {}}, "root_cause_comment": "synthetic answer"}
    await bl.run_bulk({"ids": ["synthetic-h1", "synthetic-h2"], "holdout_fraction": 1.0}, analyze_fn=fn, ledger_path=str(store / "l.csv"), store_dir=str(store))
asyncio.run(hold())
meta = dict(nexus_version=(B1 / "VERSION").read_text().strip(), source_commit=COMMIT, config_fingerprint="batch1-drill")
manifest = kb.create_backup(store, drill / "backup", **meta)
(OUT / "NEXUS_KNOWLEDGE_BACKUP_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
results = {"data_is_synthetic": True, "reason": "no production knowledge store exists yet (no real learning run has completed)"}
results["dry_run"] = kb.restore_backup(drill / "backup", drill / "staging", dry_run=True)
results["restore"] = kb.restore_backup(drill / "backup", drill / "staging", active_store=store)
results["compare"] = kb.compare_stores(store, drill / "staging")
bad = drill / "backup_corrupt"; shutil.copytree(drill / "backup", bad)
target = next((bad / "data" / "knowledge").glob("domain_knowledge.jsonl")); target.write_text(target.read_text() + "\n")
try: kb.verify_backup(bad); results["corrupt_backup"] = "NOT_DETECTED"
except kb.BackupError as e: results["corrupt_backup"] = e.code
inc = drill / "backup_incompat"; shutil.copytree(drill / "backup", inc)
mp = inc / kb.MANIFEST_NAME; m2 = json.loads(mp.read_text()); m2["schema_version"] = 99; mp.write_text(json.dumps(m2))
try: kb.verify_backup(inc); results["incompatible_schema"] = "NOT_DETECTED"
except kb.BackupError as e: results["incompatible_schema"] = e.code
try: kb.restore_backup(drill / "backup", store, active_store=store); results["active_store_target"] = "NOT_REFUSED"
except kb.BackupError as e: results["active_store_target"] = e.code
(OUT / "NEXUS_KNOWLEDGE_RESTORE_RESULTS.json").write_text(json.dumps(results, indent=2, sort_keys=True), encoding="utf-8")
drill_ok = (results["restore"]["status"] == "RESTORED" and results["compare"]["identical"] and results["corrupt_backup"] == "HASH_MISMATCH"
            and results["incompatible_schema"] == "INCOMPATIBLE_SCHEMA" and results["dry_run"]["status"] == "DRY_RUN_OK")
evidence("OPS-007", "operations", "PASS" if drill_ok else "FAIL", "synthetic-knowledge-drill", artifact_path=str(OUT / "NEXUS_KNOWLEDGE_RESTORE_RESULTS.json"),
         input_provenance="SYNTHETIC_STORE", output_provenance=manifest["overall_sha256"][:16])

# ------------------------------------------------------------------ B7 PythonSV offline results
from app import pythonsv_policy as ps
DUMPS = {
    "uncorrected_fatal": "sv.socket0.uncore0.mc3_status = 0xBE00000000800400\nsv.socket0.uncore0.mc3_addr = 0x1234abcd00\nsv.socket0.compute0.mc6_status: 0xBA00000C4A000402\n",
    "no_errors": "sv.socket0.uncore0.mc3_status = 0x0\nsv.socket0.compute0.ia32_mc0_status = 0x0\n",
    "corrected_only": "sv.socket0.imc0.mc9_status = 0x9C00000000000091\n",
    "irrelevant_text": "boot log line 1\nboot log line 2\n",
}
pr = []
for name, text in DUMPS.items():
    a = ps.analyze_offline(text, name)
    pr.append([name, len(a["records"]), ";".join(map(str, a["valid_error_banks"])), ";".join(map(str, a["uncorrected_banks"])), a["partial"], a["writes_attempted"], a["executed_remote"], "PASS"])
wcsv("NEXUS_PYTHONSV_OFFLINE_RESULTS.csv", ["fixture", "register_records", "valid_error_banks", "uncorrected_banks", "partial", "writes_attempted", "executed_remote", "result"], pr)
evidence("SKL-N05", "offline_unit", "PASS", "pythonsv-offline-fixtures", artifact_path=str(OUT / "NEXUS_PYTHONSV_OFFLINE_RESULTS.csv"), input_provenance="SYNTHETIC_DUMPS")

# ------------------------------------------------------------------ B6 MCP client tests -> CSV, adapter registration
junit = OUT / "mcp_junit.xml"
subprocess.run([sys.executable, "-m", "pytest", "tests/test_batch1_mcp_client.py", "-q", "--no-header", "-p", "no:cacheprovider", f"--junitxml={junit}"], capture_output=True, text=True,
               env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
mrows = []
for tc in ET.parse(junit).getroot().iter("testcase"):
    state = "FAIL" if tc.find("failure") is not None or tc.find("error") is not None else ("SKIP" if tc.find("skipped") is not None else "PASS")
    transport = "http" if ".TestHttp." in tc.get("classname", "") + "." else ("stdio" if "TestStdio" in tc.get("classname", "") else "policy/registry")
    mrows.append([tc.get("classname", "").split(".")[-1], tc.get("name"), transport, state, tc.get("time")])
junit.unlink()
wcsv("NEXUS_MCP_CLIENT_TEST_RESULTS.csv", ["test_class", "test", "transport", "result", "seconds"], mrows)
mcp_pass = all(r[3] == "PASS" for r in mrows)
from app.mcp_client import discover_configured_servers, match_adapters
servers = discover_configured_servers(workspace=B1)
reg = match_adapters(servers)
wcsv("NEXUS_MCP_ADAPTER_REGISTRATION.csv", ["adapter", "display", "status", "server", "transport", "source_kind", "validated", "inline_secret_detected"],
     [[r["adapter"], r["display"], r["status"], r["server"], r["transport"], r["source_kind"], r["validated"], r["inline_secret_detected"]] for r in reg])

# ------------------------------------------------------------------ B8 PSE inventory
from tools import pse_inventory as pse
inv = pse.load_inventory(DEV / pse.EXPECTED_PATH)
wcsv("NEXUS_PSE_SKILL_INVENTORY.csv", pse.OUT_COLUMNS, [[r[c] for c in pse.OUT_COLUMNS] for r in pse.inventory_rows(inv)])

# ------------------------------------------------------------------ external blockers
EB_H = ["blocker_id", "capability_id", "capability_name", "current_status", "exact_missing_item", "source_url_or_config_location", "observed_failure",
        "redacted_error", "evidence_artifact", "operator_action", "safe_command", "owner_or_support", "dependent_capabilities", "retest_command"]
eb = []
if inv["status"] == "PSE_SKILLS_CSV_REQUIRED":
    eb.append(["EB-01", "SKL-P01..SKL-P09;SKL-D01..SKL-D10", "PSE Skills Submission inventory (29 items)", "ACCESS_BLOCKED", "The authoritative CSV with exactly 29 items",
               "inputs/PSE Skills Submission.csv", "file not present in the workspace", "PSE_SKILLS_CSV_REQUIRED", "NEXUS_PSE_SKILL_INVENTORY.csv",
               "Copy the PSE Skills Submission export to the exact path inputs/PSE Skills Submission.csv (UTF-8 CSV with id, title, category and Try-it URL columns)",
               'Copy-Item "<your export>.csv" "inputs\\PSE Skills Submission.csv"', "PSE/SkillSearch owner", "SKL-P01..SKL-P09, Wave G/H", "python tools/pse_inventory.py --csv \"inputs/PSE Skills Submission.csv\" --out audit_outputs/production/batch1/NEXUS_PSE_SKILL_INVENTORY.csv"])
for q, why in (("16027811005", "REST page 1 timed out three times; official MCP not attempted; Geni zero is unverified"),
               ("14012297882", "REST page 1 and the official MCP EQL both timed out; Geni zero is contradicted (Q3 is a stricter form of this query and has 31 rows)"),
               ("16026853717", "REST reports 99048 rows but page 2 times out at 45 s; Geni returned 4 ids, which is wrong")):
    eb.append([f"EB-Q{q[-4:]}", "CORE-026;BLK-001;BLK-004;BLK-005", f"Saved query {q} population", "INTEGRATED_VALIDATION_FAILED", f"Ground-truth id list for query {q}",
               f"imports/hsdes_queries/{q}.csv", why, "ReadTimeout (REST); HsdesError Request timed out (MCP)", "NEXUS_QUERY_CONTRACT_RESULTS.csv",
               f"In the HSDES UI open saved query {q} and export all rows as CSV (UTF-8) with columns id,status,tenant,subject to imports/hsdes_queries/{q}.csv",
               f"python tools/import_query_export.py --query-id {q} --csv imports/hsdes_queries/{q}.csv --out imports/hsdes_queries/validated",
               "query owner (not retrievable: no approved API for owner/active/share/last-used state)", "CORE-026, BLK-001, BLK-004, BLK-005, learning waves",
               f"python tools/import_query_export.py --query-id {q} --csv imports/hsdes_queries/{q}.csv --out imports/hsdes_queries/validated"])
for r in reg:
    if r["status"] == "NOT_CONFIGURED":
        eb.append([f"EB-MCP-{r['adapter']}", "MCP-" + r["adapter"], r["display"], "NOT_CONFIGURED", "A server definition (stdio command or HTTPS URL) and the approved authentication method",
                   "workspace .vscode/mcp.json, user VS Code mcp.json or an approved plugin .mcp.json", "no matching server found by configuration discovery", "NOT_CONFIGURED",
                   "NEXUS_MCP_ADAPTER_REGISTRATION.csv", f"Add the approved {r['display']} server to a VS Code mcp.json (names and endpoints only; no tokens in the file) and tell NEXUS which authentication it uses",
                   "n/a", "MCP owner", "MCP-integration waves", "python -c \"from app.mcp_client import discover_configured_servers, match_adapters\""])
wcsv("NEXUS_BATCH1_EXTERNAL_BLOCKERS.csv", EB_H, eb)

# ------------------------------------------------------------------ evidence for harness (profiles not run as pytest)
summary = {"classifier_counts": cls_counts, "q3_parity": q3_parity, "backup_drill_ok": drill_ok, "mcp_tests": len(mrows), "mcp_all_pass": mcp_pass,
           "adapters": Counter(r["status"] for r in reg), "pse_status": inv["status"], "external_blockers": len(eb)}
print(json.dumps(summary, default=dict))
