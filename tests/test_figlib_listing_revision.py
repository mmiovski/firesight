from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import base64
import io
import json
import tarfile

import pytest

from firesight.data.figlib import inspect_sequence
from firesight.data.figlib_inventory import compact_inspection
from firesight.data.figlib_acquisition import file_hash, make_catalog, read_json, save_json, manifest_for
from firesight.data.figlib_listing_revision import compare_listing, reconcile_failed_listing, store_evidence

SID = '20240101_Test_camera-w-mobo-c'
URL = 'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/' + SID + '/index.html'
NAMES = ['1700000000_-00120.jpg', '1700000120_+00000.jpg', '1700000420_+00300.jpg']


def sample(tmp_path, *, wrong_name=False, wrong_parent=False, embedded=True, extra=False):
    html = ''.join(f'<a href={n}{"%2B" if i == 0 else ""}>{n}</a>' for i,n in enumerate(NAMES)).encode()
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w:gz') as t:
        parent = 'foreign' if wrong_parent else 'Data/HPWREN-FIgLib/HPWREN-FIgLib-Data/' + SID
        for i,name in enumerate(NAMES):
            if wrong_name and i == 0:name = '1700000001_-00119.jpg'
            data = b'no image decoding in acquisition';m = tarfile.TarInfo(parent + '/' + name)
            m.size = len(data);t.addfile(m,io.BytesIO(data))
        if embedded:
            m = tarfile.TarInfo(parent + '/index.html');m.size=len(html);t.addfile(m,io.BytesIO(html))
        if extra:
            m=tarfile.TarInfo(parent+'/1700000480_+00360.jpg');m.size=1;t.addfile(m,io.BytesIO(b'x'))
    archive=tmp_path/'sample.tgz';archive.write_bytes(out.getvalue())
    parsed=compact_inspection(inspect_sequence(html.decode(),URL))
    record={'object_id':'key','sequence_ids':[SID],'identity':{'bytes':archive.stat().st_size,'etag':'"one"'},
            'checkpoint_bytes':archive.stat().st_size,'checkpoint_sha256':file_hash(archive),
            'listing_html_sha256':sha256(html).hexdigest(),'expected_jpegs':parsed['jpeg_count'],
            'expected_filename_sha256':parsed['annotated_filename_list_sha256'],
            'expected_epochs_sha256':parsed['capture_epoch_sequence_sha256']}
    return html,archive,record


def test_exact_contents_and_offsets_recover_only_proven_missing_frames(tmp_path):
    html,archive,r=sample(tmp_path);original=deepcopy(r)
    e=compare_listing(r,html,html,archive,URL,1000000)
    assert r==original and e['original_expected_jpegs']==2 and e['corrected_expected_jpegs']==3
    assert [x['filename'] for x in e['frames']]==NAMES
    assert e['corrected_inspection']['reference_epochs_s']==[1700000120]
    assert e['malformed_href_count']==1 and e['embedded_listing_present']
    assert e['archive_integrity']['safe_tar_members'] and e['archive_integrity']['gzip_crc_eof']
    assert not e['archive_integrity']['jpeg_decoding_performed']
    assert all(x['smoke_label'] is None for x in e['frames'])


@pytest.mark.parametrize('options', [{'wrong_name':True},{'wrong_parent':True},{'extra':True}])
def test_matching_counts_never_replace_exact_content_or_path_checks(tmp_path,options):
    html,archive,r=sample(tmp_path,**options)
    with pytest.raises(ValueError):compare_listing(r,html,html,archive,URL,1000000)


