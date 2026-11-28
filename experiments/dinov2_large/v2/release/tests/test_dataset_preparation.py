import io
import json
import tarfile
from pathlib import Path
from hashlib import sha256
import pytest
from PIL import Image
from firesight.data.dataset_preparation import member_metadata,continuity,_write_member,process_archive,verified_records,duplicate_assessment
from firesight.data.figlib_acquisition import file_hash


def image_bytes(color=(1,2,3)):
    f=io.BytesIO();Image.new('RGB',(16,12),color).save(f,format='JPEG');return f.getvalue()


def archive(tmp_path, *, bodies=None, unsafe=False):
    bodies=bodies or {'1700000000_-00060.jpg':image_bytes(),'1700000060_+00000.jpg':image_bytes()}
    path=tmp_path/'source.tgz'
    with tarfile.open(path,'w:gz') as tar:
        for name,body in bodies.items():
            name=('../' if unsafe else 'source/')+name
            info=tarfile.TarInfo(name);info.size=len(body);tar.addfile(info,io.BytesIO(body))
    sid='20231114_Fire_bm-s-mobo-c';record={'object_id':'a'*24,'sequence_ids':[sid],
        'identity':{'url':'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/test.tgz','bytes':path.stat().st_size},
        'destination_path':str(path),'filename':path.name,'sha256':file_hash(path),'listing_html_sha256':'b'*64,
        'expected_jpegs':len(bodies),'eligibility':{sid:{'original_member_metadata':{'camera_id':'bm-s-mobo-c'},'benchmark_usable':False}},
        'status':'completed','phase':'destination_verified'}
    record['verification']={'status':'completed','sha256':record['sha256'],'bytes':path.stat().st_size}
    return record


def test_extract_decode_and_restart_without_source_change(tmp_path):
    r=archive(tmp_path);original=Path(r['destination_path']).read_bytes();receipts=tmp_path/'receipts';receipts.mkdir()
    x=process_archive(r,tmp_path/'cache',receipts,{'id':'test'})
    assert len(x['images'])==2 and x['decode_failures']==0 and len(x['members'])==2
    assert all(z['smoke_label'] is None and not z['benchmark_eligible'] for z in x['images'])
    assert Path(r['destination_path']).read_bytes()==original
    assert process_archive(r,tmp_path/'cache',receipts,{'id':'test'})==x
    assert x['continuity']['median_positive_interval_s']==60


def test_cached_conflict_never_overwritten(tmp_path):
    r=archive(tmp_path);receipts=tmp_path/'receipts';receipts.mkdir()
    x=process_archive(r,tmp_path/'cache',receipts,{})
    p=Path(x['images'][0]['cache_path']);p.write_bytes(b'conflict')
    with pytest.raises(ValueError,match='changed'):process_archive(r,tmp_path/'cache',receipts,{})
    assert p.read_bytes()==b'conflict'


def test_unsafe_source_stops_before_payload_extraction(tmp_path):
    r=archive(tmp_path,unsafe=True);receipts=tmp_path/'receipts';receipts.mkdir()
    with pytest.raises(ValueError,match='integrity'):process_archive(r,tmp_path/'cache',receipts,{})
    assert not list((tmp_path/'cache').rglob('*.jpg'))


def test_changed_source_checksum_stops(tmp_path):
    r=archive(tmp_path);Path(r['destination_path']).write_bytes(b'changed');receipts=tmp_path/'receipts';receipts.mkdir()
    with pytest.raises(ValueError,match='integrity'):process_archive(r,tmp_path/'cache',receipts,{})


def test_corrupt_jpeg_is_accounted_without_becoming_eligible(tmp_path):
    r=archive(tmp_path,bodies={'1700000000_+00000.jpg':b'not a JPEG'});receipts=tmp_path/'receipts';receipts.mkdir()
    x=process_archive(r,tmp_path/'cache',receipts,{})
    assert x['decode_failures']==1 and len(x['members'])==1 and x['images'][0]['decode_status']=='failed'
    assert x['images'][0]['smoke_label'] is None


def test_literal_alias_does_not_acquire_invented_offsets():
    alias={'alias_path':'source/1700000000_%%2B00060.jpg','counterpart_path':'source/1700000000_-00060.jpg','shared_epoch_prefix':1700000000,'shared_sha256':'a'*64}
    r={'raw_member_preservation':{'alias_pairs':[alias]}}
    x=member_metadata(alias['alias_path'],r)
    assert x['filename']=='1700000000_%%2B00060.jpg' and x['reference_epoch_s'] is None and x['offset_from_visible_plume_s'] is None
    with pytest.raises(ValueError):member_metadata(alias['alias_path'],{})


@pytest.mark.parametrize('name',['/1700000000_+00000.jpg','../1700000000_+00000.jpg','x\\1700000000_+00000.jpg'])
def test_unsafe_member_metadata(name):
    with pytest.raises(ValueError):member_metadata(name,{})


def test_partial_member_resume_checks_prefix(tmp_path):
    target=tmp_path/'image.jpg';part=tmp_path/'image.jpg.task7-part';part.write_bytes(b'ab')
    assert _write_member(io.BytesIO(b'abcdef'),target,6)==sha256(b'abcdef').hexdigest()
    assert target.read_bytes()==b'abcdef' and not part.exists()
    part.write_bytes(b'xy');other=tmp_path/'other.jpg';part.rename(tmp_path/'other.jpg.task7-part')
    with pytest.raises(ValueError,match='Conflicting'):_write_member(io.BytesIO(b'abcdef'),other,6)
    assert not other.exists()


