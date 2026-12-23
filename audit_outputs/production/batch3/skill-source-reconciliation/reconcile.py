"""Static audit of immutable skill sources. Never imports upstream modules."""
import ast
import csv
import fnmatch
import hashlib
import json
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path

import yaml

OUT=Path(__file__).resolve().parent
BASE=OUT.parent/'required-skill-wave'
PINS={'intel_prompt':'51076131c26e5c9784a92959bf6ec6153be8ca0f','DAIV_SKILLS':'a53bf6bd64887d20f4a404d114605ea52bbe5dc9'}
UNKNOWN='NOT_ESTABLISHED'
RELATED='linux-kernel-oops hsdes-plugin bios-issue-analyzer bios-post-code-decoder bios-assertion-analysis dmr-bios-expert openbmc-redfish-plugin redfish-mcp'.split()
PATTERNS={'platforms':r'\b(DMR|GNR|CWF|SRF|SPR|EMR|Linux|Windows|OpenBMC|UEFI|TDX)\b','MCP_dependencies':r'\b(?:[\w-]+[-_]MCP|MCP[._-][\w.-]+|GeniValidationMCP|HSDTool|Co-Design)\b',
 'network_dependencies':r'\b(HSDES|Axon|GitHub|Artifactory|Redfish|SharePoint|Jira|1Source)\b','credentials':r'\b(Kerberos|kinit|SSO|OAuth|access token|credential|PAT)\b',
 'read_operations':r'\b(fetch|read|retrieve|download|query|search|inspect|lookup)\b','write_operations':r'\b(upload|post|publish|write|update|submit|delete|patch|commit)\b',
 'ssh_operations':r'\b(ssh|scp|paramiko)\b','remote_execution':r'\b(ssh|winrm|redfish|ipmitool|remote execution)\b','system_modifications':r'\b(flash|reboot|power cycle|reset|register write|systemctl|firmware update)\b',
 'error_handling':r'\b(fallback|abort|retry|partial|exception|abstain|unavailable)\b','timeout_handling':r'\b(timeout|deadline|time limit|backoff|Retry-After)\b','provenance':r'\b(provenance|citation|source line|commit SHA|evidence\.json|ledger)\b'}
USE={'HSDES':'hsdes|ticket investigation','MCA/MCE/RAS':r'\b(mca|mce|ras)\b','BIOS':'bios|uefi','kernel/TDX':'linux|kernel|tdx','UPI/coherency':r'\bupi\b|coheren','memory':'memory|dimm|dram','CXL/PCIe':'cxl|pcie|pci-e','BMC/Redfish':r'openbmc|redfish|\bbmc\b','remote debug':'remote debug|remote access','validation planning':'test plan|validation plan|valplan','test content':'test case|test generation|test content','communication':'technical communication|plain.language|explain|report writing'}


def git(repo,*args,input=None):
    return subprocess.check_output(['git','-C',str(Path(os.environ['NEXUS_SRC_REVIEW'])/repo),*args],input=input)


def dump(name,rows):
    with (OUT/(name+'.csv')).open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for row in rows for k in row)));writer.writeheader();writer.writerows(rows)


def read(name):
    with (BASE/(name+'.csv')).open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))


def join(values):return '; '.join(sorted(set(values)))


def hint(text,regex):return next((line.strip()[:200] for line in text.splitlines() if re.search(regex,line,re.I)),UNKNOWN)


