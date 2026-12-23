"""Capture the pinned start state without executing a qualification workload."""
import csv
import hashlib
import json
import os
import sys
import subprocess
from datetime import datetime, timezone
from pathlib import Path

output = Path(__file__).resolve().parent
production = output.parent
repo = Path(os.environ['LOCALAPPDATA']) / 'NEXUS/rc/nexus-overnight'
expected = 'c55308b1aab565dbb55af92ecf01c0d0fb32467c'


def git(*arguments):
    return subprocess.check_output(['git', '--no-optional-locks', *arguments], cwd=repo, text=True).strip()


def emit(name, value):
    with (output / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


if git('rev-parse', 'HEAD') != expected or git('status', '--porcelain') or git('branch', '--show-current') != 'release/nexus-overnight':
    raise SystemExit('START_STATE_MISMATCH')
sys.path.insert(0, str(repo))
from tools.release_gate import config_fingerprint
from tools.release_integrity import source_manifest, source_tree_sha

inventory = source_manifest(repo)
prior = production / 'overnight/54f6061/qualification'
files = [production / 'overnight/NEXUS_COMPLETE_FEATURE_REGISTER.csv',
         max(production.rglob('NEXUS_BLOCKER_DEPENDENCY_GRAPH.csv'), key=lambda path: path.stat().st_mtime_ns),
         prior / 'NEXUS_QUALIFICATION_MANIFEST.csv', prior / 'NEXUS_CAPABILITY_EVIDENCE_INDEX.json']
identity = dict(commit=expected, captured_utc=datetime.now(timezone.utc).isoformat())
emit('NEXUS_FINAL_INTERNAL_START_STATE.json', dict(identity, version=(repo/'VERSION').read_text().strip(),
    branch=git('branch', '--show-current'), tree=git('rev-parse', 'HEAD^{tree}'), clean=True,
    source_sha256=source_tree_sha(inventory), tracked_file_count=len(inventory),
    config_fingerprint=config_fingerprint(), config_scope='release_gate.config_fingerprint; recorder environment',
    prior_read_only_preflight={'matching_python_sandbox_docker_vmmem_processes': [], 'source':'session Get-Process before recorder'},
    evidence_sha256={str(path.relative_to(production)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
    previous_qualification_commit=json.loads(files[-1].read_text())['source_commit'],
    prior_focused_evidence={'source':'previous session output; not an exact-commit full regression',
        'offline_dispatch_and_presentation':'21 passed, 15 subtests', 'scan_routing_learning':'55 passed'},
    exact_candidate_regression='NOT_RUN'))
reason = 'OFFLINE_WORKER_ISOLATION_BLOCKED'
emit('NEXUS_OFFLINE_WORKER_SECURITY_RESULTS.json', dict(identity, state=reason,
    source='session Get-Command and current-user Lxss registration inventory', wsl_launcher=True, registered_distributions=0,
    commands_not_found=['WindowsSandbox.exe','docker.exe','podman.exe','Get-VM'],
    approved_worker_established=False, worker_launched=False, upstream_executions=0,
    prohibited_network_attempts=None, credential_attempts=None, audit_source='NO_WORKER_NO_TELEMETRY',
    fixture_peer_grant='NOT_TESTED', tree_cleanup='NOT_TESTED', write_confinement='NOT_TESTED'))
for name, categories in [('NETWORK', ('public_https','corporate_https','raw_socket','dns','proxy','unapproved_loopback','approved_fixture_peer')),
                         ('CREDENTIAL', ('kerberos','integrated_auth','ssh_agent','credential_manager','credential_files','parent_environment','parent_session_secret','inherited_auth_headers','service_tokens'))]:
    with (output / f'NEXUS_OFFLINE_WORKER_{name}_ATTEMPTS.csv').open('x', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('source_commit','planned_probe','state','measured_attempts','reason'))
        writer.writerows((expected, category, 'NOT_RUN', '', reason) for category in categories)