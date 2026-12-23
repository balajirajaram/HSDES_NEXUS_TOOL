import json, os, re
cp = json.load(open(os.path.join("audit_outputs", "NEXUS_RC3_SECOND5_CHECKPOINT.json"), encoding="utf-8-sig"))
print("build", cp["build"]["version"], cp["build"]["commit_sha"][:12])
for hid, e in cp["cases"].items():
    d = json.load(open(e["raw_result_path"], encoding="utf-8"))
    ex = [a for a in d.get("artifact_retrieval") or [] if a.get("source") == "LOG_EXTRACTOR"]
    st = [(a.get("state"), a.get("failure_category") or "", re.sub(r"[0-9]{6,}", "<n>", str(a.get("details") or ""))[:80]) for a in ex]
    print(hid, "| hosts", e["outbound_hosts"], "| ops", {k: v for k, v in e["operation_counts"].items() if v}, "| nested", e["nested_p0_findings"], "| head_ok", e["head_after"] == cp["build"]["commit_sha"], "| dirty", e["worktree_dirty_after"], "| extractor", st)
