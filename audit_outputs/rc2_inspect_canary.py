"""Offline, read-only structural inspection of the saved canary result (no HSDES calls)."""
import json
import os
import re
import sys

path = os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "data", "runs", "canary_16031734105.json")
d = json.load(open(path, encoding="utf-8"))
print("top keys:", list(d.keys())[:40])
r = d.get("result") or d
print("result keys:", [k for k in r.keys()][:60])
md = r.get("report_markdown") or ""
print("report len", len(md))
for hdr in ("## Engineer Verdict Audit", "## Root-Cause Confidence", "## RCA Scorecard"):
    i = md.find(hdr)
    print("----", hdr, i)
    if i >= 0:
        print(md[i:i + 900])
lf = r.get("log_findings") or {}
dec = lf.get("decoded") or {}
ev = dec.get("evidence") or {}
print("lines_scanned", lf.get("lines_scanned"))
print("mc_status", json.dumps(ev.get("mc_status"))[:600])
print("primary_bank_state", ev.get("primary_bank_state"), "bank_map_state", ev.get("bank_map_state"))
print("ierr_table", json.dumps(dec.get("ierr_table"))[:800])
print("hypotheses", json.dumps(dec.get("hypotheses"))[:600])
for it in r.get("artifact_retrieval") or []:
    print("ART", {k: (str(v)[:160]) for k, v in it.items() if k != "content"})
print("attachments_fetched", r.get("attachments_fetched"), "analysis_partial", r.get("analysis_partial"))
print("attachment_files", [str(x)[:140] for x in (r.get("attachment_files") or [])])
print("platform", r.get("platform"), "family", r.get("family"))
tgt = r.get("target") or {}
print("target family/platform/title", tgt.get("family"), tgt.get("platform"), str(tgt.get("title"))[:80])
