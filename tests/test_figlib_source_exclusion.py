from copy import deepcopy
from pathlib import Path
import io
import tarfile

import pytest
import requests

from firesight.data.figlib_acquisition import (file_hash, read_json, save_json, stage_batch)
from firesight.data.figlib_globus import acquisition_progress, publish_catalog
from firesight.data.figlib_listing_revision import store_evidence
from firesight.data.figlib_source_exclusion import (POLICY, exclude_failed_source, is_excluded,
                                                    structural_evidence)
from test_figlib_listing_revision import state, SID
from test_figlib_acquisition import SETTINGS


def exclusion_state(tmp_path, monkeypatch):
    tmp_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr('firesight.data.figlib_source_exclusion.RateLimit.wait', lambda _:None)
    config, catalog, run, key, fetch, _, frozen = state(tmp_path)
    c = read_json(catalog);c['source_anomaly_policy'] = {'policy_id': POLICY, 'authorized_utc': 'test'}
    c['batches']['batch-0001']['expected_bytes'] = c['objects'][key]['identity']['bytes']
    save_json(catalog,c)
    config['delta_catalog'] = str(tmp_path/'remote/catalog.json')
    class Delta:
        def call(self, mode, payload):
            if mode == 'revision-evidence': return store_evidence(payload)
            if mode == 'ledger': return publish_catalog(payload)
            raise AssertionError(mode)
    return config,catalog,run,key,fetch,Delta(),frozen


def exclude(args):
    config,catalog,run,key,fetch,delta,_ = args
    return exclude_failed_source(config,catalog,run,'Malformed source membership; ordinary correction refused',
                                 fetch=fetch,delta=delta)


def test_exclusion_preserves_original_record_evidence_and_budget(tmp_path,monkeypatch):
    args=exclusion_state(tmp_path,monkeypatch);config,path,run,key,_,_,frozen=args
    before=read_json(path);original_run=read_json(run);frozen_hash=file_hash(frozen)
    result=exclude(args);c=read_json(path);r=c['objects'][key]
    assert is_excluded(r,c) and not r['source_exclusion']['verified']
    assert not r['source_exclusion']['scientifically_eligible']
    for field in ('eligibility','identity','errors','checkpoint_bytes','checkpoint_sha256'):
        assert r[field]==before['objects'][key][field]
    assert c['objects']['other']==before['objects']['other']
    b=c['batches']['batch-0001'];old=before['batches']['batch-0001']
    assert all(b[x]==old[x] for x in ('budget_bytes_committed','body_bytes_observed','transfer_budget_bytes'))
    assert b['phase']=='excluded_only' and not b['object_ids'] and b['excluded_object_ids']==[key]
    assert c['scope_revisions'][0]['previous_object_ids']==[key]
    root=Path(result['evidence_delta'])
    assert read_json(root/'original_record.json')==before['objects'][key]
    assert file_hash(frozen)==frozen_hash and Path(r['source_exclusion']['retained_local_payload']).exists()
    assert read_json(run).get('specification')==original_run.get('specification')
    assert file_hash(config['delta_catalog'])==read_json(run)['delta_catalog_sha256']
    p=acquisition_progress(c)
    assert p['original_scope_archives']==2 and p['excluded_archives']==1
    assert p['verified_archives']==0 and p['remaining_archives']==1 and not p['inventory_complete']
    with pytest.raises(ValueError,match='ambiguous failed'):exclude(args)


@pytest.mark.parametrize('failure',['not_enabled','identity','listing','checkpoint','operational_error',
                                    'already_verified','submitted','wrong_owner','preservation_failed'])