@pytest.mark.parametrize('failure',['changed_html','wrong_frozen','checkpoint','ambiguous_reference','ambiguous_href','duplicate','corrupt_gzip'])
def test_unexplained_source_changes_and_corruption_stay_held(tmp_path,failure):
    html,archive,r=sample(tmp_path);current=html
    if failure=='changed_html':current+=b'publisher change'
    if failure=='wrong_frozen':r['listing_html_sha256']='0'*64
    if failure=='checkpoint':r['checkpoint_sha256']='0'*64
    if failure in ('ambiguous_reference','ambiguous_href','duplicate'):
        if failure=='ambiguous_reference':html=html.replace(b'1700000000_-00120',b'1700000000_-00121')
        if failure=='ambiguous_href':html=html.replace(b'.jpg%2B',b'.jpg%2B%2B')
        if failure=='duplicate':html+=b'<a href=1700000000_-00120.jpg%2B>1700000000_-00120.jpg</a>'
        current=html;r['listing_html_sha256']=sha256(html).hexdigest()
    if failure=='corrupt_gzip':
        archive.write_bytes(archive.read_bytes()[:-5]);r['identity']['bytes']=r['checkpoint_bytes']=archive.stat().st_size;r['checkpoint_sha256']=file_hash(archive)
    with pytest.raises((ValueError,EOFError,OSError)):
        compare_listing(r,html,current,archive,URL,1000000)


def state(tmp_path):
    html,archive,r=sample(tmp_path,embedded=False)
    inventory_path=tmp_path/'feasibility/archive_inventory.json'
    source={'sequence_id':SID,'sequence_url':URL,'listing_html_sha256':r['listing_html_sha256'],
            'inspection':compact_inspection(inspect_sequence(html.decode(),URL)),
            'archives':[{'url':URL.rsplit('/',2)[0]+'/Tar/'+SID+'.tgz','head_status':200,
                         'compressed_bytes':archive.stat().st_size,'etag':'"one"','last_modified':'original'}]}
    inventory={'sequences':[source]};save_json(inventory_path,inventory)
    frozen=inventory_path.parent/'discovery/sequences'/f'{SID}.html';frozen.parent.mkdir(parents=True);frozen.write_bytes(html)
    c=make_catalog(inventory,{'sequences':[{'sequence_id':SID,'current_recommendation':'hold_uncertain'}]},
                   {'inventory_sha256':file_hash(inventory_path),'eligibility_sha256':'frozen'})
    key=next(iter(c['objects']));record=c['objects'][key]
    record.update(checkpoint_bytes=archive.stat().st_size,checkpoint_sha256=file_hash(archive),status='quarantined',phase='staging_failure',
                  errors=[{'type':'IntegrityFailure','message':'JPEG count differs from frozen listing'}])
    staging=tmp_path/'staging';partial=staging/'_partials'/f'{key}.tgz.part';partial.parent.mkdir(parents=True);partial.write_bytes(archive.read_bytes())
    catalog=tmp_path/'state/catalog.json';run=tmp_path/'state/runs/current.json'
    c['objects']['other']={'object_id':'other','status':'pending','phase':'not_staged','immutable_scientific_provenance':'keep'}
    c['batches']['batch-0001']={'batch_id':'batch-0001','object_ids':[key],'phase':'staging','automation_owner':str(run.resolve()),
                              'budget_bytes_committed':1234,'body_bytes_observed':1000,'transfer_budget_bytes':2000}
    save_json(catalog,c);save_json(run,{'staging_started':True,'run_id':'current','batches':[]})
    config={'inventory':str(inventory_path),'staging_root':str(staging),'delta_receipts':str(tmp_path/'delta/receipts'),
            'automation':{'ssh':{}},'acquisition':{'request_interval_s':1,'max_expanded_bytes':1000000}}
    def fetch(url,method):
        return (html if method=='GET' else b'', {'url':url,'status_code':200,'retrieved_utc':'test',
              'headers':{'content-length':str(archive.stat().st_size),'etag':'"one"','last-modified':'original'}})
    class Delta:
        def call(self,mode,payload):
            assert mode=='revision-evidence';return store_evidence(payload)
    return config,catalog,run,key,fetch,Delta(),frozen


