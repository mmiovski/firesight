"""Evidence-preserving FIgLib extraction and image validation; no training labels."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zoneinfo import ZoneInfo
import fcntl
import json
import os
import re
import shutil
import statistics
import tarfile
import time

from .figlib import parse_image, validate_image, utc_iso
from .figlib_acquisition import file_hash, now, read_json, save_json, verify_object

VERSION = 'task7-extraction-v1'


def bound_digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def verified_records(catalog):
    """Require an acquired receipt, not an arbitrary completed-looking status."""
    rows=[]
    for r in catalog['objects'].values():
        if r['status']!='completed':continue
        v=r.get('verification',{})
        if (r['phase'] not in ('destination_verified','existing_delta_verified')
                or v.get('status')!='completed' or v.get('sha256')!=r['sha256']
                or v.get('bytes')!=r['identity']['bytes'] or len(r['sequence_ids'])!=1):
            raise ValueError('Acquisition receipt or scope conflict')
        rows.append(r)
    return sorted(rows,key=lambda r:r['sequence_ids'][0])


def member_metadata(name, record):
    """Never decode percent escapes or invent annotations for literal aliases."""
    path=PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name:
        raise ValueError('Unsafe member path')
    if not path.name.lower().endswith(('.jpg','.jpeg')):raise ValueError('Not a JPEG')
    alias=next((a for a in record.get('raw_member_preservation',{}).get('alias_pairs',[]) if a['alias_path']==name),None)
    if alias:
        return {'filename':path.name,'capture_epoch_s':alias['shared_epoch_prefix'],
                'capture_timestamp_utc':utc_iso(alias['shared_epoch_prefix']),
                'offset_from_visible_plume_s':None,'reference_epoch_s':None,
                'annotation_status':'unresolved_literal_alias','alias_counterpart_path':alias['counterpart_path'],
                'expected_alias_sha256':alias['shared_sha256'],'smoke_label':None}
    try:
        row=parse_image(path.name)
        row.pop('source_url',None)
        row['filename']=path.name  # Keep literal archive names even when annotations contain URL escapes.
        row['annotation_status']='publisher_offset_not_a_smoke_label'
        return row
    except ValueError:
        match=re.fullmatch(r'(\d{10})\.jpe?g',path.name,re.I)
        if not match:raise ValueError('Unsupported member filename') from None
        epoch=int(match[1])
        return {'filename':path.name,'capture_epoch_s':epoch,'capture_timestamp_utc':utc_iso(epoch),
                'offset_from_visible_plume_s':None,'reference_epoch_s':None,
                'annotation_status':'timestamp_only','smoke_label':None}


def continuity(rows):
    counts=Counter(r['capture_epoch_s'] for r in rows)
    epochs=sorted(counts);deltas=[b-a for a,b in zip(epochs,epochs[1:])]
    cadence=statistics.median(deltas) if deltas else None
    return {'jpeg_members':len(rows),'unique_capture_epochs':len(epochs),
            'duplicate_epoch_members':sum(n-1 for n in counts.values()),
            'first_epoch_s':epochs[0] if epochs else None,'last_epoch_s':epochs[-1] if epochs else None,
            'median_positive_interval_s':cadence,'interval_histogram_s':{str(k):v for k,v in Counter(deltas).items()},
            'gaps_over_1_5x_median':[{'after_epoch_s':a,'before_epoch_s':b,'seconds':b-a}
                for a,b in zip(epochs,epochs[1:]) if cadence and b-a>1.5*cadence],
            'reference_epochs_s':sorted({r['reference_epoch_s'] for r in rows if r.get('reference_epoch_s') is not None})}


def _write_member(stream, target, size):
    """Resume an owned partial only after byte-for-byte prefix comparison."""
    if target.is_symlink() or target.with_name(target.name+'.task7-part').is_symlink():
        raise ValueError('Symlink in extracted cache')
    part=target.with_name(target.name+'.task7-part')
    target.parent.mkdir(parents=True,exist_ok=True)
    existing=target if target.exists() else part if part.exists() else None
    offset=0;h=sha256()
    if existing:
        if not existing.is_file() or existing.stat().st_size>size:raise ValueError('Conflicting extracted member size')
        with existing.open('rb') as f:
            for block in iter(lambda:f.read(1048576),b''):
                if stream.read(len(block))!=block:raise ValueError('Conflicting extracted member bytes')
                h.update(block);offset+=len(block)
        if existing==target:
            if offset!=size or stream.read(1):raise ValueError('Incomplete existing member')
            return h.hexdigest()
    if not target.exists():
        with part.open('ab' if part.exists() else 'xb') as f:
            while offset<size:
                block=stream.read(min(1048576,size-offset))
                if not block:raise ValueError('Truncated archive member')
                f.write(block);offset+=len(block);h.update(block)
            if stream.read(1):raise ValueError('Oversized archive member')
            f.flush();os.fsync(f.fileno())
        if target.exists():raise ValueError('Destination appeared during extraction')
        part.rename(target)
    return h.hexdigest()


def process_archive(record, cache_root, receipt_root, input_binding, max_expanded_bytes=1000000000):
    started=time.monotonic();cpu=time.process_time();sid=record['sequence_ids'][0]
    object_id=record['object_id']
    if not re.fullmatch(r'[a-f0-9]{24}',object_id):raise ValueError('Unsafe object ID')
    folder=Path(cache_root)/object_id;folder.mkdir(parents=True,exist_ok=True)
    if folder.is_symlink() or folder.resolve()!=folder.absolute():raise ValueError('Unsafe cache root')
    with (folder/'.task7-lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        owner={'version':VERSION,'input_binding':input_binding,'object_id':object_id,
               'archive_sha256':record['sha256'],'record_sha256':bound_digest(record)}
        marker=folder/'.task7-owner.json'
        if marker.exists():
            if read_json(marker)!=owner:raise ValueError('Cache ownership changed')
        else:
            if any(p.name!='.task7-lock' for p in folder.iterdir()):raise ValueError('Unowned existing cache')
            save_json(marker,owner,exclusive=True)
        receipt=Path(receipt_root)/(object_id+'.json')
        if receipt.exists():
            result=read_json(receipt)
            if result['owner']!=owner or result['status']!='complete':raise ValueError('Receipt ownership conflict')
            for row in result['members']:
                p=folder/row['path']
                if p.is_symlink() or not p.is_file() or file_hash(p)!=row['sha256']:raise ValueError('Cached member changed')
            return result
        path=Path(record['destination_path']);before=path.stat()
        integrity=verify_object(record,path,max_expanded_bytes,decode_jpegs=False)
        if integrity['status']!='completed':raise ValueError('Source integrity failure: '+str(integrity.get('error')))
        eligibility=record['eligibility'][sid];camera=eligibility['original_member_metadata']['camera_id']
        members=[];images=[]
        with tarfile.open(path,'r|gz') as archive:
            # Validate each name before touching the filesystem; the full archive was already checked above.
            seen=set();expanded=0
            for member in archive:
                name=member.name;p=PurePosixPath(name)
                if (p.is_absolute() or '..' in p.parts or '\\' in name or not (member.isfile() or member.isdir())
                        or str(p) in seen or member.size<0):raise ValueError('Unsafe/duplicate archive member')
                seen.add(str(p));expanded+=member.size
                if len(seen)>2000 or expanded>max_expanded_bytes:raise ValueError('Archive expansion limit')
                target=folder/p
                if not target.resolve().is_relative_to(folder) or any(q.is_symlink() for q in [target,*target.parents]):raise ValueError('Cache path escape')
                if member.isdir():target.mkdir(parents=True,exist_ok=True);continue
                with archive.extractfile(member) as stream:member_sha=_write_member(stream,target,member.size)
                members.append({'path':name,'bytes':member.size,'sha256':member_sha})
                if not name.lower().endswith(('.jpg','.jpeg')):continue
                frame=member_metadata(name,record)
                if frame.get('expected_alias_sha256') and frame['expected_alias_sha256']!=member_sha:raise ValueError('Alias bytes changed')
                frame.update(sequence_id=sid,object_id=object_id,camera_id=camera,member_path=name,
                             cache_path=str(target),source_archive_url=record['identity']['url'],
                             source_archive_path=str(path),source_archive_sha256=record['sha256'],
                             source_listing_sha256=record['listing_html_sha256'],member_sha256=member_sha,
                             source_metadata_revisions=record.get('source_metadata_revisions',[]),
                             scientific_quarantine=record.get('scientific_quarantine'),
                             prior_scientific_eligibility=eligibility,
                             capture_timestamp_pacific=datetime.fromtimestamp(frame['capture_epoch_s'],ZoneInfo('America/Los_Angeles')).isoformat(),
                             smoke_label=None,smoke_label_status='not_adjudicated',benchmark_eligible=False)
                try:
                    frame['validation']=validate_image(target)
                    if frame['validation']['sha256']!=member_sha:raise ValueError('Image changed during decoding')
                    frame['decode_status']='passed'
                except (OSError,ValueError) as error:
                    frame.update(decode_status='failed',validation_error={'type':type(error).__name__,'message':str(error)})
                images.append(frame)
        after=path.stat()
        if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError('Source changed during extraction')
        expected=integrity['integrity']['jpeg_count']
        if len(images)!=expected:raise ValueError('Incomplete extracted JPEG membership')
        result={'owner':owner,'status':'complete','sequence_id':sid,'source_verification':integrity,
                'members':members,'images':sorted(images,key=lambda r:(r['capture_epoch_s'],r['filename'])),
                'continuity':continuity(images),'decode_failures':sum(r['decode_status']!='passed' for r in images),
                'payload_bytes':sum(r['bytes'] for r in members),'elapsed_seconds':time.monotonic()-started,
                'cpu_seconds':time.process_time()-cpu,'completed_utc':now()}
        save_json(receipt,result,exclusive=True)
        return result


def duplicate_assessment(rows):
    groups={}
    for field in ['member_sha256','rgb_pixel_sha256','camera_epoch']:
        bucket=defaultdict(list)
        for r in rows:
            if field=='member_sha256':key=r[field]
            elif field=='rgb_pixel_sha256':key=r.get('validation',{}).get(field)
            else:key=(r.get('camera_id') or 'unknown:'+r['object_id'],r['capture_epoch_s'])
            if key is not None:bucket[key].append(r)
        groups[field]={'distinct_keys':len(bucket),'duplicate_groups':[
            {'key':list(k) if isinstance(k,tuple) else k,'images':[{'sequence_id':r['sequence_id'],'member_path':r['member_path'],'member_sha256':r['member_sha256'],'rgb_pixel_sha256':r.get('validation',{}).get('rgb_pixel_sha256')} for r in rs]}
            for k,rs in bucket.items() if len(rs)>1]}
    groups['interpretation']='Content hashes and camera/epoch keys are observational equivalence candidates, not independent-fire or certified-capture counts.'
    return groups


def run_extraction(catalog_path,cache_root,metadata_root,*,workers=8,limit=None):
    if not 1<=workers<=16:raise ValueError('Worker bound exceeded')
    catalog=read_json(catalog_path);records=verified_records(catalog)
    binding={'catalog_sha256':file_hash(catalog_path),'implementation_sha256':file_hash(__file__),'version':VERSION}
    root=Path(metadata_root);root.mkdir(parents=True,exist_ok=True);cache=Path(cache_root);cache.mkdir(parents=True,exist_ok=True)
    for base in (root,cache):
        if base.is_symlink() or base.resolve()!=base.absolute():raise ValueError('Symlink output root')
    marker=root/'run_specification.json';spec={'input_binding':binding,'cache_root':str(cache),'original_acquired_archives':len(records)}
    if marker.exists():
        if read_json(marker)!=spec:raise ValueError('Run specification changed; use reviewed version')
    else:
        if any(root.iterdir()):raise ValueError('Unowned metadata directory')
        save_json(marker,spec,exclusive=True)
    receipt_root=root/'archives';receipt_root.mkdir(exist_ok=True)
    required=sum(r['verification']['integrity']['expanded_tar_bytes'] for r in records)
    if shutil.disk_usage(cache).free<required+5000000000:raise ValueError('Insufficient extraction storage reserve')
    chosen=records[:limit] if limit is not None else records
    started=time.monotonic();completed=[]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(process_archive,r,cache,receipt_root,binding):r for r in chosen}
        for future in as_completed(futures):
            result=future.result();completed.append(result)
            save_json(root/'progress.json',{'updated_utc':now(),'completed_in_invocation':len(completed),'scheduled':len(chosen),'total_acquired':len(records),'last_sequence_id':result['sequence_id'],'status':'RUNNING'})
            print(json.dumps({'completed':len(completed),'scheduled':len(chosen),'sequence_id':result['sequence_id'],'images':len(result['images']),'decode_failures':result['decode_failures']}),flush=True)
    rows=[row for result in completed for row in result['images']]
    if len(chosen)!=len(records):
        save_json(root/'pilot_summary.json',{'status':'PILOT_COMPLETE','archives':len(completed),'images':len(rows),'elapsed_seconds':time.monotonic()-started});return
    rows.sort(key=lambda r:(r['sequence_id'],r['capture_epoch_s'],r['filename']))
    save_json(root/'image_catalog.json',{'schema_version':1,'input_binding':binding,'labels_assigned':False,'images':rows})
    import pandas as pd
    flat=[]
    for r in rows:
        row={k:v for k,v in r.items() if k not in ('prior_scientific_eligibility','validation','source_metadata_revisions')}
        row.update({'prior_scientific_eligibility_json':json.dumps(r['prior_scientific_eligibility'],sort_keys=True),'source_metadata_revisions_json':json.dumps(r['source_metadata_revisions'],sort_keys=True)})
        row.update(r.get('validation',{}));flat.append(row)
    pd.DataFrame(flat).to_parquet(root/'image_catalog.parquet',index=False)
    duplicates=duplicate_assessment(rows);save_json(root/'duplicates.json',duplicates)
    all_paths=[cache]+list(cache.rglob('*'))
    summary={'status':'COMPLETE','completed_utc':now(),'input_binding':binding,'acquired_archives':len(records),'compressed_bytes':sum(r['identity']['bytes'] for r in records),'raw_jpeg_members':len(rows),'decoded_images':sum(r['decode_status']=='passed' for r in rows),'decode_failures':sum(r['decode_status']!='passed' for r in rows),'distinct_encoded_images':duplicates['member_sha256']['distinct_keys'],'distinct_decoded_rgb_arrays':duplicates['rgb_pixel_sha256']['distinct_keys'],'camera_epoch_keys':duplicates['camera_epoch']['distinct_keys'],'independent_captures_certified':False,'independent_fire_count_certified':False,'smoke_labels_assigned':0,'sequence_continuity':{r['sequence_id']:r['continuity'] for r in completed},'payload_bytes':sum(r['payload_bytes'] for r in completed),'cache_logical_bytes':sum(p.stat().st_size for p in all_paths if p.is_file()),'cache_allocated_tree_bytes':sum(p.stat().st_blocks*512 for p in all_paths),'cache_files':sum(p.is_file() for p in all_paths),'invocation_wall_seconds':time.monotonic()-started,'total_archive_cpu_seconds':sum(r['cpu_seconds'] for r in completed),'worker_count':workers,'slurm_job_id':os.environ.get('SLURM_JOB_ID'),'hostname':os.uname().nodename}
    save_json(root/'extraction_summary.json',summary);save_json(root/'progress.json',{'status':'COMPLETE','archives':len(records),'jpeg_members':len(rows),'completed_utc':now()});print(json.dumps({k:v for k,v in summary.items() if k!='sequence_continuity'}),flush=True)
