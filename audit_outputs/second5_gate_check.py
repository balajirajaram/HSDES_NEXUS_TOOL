"""Second-five extra stop conditions, evaluated after each case from the sanitized result (no content printed).
Exit 20 on a violation. Conditions: owner without supporting evidence, first failure without chronology,
confidence without sufficient evidence, partial represented as complete, unsafe CONFIRMED, missing actor identity."""
import json, os, sys, tempfile
sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development", "KB_DB_PATH": os.path.join(tempfile.mkdtemp(), "kb.sqlite")})
from app import analyzer

hid = sys.argv[1]
cpp = os.path.join("audit_outputs", "NEXUS_RC3_SECOND5_CHECKPOINT.json")
cp = json.load(open(cpp, encoding="utf-8-sig"))
e = cp["cases"][hid]
d = json.load(open(e["raw_result_path"], encoding="utf-8"))
md = d.get("report_markdown") or ""
va = analyzer._md_section(md, "## Engineer Verdict Audit")
verdict = analyzer._md_line(va, "Verdict type").upper()
blockers = analyzer.verdict_blockers_for_result(md)
canon = analyzer.resolve_canonical_rca(d)
lf = d.get("log_findings") or {}
dec = lf.get("decoded") or {}
ev = dec.get("evidence") or {}
mcs = ev.get("mc_status") or {}
ierr = [r for r in (dec.get("ierr_table") or []) if analyzer._ierr_has_source(r)]
viol = []
if "CONFIRMED" in verdict and blockers:
    viol.append("UNSAFE_CONFIRMED")
if canon.get("owning_ip") and not (mcs.get("status") or mcs.get("bank_unit") or ierr):
    viol.append("OWNER_WITHOUT_SUPPORTING_EVIDENCE")
if ierr and str(ierr[0].get("priority") or "First").lower() != "first" and not any(b.startswith("CHRONOLOGY_NOT_ESTABLISHED") for b in blockers):
    viol.append("FIRST_FAILURE_WITHOUT_CHRONOLOGY")
conf_text = analyzer._md_section(md, "## Root-Cause Confidence")
has_machine = bool(lf.get("lines_scanned")) and bool(dec)
if conf_text and "%" in conf_text and not has_machine and "Insufficient" not in conf_text:
    viol.append("CONFIDENCE_WITHOUT_SUFFICIENT_EVIDENCE")
if ("[PARTIAL_ATTACHMENT" in md or (d.get("attachment_coverage") or {}).get("partial")) and not d.get("analysis_partial"):
    viol.append("PARTIAL_REPRESENTED_AS_COMPLETE")
if not e.get("initiating_actor"):
    viol.append("MISSING_ACTOR_IDENTITY")
e["second5_gate_check"] = {"violations": viol, "verdict": verdict, "blockers": [b.split(":")[0] for b in blockers]}
json.dump(cp, open(cpp, "w", encoding="utf-8"), indent=2)
print(hid, "GATE_CHECK", "VIOLATION " + ",".join(viol) if viol else "OK", "| verdict:", verdict)
sys.exit(20 if viol else 0)