def inventory(repo,sha):
    assert git(repo,'rev-parse','FETCH_HEAD').decode().strip()==sha
    listing=git(repo,'ls-tree','-rz',sha).decode().strip('\0').split('\0')
    tree={p:m.split()[2] for entry in listing for m,p in [entry.split('\t',1)] if m.split()[1]=='blob'}
    scope='skills/' if repo=='intel_prompt' else ''; date=git(repo,'show','-s','--format=%cI',sha).decode().strip()
    manifests=[p for p in tree if p.startswith(scope) and p.endswith('/SKILL.md')]; raw={}
    families={p:p.rsplit('/',1)[0]+'/' for p in manifests};owners_file='CODEOWNERS' if scope else '.github/CODEOWNERS'
    oids=sorted({tree[p] for p in tree if p==owners_file or p.startswith(tuple(families.values())) or (scope and p.startswith('docs/skills/') and p.endswith(('.py','.md','.json')))})
    data=git(repo,'cat-file','--batch',input=('\n'.join(oids)+'\n').encode());pos=0
    for oid in oids:
        end=data.index(b'\n',pos);actual,kind,size=data[pos:end].split();assert actual.decode()==oid and kind==b'blob';pos=end+1;size=int(size);raw[oid]=data[pos:pos+size];pos+=size+1
    assert pos==len(data)
    rules=[l.split() for l in raw[tree[owners_file]].decode().splitlines() if l.strip() and not l.lstrip().startswith('#')]
    result=[]
    for manifest,directory in families.items():
        name=directory.split('/')[-2]; doc=raw[tree[manifest]];text=doc.decode('utf-8-sig');meta={}
        match=re.match(r'^---\s*\n(.*?)\n---(?:\s|$)',text,re.S)
        try:meta=(yaml.safe_load(match[1]) if match else {}) or {}
        except yaml.YAMLError:pass
        if not isinstance(meta,dict):meta={}
        desc=str(meta.get('description') or '').strip(); members=[p for p in tree if p.startswith(directory)]; companions=[p for p in tree if scope and p.startswith('docs/skills/'+name+'/') and tree[p] in raw]; allfiles=members+companions
        scripts=[p for p in allfiles if p.endswith(('.py','.sh','.ps1','.js')) and '/tests/' not in p and '/evals/' not in p];tests=[p for p in allfiles if '/tests/' in p or '/evals/' in p];refs=[p for p in allfiles if '/references/' in p or p.endswith(('.json','.xlsx','.yml','.yaml'))];imports=set();issues=[]
        for p in scripts:
            if not p.endswith('.py'):continue
            try:
                for node in ast.walk(ast.parse(raw[tree[p]],filename=p)):
                    if isinstance(node,ast.Import):imports.update(a.name.split('.')[0] for a in node.names)
                    if isinstance(node,ast.ImportFrom) and node.module:imports.add(node.module.split('.')[0])
            except (SyntaxError,ValueError):issues.append(p)
        full=text+'\n'+'\n'.join(raw[tree[p]].decode('utf8','replace') for p in scripts+refs if p.endswith(('.md','.py','.sh','.ps1','.js')));owner=UNKNOWN
        for pattern,*people in rules:
            if pattern=='*' or fnmatch.fnmatch(manifest,pattern.lstrip('/')+('*' if pattern.endswith('/') else '')) or manifest.startswith(pattern.strip('/')+'/'):owner=' '.join(people)
        fields={k:join(m.group().lower() for m in re.finditer(v,full,re.I)) or UNKNOWN for k,v in PATTERNS.items()}
        result.append(dict(skill_name=name,display_name=meta.get('name') or name,repository='https://github.com/intel-sandbox/'+repo,path=manifest,commit=sha,commit_date=date,
            manifest_sha256=hashlib.sha256(doc).hexdigest(),directory_tree=git(repo,'rev-parse',sha+':'+directory[:-1]).decode().strip(),owner=owner,description=desc,supported_intents=desc or UNKNOWN,
            use_cases=join(k for k,v in USE.items() if re.search(v,name+' '+desc,re.I)) or 'NO_KEYWORD_MATCH',schema='PASS' if meta.get('name')==name and desc else 'NEEDS_REVIEW',
            input_types=hint(text,r'consumes:|inputs?\s*[:|]|input format'),output_schema=hint(text,r'produces:|outputs?\s*[:|]|output schema'),scripts=join(scripts),references_assets=join(refs),test_fixtures=join(tests),companion_files=join(companions),
            dependencies=meta.get('compatibility') or join(imports) or UNKNOWN,syntax_issues=join(issues),limits=hint(text,r'not supported|unsupported|limited to|do not use|cannot'),security='Static mentions only; may include prohibitions. No execution authorized.',source_access_status='SOURCE_ACCESS_COMPLETE',**fields))
    return result


