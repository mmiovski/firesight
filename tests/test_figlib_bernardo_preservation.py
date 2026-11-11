from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import io
import tarfile

import pytest

from firesight.data import figlib_bernardo_preservation as policy
from firesight.data.figlib import parse_image
from firesight.data.figlib_acquisition import (
    apply_verification, manifest_for, now, read_json, validate_tgz, verify_object,
)
from firesight.data.figlib_globus import acquisition_progress

FIXTURE = Path(__file__).parent / 'fixtures/bernardo_raw_members_v1.json'


def actual_record():
    fixture = read_json(FIXTURE);record = deepcopy(fixture['original_record']);m = fixture['manifest']
    record.update(raw_member_preservation=deepcopy(m), scientific_quarantine=policy.QUARANTINE,
                  expected_jpegs=122, expected_filename_sha256=m['supported_annotated_filename_sha256'],
                  expected_epochs_sha256=m['supported_capture_epochs_sha256'])
    return record


def pack(path, manifest, bodies, *, omit=None, extra=None, unsafe=None):
    with tarfile.open(path, 'w:gz') as archive:
        for row in manifest['members']:
            if row['path'] == omit:continue
            entry = tarfile.TarInfo(unsafe if unsafe and row.get('jpeg_role') == 'malformed_literal_alias' else row['path'])
            if row['kind'] == 'directory':entry.type=tarfile.DIRTYPE;archive.addfile(entry)
            else:
                entry.size=len(bodies[row['path']]);archive.addfile(entry,io.BytesIO(bodies[row['path']]))
        if extra:
            entry=tarfile.TarInfo(extra);entry.size=1;archive.addfile(entry,io.BytesIO(b'x'))


def repin_transport(monkeypatch, record, path):
    """Synthetic test bodies only: outer pins change, exact member plan does not."""
    m=record['raw_member_preservation'];identity=deepcopy(record['identity']);identity['bytes']=path.stat().st_size
    record['identity']=identity;record['sha256']=sha256(path.read_bytes()).hexdigest()
    m['identity']=deepcopy(identity);m['archive_sha256']=record['sha256']
    monkeypatch.setattr(policy,'SOURCE_IDENTITY',deepcopy(identity))
    monkeypatch.setattr(policy,'ARCHIVE_SHA256',record['sha256'])
    monkeypatch.setattr(policy,'MANIFEST_SHA256',policy.canonical_hash(m))


@pytest.fixture
def synthetic(tmp_path,monkeypatch):
    record=actual_record();m=record['raw_member_preservation'];bodies={}
    for row in m['members']:
        if row['kind']=='file':bodies[row['path']]=('synthetic content '+row['path']).encode()
    for pair in m['alias_pairs']:bodies[pair['alias_path']]=bodies[pair['counterpart_path']]
    for row in m['members']:
        body=bodies.get(row['path'],b'');row['bytes']=len(body);row['sha256']=sha256(body).hexdigest()
    for pair in m['alias_pairs']:pair['shared_sha256']=sha256(bodies[pair['alias_path']]).hexdigest()
    path=tmp_path/'archive.tgz';pack(path,m,bodies);repin_transport(monkeypatch,record,path)
    return record,path,bodies


def test_documented_manifest_pins_all_original_literal_members_and_quarantine():
    r=actual_record();m=policy.checked_manifest(r)
    assert len(m['members'])==125 and m['jpeg_member_count']==122
    assert m['annotated_capture_members']==81 and m['malformed_alias_members']==41
    assert len(m['alias_pairs'])==len(m['listing_archive_differences'])==41
    assert policy.canonical_hash(m)==policy.MANIFEST_SHA256
    assert r['eligibility']==read_json(FIXTURE)['original_record']['eligibility']
    assert r['identity']==read_json(FIXTURE)['original_record']['identity']
    assert all(p['offset_from_visible_plume_s'] is None and p['reference_epoch_s'] is None for p in m['alias_pairs'])
    for pair in m['alias_pairs']:
        assert '%%2B' in pair['alias_path']
        with pytest.raises(ValueError):parse_image(pair['alias_path'])


def test_preservation_accounts_for_122_jpegs_and_81_distinct_contents_without_modifying_them(synthetic):
    r,path,_=synthetic;before=sha256(path.read_bytes()).hexdigest();original=deepcopy(r)
    result=validate_tgz(path,r)
    assert result['jpeg_count']==122 and result['member_count']==125
    assert result['annotated_capture_members']==81 and result['alias_pairs_verified']==41
    assert result['malformed_alias_members']==41 and result['distinct_jpeg_content_sha256_count']==81
    assert result['complete_raw_membership_verified']
    assert result['scientifically_eligible_examples_assigned']==0 and not result['unsupported_alias_offsets_resolved']
    assert not result['jpeg_decoding_performed'] and sha256(path.read_bytes()).hexdigest()==before and r==original


