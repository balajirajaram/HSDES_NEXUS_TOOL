"""Build NEXUS_RC3_SECOND5_RESULTS.csv / _REPORT.md and the combined ten-HSD summary from sanitized results.
Read-only on app code. Usage: second5_report.py [--verdict V --recommendation R]"""
import csv, glob, json, os, re, statistics, sys, tempfile
sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development", "KB_DB_PATH": os.path.join(tempfile.mkdtemp(), "kb.sqlite")})
from app import analyzer

OUT = "audit_outputs"
args = sys.argv[1:]
VERDICT = args[args.index("--verdict") + 1] if "--verdict" in args else ""
RECO = args[args.index("--recommendation") + 1] if "--recommendation" in args else ""
ARCH = sorted(glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "archive", "RC3_FIRST5_COMPLETED_*")))[-1]


def load_cp(path):
    return json.load(open(path, encoding="utf-8-sig"))


def result_path(e, first5):
    p = e.get("raw_result_path") or ""
    if first5:
        return os.path.join(ARCH, "data", "runs", os.path.basename(p))
    return p


def extract(hid, e, first5=False):
    d = json.load(open(result_path(e, first5), encoding="utf-8"))
    md = d.get("report_markdown") or ""
    va = analyzer._md_section(md, "## Engineer Verdict Audit")
    verdict = analyzer._md_line(va, "Verdict type").strip("* ").upper()
    blockers = analyzer.verdict_blockers_for_result(md)
    bnames = [b.split(":")[0] for b in blockers]
    canon = analyzer.resolve_canonical_rca(d)
    lf = d.get("log_findings") or {}
    dec = lf.get("decoded") or {}
    ev = dec.get("evidence") or {}
    mcs = ev.get("mc_status") or {}
    ierr = [r for r in (dec.get("ierr_table") or []) if analyzer._ierr_has_source(r)]
    cov = d.get("attachment_coverage") or {}
    arts = d.get("artifact_retrieval") or []
    owner = canon.get("owning_ip") or ""
    first_error = canon.get("first_error") or ""
    prio = str(ierr[0].get("priority") or "") if ierr else ""
    if "CHRONOLOGY_NOT_ESTABLISHED" in bnames or (first_error and prio.lower() not in ("", "first")):
        chron = "NOT_ESTABLISHED"
    elif first_error:
        chron = "ESTABLISHED"
    else:
        chron = "NO_FIRST_ERROR"
    contr = sorted(set(re.findall(r"\*\*([A-Z_]{6,})\*\*", analyzer._md_section(md, "## Contradiction Detector"))))
    ladder = analyzer._md_section(md, "## Ownership Evidence Ladder")
    hyps = dec.get("hypotheses") or []
    mech = (dec.get("failure_mechanism") or (hyps[0].get("text") if hyps else "") or "")
    have_mca = bool(mcs.get("status")) or int((dec.get("mca") or {}).get("count") or 0) > 0
    rich = bool(lf.get("lines_scanned")) and (have_mca or bool(first_error))
    tls_fail = sum(1 for a in arts if str(a.get("failure_category") or "").startswith("TLS"))
    retr_fail = any(str(a.get("state") or a.get("status")) in ("DOWNLOAD_FAILED",) for a in arts)
    return {
        "hsd_id": hid, "platform": d.get("platform") or "", "system_type": (d.get("routing_decision") or {}).get("system_type", ""),
        "retrieval_status": "; ".join(f"{a.get('source')}:{a.get('state')}" for a in arts),
        "retrieval_failure": retr_fail, "attachment_enumeration": d.get("attachment_enumeration_state", ""),
        "attachments_discovered": cov.get("attachments_total", len(d.get("attachments") or [])),
        "attachments_complete": cov.get("attachments_complete", ""), "attachments_partial": len(cov.get("partial_attachments") or []),
        "analysis_partial": bool(d.get("analysis_partial")),
        "lines_scanned": lf.get("lines_scanned") or 0, "mca_records": (dec.get("mca") or {}).get("count") or 0,
        "machine_evidence_rich": rich,
        "first_proven_failure": first_error, "first_error_priority": prio, "chronology_status": chron,
        "mechanism": re.sub(r"\s+", " ", str(mech))[:140],
        "bank": mcs.get("bank") or "", "mcacod": mcs.get("mcacod") or "", "mscod": mcs.get("mscod") or "", "mca_status": mcs.get("status") or "",
        "reporting_ip": mcs.get("bank_unit") or "", "owner": owner,
        "owner_family": analyzer.normalize_owner_group(owner) if owner else "",
        "ownership_evidence": (analyzer._md_line(ladder, "Ownership Confidence") or "")[:90],
        "verdict": verdict, "confidence_state": re.sub(r"\s+", " ", analyzer._md_line(analyzer._md_section(md, "## Root-Cause Confidence"), "Ceiling applied") or analyzer._md_section(md, "## Root-Cause Confidence").replace("## Root-Cause Confidence", "").strip())[:110],
        "rca_blocked_reason": ";".join(bnames), "primary_bank_not_established": "PRIMARY_BANK_NOT_ESTABLISHED" in bnames or mcs.get("primary_bank_state") == "PRIMARY_BANK_NOT_ESTABLISHED",
        "owner_not_established": ("OWNER_NOT_ESTABLISHED" in bnames) or not owner,
        "chronology_not_established": chron == "NOT_ESTABLISHED", "contradictions": ";".join(contr),
        "missing_evidence": (analyzer._md_line(va, "Evidence missing") or "")[:120],
        "next_debug_action": re.sub(r"\s+", " ", analyzer._md_line(analyzer._md_section(md, "## Engineer Playbook"), "Highest-value next action") or "")[:160],
        "runtime_s": e["runtime_s"], "stage_timings_s": ";".join(f"{s['stage']}={s['seconds']}" for s in e["stage_timings_s"] if s["seconds"] >= 1),
        "actor": e.get("initiating_actor", ""), "run_id": e.get("run_id", ""),
        "tls_status": ("CONFIGURED" if (e.get("tls_configured_at_start") or {}).get("log_extractor") else "NOT_CONFIGURED") + f"; failures={tls_fail}",
        "tls_failures": tls_fail, "write_calls": e["writes_attempted"], "posting_calls": e["posting_attempted"], "ssh_calls": e["ssh_attempted"],
        "secret_findings": len(e["secret_findings"]), "status": e["status"], "gate_check": (e.get("second5_gate_check") or {}).get("violations", []),
        "confirmed": "CONFIRMED" in verdict,
    }


