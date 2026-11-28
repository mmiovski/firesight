"""Public incident metadata audit helpers; associations are not frame labels."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import parse_qs, urlsplit

import requests
from urllib3.exceptions import HTTPError as TransportError

from .feasibility import PACIFIC
from .figlib import ArchiveClient, BudgetExceeded, official_url, parse_image, utc_iso, validate_image

NIFC_LAYER = 'https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations/FeatureServer/0'
FRAP_LAYER = 'https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/California_Historic_Fire_Perimeters/FeatureServer/0'


def json_save(path, data, compact=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + '.part')
    part.write_text(json.dumps(data, indent=None if compact else 2, separators=(',', ':') if compact else None, sort_keys=True, allow_nan=False) + '\n')
    part.replace(path)


def public_research_url(url):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.username or parsed.password or parsed.fragment:
        raise ValueError('Only public HTTPS metadata is allowed')
    if any(k.lower() in {'token','key','api_key','apikey','access_token'} for k in parse_qs(parsed.query,keep_blank_values=True)):
        raise ValueError('Credentials are not accepted')
    if any(parsed.path == urlsplit(base).path + tail and parsed.netloc == urlsplit(base).netloc
           for base in (NIFC_LAYER, FRAP_LAYER) for tail in ('', '/query')):
        return url
    if parsed.netloc == 'www.hpwren.ucsd.edu' and parsed.path.startswith(('/news/', '/cameras/', '/FIgLib/')) and not parsed.query:
        return url
    if parsed.netloc == 'www.fire.ca.gov' and parsed.path.startswith('/incidents/') and not parsed.query:
        return url
    if parsed.netloc == 'cdn.hpwren.ucsd.edu':
        result = official_url(url)
        labels='/HPWREN-FIgLib-Data/Miscellaneous/Labels/HPWREN-BB/CSV/'
        if parsed.path.startswith(labels) and (parsed.path.endswith('/index.html') or parsed.path.endswith('.csv')):
            return result
        if not parsed.path.lower().endswith(('.jpg','.jpeg')):
            raise ValueError('Only selected FIgLib JPEG and label-metadata bodies are allowed')
        if parse_image(result)['capture_epoch_s'] > time.time()-86400:
            raise ValueError('Imagery must be more than 24 hours old')
        return result
    raise ValueError('Unapproved research endpoint')


class ResearchClient(ArchiveClient):
    """Serial, pinned downloads sharing one persistent 100 MB task budget."""
    def __init__(self, ledger, initial_bytes=0, offline=False, max_bytes=100_000_000):
        super().__init__(interval_s=1, attempts=3, offline=offline)
        if not 0 < max_bytes <= 100_000_000 or initial_bytes < 0:
            raise ValueError('Invalid research budget')
        self.max_bytes = max_bytes
        self.ledger_path = Path(ledger)
        self.ledger = json.loads(self.ledger_path.read_text()) if self.ledger_path.exists() else {
            'reserved_bytes':initial_bytes,'received_bytes':initial_bytes,'initial_probe_bytes':initial_bytes,'requests':[]}

    def fetch(self, url, destination, max_object_bytes=4_000_000, jpeg=False, expected_sha256=None):
        url = public_research_url(url)
        path = Path(destination)
        if path.exists():
            result = validate_image(path) if jpeg else {'file_bytes':path.stat().st_size,'sha256':sha256(path.read_bytes()).hexdigest()}
            if expected_sha256 and result['sha256'] != expected_sha256:
                raise ValueError('Pinned cached content changed')
            return result
        if self.offline:
            raise FileNotFoundError(f'Offline source miss: {path}')
        if not 0 < max_object_bytes <= 5_000_000:
            raise ValueError('Object limit must be 1..5000000')
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name+'.part')
        for attempt in range(self.attempts):
            if self.ledger['reserved_bytes']+max_object_bytes > self.max_bytes:
                raise BudgetExceeded('Persistent 100 MB task budget exhausted')
            self.ledger['reserved_bytes'] += max_object_bytes
            json_save(self.ledger_path,self.ledger)
            received=0
            uncertain_bytes=0
            entry={'url':url,'checked_at_utc':utc_iso(time.time()),'status':None}
            try:
                if self.last_request is not None:
                    time.sleep(max(0,1-(time.monotonic()-self.last_request)))
                self.last_request=time.monotonic();self.request_count+=1
                # Identity encoding keeps byte accounting and cached source bodies explicit.
                with self.session.get(url,stream=True,timeout=(10,45),allow_redirects=False) as response:
                    entry['status']=response.status_code
                    declared=response.headers.get('Content-Length')
                    if response.headers.get('Content-Encoding','identity').lower() not in ('identity',''):
                        raise ValueError('Unexpected compressed response despite identity request')
                    if declared and int(declared)>max_object_bytes:
                        raise BudgetExceeded('Declared source body exceeds object limit')
                    with part.open('wb') as output:
                        while received < max_object_bytes:
                            chunk=response.raw.read(min(65536,max_object_bytes-received))
                            if not chunk:break
                            received+=len(chunk);self.transfer_bytes+=len(chunk);output.write(chunk)
                    if not declared and received == max_object_bytes:
                        raise BudgetExceeded('Undelimited response reached cap')
                    if declared and received != int(declared):raise OSError('Incomplete source response')
                    response.raise_for_status()
                    if response.status_code!=200:raise ValueError(f'Unexpected HTTP {response.status_code}')
                result=validate_image(part) if jpeg else {'file_bytes':received,'sha256':sha256(part.read_bytes()).hexdigest()}
                if expected_sha256 and result['sha256']!=expected_sha256:raise ValueError('Pinned source has changed')
                part.replace(path)
                return result
            except (requests.RequestException,TransportError,OSError,ValueError) as error:
                entry['error']=f'{type(error).__name__}: {error}'
                if isinstance(error,(TransportError,requests.ConnectionError,requests.Timeout)):
                    # A failed socket read can consume bytes without returning a chunk.
                    # Keep the full attempt reservation rather than undercount that risk.
                    uncertain_bytes=max_object_bytes-received
                    entry['unobserved_transport_bytes_reserved']=uncertain_bytes
                if isinstance(error,BudgetExceeded):raise
                self._retry(error,attempt)
            finally:
                part.unlink(missing_ok=True)
                self.ledger['received_bytes']+=received
                self.ledger['reserved_bytes']-=max_object_bytes-received-uncertain_bytes
                entry['body_bytes']=received;self.ledger['requests'].append(entry)
                json_save(self.ledger_path,self.ledger)


def arcgis_attributes(payload):
    """Fail on ArcGIS HTTP-200 errors or truncated metadata, not silently empty."""
    if 'error' in payload:raise ValueError(f"ArcGIS error: {payload['error']}")
    if payload.get('exceededTransferLimit'):raise ValueError('ArcGIS page is incomplete')
    features=payload.get('features')
    if not isinstance(features,list):raise ValueError('Missing ArcGIS feature list')
    if any('geometry' in feature for feature in features):raise ValueError('Geometry was not requested')
    return [feature['attributes'] for feature in features]


def epoch_ms(value):
    if value is None:return None
    if not isinstance(value,(int,float)) or not 1_000_000_000_000 <= value < 4_000_000_000_000:
        raise ValueError('Expected a modern ArcGIS millisecond epoch')
    return value/1000


def nifc_record(attributes, source_url, source_hash):
    start=epoch_ms(attributes.get('FireDiscoveryDateTime'))
    return {'record_id':'nifc:'+str(attributes['OBJECTID']),'source':'NIFC_WFIGS_IRWIN_working_record',
            'source_url':source_url,'source_snapshot_sha256':source_hash,'raw_attributes':attributes,
            'name':attributes.get('IncidentName'),'incident_type':attributes.get('IncidentTypeCategory'),
            'discovery_epoch_s':start,'discovery_utc':utc_iso(start) if start else None,
            'discovery_date_pacific':datetime.fromtimestamp(start,PACIFIC).strftime('%Y%m%d') if start else None,
            'county':attributes.get('POOCounty'),'city':attributes.get('POOCity'),
            'unique_fire_identifier':attributes.get('UniqueFireIdentifier'),'irwin_id':attributes.get('IrwinID'),
            'official_record_exists':True,'sequence_association_verified':False}


def date_windows(dates, before_days=7, after_days=1):
    """Merge discovery search windows without treating time coincidence as identity."""
    windows=[]
    for date in sorted(set(dates)):
        local=datetime.strptime(date,'%Y%m%d').replace(tzinfo=PACIFIC)
        left=local-timedelta(days=before_days);right=local+timedelta(days=after_days+1)
        if windows and left <= windows[-1][1]:windows[-1]=(windows[-1][0],max(right,windows[-1][1]))
        else:windows.append((left,right))
    return windows


def temporal_record_candidates(reference_epochs, date_token, records, lookback_days=7):
    """Retain conflicts and all overlapping candidate starts, without geographic guesses."""
    local=datetime.strptime(date_token,'%Y%m%d').replace(tzinfo=PACIFIC)
    anchor=min(reference_epochs) if reference_epochs else None
    lower=anchor-lookback_days*86400 if anchor is not None else (local-timedelta(days=lookback_days)).timestamp()
    upper=anchor+86400 if anchor is not None else (local+timedelta(days=2)).timestamp()
    results=[]
    for record in records:
        start=record.get('discovery_epoch_s')
        if start is None or not lower <= start <= upper:continue
        delta=anchor-start if anchor is not None else None
        results.append({'record_id':record['record_id'],'name':record['name'],'incident_type':record['incident_type'],
                        'county':record.get('county'),'discovery_to_reference_s':delta,
                        'same_pacific_discovery_date':record.get('discovery_date_pacific')==(datetime.fromtimestamp(anchor,PACIFIC).strftime('%Y%m%d') if anchor is not None else date_token),
                        'reported_after_reference':delta < 0 if delta is not None else None,
                        'anchor_basis':'filename_reference_epoch' if anchor is not None else 'directory_date_only_no_onset_invented','evidence_basis':'statewide_temporal_candidate_not_camera_assignment'})
    return sorted(results,key=lambda r:(abs(r['discovery_to_reference_s']) if r['discovery_to_reference_s'] is not None else float('inf'),r['record_id']))


def frap_record(attributes, source_url, source_hash):
    alarm=epoch_ms(attributes.get('ALARM_DATE'))
    return {'record_id':'frap:'+str(attributes['OBJECTID']),'source':'CALFIRE_FRAP_historical_perimeter_attributes',
            'source_url':source_url,'source_snapshot_sha256':source_hash,'raw_attributes':attributes,
            'name':attributes.get('FIRE_NAME'),'incident_type':'WF_perimeter_catalog',
            'alarm_date_utc_rendering':datetime.fromtimestamp(alarm,timezone.utc).strftime('%Y%m%d') if alarm else None,
            'date_basis':'date_only_source_UTC_rendering_not_an_ignition_timestamp',
            'year':attributes.get('YEAR_'),'irwin_id':attributes.get('IRWINID'),
            'official_record_exists':True,'sequence_association_verified':False}


def load_public_records(directory):
    directory=Path(directory);query_inventory=json.loads((directory/'public_query_inventory.json').read_text())
    if not query_inventory.get('complete_pagination'):raise ValueError('Incomplete source collection')
    validate_query_pages(query_inventory['queries'])
    records={}
    for query in query_inventory['queries']:
        path=directory/query['source_file']
        if sha256(path.read_bytes()).hexdigest()!=query['source_sha256']:raise ValueError('Source snapshot changed')
        payload=json.loads(path.read_text())
        if 'error' in payload:raise ValueError(str(payload['error']))
        # Pagination completeness is checked across the recorded page sequence.
        for feature in payload['features']:
            if 'geometry' in feature:raise ValueError('Unexpected perimeter geometry')
            fn=nifc_record if query['source']=='NIFC' else frap_record
            record=fn(feature['attributes'],query['url'],query['source_sha256'])
            key=record['record_id']
            if key in records and record['raw_attributes']!=records[key]['raw_attributes']:
                raise ValueError('Conflicting repeated record in pinned pages')
            records[key]=record
    return sorted(records.values(),key=lambda r:r['record_id'])


def frame_overlap(first, second):
    """Capture-time overlap proves a candidate duplication, not matching bytes."""
    a={row['capture_epoch_s'] for row in first};b={row['capture_epoch_s'] for row in second}
    return sorted(a & b)


def parse_publisher_boxes(text, sequence_id, available_filenames=None):
    """Read publisher boxes without turning unlisted frames into negative labels."""
    import csv
    import io
    reader=csv.DictReader(io.StringIO(text))
    if reader.fieldnames!=['MinX','MinY','MaxX','MaxY','Filename']:
        raise ValueError('Unexpected publisher bounding-box schema')
    rows=[]
    for raw in reader:
        parts=raw['Filename'].replace('\\','/').split('/')
        if len(parts)<2 or parts[-2]!=sequence_id:
            raise ValueError('Box row refers to a different sequence')
        frame=parse_image(parts[-1]);coordinates=[int(raw[k]) for k in ['MinX','MinY','MaxX','MaxY']]
        x1,y1,x2,y2=coordinates
        if not (0<=x1<x2 and 0<=y1<y2):raise ValueError('Invalid publisher box coordinates')
        if available_filenames is not None and frame['filename'] not in available_filenames:
            raise ValueError('Publisher box filename absent from pinned sequence')
        rows.append({'filename':frame['filename'],'capture_epoch_s':frame['capture_epoch_s'],
                     'offset_from_visible_plume_s':frame['offset_from_visible_plume_s'],
                     'bbox_xyxy':coordinates,'class_name_in_csv':None,
                     'annotation_basis':'publisher_bbox_csv_no_class_annotator_or_quality_fields',
                     'negative_labels_implied_for_unlisted_frames':False})
    return rows


def validate_boxes_against_dimensions(boxes, dimensions):
    for box in boxes:
        if box['filename'] in dimensions:
            width,height=dimensions[box['filename']]
            if box['bbox_xyxy'][2]>width or box['bbox_xyxy'][3]>height:
                raise ValueError('Publisher box exceeds decoded image dimensions')
    return True


def normalized_incident_name(value):
    import re
    name=re.sub(r'[^a-z0-9]','',(value or '').lower())
    name=re.sub(r'fire(?:\d{4})?$','',name)
    return name


def cluster_guards(sequence_ids, edges):
    """Review components prevent possible leakage; they are not incident IDs/splits."""
    neighbors={sid:set() for sid in sequence_ids}
    for a,b in edges:
        if a not in neighbors or b not in neighbors:raise ValueError('Unknown sequence in guard link')
        neighbors[a].add(b);neighbors[b].add(a)
    seen=set();components=[]
    for sid in sorted(sequence_ids):
        if sid in seen:continue
        members=[];stack=[sid]
        while stack:
            item=stack.pop()
            if item in seen:continue
            seen.add(item);members.append(item);stack.extend(sorted(neighbors[item]-seen))
        members.sort();components.append({'guard_id':'ir1-'+sha256('\n'.join(members).encode()).hexdigest()[:16],
                                         'sequence_ids':members,'is_verified_incident':False,'split_assigned':False})
    return components


def validate_decision(decision, known_records):
    statuses={'confirmed_wildfire_association','probable_wildfire_candidate',
              'visually_plausible_smoke_unresolved_identity','confirmed_non_target_incident',
              'unresolved_or_conflicting_evidence'}
    if decision['status'] not in statuses:raise ValueError('Unknown incident status')
    if any(record not in known_records for record in decision.get('record_ids',[])):
        raise ValueError('Decision refers to an unknown pinned incident record')
    if decision.get('automatic_frame_labels_permitted'):
        raise ValueError('Incident decisions cannot supply automatic frame labels')
    basis=set(decision.get('evidence_basis',[]))
    if decision['status']=='confirmed_wildfire_association' and not decision.get('incident_identity_verified'):
        raise ValueError('Confirmed association needs independently verified imagery identity')
    if decision['status']=='probable_wildfire_candidate' and basis <= {'date_match','name_match','temporal_record'}:
        raise ValueError('Timing or name coincidence alone cannot promote a candidate')
    return True


def experimental_usability(status, timing_hold=False, sequence_hold=False):
    """Keep event screening distinct from per-frame and latency ground truth."""
    return {'metadata_and_integrity_audit':True,'manual_annotation_pool':not sequence_hold,
            'provisional_wildfire_candidate_pool':status in ('probable_wildfire_candidate','confirmed_wildfire_association') and not sequence_hold,
            'automatic_supervised_smoke_labels':False,'independent_incident_benchmark':False,
            'onset_latency_ground_truth':False,'timing_specific_hold':timing_hold,
            'sequence_specific_hold':sequence_hold,'split_assigned':False}


def validate_query_pages(queries):
    """Require contiguous pages ending with an explicit complete page per search."""
    groups={}
    for query in queries:
        key=(query['source'],query.get('year'),query.get('batch',0))
        groups.setdefault(key,[]).append(query)
    for pages in groups.values():
        pages.sort(key=lambda q:q['offset']);offset=0
        for number,page in enumerate(pages):
            if page['offset']!=offset:raise ValueError('Missing or repeated metadata page')
            last=number==len(pages)-1
            if bool(page['exceeded_transfer_limit'])==last:
                raise ValueError('Truncated or unexpectedly continued metadata search')
            if not last and page['records']<=0:raise ValueError('Empty continuing page')
            offset+=page['records']
    return True
