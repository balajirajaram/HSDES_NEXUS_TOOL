import re, sys
p = sys.argv[1]
lines = open(p, encoding="utf-8-sig").read().split("\n")
out = []
for ln in lines:
    if ln.startswith('R("SKL-N05"'):
        ln = ('R("SKL-N05", "PythonSV read-only register collection adapter", "LIVE_DEBUG", "AIDD", "app/pythonsv_policy.py;app/skill_adapters.py:pythonsv_readonly", '
              '"Offline decode of supplied dumps plus a gated live read-only mode", Y, ["app/pythonsv_policy.py", "app/skill_adapters.py"], Y, N, Y, Y, Y, '
              '"NEXUS_PYTHONSV_LIVE_READONLY;NEXUS_PYTHONSV_RUNTIME_AUTHORIZED", "OFF", "DIRECT_MACHINE_EVIDENCE", Y, "PythonSV runtime for live mode only", Y, Y, N, N, '
              '"pythonsv", "NO", NC, "Batch 1: OFFLINE_ARTIFACT mode implemented and qualified on synthetic fixtures; LIVE_READ_ONLY implemented, default OFF, not live-qualified. '
              'PythonSV stays required.", "Live read-only qualification with an operator-approved host, actor and authorization")')
    elif ln.startswith('    ("BLK-006"'):
        ln = ('    ("BLK-006", "Value classification (HIGH/MEDIUM/LOW) before retrieval", "app/value_classifier.py", "value_classifier", NI, '
              '"Batch 1: deterministic classifier implemented with 17 tests; metadata smoke run on 35 HSDs; not yet run on machine evidence", '
              '"Run on retrieved evidence in the learning waves"),')
    elif ln.startswith('R("OPS-007"'):
        ln = ('R("OPS-007", "Knowledge backup and restore", "OPERATIONS", "NEXUS", "app/knowledge_backup.py", "Recover knowledge stores", Y, ["app/knowledge_backup.py"], '
              'Y, Y, Y, "N/A", "N/A", "", "ON", "N/A", "N/A", "", N, N, N, N, "knowledge_backup", "NO", NI, '
              '"Batch 1: implemented with 9 tests; backup, isolated restore, corruption and schema-mismatch drills passed on a SYNTHETIC store (no real knowledge exists yet)", '
              '"Drill on a store produced by a real learning run")')
    out.append(ln)
text = "\n".join(out)
marker = "ids = [r[0] for r in ROWS]"
override = '''
# ---- Evidence-derived status (Batch 1): statuses may only change through the harness index ----
_idx = os.environ.get("NEXUS_EVIDENCE_INDEX")
if _idx and os.path.isfile(_idx):
    import json as _json
    _cap = _json.load(open(_idx, encoding="utf-8"))["capabilities"]
    _ci = {"id": 0}
    for r in ROWS:
        e = _cap.get(r[0])
        if e and e["derived_status"] in (PV, IVF, INQ):
            r[26] = e["derived_status"]
            r[27] = (r[27] + " | " if r[27] else "") + "harness: passed=" + ",".join(e["passed"]) + " failed=" + ",".join(e["failed"]) + " missing=" + ",".join(e["missing"])
'''
text = text.replace(marker, override + "\n" + marker, 1)
open(p, "w", encoding="utf-8").write(text)
print("patched")