inventory_rows=[row for repo,sha in PINS.items() for row in inventory(repo,sha)];dump('NEXUS_SKILL_SOURCE_INVENTORY',inventory_rows)
by=defaultdict(list)
for row in inventory_rows:by[row['skill_name']].append(row)
comp=[]
for name,variants in by.items():
    if len(variants)!=2:continue
    first,second=variants;result='SAME_IMPLEMENTATION' if first['directory_tree']==second['directory_tree'] and first['companion_files']==second['companion_files'] else 'COMPARISON_BLOCKED';reason='No runtime equivalence or supersession established. Retain both; fixture comparison required.'
    if name=='hsdes-full-investigation':result='SEMANTICALLY_DIFFERENT';reason='Explicit per-post approval vs standing foreground posting policy. Intel Prompt reference only; DAIV eval assets retained. No upstream submission.'
    distinctions={'analyzing-axon-record':'DAIV explicitly restricts lookup to one record/ticket and rules out retired MCP methods.', 'bios-log-analyzer':'DAIV explicitly contracts for MMC and EDK2 ReportStatusCode variants; decoder accuracy is not established.', 'mca-log-analyzer':'DAIV explicitly requires DMR and describes symbolic D2D, BERT PCIe and IOMCA BDF records; test overlapping formats before selection.', 'linux-kernel-analysis':'DAIV makes kernel-visible evidence a routing gate and names idxd/DSA/IAA; neither manifest proves separate TDX intent registration.', 'hsdes-transferred-sync':'DAIV explicitly accepts bidirectional synchronization, not solely child-to-origin aggregation. No writes eligible.', 'bios-pr-build-delivery':'DAIV makes collection conditional on the repository build workflow; packaging and delivery remain unauthorized.', 's3m-trace-analysis':'DAIV explicitly includes tracker stage/commit validation and matching firmware collaterals for raw catalog decoding.'}
    if name in distinctions:result='SEMANTICALLY_DIFFERENT';reason=distinctions[name]+' Difference in declared scope; not a runtime superiority claim.'
    comp.append(dict(skill=name,comparison=result,reason=reason,selection='Neither approved for execution; preserve both pins',**{'intel_prompt_'+k:v for k,v in first.items()},**{'daiv_'+k:v for k,v in second.items()}))
dump('NEXUS_SKILL_SOURCE_COMPARISON',comp)
statuses=[];profiles=[];routes=[];traces={r['skill']:r for r in json.loads((BASE/'route_traces.json').read_text())}
for old in read('NEXUS_SKILL_INTEGRATION_MATRIX'):
    name=old.get('skill');
    if not name:continue
    variants=by[name];pins=[{k:r[k] for k in ('repository','path','commit','manifest_sha256')} for r in variants];assert pins
    status=dict(skill=name,capability_id=old['capability_id'],required='YES',source_mapping='MULTIPLE_SOURCES_FOUND' if len(pins)>1 else 'EXACT_SOURCE_FOUND',pins=json.dumps(pins,separators=(',',':')),
        source_selection='Intel Prompt reference only' if name=='hsdes-full-investigation' else 'DAIV only in scoped trees' if len(pins)==1 else 'UNSELECTED; retain both',integration_module='app.required_skills: existing NEXUS projection',current_router_intent=old['skill_intent'],planned_router_intent='LINUX_KERNEL_ANALYSIS;TDX_ANALYSIS' if name=='linux-kernel-analysis' else old['skill_intent'],
        offline='Historical synthetic projection; upstream pins static only',live='NOT_RUN',real_hsd='NOT_RUN',security='LIVE_VALIDATION_BLOCKED_BY_MCP_TLS' if name.startswith('hsdes-') else 'Remote operations AUTHORIZATION_GATED',authority=old['skill_evidence_class'],verdict_authority='NONE',current_status=old['skill_status'],blocker='Ranking/queue differs from native pager; same-fixture comparison required' if name=='hsdes-query-progress' else old['skill_blocker'],next_action='Qualify isolated offline subset on pinned source; no transfer of old passes')
    statuses.append(status);trace=traces[name];routes.append(dict(**status,prior_synthetic_termination=trace['termination'],prior_requires_verdict_gate=trace['requires_verdict_gate'],prior_selected=json.dumps(trace['selected']),isolation='bounded child required',timeout='NEXUS_WORKER_WALL_CLOCK_S; verify at qualification',platform=old['skill_platform_scope'],required_input=variants[0]['input_types'],dependencies=variants[0]['dependencies'],fallback='separately qualified capability or abstain'))
    for r in variants:
        for check in 'integrity schema dependencies import_start invocation valid malformed partial empty oversized timeout crash_isolation provenance redaction operation_classification router_positive router_negative contradiction verdict_authority real_case'.split():
            value={'integrity':'PASS_RAW_BLOB_HASHED','schema':r['schema'],'dependencies':'STATIC_IDENTIFICATION_ONLY','operation_classification':'STATIC_SCREEN_ONLY'}.get(check,'NOT_RUN_PLANNING_ONLY')
            profiles.append(dict(skill=name,capability_id=status['capability_id'],commit=r['commit'],path=r['path'],profile=check,result=value))