@pytest.mark.parametrize('change',['missing','unexpected','changed_hash','unsafe_path'])
def test_missing_extra_modified_or_unsafe_members_fail_even_with_rehashed_transport(synthetic,monkeypatch,change):
    r,path,bodies=synthetic;m=r['raw_member_preservation'];alias=m['alias_pairs'][0]['alias_path'];kwargs={}
    if change=='missing':kwargs['omit']=alias
    if change=='unexpected':kwargs['extra']='unexpected.jpg'
    if change=='changed_hash':bodies[alias]=b'changed bytes'
    if change=='unsafe_path':kwargs['unsafe']='../escape.jpg'
    pack(path,m,bodies,**kwargs);repin_transport(monkeypatch,r,path)
    with pytest.raises(ValueError):validate_tgz(path,r)


def test_nonidentical_alias_fails_even_if_individual_member_hash_was_altered(synthetic,monkeypatch):
    r,path,bodies=synthetic;m=r['raw_member_preservation'];alias=m['alias_pairs'][0]['alias_path'];bodies[alias]=b'not counterpart'
    row=next(row for row in m['members'] if row['path']==alias)
    row.update(bytes=len(bodies[alias]),sha256=sha256(bodies[alias]).hexdigest())
    pack(path,m,bodies);repin_transport(monkeypatch,r,path)
    with pytest.raises(ValueError,match='nonidentical alias pair'):validate_tgz(path,r)


@pytest.mark.parametrize('change',['sequence','object','url','etag','bytes','last_modified','listing','quarantine','eligibility','manifest','compressed_hash'])
def test_exception_cannot_apply_to_other_sequences_or_changed_evidence(synthetic,change):
    r,path,_=synthetic
    if change=='sequence':r['sequence_ids']=['20250801_Other_bl-n-mobo-c']
    if change=='object':r['object_id']='other'
    if change=='url':r['identity']['url']=r['identity']['url'].replace('BernardoFire','Other')
    if change=='etag':r['identity']['etag']='"different"'
    if change=='bytes':r['identity']['bytes']+=1
    if change=='last_modified':r['source_last_modified']='different'
    if change=='listing':r['listing_html_sha256']='0'*64
    if change=='quarantine':r['scientific_quarantine']=None
    if change=='eligibility':r['eligibility'][policy.SID]['benchmark_usable']=True
    if change=='manifest':r['raw_member_preservation']['members'].pop()
    if change=='compressed_hash':r['sha256']='0'*64
    with pytest.raises(ValueError):validate_tgz(path,r)


def test_no_policy_or_requested_decoding_does_not_silently_relax_other_validation(synthetic):
    r,path,_=synthetic;ordinary=deepcopy(r);ordinary.pop('raw_member_preservation')
    with pytest.raises(ValueError,match='Unexpected JPEG filename'):validate_tgz(path,ordinary)
    with pytest.raises(ValueError,match='does not decode'):validate_tgz(path,r,decode_jpegs=True)


def test_transfer_manifest_carries_the_full_pinned_policy_and_original_eligibility(synthetic):
    r,path,_=synthetic;r['integrity']=validate_tgz(path,r)
    c={'sources':{'frozen':'preserved'},'objects':{r['object_id']:r}}
    output=manifest_for(c,{'batch_id':'batch-0025','object_ids':[r['object_id']]})
    row=output['files'][0]
    assert row['raw_member_preservation']==r['raw_member_preservation']
    assert row['scientific_quarantine']==policy.QUARANTINE and row['eligibility']==r['eligibility']


def test_generic_receipt_cannot_complete_or_authorize_this_exception(synthetic):
    r,path,_=synthetic;proof=verify_object(r,path,1000000);assert proof['status']=='completed'
    r.update(status='completed',phase='destination_verified',verification=proof)
    c={'objects':{r['object_id']:r},'sources':{'frozen':'kept'},'batches':{}}
    assert acquisition_progress(c)['verified_archives']==1
    proof['integrity'].pop('raw_member_manifest_sha256')
    assert acquisition_progress(c)['verified_archives']==0
    receipt={'kind':'existing_archive','schema_version':1,'sources':c['sources'],'verified_utc':now(),
             'files':[proof],'all_verified':True}
    with pytest.raises(ValueError,match='pinned raw-preservation'):apply_verification(c,receipt,'0'*64)
