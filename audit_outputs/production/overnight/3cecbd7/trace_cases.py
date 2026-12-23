import asyncio
import csv
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

receipt = Path(__file__).resolve().parent
root = Path.cwd()
commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
if not commit.startswith(receipt.name):
    raise SystemExit('Candidate mismatch')
sys.path.insert(0, str(root))
from tools import rca_benchmark as benchmark


async def main():
    rows = []
    analyze = benchmark.analyze
    for case in benchmark._load_cases(root / 'golden_cases'):
        captures = []

        async def capture(*args, **kwargs):
            if not kwargs['offline_mode'] or kwargs['fetch_attachments']:
                raise RuntimeError('Not fixture-only')
            result = await analyze(*args, **kwargs)
            captures.append(result)
            return result

        with patch.object(benchmark, 'analyze', capture):
            score = await benchmark._score_fixture_case(case)
        result = captures[0] if captures else {}
        ev = ((result.get('log_findings') or {}).get('decoded') or {}).get('evidence') or {}
        selected = ev.get('mc_status') or {}
        status = selected.get('status') or ''
        context = selected.get('context') or ''
        offset = context.lower().find(status.lower().removeprefix('0x')) if status else -1
        excerpt = context[max(0, offset - 75):max(0, offset) + 60] if context else ''
        rows.append(dict(commit=commit, fixture=case['_file'], platform=case['platform'], hsd=case['hsd_id'],
                         false_attr=score['false_attr'], strict=score['owner_ok'], normalized=score['normalized_owner_ok'],
                         core=score['core_rca_pass'], named=score['named_owner'], expected_owner=case['expected_owner'],
                         actual_owner=score['detected_owner'], normalized_expected=benchmark.normalize_owner_group(case['expected_owner']),
                         normalized_actual=benchmark.normalize_owner_group(score['detected_owner']),
                         expected_reporter=case.get('expected_reporting_ip'), actual_reporter=score.get('detected_reporting_ip'),
                         label_validator=case['evidence'].get('validated_by'), bank=selected.get('bank'), bank_index=selected.get('bank_index'),
                         selected_status=status, mcacod=selected.get('mcacod'), mscod=selected.get('mscod'), context_excerpt=excerpt,
                         map_source=json.dumps(ev.get('bank_map_source') or {}, sort_keys=True),
                         primary_state=json.dumps(ev.get('primary_bank_state') or {}, sort_keys=True),
                         first_error=benchmark.extract_ownership(result)['first_error'] if result else '',
                         distinct_records=json.dumps(sorted({(str(rec.get('bank')), str(rec.get('status'))) for rec in ev.get('mca_records', [])})),
                         owner_path='resolve_canonical_rca: bank_unit or first_error, subject to contradiction gate',
                         decoder_path='MCADecoder.parse_log -> log_triage.mc_status -> bank_label',
                         normalization_path='rca_benchmark._normalized_match', title=case.get('title','')[:200]))
    assert len(rows) == len({row['fixture'] for row in rows}) == 48
    with (receipt / 'fixture_trace.csv').open('x', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


asyncio.run(main())