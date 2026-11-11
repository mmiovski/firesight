"""Bounded auxiliary-source pilots, with labels and historical mappings unresolved."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from collections import Counter
import json
import math
import time
from urllib.parse import urlsplit

import requests
from PIL import Image

from .figlib_acquisition import now, file_hash, read_json, save_json
from .feasibility import PACIFIC, continuity, parse_pilot_listing, pilot_urls
from .hpwren_pilot import PilotClient


def grid_point(latitude, longitude):
    if not (math.isfinite(latitude) and math.isfinite(longitude) and -90<=latitude<=90 and -180<=longitude<=180):
        raise ValueError('Invalid coordinates')
    # Request exact grid nodes; compare returned coordinates before using data.
    if any(abs(v*10-round(v*10)-0.5)<1e-8 or abs(v*10-round(v*10)+0.5)<1e-8 for v in [latitude,longitude]):
        raise ValueError('Ambiguous equidistant grid neighbors')
    lat,lon=round(round(latitude*10)/10,1),round(round(longitude*10)/10,1)
    return lat, -180.0 if lon==180.0 else lon


def relative_humidity(temperature_k, dewpoint_k):
    if not (150<temperature_k<350 and 150<dewpoint_k<350) or dewpoint_k>temperature_k+0.2:
        raise ValueError('Invalid temperature/dewpoint')
    t=temperature_k-273.15;td=dewpoint_k-273.15
    return min(100.0,100*math.exp(17.625*td/(243.04+td)-17.625*t/(243.04+t)))


def validate_weather_rows(rows, *, dataset, grid):
    """Validate canonical UTC pilot rows without joining them to image samples."""
    if dataset!='reanalysis-era5-land-timeseries':
        raise ValueError('Accumulation policy only applies to the de-accumulated time-series product')
    times=[]
    for row in rows:
        stamp=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
        if stamp.tzinfo is None or stamp.utcoffset().total_seconds()!=0 or stamp.minute or stamp.second:
            raise ValueError('Expected UTC hourly timestamps')
        if not all(math.isclose(v,g,abs_tol=1e-6,rel_tol=0) for v,g in zip((row['latitude'],row['longitude']),grid)):
            raise ValueError('Returned grid differs from requested grid')
        for variable,value in row['values'].items():
            if value is not None and not math.isfinite(value):raise ValueError('Nonfinite weather value')
        times.append(stamp.timestamp())
    if len(times)!=len(set(times)) or times!=sorted(times):raise ValueError('Duplicate/unordered weather timestamps')
    return {'hours':len(times),'missing_hour_intervals':[b-a for a,b in zip(times,times[1:]) if b-a!=3600],
            'precipitation_policy':'already hourly de-accumulated; retain m, do not difference again',
            'radiation_policy':'already hourly de-accumulated J m-2; divide by 3600 only for hourly mean W m-2',
            'source_valid_time_is_interval_end_for_accumulations':True,'image_alignment_performed':False}


def available_before_image(weather_timestamp, image_timestamp):
    weather=datetime.fromisoformat(weather_timestamp.replace('Z','+00:00'))
    image=datetime.fromisoformat(image_timestamp.replace('Z','+00:00'))
    if weather.tzinfo is None or image.tzinfo is None:raise ValueError('Timezone required')
    return weather<=image


class PublicCache:
    """Persistent conservative 50 MB budget for public metadata/small raster pilots."""
    def __init__(self, root, limit=50_000_000):
        self.root=Path(root);self.path=self.root/'public_transfer_ledger.json'
        self.ledger=read_json(self.path) if self.path.exists() else {'charged_bytes':0,'requests':[]}
        self.limit=limit;self.last=0

    def get(self, url, path, params=None, maximum=2_000_000):
        if urlsplit(url).scheme!='https' or urlsplit(url).hostname not in {
            'www.hpwren.ucsd.edu','cdn.hpwren.ucsd.edu','elevation.nationalmap.gov',
            'dmsdata.cr.usgs.gov','epqs.nationalmap.gov'}:raise ValueError('Unsupported public source')
        path=Path(path);sidecar=path.with_name(path.name+'.source.json')
        if path.exists():
            evidence=read_json(sidecar)
            if evidence.get('url')!=url or evidence.get('params')!=params:
                raise ValueError('Cached source request changed')
            if evidence['sha256']!=file_hash(path):raise ValueError('Cached source changed')
            return path.read_bytes(),evidence
        if self.ledger['charged_bytes']+maximum>self.limit:raise ValueError('Persistent public-pilot budget exhausted')
        self.ledger['charged_bytes']+=maximum;save_json(self.path,self.ledger)
        time.sleep(max(0,1-(time.monotonic()-self.last)));self.last=time.monotonic()
        entry={'url':url,'params':params,'retrieved_utc':now()};body=b''
        try:
            with requests.get(url,params=params,headers={'Accept-Encoding':'identity','User-Agent':'FireSight/0.1 bounded auxiliary access pilot'},stream=True,timeout=(10,40),allow_redirects=False) as reply:
                entry.update(source_url=reply.url,status=reply.status_code)
                reply.raise_for_status()
                if reply.status_code!=200:raise ValueError('Unexpected response')
                body=reply.raw.read(maximum+1,decode_content=True)
                if len(body)>maximum:raise ValueError('Object exceeds pilot cap')
                entry.update(bytes=len(body),sha256=sha256(body).hexdigest(),headers={k:v for k,v in reply.headers.items() if k.lower() in ('etag','last-modified','content-type','content-encoding')})
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('xb') as stream:stream.write(body)
                save_json(sidecar,entry,exclusive=True)
                self.ledger['charged_bytes']-=maximum-len(body)
                return body,entry
        finally:
            self.ledger['requests'].append(entry);save_json(self.path,self.ledger)


def current_camera_mapping(body, prior):
    sites=json.JSONDecoder().raw_decode(body.decode().split('=',1)[1].lstrip())[0]
    rows=[]
    for old in prior['cameras']:
        matches=[(sid,site,site['cams'][old['camera_id']]) for sid,site in sites.items() if old['camera_id'] in site.get('cams',{})]
        row={'camera_id':old['camera_id'],'figlib_sequence_ids':old['sequence_ids'],
             'historical_coordinates_verified':False,'historical_valid_from':None,'historical_valid_to':None,
             'source_url':'https://www.hpwren.ucsd.edu/cameras/sites.js','source_sha256':sha256(body).hexdigest(),
             'prior_manifest_mapping':{'site_id':old['site_id'],'latitude':old['latitude'],'longitude':old['longitude']}}
        if len(matches)==1:
            sid,site,cam=matches[0];lat,lon=site.get('lat'),site.get('long');grid=grid_point(lat,lon)
            row.update(current_exact_match=True,site_id=sid,latitude=lat,longitude=lon,
                       era5_grid_latitude=grid[0],era5_grid_longitude=grid[1],imager=cam.get('imager'),
                       coordinate_datum='publisher unspecified; EPSG:4326 operational assumption',
                       coordinates_unchanged_from_prior=lat==old['latitude'] and lon==old['longitude'])
        else:row.update(current_exact_match=False,match_count=len(matches))
        rows.append(row)
    return {'schema_version':1,'retrieved_utc':now(),'cameras':rows,'historical_verified_count':0,
            'exact_match_count':sum(r['current_exact_match'] for r in rows),
            'unique_current_grid_nodes':sorted({(r['era5_grid_latitude'],r['era5_grid_longitude']) for r in rows if r['current_exact_match']})}


def negative_pilot(config, *, offline=False):
    root=Path(config['metadata_root']);raw=Path(config['raw_root'])/'candidate_negative'
    settings=config['negative'];client=PilotClient(root/'negative_transfer_ledger.json',max_bytes=settings['max_bytes'],interval_s=1,attempts=2,offline=offline)
    old=read_json(root/'candidate_negative_manifest.json') if (root/'candidate_negative_manifest.json').exists() else {}
    pinned={r['source_url']:r['validation']['sha256'] for r in old.get('images',[])}
    images=[];intervals=[];failures=[]
    try:
        for camera in settings['cameras']:
            for selection in settings['intervals']:
                date=selection['date'];quaver=selection['quaver'];listing,video=pilot_urls(camera,date,quaver)
                target=root/'negative_listings'/f'{camera}_{date}_Q{quaver}.txt'
                identifier=f'{camera}_{date}_Q{quaver}_{selection["start_minute"]}'
                try:
                    evidence,_=client.fetch(listing,target,max_object_bytes=100000)
                    rows=parse_pilot_listing(target.read_text(),camera,date,quaver)
                    selected=[r for r in rows if selection['start_minute'] <= datetime.fromtimestamp(r['capture_epoch_s'],PACIFIC).hour*60+datetime.fromtimestamp(r['capture_epoch_s'],PACIFIC).minute < selection['start_minute']+selection['minutes']]
                    downloaded=[]
                    for row in selected:
                        path=raw/camera/date/(str(row['capture_epoch_s'])+'.jpg')
                        validation,_=client.fetch(row['source_url'],path,max_object_bytes=settings['object_limit_bytes'],expected_sha256=pinned.get(row['source_url']),jpeg=True)
                        images.append({**row,'path':str(path),'interval_id':identifier,'validation':validation,
                                       'label_status':'candidate_negative_unreviewed','smoke_label':None,'fire_free_verified':False})
                        downloaded.append(row['capture_epoch_s'])
                    intervals.append({'interval_id':identifier,'camera_id':camera,'selection':selection,'listing_url':listing,
                        'listing_sha256':evidence['sha256'],'listed_coverage':continuity(r['capture_epoch_s'] for r in rows),
                        'downloaded_coverage':continuity(downloaded),'candidate_label_only':True,'conditions_verified':[],
                        'incident_overlap_status':'not_screened; absence of a known incident is not absence of smoke',
                        'video_head':client.head(video,root/'negative_video_heads'/(identifier+'.json'))})
                    print(identifier,len(downloaded),'decoded',flush=True)
                except (requests.RequestException,OSError,ValueError) as error:
                    failures.append({'interval_id':identifier,'error':str(error),'type':type(error).__name__})
                    if 'budget' in str(error).lower() or 'changed' in str(error).lower():raise
        manifest={'schema_version':1,'created_utc':now(),'images':images,'intervals':intervals,'failures':failures,
                  'summary':{'images':len(images),'jpeg_bytes':sum(r['validation']['file_bytes'] for r in images),
                    'download_body_bytes':client.ledger['actual_body_bytes'],
                    'observed_candidate_camera_hours':sum(r['downloaded_coverage']['continuous_adjacent_seconds'] for r in intervals)/3600,
                    'verified_fire_free_hours':0,'duplicate_content_groups':sum(n>1 for n in Counter(r['validation']['sha256'] for r in images).values())},
                  'camera_history_warning':'Current identifier does not prove historical location or viewpoint',
                  'timestamp_basis':'filename Unix epoch UTC; date directories/Q blocks Pacific civil time'}
        save_json(root/'candidate_negative_manifest.json',manifest)
        save_json(root/'verified_fire_free_intervals.json',{'schema_version':1,'intervals':[],'verified_camera_hours':0,'reason':'Independent interval-level smoke/fire absence adjudication not performed'})
        return manifest
    finally:client.close()


def terrain_pilot(config):
    from pyproj import Transformer
    import io
    import xml.etree.ElementTree as ET
    root=Path(config['metadata_root']);raw=Path(config['raw_root'])/'geospatial'
    cache=PublicCache(root);mapping=read_json(root/'camera_coordinates_and_history.json')
    rows=[next(r for r in mapping['cameras'] if r['camera_id']==camera) for camera in config['geo']['cameras']]
    if not all(r['current_exact_match'] for r in rows):raise ValueError('Camera coordinate not published/verified')
    coverage='mrlc_Land-Cover-Native_conus_year_data:Land-Cover-Native_conus_year_data'
    nlcd='https://dmsdata.cr.usgs.gov/geoserver/mrlc_Land-Cover-Native_conus_year_data/wcs'
    body,description=cache.get(nlcd,root/'sources/nlcd_describe.xml',{'service':'WCS','request':'DescribeCoverage','version':'1.0.0','coverage':coverage})
    xml=ET.fromstring(body);years=sorted({int(e.text[:4]) for e in xml.iter() if e.tag.split('}')[-1]=='timePosition'})
    service='https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer'
    body,service_proof=cache.get(service,root/'sources/3dep_service.json',{'f':'json'})
    service_info=json.loads(body);results=[];failures=[]
    transform=Transformer.from_crs(4326,5070,always_xy=True)
    for row in rows:
        site=row['site_id'];lat,lon=row['latitude'],row['longitude'];d=config['geo']['half_width_degrees']
        try:
            request={'bbox':f'{lon-d},{lat-d},{lon+d},{lat+d}','bboxSR':4326,'imageSR':3857,
                     'size':f'{config["geo"]["raster_size"]},{config["geo"]["raster_size"]}',
                     'format':'tiff','pixelType':'F32','renderingRule':json.dumps({'rasterFunction':'None'}),'f':'json'}
            body,export_proof=cache.get(service+'/exportImage',root/'sources'/f'{site}_3dep_export.json',request)
            export=json.loads(body)
            if 'error' in export:raise ValueError('3DEP export failed')
            path=raw/site/'3dep.tif';body,raster_proof=cache.get(export['href'],path)
            with Image.open(io.BytesIO(body)) as image:
                image.load();values=list(image.getdata());valid=[float(x) for x in values if math.isfinite(x) and -500<float(x)<9000]
                if image.format!='TIFF' or not valid:raise ValueError('Invalid DEM pixels')
                center=float(image.getpixel((image.width//2,image.height//2)))
                extent=export['extent'];pixel=(extent['xmax']-extent['xmin'])/image.width
                dem={'source':'USGS 3DEP dynamic bare-earth mosaic','service_version':service_info.get('copyrightText'),
                     'camera_id':row['camera_id'],'site_id':site,'path':str(path),'sha256':raster_proof['sha256'],
                     'shape':[image.height,image.width],'pixel_type':image.mode,'extent':extent,
                     'export_pixel_size_projected_m':pixel,'native_source_resolution':'multi-resolution; export spacing is not source resolution',
                     'horizontal_crs':'EPSG:3857','vertical_unit':'m','vertical_datum':'source-dependent; not established by export',
                     'valid_fraction':len(valid)/len(values),'center_elevation_m':center,'minimum_m':min(valid),'maximum_m':max(valid),
                     'request':request,'export_provenance':export_proof,'camera_historical_location_verified':False}
                results.append({'kind':'terrain','features':dem})
            x,y=transform.transform(lon,lat);half=600
            bbox=','.join(str(v) for v in [x-half,y-half,x+half,y+half])
            for year in [config['geo']['nlcd_compare_year'],config['geo']['nlcd_year']]:
                if year not in years:raise ValueError('Requested Annual NLCD year unavailable')
                request={'service':'WCS','version':'1.0.0','request':'GetCoverage','coverage':coverage,'CRS':'EPSG:5070',
                         'RESPONSE_CRS':'EPSG:5070','BBOX':bbox,'RESX':30,'RESY':30,'FORMAT':'GeoTIFF','TIME':f'{year}-01-01T00:00:00.000Z'}
                path=raw/site/f'annual_nlcd_{year}.tif';body,proof=cache.get(nlcd,path,request)
                with Image.open(io.BytesIO(body)) as image:
                    image.load();values=[int(v) for v in image.getdata()];counts=Counter(values)
                    classes={11,12,21,22,23,24,31,41,42,43,52,71,81,82,90,95};bad=set(counts)-classes-{0,255}
                    if image.format!='TIFF' or bad or not(set(counts)&classes):raise ValueError('Invalid categorical land-cover values')
                    results.append({'kind':'land_cover','features':{'camera_id':row['camera_id'],'site_id':site,'year':year,
                        'path':str(path),'sha256':proof['sha256'],'source':'Annual NLCD Collection 1 native-year WCS',
                        'available_service_years':[min(years),max(years)],'resolution_m':30,'crs':'EPSG:5070',
                        'shape':[image.height,image.width],'class_counts':dict(counts),'nodata_classes':[0,255],
                        'center_class':int(image.getpixel((image.width//2,image.height//2))),
                        'temporal_mismatch_for_2026_images_years':2026-year,'same_year_is_retrospective_not_realtime_available':True,
                        'request':request,'retrieval':proof,'camera_historical_location_verified':False}})
            print(site,'DEM + Annual NLCD pilots validated',flush=True)
        except (requests.RequestException,OSError,ValueError,KeyError) as error:
            failures.append({'site_id':site,'error':str(error),'type':type(error).__name__})
    terrain=[r['features'] for r in results if r['kind']=='terrain'];land=[r['features'] for r in results if r['kind']=='land_cover']
    for feature in terrain:feature['geotiff_validation']=validate_geotiff(feature['path'],3857)
    for feature in land:
        feature['geotiff_validation']=validate_geotiff(feature['path'],5070)
        feature['product_release_version']='Not explicitly declared by WCS; pinned native-year service metadata preserved'
        feature['describe_coverage_sha256']=description['sha256']
    save_json(root/'terrain_manifest.json',{'schema_version':1,'features':terrain,'failures':failures,'not_fire_or_plume_locations':True})
    save_json(root/'land_cover_manifest.json',{'schema_version':1,'features':land,'available_years':years,'failures':failures,'future_year_substitution_performed':False})
    return {'terrain_sites':len(terrain),'land_cover_subsets':len(land),'available_nlcd_years':[min(years),max(years)],'failures':failures}


def weather_pilot_step(config):
    """Submit/resume only the pinned <=9 grid/day pilot jobs; no credential logging."""
    import cdsapi
    import logging
    logging.getLogger('ecmwf.datastores').setLevel(logging.ERROR)
    root=Path(config['metadata_root']);raw=Path(config['raw_root'])/'weather';raw.mkdir(parents=True,exist_ok=True)
    mapping=read_json(root/'camera_coordinates_and_history.json')
    selected=[r for r in mapping['cameras'] if r['camera_id'] in config['geo']['cameras']]
    grids=sorted({(r['era5_grid_latitude'],r['era5_grid_longitude']) for r in selected if r['current_exact_match']})
    if len(selected)!=len(config['geo']['cameras']) or not 0<len(grids)<=3 or not 0<len(config['weather']['pilot_dates'])<=3:
        raise ValueError('Weather pilot exceeds 3 grids x 3 dates or lacks camera coordinates')
    dataset=config['weather']['dataset'];jobs=[]
    for grid in grids:
        for day in config['weather']['pilot_dates']:
            datetime.strptime(day,'%Y-%m-%d')
            request={'variable':config['weather']['variables'],'location':{'latitude':grid[0],'longitude':grid[1]},
                     'date':day+'/'+day,'data_format':'csv'}
            jobs.append({'request_key':sha256(json.dumps(request,sort_keys=True).encode()).hexdigest(),
                         'request':request,'grid':grid,'day':day})
    state_path=root/'weather_jobs.json'
    state=read_json(state_path) if state_path.exists() else {'dataset':dataset,'specification':jobs,'jobs':{},'charged_download_bytes':0}
    # JSON serializes grid tuples as lists; compare the canonical representation.
    if json.dumps(state['specification'],sort_keys=True)!=json.dumps(jobs,sort_keys=True) or state['dataset']!=dataset:
        raise ValueError('Weather pilot specification changed; preserve saved job IDs')
    client=cdsapi.Client(quiet=True,progress=False,timeout=30,retry_max=1,wait_until_complete=False).client
    client.check_authentication()
    for planned in jobs:
        key=planned['request_key'];record=state['jobs'].get(key)
        if record is None:
            state['jobs'][key]={'status':'SUBMITTING','request':planned['request'],'submitted_utc':now()};save_json(state_path,state)
            job=client.submit(dataset,planned['request'])
            record=state['jobs'][key];record.update(request_id=job.request_id,status='accepted');save_json(state_path,state)
        elif not record.get('request_id'):
            raise ValueError('Ambiguous interrupted CDS submission; inspect account, do not resubmit')
        if record.get('sha256'):
            if file_hash(record['path'])!=record['sha256']:raise ValueError('Weather payload changed')
            continue
        job=client.get_remote(record['request_id']);record['status']=job.status;save_json(state_path,state)
        if record['status'] in ('failed','rejected','dismissed','deleted'):
            raise ValueError('CDS pilot job failed; preserve request ID and inspect account')
        if record['status']=='successful':
            result=job.get_results();size=result.content_length
            if not 0<size<=1_000_000 or state['charged_download_bytes']+size>10_000_000:
                raise ValueError('Weather pilot result exceeds persistent download cap')
            state['charged_download_bytes']+=size;save_json(state_path,state)
            path=raw/(key+'.download');part=path.with_suffix('.part')
            if part.exists() or path.exists():raise ValueError('Uncheckpointed weather payload; preserve before retry')
            # The result location may carry temporary authorization; NEVER persist it.
            try:
                with requests.get(result.location,stream=True,timeout=(10,45)) as reply:
                    reply.raise_for_status();body=reply.raw.read(size+1)
                    if len(body)!=size:raise ValueError('Incomplete weather result')
            except requests.RequestException:
                raise RuntimeError('Weather result download failed; temporary authorization URL omitted') from None
            with part.open('xb') as stream:stream.write(body)
            part.replace(path);record.update(path=str(path),bytes=size,sha256=file_hash(path),downloaded_utc=now())
            save_json(state_path,state)
        print('weather',planned['grid'],planned['day'],record['status'],flush=True)
    manifest={'schema_version':1,'dataset':dataset,'dataset_doi':'10.24381/ee82e357','created_utc':now(),
              'jobs':list(state['jobs'].values()),'complete':all(r.get('sha256') for r in state['jobs'].values()) and len(state['jobs'])==len(jobs),
              'grids':grids,'requested_grid_day_count':len(jobs),'units':{'2m_temperature':'K','2m_dewpoint_temperature':'K',
                 '10m_u_component_of_wind':'m s-1','10m_v_component_of_wind':'m s-1','surface_pressure':'Pa',
                 'total_precipitation':'m per preceding hour (already de-accumulated)',
                 'surface_solar_radiation_downwards':'J m-2 per preceding hour (already de-accumulated)',
                 'volumetric_soil_water_level_1':'m3 m-3; 0-7 cm'},
              'timestamp_timezone':'UTC','image_alignment_performed':False,'historical_camera_locations_verified':False,
              'historical_dates_are_fixed_grid_source_access_checks_not_camera_assignments':True,
              'download_bytes':sum(r.get('bytes',0) for r in state['jobs'].values())}
    save_json(root/'era5_land_manifest.json',manifest)
    return manifest


def validate_candidate_manifest(manifest):
    rows=manifest['images']
    if any(r['smoke_label'] is not None or r['fire_free_verified'] for r in rows):
        raise ValueError('Candidate acquisition cannot certify negative labels')
    if len({r['source_url'] for r in rows})!=len(rows):raise ValueError('Repeated source image')
    for row in rows:
        if not row['validation'].get('decode_ok'):raise ValueError('Undecodable candidate image')
        if file_hash(row['path'])!=row['validation']['sha256']:raise ValueError('Candidate file changed')
    return {'image_count':len(rows),'all_candidate_only':True,'all_decoded_and_hash_verified':True}


def validate_weather_downloads(config):
    import csv
    import io
    import zipfile
    from pathlib import PurePosixPath
    root=Path(config['metadata_root']);manifest=read_json(root/'era5_land_manifest.json')
    if not manifest['complete']:raise ValueError('Weather pilot jobs are not complete')
    variables={'t2m','d2m','u10','v10','sp','tp','ssrd','swvl1'};all_rows=[];files=[];flags=[]
    for job in manifest['jobs']:
        path=Path(job['path'])
        if file_hash(path)!=job['sha256']:raise ValueError('Weather archive hash changed')
        grid=(job['request']['location']['latitude'],job['request']['location']['longitude'])
        expected_day=job['request']['date'].split('/')[0];merged={}
        with zipfile.ZipFile(path) as archive:
            infos=archive.infolist()
            if len(infos)!=5 or sum(x.file_size for x in infos)>5_000_000:raise ValueError('Unexpected weather group archive')
            for item in infos:
                member=PurePosixPath(item.filename)
                if member.is_absolute() or '..' in member.parts or '\\' in item.filename or item.file_size>1_000_000:
                    raise ValueError('Unsafe weather member')
                body=archive.read(item);parsed=list(csv.DictReader(io.StringIO(body.decode())))
                if len(parsed)!=24:raise ValueError('Incomplete hourly weather day')
                group=[]
                for source in parsed:
                    stamp=datetime.fromisoformat(source['valid_time'])
                    if stamp.tzinfo is not None and stamp.utcoffset().total_seconds()!=0:
                        raise ValueError('Unexpected non-UTC weather source clock')
                    stamp=stamp.replace(tzinfo=timezone.utc)
                    if stamp.date().isoformat()!=expected_day:raise ValueError('Weather date outside request')
                    values={k:float(v) if v not in ('','nan','NaN') else None for k,v in source.items() if k in variables}
                    row={'timestamp_utc':stamp.isoformat(),'latitude':float(source['latitude']),
                         'longitude':float(source['longitude']),'values':values}
                    group.append(row)
                    combined=merged.setdefault(row['timestamp_utc'],{**row,'values':{},'raw_valid_time':source['valid_time']})
                    if set(combined['values'])&set(values):raise ValueError('Duplicate source variable/time')
                    combined['values'].update(values)
                checked=validate_weather_rows(group,dataset=manifest['dataset'],grid=grid)
                if checked['missing_hour_intervals']:raise ValueError('Weather group has hourly gaps')
                files.append({'request_id':job['request_id'],'member':item.filename,'bytes':len(body),
                              'sha256':sha256(body).hexdigest(),'validation':checked})
        if len(merged)!=24 or any(set(r['values'])!=variables for r in merged.values()):raise ValueError('Missing weather variable or hour')
        for row in sorted(merged.values(),key=lambda r:r['timestamp_utc']):
            row.update(request_id=job['request_id'],requested_grid=list(grid))
            values=row['values'];u,v=values['u10'],values['v10'];t,td=values['t2m'],values['d2m']
            row['derived_wind_speed_m_s']=math.hypot(u,v) if u is not None and v is not None else None
            try:row['derived_relative_humidity_percent']=relative_humidity(t,td) if t is not None and td is not None else None
            except ValueError:
                row['derived_relative_humidity_percent']=None;flags.append({'request_id':job['request_id'],'time':row['timestamp_utc'],'reason':'temperature/dewpoint outside derivation policy'})
            for variable,value in values.items():
                if value is None or variable in ('tp','ssrd','swvl1') and value<0:
                    flags.append({'request_id':job['request_id'],'time':row['timestamp_utc'],'variable':variable,'value':value,'reason':'missing or negative accumulated/moisture value; raw value preserved'})
            all_rows.append(row)
    result={'schema_version':1,'dataset':manifest['dataset'],'source_units':{'t2m':'K','d2m':'K','u10':'m s-1','v10':'m s-1',
              'sp':'Pa','tp':'m per preceding hour','ssrd':'J m-2 per preceding hour','swvl1':'m3 m-3'},
            'observations':all_rows,'source_groups':files,'quality_flags':flags,'deaccumulation_applied':False,
            'historical_camera_assignment_performed':False,'image_alignment_performed':False,
            'summary':{'point_hours':len(all_rows),'variables':8,'source_csv_groups':len(files),
                       'missing_values':sum(v is None for r in all_rows for v in r['values'].values()),'quality_flag_count':len(flags)}}
    save_json(root/'weather_observations_manifest.json',result)
    return result['summary']


def validate_geotiff(path, expected_epsg):
    with Image.open(path) as image:
        image.load();keys=list(image.tag_v2.get(34735,[]))
        if len(keys)<4 or len(keys)!=4+4*keys[3]:raise ValueError('Missing GeoTIFF CRS keys')
        codes={keys[i]:keys[i+3] for i in range(4,len(keys),4) if keys[i+1]==0 and keys[i+2]==1}
        if codes.get(3072)!=expected_epsg:raise ValueError('Unexpected GeoTIFF CRS')
        scale=image.tag_v2.get(33550);matrix=image.tag_v2.get(34264)
        if scale:spacing=[float(scale[0]),float(scale[1])]
        elif matrix:spacing=[abs(float(matrix[0])),abs(float(matrix[5]))]
        else:raise ValueError('Missing GeoTIFF transform')
        if not all(v>0 and math.isfinite(v) for v in spacing):raise ValueError('Invalid GeoTIFF spacing')
        return {'epsg':expected_epsg,'shape':[image.height,image.width],'pixel_spacing_projected_m':spacing,
                'geokey_directory':keys,'pixel_scale':list(scale) if scale else None,
                'model_transformation':list(matrix) if matrix else None,
                'model_tiepoint':list(image.tag_v2.get(33922,[]))}
