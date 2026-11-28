from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import pytest

from firesight.data.auxiliary import (grid_point,relative_humidity,available_before_image,
    validate_weather_rows,validate_candidate_manifest,PublicCache,current_camera_mapping)
from firesight.data.figlib_acquisition import save_json


def test_grid_dedup_and_dateline():
    assert grid_point(32.70153,-116.76457)==(32.7,-116.8)
    assert grid_point(32.72,-116.78)==grid_point(32.70153,-116.76457)
    assert grid_point(0,180)==(0,-180)

@pytest.mark.parametrize('coord',[(91,0),(0,181),(float('nan'),0),(32.65,-116.8)])
def test_invalid_or_ambiguous_grid_is_not_silently_assigned(coord):
    with pytest.raises(ValueError):grid_point(*coord)


def test_weather_units_and_deaccumulation_are_product_specific():
    rows=[{'timestamp_utc':'2020-01-01T00:00:00Z','latitude':32.7,'longitude':-116.8,'values':{'total_precipitation':0.001}},
          {'timestamp_utc':'2020-01-01T02:00:00Z','latitude':32.7,'longitude':-116.8,'values':{'total_precipitation':None}}]
    result=validate_weather_rows(rows,dataset='reanalysis-era5-land-timeseries',grid=(32.7,-116.8))
    assert result['missing_hour_intervals']==[7200] and 'do not difference again' in result['precipitation_policy']
    with pytest.raises(ValueError):validate_weather_rows(rows,dataset='reanalysis-era5-land',grid=(32.7,-116.8))

@pytest.mark.parametrize('failure',['naive','nonutc','duplicate','grid','nan'])
def test_bad_weather_metadata_is_rejected(failure):
    rows=[{'timestamp_utc':'2020-01-01T00:00:00Z','latitude':32.7,'longitude':-116.8,'values':{'t2m':280.0}}]
    if failure=='naive':rows[0]['timestamp_utc']='2020-01-01T00:00:00'
    if failure=='nonutc':rows[0]['timestamp_utc']='2020-01-01T00:00:00+01:00'
    if failure=='duplicate':rows.append(deepcopy(rows[0]))
    if failure=='grid':rows[0]['longitude']=-117
    if failure=='nan':rows[0]['values']['t2m']=float('nan')
    with pytest.raises(ValueError):validate_weather_rows(rows,dataset='reanalysis-era5-land-timeseries',grid=(32.7,-116.8))


def test_future_weather_and_naive_clocks_are_not_accepted():
    assert available_before_image('2020-01-01T10:00:00Z','2020-01-01T10:01:00Z')
    assert not available_before_image('2020-01-01T11:00:00Z','2020-01-01T10:59:00Z')
    with pytest.raises(ValueError):available_before_image('2020-01-01T10:00:00','2020-01-01T11:00:00Z')


def test_derived_humidity_is_bounded_and_invalid_dewpoint_fails():
    assert relative_humidity(293.15,293.15)==100
    assert 50<relative_humidity(293.15,283.15)<55
    with pytest.raises(ValueError):relative_humidity(280,290)


def test_current_camera_does_not_certify_historical_location():
    prior={'cameras':[{'camera_id':'lp-s-mobo-c','sequence_ids':['old'],'site_id':'lp','latitude':32.7,'longitude':-116.8},
                      {'camera_id':'legacy','sequence_ids':['old2'],'site_id':None,'latitude':None,'longitude':None}]}
    body=b'var sites={"lp":{"lat":32.7,"long":-116.8,"cams":{"lp-s-mobo-c":{"imager":"color"}}}};'
    result=current_camera_mapping(body,prior)
    assert result['exact_match_count']==1 and result['historical_verified_count']==0
    assert result['cameras'][0]['coordinates_unchanged_from_prior']
    assert not result['cameras'][0]['historical_coordinates_verified']
    assert not result['cameras'][1]['current_exact_match']


def test_cached_public_evidence_is_hash_checked_and_budget_cannot_reset(tmp_path,monkeypatch):
    cache=PublicCache(tmp_path,limit=100)
    path=tmp_path/'data';path.write_bytes(b'original')
    save_json(path.with_name('data.source.json'),{'sha256':sha256(b'original').hexdigest()})
    path.write_bytes(b'changed')
    with pytest.raises(ValueError,match='changed'):cache.get('https://www.hpwren.ucsd.edu/cameras/sites.js',path)
    save_json(cache.path,{'charged_bytes':100,'requests':[]})
    restarted=PublicCache(tmp_path,limit=100)
    with pytest.raises(ValueError,match='budget'):restarted.get('https://www.hpwren.ucsd.edu/cameras/sites.js',tmp_path/'new',maximum=1)
    with pytest.raises(ValueError,match='source'):restarted.get('http://untrusted.example/a',tmp_path/'other')


def test_candidate_labels_cannot_be_inferred_from_acquisition(tmp_path):
    p=tmp_path/'a.jpg';p.write_bytes(b'test')
    r={'path':str(p),'smoke_label':None,'fire_free_verified':False,'source_url':'source',
       'validation':{'decode_ok':True,'sha256':sha256(b'test').hexdigest()}}
    m={'images':[r]};assert validate_candidate_manifest(m)['all_candidate_only']
    r['smoke_label']=0
    with pytest.raises(ValueError,match='certify'):validate_candidate_manifest(m)
    r['smoke_label']=None;p.write_bytes(b'changed')
    with pytest.raises(ValueError,match='changed'):validate_candidate_manifest(m)