def test_single_record_revision_preserves_budget_run_eligibility_and_frozen_inputs(tmp_path,monkeypatch):
    monkeypatch.setattr('firesight.data.figlib_listing_revision.RateLimit.wait',lambda _:None)
    config,catalog,run,key,fetch,delta,frozen=state(tmp_path)
    before=read_json(catalog);run_before=run.read_bytes();frozen_before=frozen.read_bytes()
    result=reconcile_failed_listing(config,catalog,run,fetch=fetch,delta=delta)
    after=read_json(catalog);r=after['objects'][key]
    assert result['corrected_expected_jpegs']==3 and r['expected_jpegs']==3
    assert after['batches']==before['batches'] and after['sources']==before['sources']
    assert after['objects']['other']==before['objects']['other']
    assert r['eligibility']==before['objects'][key]['eligibility'] and r['errors']==before['objects'][key]['errors']
    assert run.read_bytes()==run_before and frozen.read_bytes()==frozen_before
    root=Path(result['evidence_delta']);assert read_json(root/'original_catalog.json')==before
    assert len(read_json(root/'frame_inventory.json')['frames'])==3
    assert r['source_metadata_revisions'][0]['revalidation']['jpeg_count']==3
    r.update(status='quarantined',phase='staging_failure');save_json(catalog,after)
    with pytest.raises(ValueError,match='already revised'):reconcile_failed_listing(config,catalog,run,fetch=fetch,delta=delta)


@pytest.mark.parametrize('failure',['changed_identity','authentication'])
def test_failed_evidence_or_identity_never_updates_ledger(tmp_path,monkeypatch,failure):
    monkeypatch.setattr('firesight.data.figlib_listing_revision.RateLimit.wait',lambda _:None)
    config,catalog,run,key,fetch,delta,_=state(tmp_path);before=catalog.read_bytes();original=fetch
    if failure=='changed_identity':
        def fetch(url,method):
            body,info=original(url,method)
            if method=='HEAD':info['headers']['etag']='"changed"'
            return body,info
    else:
        def fail(*args):raise RuntimeError('authentication expired')
        delta.call=fail
    with pytest.raises((ValueError,RuntimeError)):
        reconcile_failed_listing(config,catalog,run,fetch=fetch,delta=delta)
    assert catalog.read_bytes()==before


def test_interruption_after_evidence_upload_preserves_original_and_resumes(tmp_path,monkeypatch):
    import firesight.data.figlib_listing_revision as module
    monkeypatch.setattr(module.RateLimit,'wait',lambda _:None)
    config,catalog,run,key,fetch,delta,_=state(tmp_path);before=catalog.read_bytes();real=module.save_json
    def fail(path,*args,**kwargs):
        if Path(path)==catalog:raise OSError('interrupted before atomic ledger save')
        return real(path,*args,**kwargs)
    monkeypatch.setattr(module,'save_json',fail)
    with pytest.raises(OSError):reconcile_failed_listing(config,catalog,run,fetch=fetch,delta=delta)
    assert catalog.read_bytes()==before
    monkeypatch.setattr(module,'save_json',real)
    result=reconcile_failed_listing(config,catalog,run,fetch=fetch,delta=delta)
    assert result['revision_id'].endswith('/v2')
    assert Path(result['evidence_delta']).with_name('v1').is_dir()
    assert read_json(catalog)['batches']['batch-0001']['budget_bytes_committed']==1234


def test_evidence_is_idempotent_but_never_overwrites_conflicts_or_escapes(tmp_path):
    payload={'root':str(tmp_path/'evidence'),'files':[{'name':'one.json','sha256':sha256(b'original').hexdigest(),
                                                     'body':base64.b64encode(b'original').decode()}]}
    assert store_evidence(payload)==store_evidence(payload)
    target=Path(payload['root'])/'one.json';target.write_bytes(b'conflict')
    with pytest.raises(ValueError,match='conflicting'):store_evidence(payload)
    assert target.read_bytes()==b'conflict'
    payload['files'][0]['name']='../escape'
    with pytest.raises(ValueError,match='unsafe'):store_evidence(payload)
