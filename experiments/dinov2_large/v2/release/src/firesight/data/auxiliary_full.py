"""Task 6: bounded auxiliary acquisition. Raw evidence never implies labels."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path, PurePosixPath
import io
import json
import logging
import math
import os
import shutil
import time
import zipfile

import numpy as np
import pandas as pd
import requests

from .auxiliary import relative_humidity
from .figlib_acquisition import file_hash, now, read_json, save_json

DATASET = 'reanalysis-era5-land-timeseries'
VARIABLES = ['2m_temperature', '2m_dewpoint_temperature', '10m_u_component_of_wind',
             '10m_v_component_of_wind', 'surface_pressure', 'total_precipitation',
             'surface_solar_radiation_downwards', 'volumetric_soil_water_level_1']
UNITS = {'t2m':'K', 'd2m':'K', 'u10':'m s-1', 'v10':'m s-1', 'sp':'Pa',
         'tp':'m per preceding hour', 'ssrd':'J m-2 per preceding hour', 'swvl1':'m3 m-3 (0-7 cm)'}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def pinned_state(path, spec):
    state = read_json(path) if Path(path).exists() else {'specification': spec, 'created_utc': now(), 'records': {}}
    if digest(state['specification']) != digest(spec):
        raise ValueError('Acquisition specification changed; preserve state and create a reviewed new version')
    save_json(path, state)
    return state


class DownloadBudget:
    """Crash-safe reservations, checksum cache, and checkpointed HTTP ranges.

    Source descriptions must never contain signed result URLs or credentials.
    Reservation limits are pinned, including unsuccessful/interrupted requests.
    """
    def __init__(self, path, limit, interval=1):
        self.path = Path(path)
        self.state = pinned_state(self.path, {'limit_bytes': limit, 'interval_seconds': interval})
        self.state.setdefault('charged_bytes', 0)
        self.interval = interval
        self.last = 0

    def save(self):
        save_json(self.path, self.state)

    def get(self, url, path, *, source, maximum, expected_size=None, private_url=False, params=None):
        path = Path(path)
        key = digest({'path': str(path), 'source': source})
        record = self.state['records'].get(key)
        if record and record.get('sha256'):
            if not path.is_file() or path.is_symlink() or file_hash(path) != record['sha256']:
                raise ValueError('Cached payload changed')
            return record
        part = path.with_name(path.name + '.part')
        if record is None:
            if path.exists() or part.exists():
                raise ValueError('Unowned existing download; refuse overwrite')
            if maximum <= 0 or self.state['charged_bytes'] + maximum > self.state['specification']['limit_bytes']:
                raise ValueError('Persistent transfer budget exhausted')
            if shutil.disk_usage(path.parent if path.parent.exists() else '.').free < maximum + 2_000_000_000:
                raise ValueError('Insufficient local storage reserve')
            self.state['charged_bytes'] += maximum
            record = {'source': source, 'path': str(path), 'reservation': maximum, 'checkpoint_bytes': 0,
                      'checkpoint_sha256': sha256(b'').hexdigest(), 'status': 'reserved'}
            self.state['records'][key] = record
            self.save()
        elif record.get('status') == 'unavailable':
            raise FileNotFoundError('Previously unavailable public source; no repeat request')
        elif record['reservation'] != maximum:
            raise ValueError('Download reservation changed')
        if path.exists():
            # Atomic move succeeded before journal update: adopt only the exact full checkpoint.
            if record['checkpoint_bytes'] != expected_size or file_hash(path) != record['checkpoint_sha256']:
                raise ValueError('Ambiguous completed download')
        else:
            offset = record['checkpoint_bytes']
            if part.exists():
                if part.stat().st_size != offset or file_hash(part) != record['checkpoint_sha256']:
                    raise ValueError('Interrupted payload/checkpoint conflict; preserve evidence')
            elif offset:
                raise ValueError('Missing partial checkpoint')
            headers = {'Accept-Encoding': 'identity', 'User-Agent': 'FireSight/0.1 bounded research acquisition'}
            if offset:
                headers['Range'] = f'bytes={offset}-'
                if record.get('etag'): headers['If-Range'] = record['etag']
            time.sleep(max(0, self.interval - (time.monotonic() - self.last)))
            self.last = time.monotonic()
            try:
                with requests.get(url, params=params, headers=headers, stream=True, timeout=(15,90),
                                  allow_redirects=private_url) as reply:
                    if reply.status_code in (403,404,410) and not private_url:
                        record.update(status='unavailable', http_status=reply.status_code)
                        self.save()
                        raise FileNotFoundError(f'Public source unavailable HTTP {reply.status_code}')
                    if reply.status_code != (206 if offset else 200):
                        raise RuntimeError(f'Download HTTP {reply.status_code}; no automatic retry')
                    if offset and not reply.headers.get('Content-Range','').startswith(f'bytes {offset}-'):
                        raise ValueError('Incorrect range response')
                    if record.get('etag') and record['etag'] != reply.headers.get('ETag'):
                        raise ValueError('Source identity changed during resumed download')
                    record.setdefault('etag', reply.headers.get('ETag'))
                    record.setdefault('last_modified', reply.headers.get('Last-Modified'))
                    declared = reply.headers.get('Content-Length')
                    total = offset + int(declared) if declared is not None else None
                    if total is not None and (total > maximum or expected_size is not None and total != expected_size):
                        raise ValueError('Download size differs from bounded source declaration')
                    path.parent.mkdir(parents=True, exist_ok=True)
                    h = sha256()
                    if offset:
                        with part.open('rb') as previous:
                            for block in iter(lambda: previous.read(1_048_576), b''): h.update(block)
                    with part.open('ab' if offset else 'xb') as output:
                        for block in reply.iter_content(262144):
                            if not block: continue
                            if offset + len(block) > maximum: raise ValueError('Object exceeds reserved cap')
                            output.write(block); output.flush(); os.fsync(output.fileno())
                            offset += len(block); h.update(block)
                            record.update(checkpoint_bytes=offset, checkpoint_sha256=h.hexdigest(), status='partial')
                            self.save()
                    if total is not None and offset != total or expected_size is not None and offset != expected_size:
                        raise ValueError('Incomplete result retained for range resume')
                    if not offset: raise ValueError('Empty result')
                    part.replace(path)
            except requests.RequestException:
                # Exception text can contain signed CDS URLs; omit it entirely.
                raise RuntimeError('Network download interrupted; checkpoint retained; URL omitted') from None
        size = path.stat().st_size
        record.update(bytes=size, sha256=file_hash(path), status='complete', completed_utc=now())
        self.state['charged_bytes'] -= maximum - size
        self.save()
        return record


def weather_plan(mapping, end):
    grids = sorted({tuple(x) for x in mapping['unique_current_grid_nodes']})
    if len(grids) != 33 or end < '2026-01-01' or end > datetime.now(timezone.utc).date().isoformat():
        raise ValueError('Unexpected grid scope or availability date')
    return [{'variable': VARIABLES, 'location': {'latitude': lat, 'longitude': lon},
             'date': '2016-01-01/' + end, 'data_format': 'csv'} for lat,lon in grids]


def quality_flags(frame):
    """Flags: 1 missing, 2 broad physical-range screen, 4 numerical-negative.

    Flags are research screens, not corrections or evidence of publisher error.
    Raw values are unchanged. Tiny negatives are distinguished from large ones.
    """
    bounds = {'t2m':(180,340), 'd2m':(150,340), 'u10':(-100,100), 'v10':(-100,100),
              'sp':(30000,110000), 'tp':(0,0.5), 'ssrd':(0,6_000_000), 'swvl1':(0,1)}
    flags = pd.DataFrame(index=frame.index)
    for k,(lo,hi) in bounds.items():
        v = frame[k]
        if np.isinf(v).any(): raise ValueError('Infinite weather value')
        flag = np.where(v.isna(),1,0).astype('uint8')
        numerical = ((v<0)&(v>=-1e-6)) if k=='tp' else ((v<0)&(v>=-10)) if k=='ssrd' else pd.Series(False,index=frame.index)
        flag |= np.where(numerical,4,0).astype('uint8')
        flag |= np.where(((v<lo)|(v>hi)) & ~numerical,2,0).astype('uint8')
        if k=='d2m': flag |= np.where(v>frame['t2m']+0.2,2,0).astype('uint8')
        flags[k+'_qc'] = flag
    return flags


def validate_weather_zip(path, request, out_root):
    """Validate one long grid series on the Mac; source ZIP CRC checked by reads."""
    start,end = request['date'].split('/')
    expected = pd.date_range(start, pd.Timestamp(end)+pd.Timedelta(hours=23), freq='h', tz='UTC')
    max_rows = len(expected)
    merged = None; groups=[]; seen=set()
    with zipfile.ZipFile(path) as archive:
        infos=archive.infolist()
        if not 1<=len(infos)<=8 or len({x.filename for x in infos}) != len(infos) or sum(x.file_size for x in infos)>500_000_000:
            raise ValueError('Unexpected weather archive extent')
        for item in infos:
            p=PurePosixPath(item.filename)
            if p.is_absolute() or '..' in p.parts or '\\' in item.filename or item.is_dir() or p.suffix!='.csv':
                raise ValueError('Unsafe weather archive member')
            # A single point decade is ~95k rows; one CSV group at a time bounds RAM.
            body=archive.read(item)
            table=pd.read_csv(io.BytesIO(body))
            if len(table)>max_rows: raise ValueError('Too many weather rows')
            required={'valid_time','latitude','longitude'}
            variables=set(table.columns)-required
            if not required.issubset(table.columns) or not variables or variables-set(UNITS) or seen&variables:
                raise ValueError('Missing/duplicate/unexpected weather variables')
            seen |= variables
            stamps=pd.to_datetime(table.pop('valid_time'),utc=True)
            if stamps.duplicated().any() or not stamps.is_monotonic_increasing or not pd.DatetimeIndex(stamps).isin(expected).all():
                raise ValueError('Duplicate/unordered/out-of-range weather time')
            for axis in ['latitude','longitude']:
                if not np.allclose(table[axis],request['location'][axis],rtol=0,atol=1e-6):
                    raise ValueError('Wrong returned grid')
            table.index=pd.DatetimeIndex(stamps,name='timestamp_utc')
            groups.append({'member':item.filename,'sha256':sha256(body).hexdigest(),'bytes':len(body),'rows':len(table),
                           'exact_returned_coordinates':{x:sorted(table[x].unique().tolist()) for x in ['latitude','longitude']}})
            table=table.drop(columns=['latitude','longitude'])
            merged=table if merged is None else merged.join(table,how='outer',validate='one_to_one')
    if seen != set(UNITS): raise ValueError('Incomplete weather variable set')
    present_hours=len(merged);missing_hours=len(expected.difference(merged.index))
    merged=merged.reindex(expected);merged.index.name='timestamp_utc'
    for k in UNITS: merged[k]=pd.to_numeric(merged[k],errors='raise')
    flags=quality_flags(merged)
    key=digest(request);root=Path(out_root);root.mkdir(parents=True,exist_ok=True)
    # Raw original values in ZIP; this validated table adds flags without altering values.
    validated=pd.concat([merged,flags],axis=1)
    validated['latitude']=request['location']['latitude'];validated['longitude']=request['location']['longitude']
    features=pd.DataFrame(index=merged.index)
    good=merged.copy()
    for k in UNITS: good.loc[flags[k+'_qc']!=0,k]=np.nan
    features['wind_speed_m_s']=np.hypot(good.u10,good.v10)
    features['relative_humidity_percent']=[relative_humidity(t,d) if pd.notna(t) and pd.notna(d) else np.nan for t,d in zip(good.t2m,good.d2m)]
    features['solar_hourly_mean_W_m2']=good.ssrd/3600
    paths={}
    for label,table in [('validated',validated),('derived',features)]:
        target=root/f'{key}.{label}.parquet';part=target.with_suffix('.part')
        if part.exists(): raise ValueError('Uncheckpointed table output; preserve before recovery')
        table.to_parquet(part);new_sha=file_hash(part)
        if target.exists():
            if file_hash(target)!=new_sha: raise ValueError('Validated output conflict')
            part.unlink()
        else: part.replace(target)
        paths[label]={'path':str(target),'bytes':target.stat().st_size,'sha256':new_sha}
    return {'request':request,'source_sha256':file_hash(path),'expected_hours':len(expected),'present_hours':present_hours,
            'missing_hours':missing_hours,'missing_values':{k:int(merged[k].isna().sum()) for k in UNITS},
            'quality_counts':{k:{'missing':int((flags[k+'_qc']&1!=0).sum()),'physical_screen':int((flags[k+'_qc']&2!=0).sum()),
                                'numerical_negative':int((flags[k+'_qc']&4!=0).sum())} for k in UNITS},
            'groups':groups,'tables':paths,'units':UNITS,'timezone':'UTC','deaccumulation_applied':False,
            'raw_values_modified':False,'image_assignment_performed':False}


def weather_step(config, *, client=None, max_active=2):
    import cdsapi
    logging.getLogger('ecmwf.datastores').setLevel(logging.ERROR)
    root=Path(config['metadata_root']);raw=Path(config['raw_root'])/'weather'
    mapping=read_json(root/'camera_coordinates_and_history.json')
    end=read_json(root/'public_sources.json')['latest_available_date']
    plan=weather_plan(mapping,end)
    state_path=root/'weather_jobs.json'
    state=pinned_state(state_path,{'dataset':DATASET,'requests':plan})
    budget=DownloadBudget(root/'weather_download_budget.json',config['weather_max_bytes'])
    api=client or cdsapi.Client(quiet=True,progress=False,timeout=60,retry_max=1,wait_until_complete=False).client
    api.check_authentication()
    # Process saved jobs before issuing more, never silently resubmit ambiguous requests.
    for key,record in state['records'].items():
        if not record.get('request_id'): raise ValueError('Ambiguous CDS submission; inspect account, do not duplicate')
        if record.get('validation'):
            if file_hash(record['path'])!=record['sha256']: raise ValueError('Weather raw source changed')
            for table in record['validation']['tables'].values():
                if file_hash(table['path'])!=table['sha256']: raise ValueError('Validated weather table changed')
            continue
        job=api.get_remote(record['request_id']);record['status']=job.status;save_json(state_path,state)
        if record['status'] in ('failed','rejected','dismissed','deleted'):
            raise RuntimeError('CDS request failed; saved identity retained, no automatic resubmission')
        if record['status']=='successful':
            result=job.get_results();size=result.content_length
            if not 0<size<=120_000_000:raise ValueError('Long weather response exceeds bounded cap')
            path=raw/(key+'.zip')
            proof=budget.get(result.location,path,source={'dataset':DATASET,'request_id':record['request_id']},
                             maximum=size,expected_size=size,private_url=True)
            record.update(path=str(path),bytes=proof['bytes'],sha256=proof['sha256'])
            save_json(state_path,state)
            record['validation']=validate_weather_zip(path,record['request'],Path(config['processed_root'])/'weather')
            save_json(state_path,state)
            print('weather verified',record['request']['location'],record['validation']['present_hours'],'hours',flush=True)
    active=sum(not r.get('validation') for r in state['records'].values())
    for request in plan:
        key=digest(request)
        if key in state['records']: continue
        if active>=max_active: break
        state['records'][key]={'request':request,'status':'SUBMITTING','submitted_utc':now()};save_json(state_path,state)
        try: job=api.submit(DATASET,request)
        except Exception: raise RuntimeError('CDS submission interrupted; account reconciliation required; secrets omitted') from None
        state['records'][key].update(request_id=job.request_id,status='accepted');save_json(state_path,state)
        active+=1
    complete=len(state['records'])==len(plan) and all(r.get('validation') for r in state['records'].values())
    state.update(complete=bool(complete),checked_utc=now());save_json(state_path,state)
    print('weather progress',sum(bool(r.get('validation')) for r in state['records'].values()),'/',len(plan),'active',active,flush=True)
    return bool(complete)


def acquire_geo(config):
    """Small site patches, deduplicated by site; previous pilot payloads are reused."""
    from pyproj import Transformer
    from PIL import Image
    import xml.etree.ElementTree as ET
    from .auxiliary import PublicCache,validate_geotiff
    root=Path(config['metadata_root']);raw=Path(config['raw_root'])/'geospatial'
    mapping=read_json(root/'camera_coordinates_and_history.json')
    sites={}
    for row in mapping['cameras']:
        if row['current_exact_match']:
            site=sites.setdefault(row['site_id'],{'latitude':row['latitude'],'longitude':row['longitude'],'camera_ids':[]})
            if (site['latitude'],site['longitude'])!=(row['latitude'],row['longitude']):raise ValueError('Conflicting site coordinates')
            site['camera_ids'].append(row['camera_id'])
    settings=config['geo'];path=root/'geospatial_manifest.json'
    state=pinned_state(path,{'sites':sites,'settings':settings,'mapping_sha256':file_hash(root/'camera_coordinates_and_history.json')})
    cache=RetryPublicCache(root/'geo_cache',limit=config['public_max_bytes'])
    coverage='mrlc_Land-Cover-Native_conus_year_data:Land-Cover-Native_conus_year_data'
    wcs='https://dmsdata.cr.usgs.gov/geoserver/mrlc_Land-Cover-Native_conus_year_data/wcs'
    body,description=cache.get(wcs,root/'geo_sources/nlcd_describe.xml',{'service':'WCS','request':'DescribeCoverage','version':'1.0.0','coverage':coverage})
    years=sorted({int(e.text[:4]) for e in ET.fromstring(body).iter() if e.tag.split('}')[-1]=='timePosition'})
    if not set(settings['nlcd_years']).issubset(years):raise ValueError('Requested land-cover year not available')
    service='https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer'
    body,service_proof=cache.get(service,root/'geo_sources/3dep_service.json',{'f':'json'})
    service_info=json.loads(body);transform=Transformer.from_crs(4326,5070,always_xy=True)
    pilot=Path('data/interim/auxiliary_task5')
    reused={}
    for kind,filename in [('terrain','terrain_manifest.json'),('land_cover','land_cover_manifest.json')]:
        for feature in read_json(pilot/filename)['features']:
            reused[(feature['site_id'],kind,feature.get('year'))]=feature
    for sid,site in sorted(sites.items()):
        lat,lon=site['latitude'],site['longitude'];d=settings['half_width_degrees'];x,y=transform.transform(lon,lat)
        for year in [None]+settings['nlcd_years']:
            kind='terrain' if year is None else 'land_cover';key=sid+':'+kind+':'+str(year)
            if key in state['records']:
                record=state['records'][key]
                if file_hash(record['path'])!=record['sha256']:raise ValueError('Geospatial payload changed')
                continue
            if key in state.get('failures',{}):continue
            try:
                original=reused.get((sid,kind,year))
                if original:
                    if file_hash(original['path'])!=original['sha256']:raise ValueError('Pilot geospatial payload changed')
                    record={**original,'reused_from_task5':True,'camera_ids':site['camera_ids']}
                elif year is None:
                    request={'bbox':f'{lon-d},{lat-d},{lon+d},{lat+d}','bboxSR':4326,'imageSR':3857,
                             'size':f'{settings["raster_size"]},{settings["raster_size"]}','format':'tiff','pixelType':'F32',
                             'renderingRule':json.dumps({'rasterFunction':'None'}),'f':'json'}
                    body,export_proof=cache.get(service+'/exportImage',root/'geo_sources'/f'{sid}_3dep_export.json',request)
                    export=json.loads(body)
                    if 'error' in export:raise ValueError('3DEP service error; no automatic substitute')
                    target=raw/sid/'3dep.tif';body,proof=cache.get(export['href'],target)
                    with Image.open(io.BytesIO(body)) as image:
                        image.load();values=np.asarray(image,dtype=float);valid=np.isfinite(values)&(values>-500)&(values<9000)
                        if image.format!='TIFF' or not valid.any():raise ValueError('Invalid DEM pixels')
                        record={'site_id':sid,'camera_ids':site['camera_ids'],'path':str(target),'sha256':proof['sha256'],
                                'source':'USGS 3DEP dynamic mosaic','service_metadata':service_proof,'request':request,
                                'export_provenance':export_proof,'source_version_as_declared':service_info.get('copyrightText'),
                                'original_acquisition_date':'not established by export','vertical_unit':'m','vertical_datum':'not established',
                                'native_resolution':'mixed sources; projected export spacing is not native source resolution',
                                'extent':export['extent'],'valid_fraction':float(valid.mean()),'minimum_m':float(values[valid].min()),
                                'maximum_m':float(values[valid].max()),'center_elevation_m':float(values[image.height//2,image.width//2]),
                                'geotiff_validation':validate_geotiff(target,3857),'raw_source_retrieval':proof}
                else:
                    request={'service':'WCS','version':'1.0.0','request':'GetCoverage','coverage':coverage,'CRS':'EPSG:5070',
                             'RESPONSE_CRS':'EPSG:5070','BBOX':','.join(str(v) for v in [x-600,y-600,x+600,y+600]),
                             'RESX':30,'RESY':30,'FORMAT':'GeoTIFF','TIME':f'{year}-01-01T00:00:00.000Z'}
                    target=raw/sid/f'annual_nlcd_{year}.tif';body,proof=cache.get(wcs,target,request)
                    with Image.open(io.BytesIO(body)) as image:
                        image.load();values=np.asarray(image);unique,counts=np.unique(values,return_counts=True)
                        if image.format!='TIFF' or set(unique)-{0,255,11,12,21,22,23,24,31,41,42,43,52,71,81,82,90,95}:
                            raise ValueError('Unexpected land-cover categories')
                        if not np.any((values!=0)&(values!=255)):raise ValueError('Land-cover patch all missing')
                        record={'site_id':sid,'camera_ids':site['camera_ids'],'path':str(target),'sha256':proof['sha256'],'year':year,
                                'source':'USGS Annual NLCD native-year WCS','crs':'EPSG:5070','native_resolution_m':30,
                                'geotiff_validation':validate_geotiff(target,5070),'class_counts':dict(zip(map(str,unique),map(int,counts))),
                                'nodata_classes':[0,255],'request':request,'retrieval':proof,'describe_coverage':description,
                                'product_release':'WCS does not explicitly declare release; public Collection1.2 supports through2025',
                                'publication_date_for_exact_raster':'not established; retrieval time is not publication time'}
            except requests.HTTPError as error:
                code=getattr(error.response,'status_code',None)
                if code not in (500,502,503,504):raise
                state.setdefault('failures',{})[key]={'site_id':sid,'kind':kind,'year':year,'http_status':code,
                    'reason':'Transient-source retry allowance exhausted; no further attempts in this version','recorded_utc':now()}
                save_json(path,state);continue
            except RuntimeError as error:
                if str(error)!='Public service retry limit reached; retain source failure evidence':raise
                state.setdefault('failures',{})[key]={'site_id':sid,'kind':kind,'year':year,
                    'reason':str(error),'recorded_utc':now()}
                save_json(path,state);continue
            record.update(kind=kind,historical_camera_location_verified=False,represents_camera_field_of_view=False)
            state['records'][key]=record;save_json(path,state)
        print('USGS verified site',sid,flush=True)
    state.update(complete=len(state['records'])==len(sites)*(1+len(settings['nlcd_years'])),available_service_years=years,
                 pre_event_policy='Plan image-year minus one for 2016..2026 using2015..2025; also require publication availability before real-time use. No image joins performed.',
                 checked_utc=now());save_json(path,state)
    return state


def negative_plan(config,mapping):
    settings=config['negative'];cameras=settings['cameras'];windows=settings['windows']
    if len(set(cameras))!=len(cameras):raise ValueError('Repeated candidate camera')
    known={r['camera_id']:r for r in mapping['cameras'] if r['current_exact_match']}
    if any(c not in known for c in cameras):raise ValueError('Candidate camera lacks current catalog match')
    if len({known[c]['site_id'] for c in cameras})!=len(cameras):raise ValueError('Select independent sites, not paired views')
    frames=len(cameras)*sum(w['minutes'] for w in windows)
    if frames>settings['maximum_images'] or frames/60>settings['maximum_nominal_camera_hours']:
        raise ValueError('Candidate coverage budget exceeded')
    if any(not 0<w['minutes']<=180 or not 0<=w['start_minute']<1440 for w in windows):raise ValueError('Invalid candidate window')
    return [{'camera_id':c,'site_id':known[c]['site_id'],'selection':w} for c in cameras for w in windows]


def acquire_negative(config):
    from .feasibility import PACIFIC,parse_pilot_listing,pilot_urls,continuity
    from .hpwren_pilot import public_archive_url
    from .figlib import validate_image
    root=Path(config['metadata_root']);raw=Path(config['raw_root'])/'candidate_negative'
    mapping=read_json(root/'camera_coordinates_and_history.json');plan=negative_plan(config,mapping)
    path=root/'candidate_negative_manifest.json';state=pinned_state(path,{'intervals':plan,'budget':config['negative_max_bytes']})
    budget=DownloadBudget(root/'negative_download_budget.json',config['negative_max_bytes'])
    prior=read_json('data/interim/auxiliary_task5/candidate_negative_manifest.json')
    prior_by_url={r['source_url']:r for r in prior['images']}
    state.setdefault('images',{});state.setdefault('unresolved_intervals',[])
    for planned in plan:
        c=planned['camera_id'];w=planned['selection'];key=f'{c}_{w["date"]}_Q{w["quaver"]}_{w["start_minute"]}'
        if key in state['records']:continue
        listing,_=pilot_urls(c,w['date'],w['quaver']);public_archive_url(listing)
        target=root/'negative_listings'/(key+'.txt')
        try:proof=budget.get(listing,target,source={'url':listing},maximum=100000)
        except FileNotFoundError:
            state['records'][key]={'interval_id':key,**planned,'status':'unavailable','listing_url':listing,'reason':'Public archive unavailable; do not retry AccessDenied'}
            state['unresolved_intervals'].append(key);save_json(path,state);continue
        rows=parse_pilot_listing(target.read_text(),c,w['date'],w['quaver'])
        selected=[r for r in rows if w['start_minute']<=datetime.fromtimestamp(r['capture_epoch_s'],PACIFIC).hour*60+datetime.fromtimestamp(r['capture_epoch_s'],PACIFIC).minute<w['start_minute']+w['minutes']]
        if len(selected)>w['minutes']:raise ValueError('Unexpected candidate cadence; coverage cap unchanged')
        if len(state['images'])+sum(r['source_url'] not in state['images'] for r in selected)>config['negative']['maximum_images']:
            raise ValueError('Persistent image cap exceeded')
        epochs=[];unavailable=[]
        for row in selected:
            url=row['source_url'];public_archive_url(url)
            if url in state['images']:
                old=state['images'][url]
                if old['interval_id']!=key:raise ValueError('Overlapping candidate intervals')
                if file_hash(old['path'])!=old['validation']['sha256']:raise ValueError('Candidate payload changed')
                epochs.append(row['capture_epoch_s']);continue
            previous=prior_by_url.get(url)
            if previous:
                image_path=Path(previous['path']);validation=validate_image(image_path)
                if validation['sha256']!=previous['validation']['sha256']:raise ValueError('Prior candidate changed')
            else:
                image_path=raw/c/w['date']/(str(row['capture_epoch_s'])+'.jpg')
                try:download=budget.get(url,image_path,source={'url':url},maximum=2_000_000)
                except FileNotFoundError:unavailable.append(url);continue
                validation=validate_image(image_path)
                if validation['sha256']!=download['sha256']:raise ValueError('Candidate validation mismatch')
            state['images'][url]={**row,'site_id':planned['site_id'],'path':str(image_path),'interval_id':key,'validation':validation,
                                  'reused_from_task5':bool(previous),'smoke_label':None,'fire_free_verified':False,
                                  'historical_camera_location_verified':False,'review_status':'candidate_unreviewed'}
            epochs.append(row['capture_epoch_s']);save_json(path,state)
        temporal=continuity(epochs)
        status='candidate_unreviewed' if len(epochs)==w['minutes'] and not temporal['gap_flags'] else 'unresolved_continuity'
        state['records'][key]={'interval_id':key,**planned,'status':status,'listing_url':listing,'listing_sha256':proof['sha256'],
                               'downloaded_coverage':temporal,'unavailable_images':unavailable,'selected_frames':len(epochs),
                               'conditions':'lighting/weather/visibility require independent review; no automatic labels',
                               'incident_overlap':'not screened; catalog absence is not fire-free evidence'}
        if status!='candidate_unreviewed':state['unresolved_intervals'].append(key)
        save_json(path,state);print('candidate interval',key,len(epochs),status,flush=True)
    for image in state['images'].values():
        checked=validate_image(image['path'])
        if checked['sha256']!=image['validation']['sha256']:raise ValueError('Final candidate integrity failure')
    state.update(complete=True,checked_utc=now(),summary={
        'images':len(state['images']),'nominal_budget_camera_hours':config['negative']['maximum_nominal_camera_hours'],
        'observed_adjacent_camera_hours':sum(r.get('downloaded_coverage',{}).get('continuous_adjacent_seconds',0) for r in state['records'].values())/3600,
        'verified_fire_free_hours':0,'bytes':sum(r['validation']['file_bytes'] for r in state['images'].values()),
        'distinct_sites':len({r['site_id'] for r in state['images'].values()})})
    save_json(path,state)
    save_json(root/'verified_fire_free_intervals.json',{'intervals':[],'hours':0,'certification_performed':False})
    return state


from .auxiliary import PublicCache

class RetryPublicCache(PublicCache):
    """At most two total attempts per source for transient public-service errors.

    Prior attempts count across restarts. AccessDenied/404 are never retried.
    All failed reservations remain charged by the underlying pilot cache.
    """
    def get(self,url,path,params=None,maximum=2_000_000):
        def failures():
            return [r for r in self.ledger['requests'] if r['url']==url and r.get('params')==params and r.get('status')!=200]
        previous=failures()
        if previous and (len(previous)>=2 or previous[-1].get('status') in (403,404,410)):
            raise RuntimeError('Public service retry limit reached; retain source failure evidence')
        try:return super().get(url,path,params,maximum)
        except (requests.RequestException,OSError) as error:
            status=getattr(getattr(error,'response',None),'status_code',None)
            if status not in (None,500,502,503,504) or len(failures())>=2:raise
            time.sleep(5)
            return super().get(url,path,params,maximum)
