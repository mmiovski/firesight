from copy import deepcopy
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
import tarfile

import pytest

from firesight.data.figlib_acquisition import (
    BudgetExceeded, catalog_lock, file_hash, initialize, make_catalog, read_json,
    record_verification, save_json, stage_batch, summary, validate_tgz,
    verify_existing, verify_transfer,
)
from test_archive_probe import body_and_frames

SETTINGS = {'batch_bytes': 1500000000, 'transfer_budget_bytes': 2000000000,
            'max_archives': 50, 'range_bytes': 128, 'request_interval_s': 1,
            'attempts': 3, 'backoff_s': 0, 'max_expanded_bytes': 1000000}


def inputs():
    body, frames = body_and_frames()
    sid = '20240101_Test_camera-w-mobo-c'
    row = {'sequence_id': sid, 'archives': [{'url': f'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/{sid}.tgz',
        'head_status': 200, 'compressed_bytes': len(body), 'etag': '"v1"'}],
        'inspection': {'jpeg_count': len(frames),
        'annotated_filename_list_sha256': sha256('\n'.join(r['filename'] for r in frames).encode()).hexdigest(),
        'capture_epoch_sequence_sha256': sha256('\n'.join(str(r['capture_epoch_s']) for r in frames).encode()).hexdigest()},
        'listing_html_sha256': 'listing'}
    decision = {'sequence_id': sid, 'current_recommendation': 'unresolved_generic', 'listed_jpeg_count': 3,
                'candidate_review_pool': False, 'frame_labels_automatically_assigned': False}
    return body, {'sequences': [row]}, {'sequences': [decision]}


def fixture(tmp_path):
    body, inventory, eligibility = inputs()
    catalog = make_catalog(inventory, eligibility, {'inventory_sha256': 'a', 'eligibility_sha256': 'b'})
    path = tmp_path / 'state/catalog.json'
    save_json(path, catalog, exclusive=True)
    return body, path, tmp_path / 'staging', next(iter(catalog['objects']))


class Reply:
    def __init__(self, status, headers, body=b''):
        self.status_code = status
        self.headers = headers
        self.raw = io.BytesIO(body)
    def __enter__(self):return self
    def __exit__(self, *_):pass
    def raise_for_status(self):pass


