from copy import deepcopy
import gzip
from hashlib import sha256
import io
import json
import tarfile
from types import SimpleNamespace

from PIL import Image
import pytest
from firesight.data.archive_probe import check_range,probe,safe_members,validate_archive
from firesight.data.figlib import BudgetExceeded,parse_image


def body_and_frames():
    rows=[parse_image(name) for name in ['1700000000_-00120.jpg','1700000120_+00000.jpg','1700000420_+00300.jpg']]
    image=io.BytesIO();Image.new('RGB',(12,8),(40,80,120)).save(image,format='JPEG')
    output=io.BytesIO()
    with tarfile.open(fileobj=output,mode='w:gz') as tar:
        for row in rows:
            entry=tarfile.TarInfo('fixture/'+row['filename']);entry.size=len(image.getvalue());tar.addfile(entry,io.BytesIO(image.getvalue()))
    return output.getvalue(),rows


def response(start=10,end=19,total=30,etag='"v1"',status=206):
    return SimpleNamespace(status_code=status,headers={'Content-Range':f'bytes {start}-{end}/{total}',
        'Content-Length':str(end-start+1),'ETag':etag})


def test_range_ignoring_server_or_changed_object_cannot_append():
    assert check_range(response(),10,19,30,'"v1"') is None
    for r in [response(status=200),response(start=0,end=9),response(total=31),response(etag='"v2"'),response(etag='W/"v1"')]:
        with pytest.raises(ValueError):check_range(r,10,19,30,'"v1"')


@pytest.mark.parametrize('name,kind',[('../escape',tarfile.REGTYPE),('/absolute',tarfile.REGTYPE),('safe/link',tarfile.SYMTYPE),('safe/hard',tarfile.LNKTYPE),('safe/fifo',tarfile.FIFOTYPE)])
def test_no_unsafe_tar_members_accepted(name,kind):
    output=io.BytesIO()
    with tarfile.open(fileobj=output,mode='w') as tar:
        entry=tarfile.TarInfo(name);entry.type=kind;entry.linkname='target';tar.addfile(entry)
    output.seek(0)
    with tarfile.open(fileobj=output,mode='r:') as tar:
        with pytest.raises(ValueError):safe_members(tar,1000)


def test_gzip_integrity_and_limited_extraction_does_not_overwrite(tmp_path):
    body,frames=body_and_frames();archive=tmp_path/'data.tgz';archive.write_bytes(body)
    result=validate_archive(archive,tmp_path/'sample',frames)
    assert result['gzip_crc_and_eof_verified'] and result['jpeg_count']==3
    assert all(r['validation']['decode_ok'] for r in result['sample_images'])
    again=validate_archive(archive,tmp_path/'sample',frames)
    assert all(r['status']=='verified_existing' for r in again['sample_images'])
    target=tmp_path/'sample'/frames[0]['filename'];target.write_bytes(b'existing content')
    with pytest.raises(ValueError,match='overwrite'):validate_archive(archive,tmp_path/'sample',frames)
    assert target.read_bytes()==b'existing content'
    archive.write_bytes(body[:-5])
    with pytest.raises((EOFError,OSError)):validate_archive(archive,tmp_path/'other',frames)


def test_archive_expansion_and_listing_mismatch_are_not_valid_data(tmp_path):
    body,frames=body_and_frames();archive=tmp_path/'data.tgz';archive.write_bytes(body)
    with pytest.raises(BudgetExceeded):validate_archive(archive,tmp_path/'sample',frames,max_bytes=100)
    with pytest.raises(ValueError,match='listing'):validate_archive(archive,tmp_path/'sample',frames[:-1])


class Reply:
    def __init__(self,status,headers,body=b''):
        self.status_code=status;self.headers=headers;self.raw=io.BytesIO(body)
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def raise_for_status(self):pass


class Session:
    def __init__(self,body):self.body=body;self.headers={};self.ranges=[]
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def head(self,*args,**kwargs):return Reply(200,{'Content-Length':str(len(self.body)),'ETag':'"v1"','Accept-Ranges':'bytes'})
    def get(self,url,headers,**kwargs):
        start,end=map(int,headers['Range'][6:].split('-'));self.ranges.append((start,end))
        assert headers['If-Range']=='"v1"'
        reply=response(start,end,len(self.body));return Reply(206,reply.headers,self.body[start:end+1])


def test_seed_then_resume_across_runs_and_verified_cache_skips_network(tmp_path,monkeypatch):
    body,frames=body_and_frames();session=Session(body)
    monkeypatch.setattr('firesight.data.archive_probe.requests.Session',lambda:session)
    monkeypatch.setattr('firesight.data.archive_probe.time.sleep',lambda *_:None)
    metadata={'url':'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/fixture.tgz','compressed_bytes':len(body),'etag':'"v1"'}
    original=deepcopy(metadata)
    first=probe(metadata,frames,tmp_path/'raw',tmp_path/'out',seed_only=True,seed_bytes=128)
    assert not first['valid_dataset'] and not (tmp_path/'raw/fixture.tgz').exists()
    assert (tmp_path/'raw/fixture.tgz.part').stat().st_size==128
    second=probe(metadata,frames,tmp_path/'raw',tmp_path/'out',seed_bytes=128)
    assert second['valid_dataset'] and second['resume_offset_bytes']==128
    assert session.ranges==[(0,127),(128,len(body)-1)]
    assert second['cumulative_body_bytes']==len(body) and metadata==original
    assert not (tmp_path/'raw/fixture.tgz.part').exists()
    third=probe(metadata,frames,tmp_path/'raw',tmp_path/'out',seed_bytes=128)
    assert third['status']=='verified_existing' and third['http_requests_this_run']==0
    assert (tmp_path/'raw/fixture.tgz').read_bytes()==body
    (tmp_path/'raw/fixture.tgz').write_bytes(b'wrong')
    with pytest.raises(ValueError,match='overwrite'):probe(metadata,frames,tmp_path/'raw',tmp_path/'out',seed_bytes=128)


def test_uncheckpointed_partial_is_not_trusted_or_overwritten(tmp_path,monkeypatch):
    body,frames=body_and_frames();folder=tmp_path/'raw';folder.mkdir()
    (folder/'fixture.tgz.part').write_bytes(b'unrecorded')
    metadata={'url':'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/fixture.tgz','compressed_bytes':len(body),'etag':'"v1"'}
    with pytest.raises(ValueError,match='Uncheckpointed'):probe(metadata,frames,folder,tmp_path/'out',seed_bytes=128)
    assert (folder/'fixture.tgz.part').read_bytes()==b'unrecorded'