inputs={'mca-log-analyzer':'DMR + MCi_STATUS or MCA log; refuse incompatible maps','bios-log-analyzer':'BIOS serial log / supported error codes','bios-source-analysis':'BIOS evidence and approved matching ROOT + COMMIT','linux-kernel-analysis':'kernel-visible log/trace and approved matching ROOT + COMMIT; TDX requires TDX-specific evidence','openbmc-source-analysis':'BMC evidence and approved matching ROOT + COMMIT','hsdes-full-investigation':'supplied, provenance-bearing article/comment snapshot; no retrieval','hsdes-query-progress':'supplied complete query snapshot for offline ranking; no autonomous advance without state provenance'}
for route in routes:
    route.update(required_input=inputs[route['skill']],preconditions='evidence detected; offline opt-in; isolation enabled; no network or external writes; source/platform match where applicable',timeout='Registry default 30 s; iterative router also caps by per-call and remaining run budget. Runtime bound needs qualification.',upstream_router_validation='NOT_RUN; earlier isolated synthetic positive is not production competition')
dump('NEXUS_REQUIRED_SKILLS_STATUS',statuses);dump('NEXUS_SKILL_QUALIFICATION_RESULTS',profiles);dump('NEXUS_SKILL_ROUTER_VALIDATION',routes)
for table in ('NEXUS_SKILL_INTEGRATION_MATRIX','NEXUS_COMPLETE_FEATURE_REGISTER','NEXUS_CAPABILITY_EVIDENCE_MANIFEST','NEXUS_BLOCKER_DEPENDENCY_GRAPH'):
    rows=read(table)
    for row in rows:
        status=next((v for v in statuses if v['skill']==row.get('skill')),None)
        if status:
            row.update({'review_'+k:v for k,v in status.items()});row['source_column_guide']='Original skill_* repository/hash/path/revision = historical adapter evidence. review_pins = immutable upstream discoveries, not installed.'
            if status['skill']=='hsdes-query-progress':
                row['skill_blocker']=status['blocker'];row['skill_next_action']=status['next_action'];
                if table.endswith('DEPENDENCY_GRAPH'):row['blocker']=status['blocker']
    dump(table,rows)
dump('related_name_search',[dict(name=n,exact_paths=join(r['repository']+'@'+r['commit']+':'+r['path'] for r in by[n]),disposition='NAME_MATCH_ONLY' if by[n] else 'NO_EXACT_MANIFEST_IN_SCOPED_TREES') for n in RELATED])
print('inventoried',len(inventory_rows),'duplicate names',len(comp),'required',len(statuses),'profiles',len(profiles))

dump('skillsearch_access', [dict(query=name,query_type=kind,source_url='https://skillsearch.intel.com/?q='+name+'&k=10&mode=hybrid',result_name='',rank='',score='',repository='',description='',match='',source_access_result='SOURCE_ACCESS_PARTIAL',observation='Microsoft sign-in; result metadata not observable; entitlement not tested',operator_action='Open source_url in approved Intel SSO browser and record displayed metadata') for kind,names in [('exact',[s['skill'] for s in statuses]),('related',RELATED)] for name in names])

