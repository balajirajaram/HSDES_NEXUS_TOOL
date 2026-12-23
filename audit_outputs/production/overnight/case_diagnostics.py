"""Offline scorer-side diagnostics. Never import this module into the analyzer."""
import asyncio
import csv
import subprocess
import sys
from pathlib import Path

repo = Path.cwd().resolve()
expected = '1b1cfd2266e776b410e336d1a9a3255192d51b92'
if subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != expected:
    raise SystemExit('Candidate mismatch')
sys.path.insert(0, str(repo))
from tools import rca_benchmark as benchmark


async def main():
    cases = benchmark._load_cases(repo / 'golden_cases')
    rows = []
    for case in cases:
        row = await benchmark._score_fixture_case(case)
        mismatches = [stage for key, stage in [('bank_ok', 'BANK'), ('mcacod_ok', 'MCACOD'),
                      ('mscod_ok', 'MSCOD'), ('reporting_ok', 'REPORTING_IP')]
                      if row.get(key) is False]
        stage = ('NO_EVIDENCE' if row.get('insufficient_evidence') else
                 mismatches[0] if mismatches else
                 'OWNER_NORMALIZATION' if row['false_attr'] and row['normalized_owner_ok'] else
                 'OWNER_UNRESOLVED' if row['false_attr'] else row.get('outcome_bucket', 'UNKNOWN'))
        rows.append(dict(commit=expected, fixture=case['_file'], hsd=case['hsd_id'], first_comparable_difference=stage,
                         other_comparable_differences=';'.join(mismatches[1:]), named=row['named_owner'],
                         false_attribution=row['false_attr'], false_confirmed=row['false_confirmed'],
                         strict=row['owner_ok'], normalized=row['normalized_owner_ok'],
                         core=row['core_rca_pass'], full=row['full_field_pass'],
                         causal_adjudication='NOT_ESTABLISHED'))
    if len(rows) != 48 or len({row['fixture'] for row in rows}) != len(rows):
        raise RuntimeError('Unexpected fixture population')
    with (Path(__file__).parent / expected[:7] / 'NEXUS_CORE_RCA_CASE_DIAGNOSTICS.csv').open('x', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print('cases', len(rows), 'false attributions', sum(row['false_attribution'] for row in rows))


if __name__ == '__main__':
    asyncio.run(main())