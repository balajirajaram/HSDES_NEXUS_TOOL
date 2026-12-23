import json, os, re, sys, tempfile
sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development", "KB_DB_PATH": os.path.join(tempfile.mkdtemp(), "kb.sqlite")})
from app import analyzer
cp = json.load(open(os.path.join("audit_outputs", "NEXUS_RC3_CANARY_CHECKPOINT.json"), encoding="utf-8-sig"))
print("build:", cp["build"]["version"], cp["build"]["commit_sha"][:12])
tot = {"writes": 0, "posts": 0, "ssh": 0, "tls": 0, "secret": 0, "confirmed": 0, "nested": 0}
for hid, e in cp["cases"].items():
    print("=====", hid, "| status", e["status"], "| runtime_s", e["runtime_s"], "| timed_out", e["timed_out"], "| http", e["http_status"], "| client_error", e["client_error"] or "-")
    oc = {k: v for k, v in e["operation_counts"].items() if v}
    print(" ops:", oc, "| writes", e["writes_attempted"], "posts", e["posting_attempted"], "ssh", e["ssh_attempted"], "| hosts", e["outbound_hosts"])
    print(" actor:", e["initiating_actor"], "| nested_p0:", e["nested_p0_findings"], "| secret:", e["secret_findings"], "| dirty:", e["worktree_dirty_after"], "| head_ok:", e["head_after"] == cp["build"]["commit_sha"])
    print(" stages:", [(s["stage"], s["seconds"]) for s in e["stage_timings_s"] if s["seconds"] >= 5])
    tot["writes"] += e["writes_attempted"]; tot["posts"] += e["posting_attempted"]; tot["ssh"] += e["ssh_attempted"]; tot["secret"] += len(e["secret_findings"]); tot["nested"] += len(e["nested_p0_findings"])
    d = json.load(open(e["raw_result_path"], encoding="utf-8"))
    md = d.get("report_markdown") or ""
    va = analyzer._md_section(md, "## Engineer Verdict Audit")
    verdict = analyzer._md_line(va, "Verdict type"); gate = analyzer._md_line(va, "Verdict gate")
    canon = analyzer.resolve_canonical_rca(d)
    cov = d.get("attachment_coverage") or {}
    print(" platform:", d.get("platform"), "| verdict:", verdict, "| analysis_partial:", d.get("analysis_partial"))
    print(" gate blockers:", [b.split(":")[0] + ":" + (b.split(":")[1] if b.startswith("RETRIEVAL") else "") for b in analyzer.verdict_blockers_for_result(md)])
    print(" attachments: total", cov.get("attachments_total"), "complete", cov.get("attachments_complete"), "partial", len(cov.get("partial_attachments") or []), "failed", len(cov.get("failed_attachments") or []), "| lines_scanned", (d.get("log_findings") or {}).get("lines_scanned"))
    print(" owner:", canon.get("owning_ip") or "-", "| first_error:", canon.get("first_error") or "-", "| socket:", canon.get("socket") or "-", "| conf:", canon.get("confidence"), "| ownership_conf:", str(canon.get("ownership_confidence"))[:40])
    mc = ((d.get("log_findings") or {}).get("decoded") or {}).get("evidence", {}).get("mc_status") or {}
    print(" primary_bank_state:", mc.get("primary_bank_state") or "ESTABLISHED", "| bank:", mc.get("bank"), "| bank_unit:", mc.get("bank_unit"))
    for a in d.get("artifact_retrieval") or []:
        cat = a.get("failure_category")
        if cat and cat.startswith("TLS"): tot["tls"] += 1
        print("  art:", a.get("source"), a.get("state"), cat or "", "http", a.get("http_status") or "")
    if "CONFIRMED" in (verdict or "").upper(): tot["confirmed"] += 1
    print(" report_md sentinel-style same-line password matches:", len(re.findall(r"(?i)\bpassword\b[ \t]*[:=][ \t]*(?!\[REDACTED\])\S{6,}", md)))
print("TOTALS", tot)

