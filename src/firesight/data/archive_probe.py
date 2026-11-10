"""Small single-archive transfer probe, not a full-collection downloader."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import gzip
import json
import tarfile
import time
from urllib.parse import urlsplit

import requests
from .figlib import BudgetExceeded, official_url, select_images, validate_image
from .incident_resolution import json_save


def check_range(response, start, end, total, etag):
    """Never append a whole-object/error response to a partially downloaded gzip."""
    if response.status_code != 206:
        raise ValueError(f'Expected HTTP 206, received {response.status_code}')
    headers=response.headers
    if headers.get('Content-Range') != f'bytes {start}-{end}/{total}':
        raise ValueError('Range does not match the requested byte interval')
    if int(headers.get('Content-Length','-1')) != end-start+1:
        raise ValueError('Range length mismatch')
    if headers.get('ETag') != etag or not etag or etag.startswith('W/'):
        raise ValueError('Object identity changed or lacks a strong ETag')
    if headers.get('Content-Encoding','identity').lower() not in ('identity',''):
        raise ValueError('Unexpected HTTP content encoding')


def safe_members(archive, max_bytes):
    members=[];seen=set();size=0
    for member in archive:
        members.append(member)
        if len(members)>2000:raise ValueError('Too many archive members for this probe')
        path=PurePosixPath(member.name)
        if path.is_absolute() or '..' in path.parts or '\\' in member.name:
            raise ValueError('Unsafe archive path')
        if not (member.isfile() or member.isdir()):raise ValueError('Archive links/special files are not accepted')
        normalized=str(path)
        if normalized in seen:raise ValueError('Duplicate archive member path')
        seen.add(normalized)
        if member.size<0:raise ValueError('Invalid member length')
        size+=member.size
        if size>max_bytes:raise BudgetExceeded('Archive expansion exceeds probe limit')
    return members


def validate_archive(path, sample_directory, frames, max_bytes=200_000_000, offsets=(-120,0,300)):
    """Verify gzip through EOF, inspect all paths, extract/decode only selected JPEGs."""
    inflated=0
    with gzip.open(path,'rb') as stream:
        while True:
            chunk=stream.read(min(65536,max_bytes+1-inflated))
            if not chunk:break
            inflated+=len(chunk)
            if inflated>max_bytes:raise BudgetExceeded('Gzip expansion exceeds probe limit')
    selected=select_images(frames,offsets);expected={r['filename'] for r in frames};samples=[]
    sample_directory=Path(sample_directory)
    with tarfile.open(path,'r:gz') as archive:
        members=safe_members(archive,max_bytes)
        jpeg_members={}
        for member in members:
            if member.isfile() and member.name.lower().endswith(('.jpg','.jpeg')):
                name=PurePosixPath(member.name).name
                if name in jpeg_members:raise ValueError('Repeated JPEG basename')
                jpeg_members[name]=member
        if set(jpeg_members)!=expected:raise ValueError('Archive JPEGs do not match pinned sequence listing')
        sample_directory.mkdir(parents=True,exist_ok=True)
        for frame in selected:
            member=jpeg_members[frame['filename']]
            if member.size>20_000_000:raise BudgetExceeded('Selected JPEG exceeds 20 MB')
            source=archive.extractfile(member)
            if source is None:raise ValueError('Missing regular image body')
            with source:body=source.read(20_000_001)
            if len(body)!=member.size:raise ValueError('Incomplete extracted JPEG')
            destination=sample_directory/frame['filename'];digest=sha256(body).hexdigest()
            if destination.exists():
                if sha256(destination.read_bytes()).hexdigest()!=digest:raise ValueError('Existing sample differs; refusing overwrite')
                status='verified_existing'
            else:
                with destination.open('xb') as output:output.write(body)
                status='created'
            samples.append({**frame,'validation':validate_image(destination),'local_path':str(destination),'status':status})
    return {'gzip_crc_and_eof_verified':True,'tar_paths_verified':True,'uncompressed_tar_bytes':inflated,
            'regular_member_bytes':sum(m.size for m in members if m.isfile()),'member_count':len(members),
            'jpeg_count':len(jpeg_members),'sample_images':samples}


def probe(archive_metadata, frames, directory, output_directory, seed_only=False, max_transfer_bytes=200_000_000, seed_bytes=1_048_576, max_uncompressed_bytes=200_000_000, sample_offsets=(-120,0,300)):
    if not 0<max_transfer_bytes<=200_000_000 or not 0<max_uncompressed_bytes<=200_000_000:raise ValueError('Probe transfer and expansion caps are 200 MB')
    url=official_url(archive_metadata['url']);parsed=urlsplit(url)
    if not parsed.path.startswith('/HPWREN-FIgLib-Data/Tar/') or not parsed.path.endswith('.tgz'):
        raise ValueError('Expected an official single-sequence tgz URL')
    total=archive_metadata['compressed_bytes'];etag=archive_metadata['etag']
    if not 0<total<max_transfer_bytes or not 0<seed_bytes<total:raise ValueError('Invalid archive/seed size')
    directory=Path(directory);output_directory=Path(output_directory)
    directory.mkdir(parents=True,exist_ok=True);output_directory.mkdir(parents=True,exist_ok=True)
    filename=Path(parsed.path).name;final=directory/filename;part=directory/(filename+'.part')
    statepath=directory/(filename+'.transfer.json');receiptpath=directory/(filename+'.verified.json')
    identity={'url':url,'compressed_bytes':total,'etag':etag}
    state=json.loads(statepath.read_text()) if statepath.exists() else {'identity':identity,'body_bytes_observed':0,'budget_bytes_committed':0,'checkpoint_bytes':0,'checkpoint_sha256':sha256(b'').hexdigest(),'requests':[]}
    if state['identity']!=identity:raise ValueError('Pinned source differs from existing transfer state')
    if final.exists():
        if not receiptpath.exists():raise ValueError('Archive has no verified receipt; refusing overwrite')
        receipt=json.loads(receiptpath.read_text())
        if receipt['identity']!=identity or final.stat().st_size!=total or sha256(final.read_bytes()).hexdigest()!=receipt['sha256']:
            raise ValueError('Existing archive differs; refusing overwrite')
        result={**receipt,'status':'verified_existing','http_requests_this_run':0,'body_bytes_this_run':0}
        json_save(output_directory/'existing_archive_probe.json',result)
        json_save(output_directory/'latest_archive_probe.json',result);return result
    if receiptpath.exists():raise ValueError('Receipt exists without archive')
    if part.exists():
        if part.stat().st_size!=state['checkpoint_bytes'] or sha256(part.read_bytes()).hexdigest()!=state['checkpoint_sha256']:
            raise ValueError('Uncheckpointed partial; needs inspection, not automatic promotion')
    elif state['checkpoint_bytes']:raise ValueError('Transfer state exists without partial file')
    request_count=0;run_bytes=0;run_started=time.monotonic();network_elapsed=0
    with requests.Session() as session:
        session.headers.update({'Accept-Encoding':'identity','User-Agent':'FireSight/0.1 bounded research archive probe'})
        head=session.head(url,timeout=(10,45),allow_redirects=False);request_count+=1
        head.raise_for_status()
        if head.status_code!=200 or int(head.headers.get('Content-Length','-1'))!=total or head.headers.get('ETag')!=etag:
            raise ValueError('Archive changed since inventory; no download started')
        if head.headers.get('Accept-Ranges')!='bytes':raise ValueError('Byte-range support is not advertised')
        time.sleep(1)
        start=state['checkpoint_bytes'];end=min(seed_bytes,total)-1 if seed_only else total-1
        if start<=end:
            reserved=end-start+1
            if state['budget_bytes_committed']+reserved>max_transfer_bytes:raise BudgetExceeded('Persistent probe transfer budget exhausted')
            state['budget_bytes_committed']+=reserved;json_save(statepath,state)
            received=0;began=time.monotonic();entry={'start':start,'end':end,'status':None,'complete':False}
            try:
                with session.get(url,headers={'Range':f'bytes={start}-{end}','If-Range':etag},stream=True,timeout=(10,45),allow_redirects=False) as response:
                    request_count+=1;entry['status']=response.status_code;check_range(response,start,end,total,etag)
                    with part.open('ab' if start else 'xb') as output:
                        while received<reserved:
                            chunk=response.raw.read(min(65536,reserved-received))
                            if not chunk:break
                            output.write(chunk);received+=len(chunk)
                    if received!=reserved:raise OSError('Incomplete HTTP range body')
                entry['complete']=True
            finally:
                elapsed=time.monotonic()-began;network_elapsed+=elapsed;run_bytes+=received
                state['body_bytes_observed']+=received
                # Keep unused reservation on failure: a transport may consume an unreturned chunk.
                if entry['complete']:state['budget_bytes_committed']-=reserved-received
                entry.update(body_bytes_observed=received,elapsed_s=elapsed)
                state['requests'].append(entry)
                if part.exists():
                    state['checkpoint_bytes']=part.stat().st_size
                    state['checkpoint_sha256']=sha256(part.read_bytes()).hexdigest()
                json_save(statepath,state)
        if seed_only:
            result={'status':'partial_checkpoint_only','identity':identity,'checkpoint_bytes':state['checkpoint_bytes'],
                    'valid_dataset':False,'http_requests_this_run':request_count,'body_bytes_this_run':run_bytes,
                    'cumulative_body_bytes':state['body_bytes_observed'],'network_elapsed_s':network_elapsed}
            json_save(output_directory/'seed_archive_probe.json',result);return result
    if not part.exists() or part.stat().st_size!=total:raise ValueError('Incomplete archive cannot be promoted')
    validation=validate_archive(part,directory/'sample'/filename[:-4],frames,max_uncompressed_bytes,sample_offsets)
    receipt={'identity':identity,'sha256':sha256(part.read_bytes()).hexdigest(),'validation':validation,
             'status':'downloaded_and_verified','valid_dataset':True,'http_requests_this_run':request_count,
             'body_bytes_this_run':run_bytes,'cumulative_body_bytes':state['body_bytes_observed'],
             'budget_bytes_committed':state['budget_bytes_committed'],'network_elapsed_s':network_elapsed,
             'network_bytes_per_s':run_bytes/network_elapsed if network_elapsed else None,
             'total_elapsed_s':time.monotonic()-run_started,'resume_offset_bytes':start,
             'checksum_basis':'locally_computed_SHA256; multipart_ETag_is_an_object_validator_not_MD5'}
    if final.exists():raise FileExistsError('Final archive appeared during validation')
    # Hard-link creation is exclusive; never replace an existing completed archive.
    import os
    os.link(part,final);part.unlink()
    with receiptpath.open('x') as output:json.dump(receipt,output,indent=2,sort_keys=True);output.write('\n')
    json_save(output_directory/'download_archive_probe.json',receipt)
    json_save(output_directory/'latest_archive_probe.json',receipt)
    return receipt