def test_epoch_duplicates_not_counted_as_temporal_coverage():
    rows=[{'capture_epoch_s':n,'reference_epoch_s':0} for n in [0,0,60,120,300]]
    c=continuity(rows);assert c['unique_capture_epochs']==4 and c['duplicate_epoch_members']==1
    assert c['gaps_over_1_5x_median'][0]['seconds']==180


def test_verified_scope_cannot_promote_exclusions(tmp_path):
    r=archive(tmp_path);excluded={**r,'status':'excluded_source_anomaly'}
    assert verified_records({'objects':{'a':r,'b':excluded}})==[r]
    r['verification']['sha256']='0'*64
    with pytest.raises(ValueError,match='receipt'):verified_records({'objects':{'a':r}})


def test_duplicate_categories_preserve_reencoded_uncertainty():
    rows=[]
    for i,(sha,pixel) in enumerate([('encoded-a','pixel-a'),('encoded-b','pixel-a'),('encoded-c','pixel-b')]):
        rows.append({'member_sha256':sha,'validation':{'rgb_pixel_sha256':pixel},'camera_id':'cam','capture_epoch_s':1,'object_id':str(i),'sequence_id':str(i),'member_path':str(i)})
    d=duplicate_assessment(rows)
    assert d['member_sha256']['distinct_keys']==3 and d['rgb_pixel_sha256']['distinct_keys']==2 and d['camera_epoch']['distinct_keys']==1


def test_changed_cache_specification_is_refused(tmp_path):
    r=archive(tmp_path);receipts=tmp_path/'receipts';receipts.mkdir();process_archive(r,tmp_path/'cache',receipts,{'version':1})
    with pytest.raises(ValueError,match='ownership'):process_archive(r,tmp_path/'cache',receipts,{'version':2})


def test_percent_escaped_archive_name_is_retained_literally():
    x=member_metadata('source/1700000000_%2B00060.jpg',{})
    assert x['filename']=='1700000000_%2B00060.jpg' and x['offset_from_visible_plume_s']==60


def test_pilot_to_complete_catalog_reuses_verified_cache(tmp_path):
    from firesight.data.dataset_preparation import run_extraction
    from firesight.data.figlib_acquisition import save_json,read_json
    import pandas as pd
    records=[]
    for i in range(2):
        source=tmp_path/str(i);source.mkdir();r=archive(source)
        old=r['sequence_ids'][0];sid=f'2023111{4+i}_Fire_bm-s-mobo-c'
        r.update(object_id=('a' if i==0 else 'b')*24,sequence_ids=[sid])
        r['eligibility']={sid:r['eligibility'][old]}
        r['verification']['integrity']={'expanded_tar_bytes':5000}
        records.append(r)
    catalog=tmp_path/'catalog.json';save_json(catalog,{'objects':{r['object_id']:r for r in records}})
    cache=tmp_path/'cache';metadata=tmp_path/'metadata'
    run_extraction(catalog,cache,metadata,workers=1,limit=1)
    first=metadata/'archives'/(records[0]['object_id']+'.json');before=first.read_bytes();mtime=first.stat().st_mtime_ns
    assert not (metadata/'extraction_summary.json').exists()
    run_extraction(catalog,cache,metadata,workers=1)
    assert first.read_bytes()==before and first.stat().st_mtime_ns==mtime
    complete=read_json(metadata/'extraction_summary.json');frame=pd.read_parquet(metadata/'image_catalog.parquet')
    assert complete['status']=='COMPLETE' and complete['raw_jpeg_members']==4 and complete['acquired_archives']==2
    assert complete['decode_failures']==0 and not frame['benchmark_eligible'].any() and frame['smoke_label'].isna().all()
    assert len(frame)==4 and not frame.duplicated(['object_id','member_path']).any()


def test_failed_decode_is_not_counted_as_a_duplicate_pixel_array(tmp_path):
    import subprocess,sys
    from firesight.data.dataset_preparation import run_extraction
    from firesight.data.figlib_acquisition import save_json,read_json
    r=archive(tmp_path,bodies={'1700000000_+00000.jpg':image_bytes(),'1700000060_+00060.jpg':image_bytes(),'1700000120_+00120.jpg':b''})
    r['verification']['integrity']={'expanded_tar_bytes':5000}
    catalog=tmp_path/'catalog.json';save_json(catalog,{'objects':{r['object_id']:r}})
    metadata=tmp_path/'metadata';run_extraction(catalog,tmp_path/'cache',metadata,workers=1)
    prior=tmp_path/'guards.json';save_json(prior,{'components':[{'sequence_ids':r['sequence_ids']}]})
    output=tmp_path/'assessment.json'
    subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'scripts/assess_prepared_figlib.py'),'--metadata-root',str(metadata),'--split-guards',str(prior),'--output',str(output)],check=True,capture_output=True,text=True)
    s=read_json(output)['summary']
    assert s['decode_failures']==1 and s['duplicate_member_excess']==1 and s['duplicate_pixel_excess']==1