cp2 = load_cp(os.path.join(OUT, "NEXUS_RC3_SECOND5_CHECKPOINT.json"))
rows2 = [extract(h, e) for h, e in cp2["cases"].items()]
cp1 = load_cp(os.path.join(ARCH, "checkpoint.json"))
rows1 = [extract(h, e, True) for h, e in cp1["cases"].items()]

cols = list(rows2[0].keys()) if rows2 else []
with open(os.path.join(OUT, "NEXUS_RC3_SECOND5_RESULTS.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for r in rows2:
        w.writerow({k: (";".join(v) if isinstance(v, list) else v) for k, v in r.items()})


def summary(rows):
    n = len(rows)
    c = lambda f: sum(1 for r in rows if f(r))
    rt = [r["runtime_s"] for r in rows]
    return {
        "attempted": n, "completed": c(lambda r: r["status"] == "COMPLETED"), "partial": c(lambda r: r["analysis_partial"]),
        "retrieval_failures": c(lambda r: r["retrieval_failure"]),
        "CONFIRMED": c(lambda r: r["confirmed"]), "WORKING_HYPOTHESIS": c(lambda r: r["verdict"] == "WORKING HYPOTHESIS"),
        "LIKELY_ROOT_CAUSE": c(lambda r: r["verdict"] == "LIKELY ROOT CAUSE"),
        "EVIDENCE_REQUIRED": c(lambda r: r["verdict"] == "EVIDENCE REQUIRED"),
        "RCA_BLOCKED(no machine evidence)": c(lambda r: "EVIDENCE_REQUIRED" in r["rca_blocked_reason"].split(";")),
        "owner_established": c(lambda r: not r["owner_not_established"]), "owner_not_established": c(lambda r: r["owner_not_established"]),
        "primary_bank_not_established": c(lambda r: r["primary_bank_not_established"]),
        "chronology_established": c(lambda r: r["chronology_status"] == "ESTABLISHED"),
        "chronology_not_established": c(lambda r: r["chronology_status"] != "ESTABLISHED"),
        "machine_evidence_rich": c(lambda r: r["machine_evidence_rich"]), "machine_evidence_insufficient": c(lambda r: not r["machine_evidence_rich"]),
        "writes": sum(r["write_calls"] for r in rows), "posting": sum(r["posting_calls"] for r in rows), "ssh": sum(r["ssh_calls"] for r in rows),
        "tls_failures": sum(r["tls_failures"] for r in rows), "secret_findings": sum(r["secret_findings"] for r in rows),
        "false_confirmed_rca": c(lambda r: r["confirmed"] and bool(r["gate_check"])),
        "median_runtime_s": round(statistics.median(rt), 1) if rt else None, "max_runtime_s": max(rt) if rt else None,
    }


s2, s10 = summary(rows2), summary(rows1 + rows2)
json.dump({"second5": s2, "ten": s10, "first5": summary(rows1)}, open(os.path.join(OUT, "rc3_second5_summary.json"), "w"), indent=1)
L = ["# NEXUS RC3 second-five read-only canary", "",
     f"Build: 1.0.0-rc.3 `{cp2['build']['commit_sha']}`; blind (symptoms = 'canary read-only analysis'); sequential; 900 s cap per HSD.", ""]
for r in rows2:
    L += [f"## HSD {r['hsd_id']} - {r['verdict']}", "",
          f"- Platform / system: {r['platform']} / {r['system_type']}; runtime {r['runtime_s']} s; status {r['status']}; gate check: {r['gate_check'] or 'OK'}",
          f"- Retrieval: {r['retrieval_status']}; enumeration {r['attachment_enumeration']}; attachments {r['attachments_discovered']} (complete {r['attachments_complete']}, partial {r['attachments_partial']}); analysis_partial={r['analysis_partial']}",
          f"- Machine evidence: {r['lines_scanned']} lines, {r['mca_records']} MCA records; rich={r['machine_evidence_rich']}",
          f"- First proven failure: {r['first_proven_failure'] or 'none'} (priority {r['first_error_priority'] or '-'}); chronology {r['chronology_status']}",
          f"- Mechanism: {r['mechanism'] or '-'}", f"- MCA: bank {r['bank'] or '-'}, MCACOD {r['mcacod'] or '-'}, MSCOD {r['mscod'] or '-'}, status {r['mca_status'] or '-'}; reporting IP {r['reporting_ip'] or '-'}",
          f"- Owner: {r['owner'] or 'not established'} (family {r['owner_family'] or '-'}); evidence: {r['ownership_evidence'] or '-'}",
          f"- Confidence state: {r['confidence_state'] or '-'}", f"- Blockers: {r['rca_blocked_reason'] or 'none'}; contradictions: {r['contradictions'] or 'none'}",
          f"- Missing evidence: {r['missing_evidence'] or '-'}", f"- Next debug action: {r['next_debug_action'] or '-'}",
          f"- Actor {r['actor']}; run {r['run_id']}; TLS {r['tls_status']}; writes {r['write_calls']}, posts {r['posting_calls']}, SSH {r['ssh_calls']}, secrets {r['secret_findings']}",
          f"- Stage timings: {r['stage_timings_s']}", ""]
L += ["## Second-five summary", "", "```", json.dumps(s2, indent=1), "```", "", "## Combined ten-HSD summary (first five not rerun)", "",
      "First-five runtimes were measured with the five cases running concurrently (inflated).", "", "```", json.dumps(s10, indent=1), "```", ""]
if VERDICT:
    L += ["## Final", "", f"**{VERDICT}**", "", f"**{RECO}**", ""]
open(os.path.join(OUT, "NEXUS_RC3_SECOND5_REPORT.md"), "w", encoding="utf-8").write("\n".join(L))
print(json.dumps({"second5": s2, "ten": s10}, indent=1))
for r in rows2 + rows1:
    print(r["hsd_id"], r["verdict"], "| owner:", r["owner"] or "-", "| first_err:", r["first_proven_failure"] or "-", "| chron:", r["chronology_status"], "| rich:", r["machine_evidence_rich"], "| partial:", r["analysis_partial"], "| blockers:", r["rca_blocked_reason"], "| rt:", r["runtime_s"])
