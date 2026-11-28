from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from firesight.data import figlib_globus as g
from firesight.data.figlib_acquisition import (
    apply_verification, file_hash, make_catalog, migrate_policy, read_json,
    record_verification, save_json, stage_batch, verify_transfer,
)
from test_figlib_acquisition import inputs, Session, mock_http, SETTINGS


SOURCE = 'source-uuid';DEST = 'destination-uuid'


def setup(tmp_path, monkeypatch):
    body, inv, elig = inputs()
    for i in (2, 3):
        row = deepcopy(inv['sequences'][0]);row['sequence_id'] = 'test-' + str(i)
        row['archives'][0]['url'] = row['archives'][0]['url'].replace('.tgz', str(i) + '.tgz')
        inv['sequences'].append(row)
        decision = deepcopy(elig['sequences'][0]);decision['sequence_id'] = row['sequence_id']
        elig['sequences'].append(decision)
    catalog = make_catalog(inv, elig, {'inventory_sha256': 'a', 'eligibility_sha256': 'b'})
    # Preserve a previously completed manual batch and object, exactly as on the real Mac.
    key = next(iter(catalog['objects']));row = catalog['objects'][key]
    digest = sha256(body).hexdigest()
    row.update(status='completed', phase='destination_verified', sha256=digest,
               verification={'status':'completed', 'identity':deepcopy(row['identity']),
                 'filename':row['filename'], 'bytes':len(body), 'sha256':digest,
                 'integrity':{'gzip_crc_eof':True, 'safe_tar_members':True}})
    catalog['batches']['batch-0001'] = {'phase': 'destination_verified', 'object_ids': [key],
                                      'staging_cleanup_eligible': True}
    migrate_policy(catalog)
    path = tmp_path/'state/catalog.json';save_json(path, catalog)
    staging = tmp_path/'staging';staging.mkdir()
    old = staging/'batch-0001';old.mkdir();(old/'retained.tgz').write_bytes(b'previous batch')
    delta = tmp_path/'delta';delta.mkdir()
    config = {'acquisition': SETTINGS, 'delta_destination': str(delta),
              'delta_receipts': str(tmp_path/'remote-receipts'),
              'automation': {'cli': 'globus', 'profile': 'firesight', 'source_uuid': SOURCE,
              'destination_uuid': DEST, 'reserve_bytes': 1, 'data_quota_root': '/hdd/bidb',
              'receipt_quota_root': '/projects/bidb', 'ssh': {}}}
    session = Session(body);mock_http(monkeypatch,session)
    return body, path, staging, config, session


class FakeCLI:
    def __init__(self, staging, delta):
        self.staging = staging;self.delta = Path(delta);self.submissions=[];self.statuses=['SUCCEEDED']
        self.auth_error = False;self.interrupted = False;self.task = None
    def check(self,*_):
        if self.auth_error:raise g.AuthenticationRequired('consent required')
    def submission_id(self):return 'one-persistent-submission-id'
    def prepare(self, definition):return {'validated_names': definition['names']}
    def submit(self, definition):
        self.submissions.append(deepcopy(definition))
        source = Path(definition['source'].split(':',1)[1]);dest = Path(definition['destination'].split(':',1)[1]);dest.mkdir(exist_ok=True)
        for name in definition['names']:shutil.copy2(source/name,dest/name)
        self.task = 'task-1'  # Server accepted the ID even when the client loses its response.
        if self.interrupted:
            self.interrupted=False
            raise RuntimeError('interrupted after server acceptance')
        return self.task
    def status(self,task):
        status = self.statuses.pop(0) if len(self.statuses)>1 else self.statuses[0]
        return {'status':status,'source_endpoint_id':SOURCE,'destination_endpoint_id':DEST,'task_id':task}


class FakeDelta:
    def __init__(self,config):self.config=config;self.requests=[];self.failure=False
    def call(self,mode,payload):
        assert mode=='capacity'
        return {'capacity':'ok'}
    def preflight(self,payload):return {'quota':'ok'}
    def verify(self,payload,request):
        self.requests.append(request)
        if self.failure:
            manifest=read_json(Path(payload['destination_root'])/payload['batch_id']/'transfer_manifest.json')
            (Path(payload['destination_root'])/payload['batch_id']/manifest['files'][0]['filename']).write_bytes(b'broken')
        return g.delta_verify({**payload,'request':request})


