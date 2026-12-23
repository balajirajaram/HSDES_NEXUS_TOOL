import json, os
cp = json.load(open(os.path.join("audit_outputs", "NEXUS_RC3_CANARY_CHECKPOINT.json"), encoding="utf-8"))
for hid, e in cp["cases"].items():
    print("=====", hid, e["status"], "runtime_s", e["runtime_s"], "http", e["http_status"], "timed_out", e["timed_out"])
    print("client_error:", e["client_error"])
    print("ops:", {k: v for k, v in e["operation_counts"].items() if v}, "writes", e["writes_attempted"], "posts", e["posting_attempted"], "ssh", e["ssh_attempted"])
    print("hosts:", e["outbound_hosts"], "actor:", e["initiating_actor"], "analysis_partial:", e["analysis_partial"])
    print("nested_p0:", e["nested_p0_findings"])
    print("secret_findings:", e["secret_findings"], "dirty_after:", e["worktree_dirty_after"], "head_ok:", e["head_after"] == cp["build"]["commit_sha"])
    print("stages:", [(s["stage"], s["seconds"]) for s in e["stage_timings_s"]])
    raw = e.get("raw_result_path")
    if raw and os.path.exists(raw):
        d = json.load(open(raw, encoding="utf-8"))
        md = d.get("report_markdown") or ""
        i = md.find("## Engineer Verdict Audit")
        sec = md[i:i + 1400] if i >= 0 else ""
        for line in sec.splitlines():
            if any(k in line for k in ("Verdict type", "Verdict gate", "Reason")):
                print("  ", line[:300])
        print("  platform:", d.get("platform"), "attachments_fetched:", d.get("attachments_fetched"), "coverage:", {k: (v if not isinstance(v, list) else len(v)) for k, v in (d.get("attachment_coverage") or {}).items() if k != "coverage_limit"})
        for a in d.get("artifact_retrieval") or []:
            print("   art:", a.get("source"), a.get("state"), a.get("failure_category"), "partial=", a.get("partial"))

