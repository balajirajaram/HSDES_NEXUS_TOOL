"""Offline release evidence aggregation. Never initiate retrieval or read answer keys."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

out = Path(__file__).resolve().parent
old = out.parent / 'batch2'


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def write(name, data):
    with (out / name).open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(key for row in data for key in row)))
        writer.writeheader()
        writer.writerows(data)


def load(name):
    return json.loads((out / name).read_text(encoding='utf-8-sig'))


index = load('NEXUS_CAPABILITY_EVIDENCE_INDEX.json')
commit = index['source_commit']
evidence = index['capabilities']
register = rows(old / 'NEXUS_COMPLETE_FEATURE_REGISTER.csv')
required = [row for row in register if row['required_for_nexus_1_0'] == 'YES']
assert len(required) == len(evidence) == 137 and not index['aborted']
gaps, manifest = [], []
groups = defaultdict(list)
for row in register:
    key = row['capability_id']
    previous = row['current_status']
    row['batch2_status'] = previous
    if key not in evidence:
        row['assessment'] = 'OPTIONAL_NOT_REASSESSED'
        continue
    ev = evidence[key]
    missing = ';'.join(ev['missing'])
    failed = ';'.join(ev['failed'])
    row['assessment'] = 'BATCH3_CURRENT_COMMIT'
    if key == 'MCP-001':
        status, blocker = 'INTEGRATED_VALIDATION_FAILED', 'SECURITY: B3-P0-MCP-TLS'
        action = 'Remediate provider TLS, validate untrusted-peer rejection, then requalify the official live read from this commit.'
    elif ev['derived_status'] == 'PRODUCTION_VALIDATED':
        status, blocker, action = 'PRODUCTION_VALIDATED', '', ''
    else:
        status = 'IMPLEMENTED_NOT_QUALIFIED' if previous == 'PRODUCTION_VALIDATED' else previous
        blocker = row['blocker'] or 'Missing current-commit profile evidence'
        action = row['next_action'] or 'Provide capability-specific evidence for each missing profile.'
    row.update(current_status=status, production_validation='YES' if status == 'PRODUCTION_VALIDATED' else 'NO', blocker=blocker, next_action=action)
    detail = dict(capability_id=key, capability_name=row['capability_name'], source_commit=commit, batch2_status=previous,
                  current_status=status, required_profiles=';'.join(ev['required_profiles']), passed=';'.join(ev['passed']),
                  missing=missing, failed=failed, qualification_exception='INVALID_LIVE_TLS_EVIDENCE' if key=='MCP-001' else '')
    manifest.append(detail)
    if status != 'PRODUCTION_VALIDATED':
        gaps.append(dict(detail, blocker=blocker, closure_action=action, required_retest=missing or failed))
        for group in ev['missing'] + ev['failed']:
            groups[group].append(key)
groups['B3-P0-MCP-TLS'].append('MCP-001')
write('NEXUS_COMPLETE_FEATURE_REGISTER.csv', register)
write('NEXUS_CAPABILITY_EVIDENCE_MANIFEST.csv', manifest)
write('NEXUS_PRODUCTION_GAP_LEDGER.csv', gaps)
write('NEXUS_BLOCKER_DEPENDENCY_GRAPH.csv', [dict(blocker=group, required_count=len(ids), capability_ids=';'.join(ids)) for group,ids in sorted(groups.items())])
for source, dest in [('NEXUS_MCP_INTEGRATION_MATRIX.csv','NEXUS_MCP_INTEGRATION_MATRIX.csv'),('NEXUS_SKILL_STATUS.csv','NEXUS_SKILL_INTEGRATION_MATRIX.csv'),('NEXUS_QUERY_DISCOVERY_STATUS.csv','NEXUS_QUERY_DISCOVERY_STATUS.csv')]:
    matrix = rows(old / source)
    for row in matrix:
        row['prior_state_source'] = 'Batch 2; not a current live validation'
        row['batch3_live_state'] = 'NOT_REQUALIFIED'
        if row.get('mcp') == 'hsdes (official)':
            row['batch3_live_state'] = 'INVALID_LIVE_TLS_EVIDENCE'
        if row.get('label') == 'Q2':
            row['batch3_live_state'] = 'PAUSED_TIME_BUDGET; 300 prior IDs; no new page; live attempt invalid for TLS qualification'
    write(dest, matrix)
cases = load('NEXUS_FLAGS_OFF_CHECKPOINT.json')['cases']
comparison = []
for key, case in cases.items():
    comparison.append(dict(hsd_id=key, deterministic_commit=case['head_after'], deterministic_state=case['status'], http=case['http_status'],
                           runtime_s=case['runtime_s'], writes=case['writes_attempted'], posts=case['posting_attempted'], ssh=case['ssh_attempted'],
                           secret_findings=len(case['secret_findings']), nested_p0=len(case['nested_p0_findings']),
                           agentic_state='NOT_RUN_SECURITY_STOP', comparable='NO', reason='No same-commit final candidate pair'))
write('NEXUS_DETERMINISTIC_VS_AGENTIC.csv', comparison)
write('NEXUS_AGENTIC_ROUTING_VALIDATION.csv', [dict(scope='offline integration', result='PASS', evidence='tests/test_router_analyze_integration.py::TestRouterOn::test_iterative_analyze_records_executed_round_without_confirming'),dict(scope='real HSD final candidate', result='NOT_RUN', evidence='B3-P0-MCP-TLS')])
write('NEXUS_HISTORICAL_LEARNING_STATUS.csv',[dict(scope='Batch 3',state='NOT_QUALIFIED',new_verified_patterns=0,new_verified_fixes=0,holdout_scored=0,reason='No new blinded outcome-bearing wave; prior pilot restore is not learning evidence')])
summary = dict(verdict='FULL_PRODUCTION_BLOCKED',commit=commit,required=len(required),before=dict(Counter(row['batch2_status'] for row in required)),after=dict(Counter(row['current_status'] for row in required)),
               completed_profiles=dict(Counter(row['result_state'] for row in rows(out/'NEXUS_QUALIFICATION_RESULTS.csv'))),
               live_stop='B3-P0-MCP-TLS',flags_off_attempted=len(cases),flags_off_completed=sum(case['http_status']==200 for case in cases.values()),agentic_attempted=0)
assert sum(summary['after'].values())==137 and len(gaps)==137
(out/'NEXUS_BATCH3_SUMMARY.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary))