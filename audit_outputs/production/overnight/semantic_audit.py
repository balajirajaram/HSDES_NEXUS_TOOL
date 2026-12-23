import asyncio
import csv
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

root = Path.cwd()
destination = Path(sys.argv[1])
commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
if not commit.startswith(destination.name):
    raise RuntimeError('Candidate mismatch')
sys.path.insert(0, str(root))
from tools import rca_benchmark as scorer


async def audit():
    prior = destination.parent / '6cd6f71' / 'NEXUS_CORE_RCA_FALSE_ATTRIBUTIONS.csv'
    with prior.open(encoding='utf-8-sig') as stream:
        old = {row['fixture']: row for row in csv.DictReader(stream)}
    rows = []
    analyze = scorer.analyze
    for case in scorer._load_cases(root / 'golden_cases'):
        captures = []

        async def capture(*args, **kwargs):
            assert kwargs['offline_mode'] and not kwargs['fetch_attachments']
            result = await analyze(*args, **kwargs)
            captures.append(result)
            return result

        with patch.object(scorer, 'analyze', capture):
            score = await scorer._score_fixture_case(case)
        result = captures[0] if captures else {}
        own = scorer.extract_ownership(result)
        ev = ((result.get('log_findings') or {}).get('decoded') or {}).get('evidence') or {}
        selected = ev.get('mc_status') or {}
        previous = old.get(case['_file'], {})
        reporter = own['reporting_ip']
        context = selected.get('context') or ''
        status = selected.get('status') or ''
        offset = max(0, context.lower().find(status.lower().removeprefix('0x')))
        excerpt = context[max(0, offset - 100):offset + 80]
        candidates = sorted({record.get('bank_unit') for record in ev.get('mca_records', []) if record.get('bank_unit')})
        if not result:
            reporter_review = 'FIXTURE_EVIDENCE_INSUFFICIENT'
        elif not reporter:
            reporter_review = 'MULTIPLE_REPORTING_IP_CANDIDATES' if len(candidates) > 1 else 'REPORTING_IP_NOT_ESTABLISHED'
        elif '/' in reporter and '|UBOX' not in excerpt.upper():
            reporter_review = 'SPECIFICATION_REQUIRED'
        else:
            reporter_review = 'REPORTING_IP_PROVEN'
        sources = scorer.label_provenance(case)
        rows.append(dict(commit=commit, fixture=case['_file'], platform=case['platform'], bank=selected.get('bank'),
                         bank_index=selected.get('bank_index'), mcacod=selected.get('mcacod'), mscod=selected.get('mscod'),
                         status=status, machine_evidence=excerpt, first_event=own['first_error'] or 'NOT_ESTABLISHED',
                         reporter_candidate=reporter, reporter_review=reporter_review, machine_reporters=json.dumps(candidates),
                         reporter_provenance=json.dumps(ev.get('bank_map_source') or {}),
                         originating_ip=own['originating_ip'], originating_state=own['originating_ip_state'],
                         causal_component=own['causal_component'], causal_state=own['causal_component_state'],
                         causal_provenance=json.dumps(own['causal_component_evidence']), owner_candidate=own['owner'],
                         owner_state=own['owner_state'], owner_provenance=json.dumps(own['owner_evidence']),
                         historical_owner_label=case['expected_owner'], historical_reference=case['evidence'].get('validation_source'),
                         expected_owner=case['expected_owner'], expected_reporter=case.get('expected_reporting_ip'),
                         expected_first_error=case.get('expected_first_error'), expected_bank=case.get('expected_bank'),
                         comparison_state='MACHINE_COMPARABLE' if score.get('reporting_ok') is not None else 'REPORTING_IP_LABEL_NOT_MACHINE_GROUNDED',
                         prior_first_broken_stage=previous.get('first_wrong_stage'), prior_case_rationale=previous.get('rationale'),
                         semantic_class='CONTRADICTORY_OWNERSHIP' if own['owner_state']=='OWNER_CONTRADICTION' else 'OWNER_PROVEN' if own['owner'] else 'REPORTER_ONLY' if reporter else 'OWNER_NOT_ESTABLISHED',
                         **{field+'_source': source for field, source in sources.items()}))
    assert len(rows) == len({row['fixture'] for row in rows}) == 48
    for filename, subset in [('label_and_role_audit.csv', rows), ('prior_13_semantic_audit.csv', [row for row in rows if row['fixture'] in old])]:
        with (destination / filename).open('x', newline='', encoding='utf-8') as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(subset)
        print(filename, len(subset))


asyncio.run(audit())