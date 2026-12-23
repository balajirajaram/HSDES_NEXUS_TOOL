"""Generate static checkpoint artifacts only. Never promote or run a profile."""
import csv
import importlib.metadata
import json
import os
import sys
from pathlib import Path

root = Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else Path(__file__).resolve().parent
repo = Path(os.environ['LOCALAPPDATA']) / 'NEXUS/rc/nexus-overnight'
sys.path.insert(0, str(repo))
from tools import release_integrity as integrity

commit = sys.argv[1] if len(sys.argv) == 3 else 'aa23b95352bf79c17587699be4f9a868c4dd940a'
snapshot = integrity.preflight(repo, worktree_list=False)
if (snapshot['commit'], snapshot['starting_tree_state']) != (commit, 'CLEAN'):
    raise ValueError('Unexpected checkout')


def emit(name, value):
    with (root / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)


with (root / 'inventory/NEXUS_QUALIFICATION_RESULTS.csv').open(encoding='utf-8', newline='') as stream:
    rows = list(csv.DictReader(stream))
slots = {(row['capability_id'], row['validation_profile']) for row in rows}
with (root / 'profiles.csv').open(encoding='utf-8', newline='') as stream:
    manifest = list(csv.DictReader(stream))
required = {(row['capability_id'], profile) for row in manifest for profile in row['required_profiles'].split(';')}
if slots != required or len(manifest) != 142 or len(slots) != len(rows) or len(rows) != 500:
    raise ValueError('Incomplete profile inventory')
if any(row['source_commit'] != commit or row['result_state'] != 'NOT_RUN' for row in rows):
    raise ValueError('Unexpected result or source')

evidence = {'skill_offline': 'LOCAL_PINNED_SKILL_FIXTURE', 'operations': 'LOCAL_OPERATIONS_DRILL',
            'real_hsd': 'REAL_HSD_VALIDATION_REQUIRED', 'live_read_only': 'LIVE_PRODUCTION_VALIDATION_REQUIRED'}
with (root / 'NEXUS_FINAL_GAP_LEDGER.csv').open('x', encoding='utf-8', newline='') as stream:
    columns = ['source_commit', 'capability_id', 'capability_name', 'validation_profile', 'result_state',
               'failure_or_abstention_reason', 'fixture_or_hsd_id', 'required_evidence', 'next_action']
    writer = csv.DictWriter(stream, fieldnames=columns, extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        profile = row['validation_profile']
        classification = evidence.get(profile, 'LOCAL_ISOLATED_SELECTOR')
        action = {'NO_SELECTOR_IN_MANIFEST': 'Review assertions and bind or implement an exact selector.',
                  'OFFLINE_WORKER_ISOLATION_BLOCKED': 'Execute only after independent worker admission.',
                  'NO_EVIDENCE_ARTIFACT': ('Obtain authorized external evidence after candidate approval.'
                                           if profile in {'real_hsd', 'live_read_only'}
                                           else 'Generate measured evidence inside the admitted worker.')}[row['failure_or_abstention_reason']]
        writer.writerow(dict(row, required_evidence=classification, next_action=action))

source = integrity.source_manifest(repo)
if integrity.source_tree_sha(source) != snapshot['source_tree_sha256']:
    raise ValueError('Source changed')
emit('source_manifest.json', dict(commit=commit, files=source))
emit('preflight.json', snapshot)
bom = integrity.sbom(repo, None)
installed = list(importlib.metadata.distributions(path=[str(Path(sys.executable).parent.parent / 'Lib/site-packages')]))
if not installed:
    raise ValueError('No release interpreter distribution metadata')
bom['components'] = sorted((dict(type='library', name=dist.metadata['Name'], version=dist.version)
                            for dist in installed), key=lambda component: component['name'].casefold())
bom['properties'].append(dict(name='scope', value='release interpreter package metadata; excludes worker image and external provider environment'))
emit('release_interpreter_sbom.json', bom)
print(f'{len(rows)} distinct blocked slots; {len(source)} tracked files; {len(installed)} installed distributions; no payloads')