class Session:
    def __init__(self, body, cut=False, wrong_etag=False):
        self.body = body;self.headers = {};self.gets = [];self.heads = 0
        self.cut = cut;self.wrong_etag = wrong_etag
    def __enter__(self):return self
    def __exit__(self, *_):pass
    def head(self, *_args, **_kwargs):
        self.heads += 1
        return Reply(200, {'Content-Length': str(len(self.body)), 'ETag': '"other"' if self.wrong_etag else '"v1"', 'Accept-Ranges': 'bytes'})
    def get(self, _url, headers, **_kwargs):
        start, end = map(int, headers['Range'][6:].split('-'))
        self.gets.append((start, end))
        assert headers['If-Range'] == '"v1"'
        data = self.body[start:end+1]
        if self.cut:
            self.cut = False;data = data[:max(1, len(data)//2)]
        return Reply(206, {'Content-Range': f'bytes {start}-{end}/{len(self.body)}',
                          'Content-Length': str(end-start+1), 'ETag': '"v1"'}, data)


def mock_http(monkeypatch, session):
    monkeypatch.setattr('firesight.data.figlib_acquisition.requests.Session', lambda: session)
    monkeypatch.setattr('firesight.data.figlib_acquisition.time.sleep', lambda *_: None)


def test_scope_keeps_uncertain_non_targets_and_deduplicates_exact_urls():
    _, inventory, eligibility = inputs()
    other = deepcopy(inventory['sequences'][0]);other['sequence_id'] = '20240101_Alias_camera-w-mobo-c'
    inventory['sequences'].append(other)
    d = deepcopy(eligibility['sequences'][0]);d.update(sequence_id=other['sequence_id'], current_recommendation='preserved_exclude_non_target')
    eligibility['sequences'].append(d)
    empty = deepcopy(other);empty['sequence_id'] = 'empty';empty['archives'][0]['url'] = 'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/empty.tgz';empty['inspection']['jpeg_count'] = 0
    hold = deepcopy(other);hold['sequence_id'] = 'hold';hold['archives'][0]['url'] = 'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/hold.tgz'
    inventory['sequences'] += [empty, hold]
    eligibility['sequences'] += [{'sequence_id':'empty','current_recommendation':'preserved_exclude_empty'}, {'sequence_id':'hold','current_recommendation':'duplicate_misassigned_sequence_hold'}]
    before = deepcopy(eligibility)
    result = make_catalog(inventory, eligibility, {})
    assert summary(result)['status_counts'] == {'pending': 2, 'quarantined': 1}
    assert len(next(iter(result['objects'].values()))['sequence_ids']) == 2
    assert eligibility == before and result['labels_assigned'] is False


def test_frozen_inputs_and_lock_are_not_silently_replaced(tmp_path):
    _, inv, elig = inputs()
    a=tmp_path/'inventory.json';b=tmp_path/'eligibility.json';path=tmp_path/'state/catalog.json'
    save_json(a, inv);save_json(b, elig)
    first=initialize(path,a,b)
    assert initialize(path,a,b)==first
    inv['changed']=True;save_json(a,inv)
    with pytest.raises(ValueError,match='Frozen'):initialize(path,a,b)
    with catalog_lock(path):
        with pytest.raises(FileExistsError):
            with catalog_lock(path):pass


def test_network_retry_resumes_verified_partial_and_ready_rerun_has_no_http(tmp_path, monkeypatch):
    body,path,staging,key=fixture(tmp_path);session=Session(body,cut=True);mock_http(monkeypatch,session)
    batch=stage_batch(path,staging,SETTINGS)
    record=read_json(path)['objects'][key]
    assert batch['phase']=='awaiting_globus'
    assert record['errors'] and record['checkpoint_bytes']==len(body)
    assert session.gets[1][0]==64
    counts=(session.heads,len(session.gets))
    assert stage_batch(path,staging,SETTINGS)==batch
    assert (session.heads,len(session.gets))==counts
    final=staging/batch['batch_id']/record['filename']
    partial=staging/'_partials'/(key+'.tgz.part')
    assert os.path.samefile(final,partial)  # Preserved hard link; no second data allocation.
    assert file_hash(final)==sha256(body).hexdigest()


def test_budget_stop_and_restart_preserves_commitments(tmp_path,monkeypatch):
    body,path,staging,key=fixture(tmp_path);session=Session(body);mock_http(monkeypatch,session)
    with pytest.raises(BudgetExceeded):stage_batch(path,staging,SETTINGS,transfer_budget=128)
    saved=read_json(path);assert saved['objects'][key]['checkpoint_bytes']==128
    assert saved['batches']['batch-0001']['budget_bytes_committed']==128
    batch=stage_batch(path,staging,SETTINGS,transfer_budget=200000000)
    assert batch['budget_bytes_committed']==len(body)
    assert session.gets[1][0]==128


def test_source_revision_is_quarantined_without_body_download(tmp_path,monkeypatch):
    body,path,staging,key=fixture(tmp_path);session=Session(body,wrong_etag=True);mock_http(monkeypatch,session)
    with pytest.raises(ValueError,match='identity'):stage_batch(path,staging,SETTINGS)
    assert not session.gets and read_json(path)['objects'][key]['status']=='quarantined'


def test_owned_uncheckpointed_tail_recovers_but_unowned_tail_is_preserved(tmp_path,monkeypatch):
    body,path,staging,key=fixture(tmp_path);session=Session(body);mock_http(monkeypatch,session)
    partial=staging/'_partials'/(key+'.tgz.part');partial.parent.mkdir(parents=True);partial.write_bytes(body[:64])
    with pytest.raises(ValueError,match='Unowned'):stage_batch(path,staging,SETTINGS)
    assert partial.read_bytes()==body[:64]
    catalog=read_json(path);record=catalog['objects'][key]
    record.update(status='pending',in_flight_range={'start':0,'end':127})
    catalog['batches']['batch-0001']['budget_bytes_committed']=128
    save_json(path,catalog)
    stage_batch(path,staging,SETTINGS)
    assert session.gets[0][0]==64
    assert read_json(path)['objects'][key]['recovered_tail_bytes']==64


def test_recovery_after_exclusive_promotion_before_catalog_write(tmp_path,monkeypatch):
    body,path,staging,key=fixture(tmp_path);session=Session(body);mock_http(monkeypatch,session)
    stage_batch(path,staging,SETTINGS)
    catalog=read_json(path);record=catalog['objects'][key];batch=catalog['batches']['batch-0001']
    record.pop('sha256');record.pop('integrity');batch['phase']='staging'
    # The immutable manifest exists already: it must reproduce exactly after recovery.
    save_json(path,catalog);counts=(session.heads,len(session.gets))
    stage_batch(path,staging,SETTINGS)
    assert (session.heads,len(session.gets))==counts
    assert read_json(path)['objects'][key]['sha256']==sha256(body).hexdigest()


def test_globus_receipt_checks_destination_before_cleanup_eligibility(tmp_path,monkeypatch):
    body,path,staging,key=fixture(tmp_path);mock_http(monkeypatch,Session(body))
    batch=stage_batch(path,staging,SETTINGS)
    remote=tmp_path/'delta';shutil.copytree(staging/batch['batch_id'],remote/batch['batch_id'])
    manifest=remote/batch['batch_id']/'transfer_manifest.json'
    receipt_path,receipt=verify_transfer(manifest,batch['manifest_sha256'],remote,tmp_path/'receipts')
    assert receipt['all_verified']
    record_verification(path,receipt_path)
    assert not read_json(path)['batches'][batch['batch_id']]['staging_cleanup_eligible']
    final=remote/batch['batch_id']/read_json(path)['objects'][key]['filename'];final.write_bytes(b'corrupted')
    failed_path,failed=verify_transfer(manifest,batch['manifest_sha256'],remote,tmp_path/'receipts')
    assert not failed['all_verified']
    record_verification(path,failed_path)
    assert not read_json(path)['batches'][batch['batch_id']]['staging_cleanup_eligible']
    assert (staging/batch['batch_id']/final.name).read_bytes()==body
    failed_state = file_hash(path)
    with pytest.raises(ValueError, match='Stale|replay'):
        record_verification(path, receipt_path)
    assert file_hash(path) == failed_state
    assert read_json(path)['objects'][key]['status'] == 'failed'
    forged=deepcopy(receipt);forged['files'][0]['sha256']='0'*64;bad=tmp_path/'forged.json';save_json(bad,forged)
    with pytest.raises(ValueError,match='checksum'):record_verification(path,bad)


def test_manifest_tampering_and_destination_symlink_fail_closed(tmp_path,monkeypatch):
    body,path,staging,key=fixture(tmp_path);mock_http(monkeypatch,Session(body))
    batch=stage_batch(path,staging,SETTINGS);remote=tmp_path/'delta'
    shutil.copytree(staging/batch['batch_id'],remote/batch['batch_id'])
    manifest=remote/batch['batch_id']/'transfer_manifest.json'
    with pytest.raises(ValueError,match='trusted'):verify_transfer(manifest,'0'*64,remote,tmp_path/'receipts')
    final=remote/batch['batch_id']/read_json(path)['objects'][key]['filename']
    outside=tmp_path/'outside.tgz';outside.write_bytes(body);final.unlink();final.symlink_to(outside)
    with pytest.raises(ValueError,match='symlink'):verify_transfer(manifest,batch['manifest_sha256'],remote,tmp_path/'receipts')


def test_archive_corruption_membership_and_expansion_checks(tmp_path):
    body,path,_,key=fixture(tmp_path);record=read_json(path)['objects'][key]
    archive=tmp_path/'sample.tgz';archive.write_bytes(body)
    assert validate_tgz(archive,record)['jpeg_count']==3
    bad=deepcopy(record);bad['expected_filename_sha256']='0'*64
    with pytest.raises(ValueError,match='digest'):validate_tgz(archive,bad)
    with pytest.raises(ValueError,match='Expanded'):validate_tgz(archive,record,100)
    archive.write_bytes(body[:-4])
    with pytest.raises((EOFError,OSError)):validate_tgz(archive,record)


def test_bulk_requires_completed_manual_transfer_cycle(tmp_path):
    _,path,staging,_=fixture(tmp_path)
    with pytest.raises(ValueError,match='validation Globus'):stage_batch(path,staging,SETTINGS,bulk=True)
    with pytest.raises(ValueError,match='one archive'):stage_batch(path,staging,SETTINGS,max_archives=2)


def test_existing_delta_archive_can_be_adopted_without_download(tmp_path):
    body,path,_,key=fixture(tmp_path);archive=tmp_path/'previous.tgz';archive.write_bytes(body)
    receipt_path,receipt=verify_existing(path,'20240101_Test_camera-w-mobo-c',archive,
                                        sha256(body).hexdigest(),tmp_path/'receipts')
    assert receipt['all_verified']
    record_verification(path,receipt_path)
    assert read_json(path)['objects'][key]['phase']=='existing_delta_verified'
    assert not read_json(path)['batches']  # Adoption does not satisfy the Globus-cycle gate.


def test_conflicting_staged_file_is_preserved_without_http(tmp_path,monkeypatch):
    body,path,staging,key=fixture(tmp_path);session=Session(body);mock_http(monkeypatch,session)
    stage_batch(path,staging,SETTINGS)
    catalog=read_json(path);record=catalog['objects'][key]
    final=staging/'batch-0001'/record['filename'];final.write_bytes(b'user content')
    with pytest.raises(ValueError,match='Staged file changed'):stage_batch(path,staging,SETTINGS)
    assert final.read_bytes()==b'user content'


def test_staging_subdirectory_symlink_cannot_escape_root(tmp_path,monkeypatch):
    body,path,staging,key=fixture(tmp_path);mock_http(monkeypatch,Session(body))
    staging.mkdir();outside=tmp_path/'unrelated';outside.mkdir()
    (staging/'_partials').symlink_to(outside,target_is_directory=True)
    with pytest.raises(ValueError,match='escapes'):stage_batch(path,staging,SETTINGS)
    assert list(outside.iterdir())==[]


@pytest.mark.parametrize('option',['batch_bytes','transfer_budget','max_archives'])
def test_explicit_zero_limits_cannot_expand_to_default_downloads(tmp_path,monkeypatch,option):
    body,path,staging,_=fixture(tmp_path);session=Session(body);mock_http(monkeypatch,session)
    with pytest.raises(ValueError,match='limited'):stage_batch(path,staging,SETTINGS,**{option:0})
    assert session.heads==0 and not session.gets and not staging.exists()


def test_invalid_retry_settings_fail_before_network(tmp_path,monkeypatch):
    body,path,staging,_=fixture(tmp_path);session=Session(body);mock_http(monkeypatch,session)
    with pytest.raises(ValueError,match='settings'):stage_batch(path,staging,{**SETTINGS,'attempts':0})
    assert session.heads==0 and not session.gets


def test_optional_jpeg_decoding_checks_all_members_and_detects_invalid_image(tmp_path):
    body,path,_,key=fixture(tmp_path);record=read_json(path)['objects'][key]
    archive=tmp_path/'images.tgz';archive.write_bytes(body)
    result=validate_tgz(archive,record,decode_jpegs=True)
    assert result['jpeg_decoding_performed'] and len(result['decoded_jpegs'])==3
    assert all(r['width']==12 and r['height']==8 for r in result['decoded_jpegs'])
    rebuilt=io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(body),mode='r:gz') as original, tarfile.open(fileobj=rebuilt,mode='w:gz') as target:
        for member in original:
            bad=b'not a JPEG';member.size=len(bad);target.addfile(member,io.BytesIO(bad))
    archive.write_bytes(rebuilt.getvalue())
    # gzip/tar and frozen membership still match; decoding catches image corruption.
    assert validate_tgz(archive,record)['jpeg_count']==3
    with pytest.raises(ValueError,match='JPEG decoding'):validate_tgz(archive,record,decode_jpegs=True)