def test_geotiff_crs_and_transform_are_checked(tmp_path):
    from PIL import Image,TiffImagePlugin
    from firesight.data.auxiliary import validate_geotiff
    p=tmp_path/'raster.tif';tags=TiffImagePlugin.ImageFileDirectory_v2()
    tags[34735]=(1,1,0,1,3072,0,1,5070);tags[33550]=(30.0,30.0,0.0)
    Image.new('L',(4,4),52).save(p,tiffinfo=tags)
    assert validate_geotiff(p,5070)['pixel_spacing_projected_m']==[30,30]
    with pytest.raises(ValueError,match='CRS'):validate_geotiff(p,3857)


def test_weather_submission_is_pinned_and_restarts_without_duplicates(tmp_path,monkeypatch):
    from firesight.data.auxiliary import weather_pilot_step
    import cdsapi
    root=tmp_path/'metadata';save_json(root/'camera_coordinates_and_history.json',{'cameras':[
        {'camera_id':'one','current_exact_match':True,'era5_grid_latitude':32.7,'era5_grid_longitude':-116.8},
        {'camera_id':'two','current_exact_match':True,'era5_grid_latitude':32.7,'era5_grid_longitude':-116.8}]})
    calls=[]
    class Job:
        request_id='persistent-job';status='accepted'
    class API:
        def check_authentication(self):return {}
        def submit(self,*a):calls.append(a);return Job()
        def get_remote(self,key):assert key=='persistent-job';return Job()
    class Client:
        client=API()
    monkeypatch.setattr(cdsapi,'Client',lambda **k:Client())
    cfg={'metadata_root':str(root),'raw_root':str(tmp_path/'raw'),'geo':{'cameras':['one','two']},
         'weather':{'dataset':'reanalysis-era5-land-timeseries','pilot_dates':['2020-01-01'],'variables':['2m_temperature']}}
    assert not weather_pilot_step(cfg)['complete'] and len(calls)==1
    assert not weather_pilot_step(cfg)['complete'] and len(calls)==1
    cfg['weather']['pilot_dates']=['2020-01-02']
    with pytest.raises(ValueError,match='specification'):weather_pilot_step(cfg)


def test_authentication_failure_never_submits_weather(tmp_path,monkeypatch):
    import cdsapi
    from firesight.data.auxiliary import weather_pilot_step
    root=tmp_path/'metadata';save_json(root/'camera_coordinates_and_history.json',{'cameras':[
      {'camera_id':'one','current_exact_match':True,'era5_grid_latitude':32.7,'era5_grid_longitude':-116.8}]})
    class API:
        def check_authentication(self):raise RuntimeError('authentication required')
        def submit(self,*a):pytest.fail('must not submit without authentication')
    class Client:client=API()
    monkeypatch.setattr(cdsapi,'Client',lambda **k:Client())
    cfg={'metadata_root':str(root),'raw_root':str(tmp_path/'raw'),'geo':{'cameras':['one']},
       'weather':{'dataset':'reanalysis-era5-land-timeseries','pilot_dates':['2020-01-01'],'variables':['2m_temperature']}}
    with pytest.raises(RuntimeError):weather_pilot_step(cfg)
    assert not(root/'weather_jobs.json').exists()


def weather_zip_fixture(tmp_path,failure=None):
    import csv,io,zipfile
    from firesight.data.figlib_acquisition import file_hash
    root=tmp_path/'metadata';path=tmp_path/'pilot.zip'
    groups=[['t2m','d2m'],['u10','v10'],['sp','tp'],['ssrd'],['swvl1']]
    values={'t2m':285,'d2m':280,'u10':1,'v10':2,'sp':95000,'tp':-1e-9,'ssrd':1,'swvl1':0.1}
    with zipfile.ZipFile(path,'w') as z:
        for i,fields in enumerate(groups):
            if failure=='missing_variable' and i==4:fields=[]
            out=io.StringIO();writer=csv.writer(out);writer.writerow(['valid_time','latitude','longitude',*fields])
            for hour in range(24):
                h=0 if failure=='duplicate_hour' and hour==1 else hour
                stamp=f'2020-01-01 {h:02d}:00:00'
                if failure=='timezone':stamp+='+01:00'
                writer.writerow([stamp,33.0 if failure=='wrong_grid' else 32.700000000001,-116.800000000001,*[values[k] for k in fields]])
            name='../escape.csv' if failure=='unsafe_path' and i==0 else f'group{i}.csv'
            z.writestr(name,out.getvalue())
    save_json(root/'era5_land_manifest.json',{'complete':True,'dataset':'reanalysis-era5-land-timeseries','jobs':[
        {'path':str(path),'sha256':file_hash(path),'request_id':'job','request':{'location':{'latitude':32.7,'longitude':-116.8},'date':'2020-01-01/2020-01-01'}}]})
    return {'metadata_root':str(root)}


def test_weather_group_validation_preserves_negative_raw_values_and_float_grid_roundoff(tmp_path):
    from firesight.data.auxiliary import validate_weather_downloads
    cfg=weather_zip_fixture(tmp_path);summary=validate_weather_downloads(cfg)
    assert summary=={'point_hours':24,'variables':8,'source_csv_groups':5,'missing_values':0,'quality_flag_count':24}
    result=json.loads((Path(cfg['metadata_root'])/'weather_observations_manifest.json').read_text())
    assert result['observations'][0]['values']['tp']==-1e-9 and not result['deaccumulation_applied']
    assert not result['historical_camera_assignment_performed']

@pytest.mark.parametrize('failure',['unsafe_path','missing_variable','duplicate_hour','wrong_grid','timezone'])
def test_bad_weather_archive_members_and_metadata_fail(tmp_path,failure):
    from firesight.data.auxiliary import validate_weather_downloads
    cfg=weather_zip_fixture(tmp_path,failure)
    with pytest.raises(ValueError):validate_weather_downloads(cfg)
    assert not(tmp_path/'escape.csv').exists()