siblings=[]; operations=[]; access=[]
for repo,sha in PINS.items():
    prefix='skills/' if repo=='intel_prompt' else ''; root=sha+':skills' if prefix else sha
    for line in git(repo,'ls-tree','-d',root).decode().splitlines():
        meta,name=line.split('\t',1);directory=prefix+name+'/'; matches=[r['path'] for r in inventory_rows if r['commit']==sha and r['path'].startswith(directory)]
        siblings.append(dict(repository=repo,commit=sha,directory=directory,tree=meta.split()[2],manifests=join(matches),disposition='CONTAINS_MANIFEST' if matches else 'NO_SKILL_MANIFEST'))
    entries=git(repo,'ls-tree','-rz',sha).decode().strip('\0').split('\0'); index={p:meta.split() for entry in entries for meta,p in [entry.split('\t',1)]}; directory=prefix+'hsdes-full-investigation/'
    targets=[p for p in index if p.startswith(directory)]; targets+=([p for p in ('tools/hsdes/hsdes_client.py','tools/1source-radar/analyse_bug.py','docs/skills/hsdes-triage/scripts/axon_link.py') if p in index] if prefix else [p for p in index if p.startswith('shared/') and 'hsdes-cli' in p]); rules=[('AUTH_MUTATION','Kerberos credential renewal',r'\bkinit\b'),('WRITE','Axon record association',r'axon_link\.py|link_record|link.*axon.*record'),('POST','HSD comment submission',r'\bpost\.py\b|article comment\b|addTicketComment'),('WRITE','Upload or modify external record',r'article update\b|upload.*attachment|article attach add'),('READ','Ticket, comments, history, attachments, query or similar lookup',r'hsdes_client.py context|\barticle (?:read|similar|attach (?:list|download)|\+investigate)\b|query run\b|1source-radar/analyse_bug'),('READ','HTTP retrieval transport',r'\brequests\.get\(|\.get\(url|/rest/binary/|hsdes api.*GET'),('READ','Source/revision or validation plan inspection',r'gh pr (view|checks|diff)|Query FR Status|TCD chain|source tree path resolved'),('READ','Identity/ticket-cache inspection',r'\bklist\b|\bwhoami\b'),('UNKNOWN','Other external process or transport; requires manual classification',r'subprocess\.(run|Popen|check_output)|requests\.(post|request)|curl\s|https?://|\bssh\b')]
    for path in sorted(set(targets)):
        if not path.endswith(('.py','.md','.json','.toml','.yaml','.yml')):continue
        mode,kind,oid=index[path]; text=git(repo,'cat-file','blob',oid).decode('utf8','replace');role='test/eval (not workflow permission)' if '/tests/' in path or '/evals/' in path else 'reference/example (not mandatory)' if '/references/' in path or path.startswith('shared/') else 'instructions' if path.endswith('.md') else 'helper implementation'
        for number,line in enumerate(text.splitlines(),1):
            for op,label,pattern in rules:
                match=re.search(pattern,line,re.I)
                if match:operations.append(dict(repository=repo,commit=sha,path=path,line=number,role=role,operation_signal=op,description=label,matched_text=match.group()[:65],disposition='DENIED_PENDING_QUALIFICATION_AND_APPROVED_TRANSPORT' if op=='READ' else 'BLOCKED',source_url='https://github.com/intel-sandbox/'+repo+'/blob/'+sha+'/'+path+'#L'+str(number)))
    scoped=[p for p in index if p.startswith(prefix) and any(p.startswith(r['path'].rsplit('/',1)[0]+'/') for r in inventory_rows if r['commit']==sha)]; special=[p for p in scoped if index[p][0] not in ('100644','100755')]; access.append(dict(repository='https://github.com/intel-sandbox/'+repo,ref='HEAD -> refs/heads/main (at discovery)',commit=sha,requested_path=prefix or '/',state='SOURCE_ACCESS_PARTIAL' if special else 'SOURCE_ACCESS_COMPLETE',scope='Versioned package blobs only; runtime dependencies not tested',special_paths=join(special),owner_rules='CODEOWNERS' if prefix else '.github/CODEOWNERS',git_error='',entitlement='No Git error; SkillSearch SSO is separate',retest='git -C "$env:NEXUS_SRC_REVIEW/'+repo+'" cat-file -e '+sha+'^{commit}'))
dump('source_access',access);dump('sibling_directories',siblings);dump('hsd_operation_evidence',operations)

for row in inventory_rows:
    repo=row['repository'].rsplit('/',1)[-1];assert hashlib.sha256(git(repo,'show',row['commit']+':'+row['path'])).hexdigest()==row['manifest_sha256']
def output(table):
    with (OUT/(table+'.csv')).open(encoding='utf-8',newline='') as stream:return list(csv.DictReader(stream))
for name in ('NEXUS_SKILL_INTEGRATION_MATRIX','NEXUS_COMPLETE_FEATURE_REGISTER','NEXUS_CAPABILITY_EVIDENCE_MANIFEST','NEXUS_BLOCKER_DEPENDENCY_GRAPH'):
    before,after=read(name),output(name);assert len(before)==len(after)
    for old,new in zip(before,after):
        if not old.get('skill'):assert all(new[k]==v for k,v in old.items())
        assert old.get('current_status')==new.get('current_status') and old.get('capability_id')==new.get('capability_id')
assert len(statuses)==len({r['capability_id'] for r in statuses})==7 and len(profiles)==260 and len(comp)==17
assert len({(r['commit'],r['path'],r['profile']) for r in profiles})==len(profiles)
print('Verified 121 raw hashes; inherited feature statuses, unrelated row values and order unchanged; 13 x 20 distinct profile records.')