def runner(tmp_path,monkeypatch):
    body,path,staging,config,session=setup(tmp_path,monkeypatch)
    cli=FakeCLI(staging,config['delta_destination']);delta=FakeDelta(config)
    run=path.parent/'runs/test-run.json'
    def step():
        return g.automate(config,path,staging,run,max_batches=1,batch_bytes=100000,
                          transfer_budget=100000,max_archives=2,cli=cli,delta=delta)
    return body,path,staging,config,session,cli,delta,run,step


def test_two_archive_cycle_cleans_both_owned_links_and_preserves_first_batch(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    result=step();assert result['complete'] and result['batches']==['batch-0002']
    state=read_json(path);batch=state['batches']['batch-0002']
    assert len(batch['object_ids'])==2 and len(cli.submissions)==1
    assert len(cli.submissions[0]['names'])==3  # Both archives AND immutable manifest.
    assert batch['cleanup']['owned_allocated_bytes_released']>0
    assert all(e['state']=='done' and not (staging/e['relative']).exists() for e in batch['cleanup']['entries'])
    assert (staging/'batch-0001/retained.tgz').read_bytes()==b'previous batch'
    assert (staging/'batch-0002/transfer_manifest.json').exists()
    assert not batch['staging_cleanup_eligible']
    before=file_hash(path);counts=len(session.gets)
    assert step()==result  # Same completed run never stages a further batch or authenticates.
    assert file_hash(path)==before and len(session.gets)==counts and len(cli.submissions)==1


def test_interrupted_submission_reuses_id_and_exact_definition(tmp_path,monkeypatch):
    *_,cli,delta,run,step=runner(tmp_path,monkeypatch);cli.interrupted=True
    with pytest.raises(RuntimeError,match='interrupted'):step()
    assert step()['complete']
    assert len(cli.submissions)==2 and cli.submissions[0]==cli.submissions[1]


def test_active_transfer_restart_polls_same_task_without_resubmitting(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    cli.statuses=['ACTIVE','SUCCEEDED']
    assert not step()['complete'];before=len(session.gets)
    assert not read_json(path)['batches']['batch-0002'].get('cleanup')
    assert step()['complete'] and len(cli.submissions)==1 and len(session.gets)==before


def test_authentication_failure_preserves_state_and_downloads_nothing(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    before=file_hash(path);cli.auth_error=True
    with pytest.raises(g.AuthenticationRequired):step()
    assert file_hash(path)==before and not session.gets
    cli.auth_error=False;assert step()['complete']


def test_interrupted_staging_recovers_owned_batch_without_starting_another(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    original=g.stage_batch
    def cut(*a,**kw):
        original(*a,**kw)
        raise RuntimeError('crashed after staging before run journal save')
    monkeypatch.setattr(g,'stage_batch',cut)
    with pytest.raises(RuntimeError):step()
    monkeypatch.setattr(g,'stage_batch',original)
    assert step()['complete'] and len(read_json(path)['batches'])==2


def test_partial_cleanup_recovery_requires_another_live_verification(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    unlink=Path.unlink;cut={'count':0}
    def crash(p,*args,**kwargs):
        if p.suffix=='.tgz' or p.name.endswith('.tgz.part'):
            cut['count']+=1
            if cut['count']==2:raise OSError('simulated interruption during cleanup')
        return unlink(p,*args,**kwargs)
    monkeypatch.setattr(Path,'unlink',crash)
    with pytest.raises(OSError,match='interruption'):step()
    state=read_json(path);assert not state['batches']['batch-0002']['cleanup']['complete']
    assert len(delta.requests)==1
    monkeypatch.setattr(Path,'unlink',unlink)
    assert step()['complete'] and len(delta.requests)==2
    assert delta.requests[0]['nonce']!=delta.requests[1]['nonce']
    assert len(cli.submissions)==1


def test_success_failure_old_success_replay_cannot_restore_completed_state(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    cli.statuses=['ACTIVE'];step()
    catalog=read_json(path);batch=catalog['batches']['batch-0002']
    manifest=Path(config['delta_destination'])/'batch-0002/transfer_manifest.json'
    good,_=verify_transfer(manifest,batch['manifest_sha256'],config['delta_destination'],tmp_path/'r')
    record_verification(path,good)
    row=catalog['objects'][batch['object_ids'][0]]
    (manifest.parent/row['filename']).write_bytes(b'broken')
    bad,_=verify_transfer(manifest,batch['manifest_sha256'],config['delta_destination'],tmp_path/'r')
    record_verification(path,bad);before=file_hash(path)
    with pytest.raises(ValueError,match='Stale|replay'):record_verification(path,good)
    assert file_hash(path)==before and not read_json(path)['batches']['batch-0002']['staging_cleanup_eligible']
    assert (staging/'batch-0002'/row['filename']).exists()


def test_current_destination_failure_blocks_all_cleanup(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch);delta.failure=True
    with pytest.raises(ValueError,match='integrity failed'):step()
    state=read_json(path);batch=state['batches']['batch-0002']
    assert not batch['staging_cleanup_eligible'] and batch['phase']=='awaiting_globus'
    assert not batch.get('cleanup')
    assert all((staging/'batch-0002'/state['objects'][k]['filename']).exists() for k in batch['object_ids'])


def test_stale_challenge_rejected_even_if_receipt_successful(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    actual=delta.verify
    def replay(payload,request):
        response=actual(payload,request)
        response['receipt']['verification_request']['nonce']='0'*32
        return response
    delta.verify=replay
    with pytest.raises(ValueError,match='Stale'):step()
    assert not read_json(path)['batches']['batch-0002'].get('cleanup')


def test_run_specification_cannot_be_silently_expanded(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch);step()
    with pytest.raises(ValueError,match='limits/selection'):
        g.automate(config,path,staging,run,max_batches=2,cli=cli,delta=delta)


def test_failed_globus_task_keeps_staging_and_does_not_auto_retry(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch);cli.statuses=['FAILED']
    with pytest.raises(RuntimeError,match='task failed'):step()
    with pytest.raises(RuntimeError,match='task failed'):step()
    assert len(cli.submissions)==1 and not delta.requests


def test_policy_migration_retains_alias_raw_scope_and_existing_eligibility(tmp_path):
    body,inv,elig=inputs();elig['sequences'][0]['current_recommendation']='duplicate_misassigned_sequence_hold'
    c=make_catalog(inv,elig,{})
    key=next(iter(c['objects']));row=c['objects'][key]
    assert row['status']=='pending' and row['scientific_quarantine']
    original=deepcopy(row['eligibility'])
    row.update(status='quarantined',phase='existing_alias_hold_not_whole_archive_identity_proof')
    c['batches']={'old':{'phase':'destination_verified','staging_cleanup_eligible':True}}
    assert migrate_policy(c)
    assert row['status']=='pending' and row['eligibility']==original and row['scientific_quarantine']
    assert not c['batches']['old']['staging_cleanup_eligible']
    assert not migrate_policy(c)


QUOTA='''| /hdd/bidb | 28.59G | 1000G | 1.074T | 24055 | 2550000 | 2805000 |
| /projects/bidb | 33.36G | 500G | 550G | 182777 | 750000 | 825000 |'''


@pytest.mark.parametrize('text,root,amount',[(QUOTA,'/missing',1),(QUOTA,'/hdd/bidb',2*1024**4),
    (QUOTA.replace('2550000','24055'),'/hdd/bidb',1)])
def test_quota_missing_bytes_or_inodes_fail_closed(text,root,amount):
    with pytest.raises(ValueError):g.quota_headroom(text,root,amount,10,1)


def test_delta_preflight_reserves_directory_and_never_overwrites_conflicts(tmp_path,monkeypatch):
    root=tmp_path/'delta';root.mkdir()
    monkeypatch.setattr(g.subprocess,'run',lambda *a,**kw:subprocess.CompletedProcess(a,0,QUOTA,''))
    payload={'destination_root':str(root),'receipt_directory':str(tmp_path/'r'),'batch_id':'batch-0002',
             'expected_bytes':3,'reserve_bytes':1,'files':[{'filename':'file.tgz','bytes':3,'sha256':'a'}],
             'manifest_sha256':'m','run_id':'test','data_quota_root':'/hdd/bidb','receipt_quota_root':'/projects/bidb'}
    g.delta_preflight(payload);g.delta_preflight(payload)
    conflict=root/'batch-0002/file.tgz';conflict.write_bytes(b'foreign')
    with pytest.raises(ValueError,match='Conflicting'):g.delta_preflight(payload)
    assert conflict.read_bytes()==b'foreign'


def test_cli_checksum_flags_and_no_deletion_or_recursive_paths(monkeypatch):
    cli=g.GlobusCLI('globus','firesight');captured={}
    def fake(argv,**kw):captured.update(argv=argv,**kw);return {'task_id':'task-1'}
    monkeypatch.setattr(g,'command',fake)
    monkeypatch.setattr(cli,'prepare',lambda _: {'validated':True})
    cli.submit({'prepared_request':{'validated':True},'names':['one.tgz','two.tgz','transfer_manifest.json'],'source':'s:/b/',
                'destination':'d:/b/','submission_id':'id','label':'FireSight batch'})
    assert '--verify-checksum' in captured['argv'] and '--fail-on-quota-errors' in captured['argv']
    assert '--delete-destination-extra' not in captured['argv'] and '--recursive' not in captured['argv']
    assert len(captured['stdin'].splitlines())==3
    assert all(line.startswith('--no-recursive ') for line in captured['stdin'].splitlines())
    assert '--no-recursive' not in captured['argv']


def test_ssh_master_failure_does_not_attempt_new_connection(monkeypatch):
    calls=[]
    def fake(*a,**kw):calls.append(a);return subprocess.CompletedProcess(a,1,'','master unavailable')
    monkeypatch.setattr(g.subprocess,'run',fake)
    ssh=g.DeltaSSH({'socket':'socket','host':'host','python':'python','script':'script'})
    with pytest.raises(RuntimeError,match='without reauthentication'):ssh.call('capacity',{})
    assert len(calls)==1 and '-O' in calls[0][0]


def test_legacy_manual_batch_cannot_be_cleaned_from_old_success(tmp_path,monkeypatch):
    body,path,staging,config,session=setup(tmp_path,monkeypatch)
    def never(*_):raise AssertionError('Must refuse before remote verification')
    with pytest.raises(ValueError,match='successful automated'):
        g.cleanup_verified(path,staging,'batch-0001',never,{},tmp_path/'receipts')
    assert (staging/'batch-0001/retained.tgz').read_bytes()==b'previous batch'


def test_expired_fresh_receipt_does_not_authorize_cleanup(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    original=delta.verify
    def expired(payload,request):
        response=original(payload,request)
        response['receipt']['verified_utc']='2000-01-01T00:00:00+00:00'
        return response
    delta.verify=expired
    with pytest.raises(ValueError,match='fresh'):step()
    state=read_json(path);batch=state['batches']['batch-0002']
    assert not batch.get('cleanup') and not batch['staging_cleanup_eligible']
    assert all((staging/'batch-0002'/state['objects'][k]['filename']).is_file() for k in batch['object_ids'])


def test_added_foreign_hard_link_blocks_cleanup_without_deleting_any_names(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    cli.statuses=['ACTIVE'];step()
    state=read_json(path);batch=state['batches']['batch-0002'];row=state['objects'][batch['object_ids'][0]]
    os.link(staging/'batch-0002'/row['filename'],staging/'foreign-link')
    cli.statuses=['SUCCEEDED']
    with pytest.raises(ValueError,match='hard links'):step()
    assert (staging/'foreign-link').exists()
    assert all((staging/'batch-0002'/state['objects'][k]['filename']).exists() for k in batch['object_ids'])


def test_destination_quota_failure_happens_before_downloads(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    def no_capacity(*_):raise ValueError('Insufficient shared allocation byte quota')
    delta.call=no_capacity
    with pytest.raises(ValueError,match='quota'):step()
    assert not session.gets and len(read_json(path)['batches'])==1


def test_mac_space_failure_happens_before_downloads(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    monkeypatch.setattr(g.shutil,'disk_usage',lambda _:shutil._ntuple_diskusage(100,100,0))
    with pytest.raises(ValueError,match='Mac free space'):step()
    assert not session.gets and len(read_json(path)['batches'])==1


def test_current_receipt_reimport_is_idempotent_without_enabling_cleanup(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    cli.statuses=['ACTIVE'];step()
    batch=read_json(path)['batches']['batch-0002']
    manifest=Path(config['delta_destination'])/'batch-0002/transfer_manifest.json'
    receipt,_=verify_transfer(manifest,batch['manifest_sha256'],config['delta_destination'],tmp_path/'receipts')
    record_verification(path,receipt);before=file_hash(path)
    record_verification(path,receipt)
    assert file_hash(path)==before and not read_json(path)['batches']['batch-0002']['staging_cleanup_eligible']


def test_durable_ledger_publication_is_idempotent_and_refuses_conflicts(tmp_path):
    path=tmp_path/'catalog.json';old={'sources':{'inventory':'a'},'batch':1};new={**old,'batch':2}
    save_json(path,old);oldhash=file_hash(path);candidate=tmp_path/'candidate.json';save_json(candidate,new)
    payload={'path':str(path),'expected_sha256':oldhash,'new_sha256':file_hash(candidate),'catalog':new}
    result=g.publish_catalog(payload)
    assert read_json(path)==new and Path(result['snapshot_path']).exists()
    assert g.publish_catalog(payload)==result
    save_json(path,{**old,'batch':3});before=file_hash(path)
    with pytest.raises(ValueError,match='refusing overwrite'):g.publish_catalog(payload)
    assert file_hash(path)==before


def test_configuration_is_pinned_across_restarts(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    cli.statuses=['ACTIVE'];step();config['delta_destination']='/another/destination'
    with pytest.raises(ValueError,match='limits/selection'):step()
    assert len(cli.submissions)==1


def test_open_automated_batch_cannot_be_adopted_by_another_owner(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    cli.statuses=['ACTIVE'];step();before=file_hash(path)
    with pytest.raises(ValueError,match='another acquisition run'):
        stage_batch(path,staging,SETTINGS,bulk=True,owner='another-run')
    assert file_hash(path)==before


def test_restart_after_ledger_publication_response_loss_does_not_redownload(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    remote=tmp_path/'durable/catalog.json';save_json(remote,read_json(path));config['delta_catalog']=str(remote)
    lost={'once':True}
    def call(mode,payload):
        if mode=='capacity':return {'catalog_sha256':file_hash(remote)}
        assert mode=='ledger'
        result=g.publish_catalog(payload)
        if lost['once']:
            lost['once']=False;raise RuntimeError('publication response lost')
        return result
    delta.call=call
    with pytest.raises(RuntimeError,match='response lost'):step()
    count=len(session.gets);assert read_json(path)['batches']['batch-0002']['cleanup']['complete']
    assert step()['complete']
    assert len(session.gets)==count and len(cli.submissions)==1 and len(delta.requests)==1
    assert file_hash(remote)==file_hash(path)


def test_collection_check_uses_transfer_search_for_gcs_mapped_collections(monkeypatch):
    cli=g.GlobusCLI('globus','firesight');calls=[]
    def fake(*args,**kw):
        calls.append(args)
        if args[0]=='ls':return {'DATA':[]}
        assert args[:2]==('endpoint','search')
        name=args[2]
        return {'DATA':[{'id':SOURCE if name=='FireSight-Mac' else DEST,
                         'display_name':name,'non_functional':False,
                         'gcp_connected':True,'gcp_paused':False,
                         'entity_type':'GCP_mapped_collection' if name=='FireSight-Mac' else 'GCSv5_mapped_collection'}]}
    monkeypatch.setattr(cli,'call',fake)
    result=cli.check(SOURCE,DEST,'/staging','/delta')
    assert len(result['collections'])==2 and len(calls)==4


@pytest.mark.parametrize('field,value',[('delete_destination_extra',True),('verify_checksum',False),('recursive',True)])
def test_official_cli_dry_run_rejects_unsafe_request(monkeypatch,field,value):
    cli=g.GlobusCLI('globus','firesight')
    definition={'source':'s:/source/','destination':'d:/dest/','names':['one.tgz'],
                'submission_id':'id','label':'batch'}
    request={'source_endpoint':'s','destination_endpoint':'d','verify_checksum':True,'sync_level':3,
             'delete_destination_extra':False,'fail_on_quota_errors':True,'skip_source_errors':False,
             'submission_id':'id','DATA':[{'source_path':'/source/one.tgz','destination_path':'/dest/one.tgz','recursive':False}]}
    if field=='recursive':request['DATA'][0][field]=value
    else:request[field]=value
    monkeypatch.setattr(cli,'call',lambda *a,**kw:request)
    with pytest.raises(ValueError,match='Unsafe|recursive'):cli.prepare(definition)


def test_inventory_exhausted_before_batch_limit_completes_without_another_task(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,_=runner(tmp_path,monkeypatch)
    # The quarantined scientific view is still raw acquisition scope, not excluded.
    catalog=read_json(path);pending=[r for r in catalog['objects'].values() if r['status']=='pending']
    pending[0]['scientific_quarantine']='unresolved_incident_identity'
    empty=deepcopy(pending[0]);empty.update(object_id='empty',expected_jpegs=0,
        status='quarantined',phase='empty_placeholder')
    catalog['objects']['empty']=empty
    save_json(path,catalog)
    def step():
        return g.automate(config,path,staging,run,max_batches=5,batch_bytes=100000,
                          transfer_budget=100000,max_archives=2,cli=cli,delta=delta)
    result=step()
    assert result['complete'] and result['status']=='COMPLETE'
    assert result['completion_reason']=='inventory_verified'
    assert result['scope_progress']=={'original_scope_archives':3,'excluded_archives':0,
                                      'scope_archives':3,'verified_archives':3,
                                      'remaining_archives':0,'inventory_complete':True}
    assert len(result['batches'])==1 and len(cli.submissions)==1
    counts=(len(session.gets),len(delta.requests));before=file_hash(path)
    monkeypatch.setattr(cli,'check',lambda *_:pytest.fail('Completed run must not contact Globus'))
    monkeypatch.setattr(g,'stage_batch',lambda *_a,**_kw:pytest.fail('Do not stage an exhausted inventory'))
    assert step()==result and file_hash(path)==before
    assert len(cli.submissions)==1 and counts==(len(session.gets),len(delta.requests))


def test_already_verified_inventory_finishes_before_any_globus_or_staging_calls(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    step()  # Fixture-only simulated acquisition; never accesses real collections.
    fresh=run.with_name('already-verified.json');before=file_hash(path)
    monkeypatch.setattr(cli,'check',lambda *_:pytest.fail('No Globus needed for verified exhaustion'))
    result=g.automate(config,path,staging,fresh,max_batches=5,cli=cli,delta=delta)
    assert result['complete'] and result['completion_reason']=='inventory_verified'
    assert result['batches']==[] and file_hash(path)==before and len(cli.submissions)==1


@pytest.mark.parametrize('state',['failed','quarantined','pending','missing_proof','missing_digest','stale_identity'])
def test_failed_or_unresolved_scope_objects_are_not_inventory_completion(tmp_path,monkeypatch,state):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    step();catalog=read_json(path);row=next(iter(catalog['objects'].values()))
    if state=='missing_proof':row.pop('verification')
    elif state=='missing_digest':row['sha256']=None
    elif state=='stale_identity':row['verification']['identity']['etag']='"wrong-source"'
    else:row['status']=state
    progress=g.acquisition_progress(catalog)
    assert not progress['inventory_complete'] and progress['remaining_archives']==1


def test_quarantined_unverified_archive_cannot_be_mistaken_for_empty_inventory(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,_=runner(tmp_path,monkeypatch)
    catalog=read_json(path)
    for row in catalog['objects'].values():
        if row['status']=='pending':row.update(status='quarantined',phase='staging_failure')
    save_json(path,catalog)
    with pytest.raises(ValueError,match='No pending archive'):
        g.automate(config,path,staging,run,max_batches=5,cli=cli,delta=delta)
    assert not read_json(run)['complete'] and not cli.submissions and not session.gets


def test_production_delta_checks_hashes_and_archive_members_without_jpeg_decoding(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    cli.statuses=['ACTIVE'];step()
    catalog=read_json(path);batch=catalog['batches']['batch-0002']
    payload=g.transfer_payload(catalog,batch,config,'test-run')
    request=g.issue_verification_request(catalog,batch,'cleanup')
    monkeypatch.setattr('PIL.Image.open',lambda *_a,**_kw:pytest.fail('Production acquisition must defer decoding'))
    result=g.delta_verify({**payload,'request':request,'decode_jpegs':True})
    assert result['receipt']['all_verified']
    for row in result['receipt']['files']:
        assert row['sha256']==sha256(body).hexdigest()
        assert row['integrity']['gzip_crc_eof'] and row['integrity']['safe_tar_members']
        assert row['integrity']['jpeg_count']==3
        assert not row['integrity']['jpeg_decoding_performed'] and row['integrity']['decoded_jpegs']==[]
    # Hash disagreement is still rejected, without any decoder invocation.
    (Path(payload['destination_root'])/'batch-0002'/batch['globus']['definition']['names'][0]).write_bytes(b'corrupt')
    assert not g.delta_verify({**payload,'request':request})['receipt']['all_verified']


@pytest.mark.parametrize('configured,expected',[(None,900),(240,240)])
def test_remote_verification_has_server_watchdog_and_larger_client_deadline(monkeypatch,configured,expected):
    cfg={'socket':'socket','host':'host','python':'python','script':'script'}
    if configured is not None:cfg['verification_timeout_s']=configured
    calls=[]
    monkeypatch.setattr(g.subprocess,'run',lambda *a,**kw:subprocess.CompletedProcess(a,0,'',''))
    def capture(argv,**kw):calls.append((argv,kw));return {'ok':True}
    monkeypatch.setattr(g,'command',capture)
    assert g.DeltaSSH(cfg).call('verify',{'test':'payload'})=={'ok':True}
    import shlex
    argv,kwargs=calls[0]
    assert shlex.split(argv[-1])==['timeout','--signal=TERM','--kill-after=5s',str(expected)+'s','python','script','verify']
    assert kwargs['timeout']==expected+30
    assert '-o' in argv and 'ProxyCommand=false' in argv
    g.DeltaSSH(cfg).call('capacity',{})
    assert calls[-1][1]['timeout']==55  # Lightweight operations keep short deadlines.


@pytest.mark.parametrize('timeout',[0,-1,901,True,'900'])
def test_invalid_verification_deadline_refuses_before_remote_work(monkeypatch,timeout):
    monkeypatch.setattr(g.subprocess,'run',lambda *_a,**_kw:pytest.fail('Invalid deadline must not contact SSH'))
    with pytest.raises(ValueError,match='Verification timeout'):
        g.DeltaSSH({'verification_timeout_s':timeout}).call('verify',{})


@pytest.mark.parametrize('error',[RuntimeError('Remote command timed out'),KeyboardInterrupt()])
def test_interrupted_verification_retains_all_staging_and_requires_new_challenge(tmp_path,monkeypatch,error):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    cli.statuses=['ACTIVE'];step();cli.statuses=['SUCCEEDED']
    verify=delta.verify
    def interrupted(*_a,**_kw):raise error
    delta.verify=interrupted
    with pytest.raises(type(error)):step()
    catalog=read_json(path);batch=catalog['batches']['batch-0002']
    challenge=batch['verification_request']['nonce'];gets=len(session.gets)
    assert not batch['staging_cleanup_eligible'] and not batch.get('cleanup')
    assert not list((run.parent/'receipts').glob('*.json'))
    for key in batch['object_ids']:
        row=catalog['objects'][key]
        assert (staging/'batch-0002'/row['filename']).read_bytes()==body
        assert (staging/'_partials'/(key+'.tgz.part')).read_bytes()==body
        assert row['status']!='completed'
    delta.verify=verify
    assert step()['complete']
    assert read_json(path)['batches']['batch-0002']['verification_request']['nonce']!=challenge
    assert len(cli.submissions)==1 and len(session.gets)==gets


def test_verification_longer_than_old_timeout_still_has_fresh_cleanup_window(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    clock={'now':0};verify=delta.verify
    monkeypatch.setattr(g.time,'monotonic',lambda:clock['now'])
    def slow(payload,request):
        clock['now']+=300  # No real wait; simulate a five-minute streamed verification.
        return verify(payload,request)
    delta.verify=slow
    assert step()['complete'] and read_json(path)['batches']['batch-0002']['cleanup']['complete']


@pytest.mark.parametrize('mode',['client','remote'])
def test_command_timeouts_fail_without_returning_a_receipt(monkeypatch,mode):
    def timeout(argv,**kwargs):
        if mode=='client':raise subprocess.TimeoutExpired(argv,kwargs['timeout'])
        return subprocess.CompletedProcess(argv,124,'','')
    monkeypatch.setattr(g.subprocess,'run',timeout)
    with pytest.raises(RuntimeError,match='timed out'):
        g.command(['ssh','verification-channel'],timeout=930)


def test_batch_limit_completion_reports_remaining_unverified_scope(tmp_path,monkeypatch):
    body,path,staging,config,session,cli,delta,run,step=runner(tmp_path,monkeypatch)
    catalog=read_json(path);held=deepcopy(next(iter(catalog['objects'].values())))
    held.update(object_id='held',filename='held.tgz',status='quarantined',phase='staging_failure')
    catalog['objects']['held']=held;save_json(path,catalog)
    result=step()
    assert result['complete'] and result['completion_reason']=='batch_limit'
    assert not result['scope_progress']['inventory_complete']
    assert result['scope_progress']['remaining_archives']==1
    assert result['scope_progress']['verified_archives']==3 and len(cli.submissions)==1
