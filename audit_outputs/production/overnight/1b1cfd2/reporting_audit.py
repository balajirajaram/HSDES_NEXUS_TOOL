import asyncio
import csv
import json
import subprocess
import sys
from pathlib import Path

root = Path.cwd()
receipt = Path(__file__).resolve().parent
commit = '1b1cfd2266e776b410e336d1a9a3255192d51b92'
if subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != commit:
    raise RuntimeError('Candidate mismatch')
sys.path.insert(0, str(root))
from tools import rca_benchmark as scorer


async def audit():
    with (receipt / 'NEXUS_CORE_RCA_CASE_DIAGNOSTICS.csv').open(encoding='utf-8-sig') as source:
        failures = [row for row in csv.DictReader(source) if row['false_attribution'] == 'True']
    if len(failures) != 13 or len({row['fixture'] for row in failures}) != 13:
        raise RuntimeError('Failure population mismatch')
    rows = []
    for failure in failures:
        case = json.loads((root / 'golden_cases' / failure['fixture']).read_text(encoding='utf-8-sig'))
        target, log, source = scorer._fixture_machine_input(case)
        result = await scorer.analyze(case['hsd_id'], 'RCA benchmark', log_text=log, fetch_attachments=False,
                                      target_override=target, offline_mode=True)
        own = scorer.extract_ownership(result)
        score = await scorer._score_result(case, result)
        if not score['false_attr'] or score['reporting_ok'] is not False:
            raise RuntimeError('Scorer result changed')
        decoded = (result.get('log_findings') or {}).get('decoded') or {}
        evidence = decoded.get('evidence') or {}
        status = evidence.get('mc_status') or {}
        validator = case['evidence']['validated_by']
        if validator == 'sighting_central RCA process (Intel)':
            label_source = 'ingest_sandstone_golden.build_case: component_nature -> owner -> expected_reporting_ip'
        elif validator == 'RTL/Silicon validation (bugeco record)':
            label_source = 'ingest_bugeco_golden.build_case: owner -> expected_reporting_ip'
        else:
            raise RuntimeError('Unrecognized label provenance')
        if case['expected_reporting_ip'] != case['expected_owner']:
            raise RuntimeError('Independent reporting label requires review')
        rows.append(dict(commit=commit, fixture=failure['fixture'], hsd=case['hsd_id'], platform=case['platform'],
                         expected_reporting_ip=case['expected_reporting_ip'], actual_reporting_ip=own['reporting_ip'],
                         expected_owner=case['expected_owner'], actual_owner=own['owning_ip'],
                         normalized_expected=scorer.normalize_owner_group(case['expected_owner']),
                         normalized_actual=scorer.normalize_owner_group(own['owning_ip']), bank=own['bank'],
                         bank_index=status.get('bank_index', status.get('Bank_Index', 'NOT_RECORDED_IN_SELECTED_STATUS')),
                         mcacod=own['mcacod'], mscod=own['mscod'], first_event=own['first_error'] or 'NOT_ESTABLISHED',
                         chronology=json.dumps(evidence.get('primary_bank_state') or {}, sort_keys=True),
                         input_source=source, selected_status=status.get('status'),
                         reporting_source=status.get('bank_unit'), decoder_path='log_findings.decoded.evidence.mc_status.bank_unit -> resolve_canonical_rca.reporting_ip',
                         owner_mapping='resolve_canonical_rca: bank_unit or first_error unless sources conflict',
                         normalization='rca_benchmark._normalized_match -> analyzer.normalize_owner_group',
                         expected_label_source=label_source, first_wrong_stage='ANSWER_KEY_AMBIGUITY',
                         scope='Earliest proven defect in reporting-IP comparison; decoder correctness and causal owner not adjudicated by copied owner label'))
    with (receipt / 'NEXUS_REPORTING_IP_AUDIT.csv').open('x', newline='', encoding='utf-8') as destination:
        writer = csv.DictWriter(destination, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print('Reporting-IP comparisons with outcome-derived reference labels:', len(rows))


if __name__ == '__main__':
    asyncio.run(audit())