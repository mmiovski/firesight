"""Checksum-bound auxiliary Globus publication; never deletes local or remote data."""
from pathlib import Path, PurePosixPath
import json
import os
import shlex
import subprocess
import time
from .auxiliary_full import digest,pinned_state
from .figlib_acquisition import file_hash,now,read_json,save_json
from .figlib_globus import GlobusCLI


def inventory(root):
    root=Path(root);rows=[]
    for p in sorted(root.rglob('*')):
        if p.is_symlink():raise ValueError('Symlink in publication tree')
        if p.is_file():
            if p.name.endswith('.part'):raise ValueError('Incomplete file in publication tree')
            rows.append({'relative':str(p.relative_to(root)),'bytes':p.stat().st_size,'sha256':file_hash(p)})
    if not rows:raise ValueError('Empty publication tree')
    validate_names(rows)
    return rows


def validate_names(rows):
    seen=set()
    for row in rows:
        name=row['relative'];p=PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name or str(p)!=name or name in seen or not name:
            raise ValueError('Unsafe or duplicate publication name')
        if not isinstance(row['bytes'],int) or row['bytes']<=0:raise ValueError('Invalid file size')
        seen.add(name)


def remote(ssh,code,payload):
    check=subprocess.run(['ssh','-S',ssh['socket'],'-o','BatchMode=yes','-O','check',ssh['host']],capture_output=True,timeout=10)
    if check.returncode:raise RuntimeError('Existing SSH master unavailable; no reauthentication')
    argv=['ssh','-S',ssh['socket'],'-o','BatchMode=yes','-o','ProxyCommand=false',ssh['host'],
          shlex.join(['timeout','--kill-after=5s','180s',ssh['python'],'-c',code])]
    reply=subprocess.run(argv,input=json.dumps(payload),text=True,capture_output=True,timeout=195)
    if reply.returncode:raise RuntimeError('Remote auxiliary check failed; preserve transfer state')
    return json.loads(reply.stdout)


REMOTE_FILES = r'''
import json,sys,hashlib,os
from pathlib import Path
v=json.load(sys.stdin);root=Path(v['root'])
assert str(root) in ['/work/hdd/bidb/mmiovski/firesight/raw/auxiliary_task8b/v1','/work/hdd/bidb/mmiovski/firesight/raw/auxiliary_task6/v1','/work/hdd/bidb/mmiovski/firesight/processed/auxiliary_task6/v1','/work/hdd/bidb/mmiovski/firesight/raw/auxiliary_task6/sojr_tnm_v1','/work/hdd/bidb/mmiovski/firesight/processed/auxiliary_task6/sojr_tnm_v1']
assert not root.is_symlink() and root.resolve()==root
owner={'run_id':v['run_id'],'manifest_sha256':v['manifest_sha256']};marker=root/'.firesight-task6-owner.json'
if root.exists() and any(root.iterdir()):assert marker.is_file() and json.loads(marker.read_text())==owner,'Unowned destination'
else:
 assert not v['verify'];root.mkdir(parents=True,exist_ok=True);os.chmod(root,0o700)
 with marker.open('x') as f:json.dump(owner,f)
expected={x['relative']:x for x in v['files']};assert len(expected)==len(v['files'])
for p in root.rglob('*'):
 assert not p.is_symlink()
 if p.is_file() and p!=marker:assert str(p.relative_to(root)) in expected,'Unexpected destination file'
logical=allocated=0;count=0
for row in v['files']:
 p=root/row['relative'];assert p.resolve().is_relative_to(root) and not p.is_symlink()
 if v['verify']:assert p.is_file(),'Missing destination file'
 if p.exists():
  assert p.is_file() and p.stat().st_size==row['bytes'],'Conflicting destination size'
  h=hashlib.sha256()
  with p.open('rb') as f:
   for b in iter(lambda:f.read(1048576),b''):h.update(b)
  assert h.hexdigest()==row['sha256'],'Conflicting destination checksum'
  logical+=p.stat().st_size;allocated+=p.stat().st_blocks*512;count+=1
print(json.dumps({'root':str(root),'verified_files':count,'logical_bytes':logical,'allocated_bytes':allocated,'checked_utc':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),'all_sha256_verified':bool(v['verify']),'deletion_performed':False}))
'''