def test_operational_identity_and_ownership_failures_are_never_exclusions(tmp_path,monkeypatch,failure):
    args=list(exclusion_state(tmp_path,monkeypatch));config,path,run,key,fetch,delta,_=args
    c=read_json(path);r=c['objects'][key]
    if failure=='not_enabled':c.pop('source_anomaly_policy')
    if failure=='identity':r['identity']['etag']='changed'
    if failure=='checkpoint':r['checkpoint_sha256']='0'*64
    if failure=='operational_error':r['errors'][-1]={'type':'OSError','message':'disk full'}
    if failure=='already_verified':r['verification']={'status':'completed'}
    if failure=='submitted':c['batches']['batch-0001']['globus']={'task_id':'running'}
    if failure=='wrong_owner':c['batches']['batch-0001']['automation_owner']='foreign'
    if failure=='preservation_failed':r['raw_member_preservation']={'policy_id':'pinned'}
    if failure=='listing':
        def changed(url,method):
            body,info=fetch(url,method);return body+b'changed' if method=='GET' else body,info
        args[4]=changed
    save_json(path,c);before=path.read_bytes();run_before=run.read_bytes()
    with pytest.raises(ValueError):exclude(args)
    assert path.read_bytes()==before and run.read_bytes()==run_before


@pytest.mark.parametrize('failure',['authentication','network','evidence_upload'])
def test_network_auth_and_evidence_failures_never_commit_an_exclusion(tmp_path,monkeypatch,failure):
    args=list(exclusion_state(tmp_path,monkeypatch));_,path,run,*_=args
    if failure=='authentication':
        def fail(*a):raise RuntimeError('authentication expired')
        args[5].call=fail
    elif failure=='network':
        def fail(*a):raise requests.ConnectionError('network interrupted')
        args[4]=fail
    else:
        args[5].call=lambda *a:{'sha256_verified':False}
    before=path.read_bytes()
    with pytest.raises((RuntimeError,requests.RequestException,ValueError)):exclude(args)
    assert path.read_bytes()==before


@pytest.mark.parametrize('failure',['corrupt_gzip','unsafe_path'])
def test_corruption_and_unsafe_members_stop_before_metadata_exclusion(tmp_path,monkeypatch,failure):
    config,path,run,key,_,_,_=exclusion_state(tmp_path,monkeypatch)
    r=read_json(path)['objects'][key];payload=Path(config['staging_root'])/'_partials'/(key+'.tgz.part')
    if failure=='corrupt_gzip':payload.write_bytes(payload.read_bytes()[:-5])
    else:
        out=io.BytesIO()
        with tarfile.open(fileobj=out,mode='w:gz') as t:
            m=tarfile.TarInfo('../escape.jpg');m.size=1;t.addfile(m,io.BytesIO(b'x'))
        payload.write_bytes(out.getvalue())
    r['checkpoint_bytes']=r['identity']['bytes']=payload.stat().st_size;r['checkpoint_sha256']=file_hash(payload)
    with pytest.raises((ValueError,EOFError,OSError)):
        structural_evidence(payload,r,1000000)


@pytest.mark.parametrize('tamper',['policy','history','eligibility','identity','flag'])
def test_exclusion_status_alone_cannot_complete_scope(tmp_path,monkeypatch,tamper):
    args=exclusion_state(tmp_path,monkeypatch);exclude(args);c=read_json(args[1]);r=c['objects'][args[3]]
    assert acquisition_progress(c)['excluded_archives']==1
    if tamper=='policy':c.pop('source_anomaly_policy')
    if tamper=='history':c['scope_revisions']=[]
    if tamper=='eligibility':r['eligibility']={}
    if tamper=='identity':r['identity']['bytes']+=1
    if tamper=='flag':r['source_exclusion']['verified']=True
    assert acquisition_progress(c)['excluded_archives']==0
    assert not acquisition_progress(c)['inventory_complete']


def test_scope_accounted_after_exclusion_is_complete_without_verification_claim(tmp_path,monkeypatch):
    args=exclusion_state(tmp_path,monkeypatch);exclude(args);c=read_json(args[1]);c['objects'].pop('other')
    p=acquisition_progress(c)
    assert p['inventory_complete'] and p['verified_archives']==0 and p['excluded_archives']==1
    assert p['scope_archives']==0 and p['original_scope_archives']==1