REMOTE_CAPACITY = r'''
import json,sys,subprocess,shutil
from firesight.data.figlib_globus import quota_headroom
v=json.load(sys.stdin);text=subprocess.run(['quota'],capture_output=True,text=True,check=True,timeout=20).stdout
checks=[quota_headroom(text,'/work/hdd/bidb',v['bytes'],v['files'],2000000000),quota_headroom(text,'/projects/bidb',50000000,100,2000000000)]
free=shutil.disk_usage('/work/hdd/bidb/mmiovski/firesight').free
assert free>=v['bytes']+2000000000
print(json.dumps({'quotas':checks,'filesystem_free_bytes':free}))
'''


def wait_transfer(cli,state,state_path):
    while True:
        reply=cli.status(state['task_id']);state['globus_status']=reply;save_json(state_path,state)
        if reply['status']=='SUCCEEDED':return
        if reply['status'] in ('FAILED','INACTIVE'):raise RuntimeError('Globus transfer requires review; no automatic replacement')
        time.sleep(15)


def publish_tree(source_root,destination_root,acquisition,*,state_path,run_id):
    rows=inventory(source_root);spec={'source_root':str(Path(source_root).absolute()),'destination_root':destination_root,'files':rows}
    state=pinned_state(state_path,spec);identifier=digest(spec)
    ssh=acquisition['automation']['ssh'];settings=acquisition['automation']
    payload={'root':destination_root,'run_id':run_id,'manifest_sha256':identifier,'files':rows,'verify':False}
    cli=GlobusCLI(settings['cli'],settings['profile'])
    if state.get('task_id'):
        # Never checksum a file while its recorded transfer is still writing it.
        wait_transfer(cli,state,state_path)
        state['delta_verification']=remote(ssh,REMOTE_FILES,{**payload,'verify':True})
        if state['delta_verification']['verified_files']!=len(rows):raise ValueError('Incomplete independent Delta verification')
        state.update(complete=True,completed_utc=now(),staging_retained=True)
        save_json(state_path,state)
        return state
    if state.get('submission_attempted'):
        raise RuntimeError('Ambiguous Globus submission reply; reconcile saved submission ID, never submit a replacement')
    # Check capacity and conflicts immediately before the first transfer submission.
    state['capacity']=remote(ssh,REMOTE_CAPACITY,{'bytes':sum(r['bytes'] for r in rows),'files':len(rows)})
    save_json(state_path,state)
    state['preflight']=remote(ssh,REMOTE_FILES,payload);save_json(state_path,state)
    staging=Path(acquisition['staging_root'])/run_id;marker=staging/'.firesight-task6-source-owner.json'
    owner={'run_id':run_id,'manifest_sha256':identifier}
    if staging.exists():
        if not marker.is_file() or read_json(marker)!=owner:raise ValueError('Unowned auxiliary staging directory')
    else:staging.mkdir();save_json(marker,owner,exclusive=True)
    for row in rows:
        source=Path(source_root)/row['relative'];target=staging/row['relative']
        if target.is_symlink() or not target.resolve().is_relative_to(staging.resolve()):raise ValueError('Unsafe staging path')
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():
            if not os.path.samefile(source,target) or file_hash(target)!=row['sha256']:raise ValueError('Conflicting staging hard link')
        else:os.link(source,target)
    cli=GlobusCLI(settings['cli'],settings['profile'])
    state['access_check']=cli.check(settings['source_uuid'],settings['destination_uuid'],staging,destination_root)
    save_json(state_path,state)
    if 'definition' not in state:
        definition={'source':settings['source_uuid']+':'+str(staging)+'/',
                    'destination':settings['destination_uuid']+':'+destination_root+'/',
                    'names':[r['relative'] for r in rows],'submission_id':cli.submission_id(),
                    'label':'FireSight Task6 '+run_id}
        definition['prepared_request']=cli.prepare(definition);state['definition']=definition;save_json(state_path,state)
    if 'task_id' not in state:
        state['submission_attempted']=True;save_json(state_path,state)
        state['task_id']=cli.submit(state['definition']);save_json(state_path,state)
    print('Globus task',state['task_id'],len(rows),'files',sum(r['bytes'] for r in rows),'bytes',flush=True)
    wait_transfer(cli,state,state_path)
    # A successful Globus task alone cannot mark data as independently verified.
    state['delta_verification']=remote(ssh,REMOTE_FILES,{**payload,'verify':True})
    if state['delta_verification']['verified_files']!=len(rows):raise ValueError('Incomplete independent Delta verification')
    state.update(complete=True,completed_utc=now(),staging_retained=True)
    save_json(state_path,state)
    return state