def test_unsubmitted_batch_reuses_other_staged_payloads_without_budget_reset(tmp_path,monkeypatch):
    args=exclusion_state(tmp_path,monkeypatch);config,path,run,key,*_=args
    c=read_json(path);r=deepcopy(c['objects'][key]);r.update(object_id='good',filename='good.tgz',status='pending',phase='staged_verified',sha256=r['checkpoint_sha256'])
    c['objects']['good']=r;c['batches']['batch-0001']['object_ids'].append('good')
    c['batches']['batch-0001']['expected_bytes']+=r['identity']['bytes']
    c['batches']['batch-0000']={'phase':'destination_verified','object_ids':[]}
    save_json(path,c)
    staged=Path(config['staging_root'])/'batch-0001/good.tgz';staged.parent.mkdir(parents=True);staged.write_bytes((Path(config['staging_root'])/'_partials'/(key+'.tgz.part')).read_bytes())
    # Manifest needs the fields that a normal prior staging success already has.
    c=read_json(path);c['objects']['good']['integrity']={'gzip_crc_eof':True,'safe_tar_members':True};save_json(path,c)
    exclude(args)
    monkeypatch.setattr('firesight.data.figlib_acquisition.requests.Session.head',lambda *a,**k:pytest.fail('must not redownload staged archive'))
    batch=stage_batch(path,config['staging_root'],SETTINGS,bulk=True,owner=str(run.resolve()))
    assert batch['object_ids']==['good'] and batch['phase']=='awaiting_globus'
    assert batch['budget_bytes_committed']==1234 and batch['body_bytes_observed']==1000
    assert file_hash(staged)==r['sha256'] and staged.exists()


def test_interrupted_publication_recovers_before_access_without_extra_transfer(tmp_path,monkeypatch):
    import firesight.data.figlib_globus as g
    from test_figlib_globus import runner
    args=list(exclusion_state(tmp_path/'evidence',monkeypatch))
    real=args[5].call
    def lose_response(mode,payload):
        result=real(mode,payload)
        if mode=='ledger':raise RuntimeError('publication response lost')
        return result
    args[5].call=lose_response
    with pytest.raises(RuntimeError,match='response lost'):exclude(args)
    excluded=read_json(args[1]);assert is_excluded(excluded['objects'][args[3]],excluded)
    # Restart with the exact pinned run specification and a lost publication response.
    body,path,staging,config,session,cli,delta,run,_=runner(tmp_path/'flow',monkeypatch)
    config['delta_catalog']=str(tmp_path/'flow/remote-catalog.json')
    cli.auth_error=True
    with pytest.raises(g.AuthenticationRequired):
        g.automate(config,path,staging,run,max_batches=5,cli=cli,delta=delta)
    c=read_json(path);c['objects']={args[3]:excluded['objects'][args[3]]};c['batches']={}
    c['source_anomaly_policy']=excluded['source_anomaly_policy'];c['scope_revisions']=excluded['scope_revisions']
    save_json(path,c)
    publish_catalog({'path':config['delta_catalog'],'catalog':c,'new_sha256':file_hash(path),'expected_sha256':None})
    def publish(mode,payload):
        assert mode=='ledger';return publish_catalog(payload)
    delta.call=publish
    monkeypatch.setattr(cli,'check',lambda *a:pytest.fail('no new Globus task for exhausted active scope'))
    result=g.automate(config,path,staging,run,max_batches=5,cli=cli,delta=delta)
    assert result['complete'] and result['published_scope_revision_count']==1
    assert result['scope_progress']['excluded_archives']==1 and result['scope_progress']['verified_archives']==0
    assert not cli.submissions and not session.gets
    before=file_hash(path)
    assert g.automate(config,path,staging,run,max_batches=5,cli=cli,delta=delta)==result
    assert file_hash(path)==before
