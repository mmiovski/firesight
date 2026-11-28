from copy import deepcopy
from pathlib import Path
import io
import json
import zipfile
import pandas as pd
import numpy as np
import pytest
from firesight.data.auxiliary_full import (DownloadBudget, pinned_state, weather_plan,
    validate_weather_zip, quality_flags, weather_step, VARIABLES, UNITS)
from firesight.data.figlib_acquisition import read_json,save_json


def mapping():
    return {'unique_current_grid_nodes':[[32+i/10,-117] for i in range(33)]}


def test_long_request_scope_is_deduplicated_not_daily():
    m=mapping();m['unique_current_grid_nodes']+=m['unique_current_grid_nodes'][:3]
    plan=weather_plan(m,'2026-11-04')
    assert len(plan)==33
    assert all(p['date']=='2016-01-01/2026-11-04' and p['variable']==VARIABLES for p in plan)
    with pytest.raises(ValueError):weather_plan({'unique_current_grid_nodes':[]},'2026-11-04')


def make_zip(path, mutation=None):
    request={'location':{'latitude':32.7,'longitude':-116.8},'date':'2020-01-01/2020-01-02'}
    base=pd.DataFrame({'valid_time':pd.date_range('2020-01-01',periods=48,freq='h').astype(str),
        'latitude':32.7,'longitude':-116.8,'t2m':290.,'d2m':280.,'u10':3.,'v10':4.,'sp':90000.,'tp':.001,'ssrd':100.,'swvl1':.3})
    if mutation:base=mutation(base)
    with zipfile.ZipFile(path,'w') as z:
        for group,vs in enumerate([['t2m','d2m'],['u10','v10'],['sp','tp'],['ssrd'],['swvl1']]):
            z.writestr(str(group)+'.csv',base[['valid_time','latitude','longitude']+vs].to_csv(index=False))
    return request


def test_long_series_full_validation_and_separate_derived_features(tmp_path):
    p=tmp_path/'a.zip';r=make_zip(p)
    proof=validate_weather_zip(p,r,tmp_path/'tables')
    assert proof['present_hours']==48 and proof['missing_hours']==0
    assert not proof['deaccumulation_applied'] and not proof['raw_values_modified']
    raw=pd.read_parquet(proof['tables']['validated']['path'])
    derived=pd.read_parquet(proof['tables']['derived']['path'])
    assert raw.tp.iloc[0]==.001 and derived.wind_speed_m_s.iloc[0]==5
    assert raw.index.tz is not None and 'wind_speed_m_s' not in raw
    # Rerun is checksum-stable, preserving existing source/outputs.
    assert validate_weather_zip(p,r,tmp_path/'tables')['tables']==proof['tables']

@pytest.mark.parametrize('kind',['duplicate','grid','outside','infinite'])
def test_bad_long_series_fails(tmp_path,kind):
    def mutate(x):
        if kind=='duplicate':x.loc[1,'valid_time']=x.loc[0,'valid_time']
        if kind=='grid':x.loc[1,'latitude']=33
        if kind=='outside':x.loc[0,'valid_time']='2019-12-31'
        if kind=='infinite':x.loc[0,'t2m']=float('inf')
        return x
    p=tmp_path/'a.zip';r=make_zip(p,mutate)
    with pytest.raises(ValueError):validate_weather_zip(p,r,tmp_path/'out')


def test_gaps_are_explicit_not_silently_complete(tmp_path):
    p=tmp_path/'a.zip';r=make_zip(p,lambda x:x.drop(index=[1,47]))
    proof=validate_weather_zip(p,r,tmp_path/'tables')
    assert proof['present_hours']==46 and proof['missing_hours']==2
    assert all(v==2 for v in proof['missing_values'].values())


def test_numerical_and_physical_qc_preserves_original_values():
    t=pd.DataFrame({k:[290.] for k in UNITS});t.loc[0,['d2m','u10','v10','sp','tp','ssrd','swvl1']]=[300,3,4,90000,-1e-8,-2,2]
    original=t.copy();q=quality_flags(t)
    assert q.tp_qc[0]==4 and q.ssrd_qc[0]==4 and q.swvl1_qc[0]==2 and q.d2m_qc[0]==2
    pd.testing.assert_frame_equal(t,original)


def test_unsafe_zip_fails(tmp_path):
    p=tmp_path/'a.zip'
    with zipfile.ZipFile(p,'w') as z:z.writestr('../x.csv','test')
    with pytest.raises(ValueError,match='Unsafe'):validate_weather_zip(p,{'date':'2020-01-01/2020-01-02'},tmp_path/'out')


def test_budget_is_pinned_and_cannot_reset_or_overwrite(tmp_path):
    b=DownloadBudget(tmp_path/'ledger',10)
    with pytest.raises(ValueError,match='budget'):b.get('url',tmp_path/'x',source={'id':1},maximum=11)
    with pytest.raises(ValueError,match='specification'):DownloadBudget(tmp_path/'ledger',11)
    (tmp_path/'x').write_text('existing')
    with pytest.raises(ValueError,match='Unowned'):b.get('url',tmp_path/'x',source={'id':1},maximum=5)


def test_checkpointed_resume_and_checksum_cache(tmp_path,monkeypatch):
    import firesight.data.auxiliary_full as mod
    class Reply:
        status_code=200;headers={'Content-Length':'5','ETag':'fixed'}
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def iter_content(self,n):yield b'hello'
    monkeypatch.setattr(mod.requests,'get',lambda *a,**k:Reply())
    b=DownloadBudget(tmp_path/'ledger',10,interval=0)
    proof=b.get('secret-signed-url',tmp_path/'x',source={'job':'public-id'},maximum=5,expected_size=5,private_url=True)
    assert b.state['charged_bytes']==5 and 'secret-signed-url' not in (tmp_path/'ledger').read_text()
    restarted=DownloadBudget(tmp_path/'ledger',10,interval=0)
    monkeypatch.setattr(mod.requests,'get',lambda *a,**k:pytest.fail('must reuse'))
    assert restarted.get('new-url',tmp_path/'x',source={'job':'public-id'},maximum=5,expected_size=5)==proof
    (tmp_path/'x').write_text('wrong')
    with pytest.raises(ValueError,match='changed'):restarted.get('url',tmp_path/'x',source={'job':'public-id'},maximum=5)


def weather_config(tmp_path):
    save_json(tmp_path/'metadata/camera_coordinates_and_history.json',mapping())
    save_json(tmp_path/'metadata/public_sources.json',{'latest_available_date':'2026-11-04'})
    return {'metadata_root':str(tmp_path/'metadata'),'raw_root':str(tmp_path/'raw'),
            'processed_root':str(tmp_path/'processed'),'weather_max_bytes':1000}


def test_cds_auth_failure_and_ambiguous_submission_are_safe(tmp_path):
    cfg=weather_config(tmp_path)
    class API:
        def check_authentication(self):raise RuntimeError('auth failure')
        def submit(self,*a):pytest.fail('No unauthenticated submission')
    with pytest.raises(RuntimeError,match='auth'):weather_step(cfg,client=API())
    state=read_json(tmp_path/'metadata/weather_jobs.json');state['records']['ambiguous']={'status':'SUBMITTING'}
    save_json(tmp_path/'metadata/weather_jobs.json',state)
    class Auth:
        def check_authentication(self):pass
    with pytest.raises(ValueError,match='Ambiguous'):weather_step(cfg,client=Auth())


def test_restarting_queued_cds_jobs_does_not_submit_duplicates(tmp_path):
    cfg=weather_config(tmp_path);calls=[]
    class Job:
        request_id='request';status='accepted'
    class API:
        def check_authentication(self):pass
        def get_remote(self,key):return Job()
        def submit(self,*a):calls.append(a);return Job()
    assert not weather_step(cfg,client=API())
    assert len(calls)==2
    assert not weather_step(cfg,client=API())
    assert len(calls)==2


def test_interrupted_range_resumes_exact_checkpoint(tmp_path,monkeypatch):
    from hashlib import sha256
    import firesight.data.auxiliary_full as mod
    import requests
    calls=[]
    class Interrupted:
        status_code=200;headers={'Content-Length':'5','ETag':'fixed'}
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def iter_content(self,n):
            yield b'he'
            raise requests.ConnectionError('secret signed URL')
    class Resumed(Interrupted):
        status_code=206;headers={'Content-Length':'3','Content-Range':'bytes 2-4/5','ETag':'fixed'}
        def iter_content(self,n):yield b'llo'
    def get(*args,**kw):
        calls.append(kw['headers']);return Interrupted() if len(calls)==1 else Resumed()
    monkeypatch.setattr(mod.requests,'get',get)
    b=DownloadBudget(tmp_path/'ledger',10,interval=0)
    with pytest.raises(RuntimeError,match='checkpoint'):b.get('secret',tmp_path/'x',source={'job':1},maximum=5,expected_size=5)
    assert (tmp_path/'x.part').read_bytes()==b'he'
    b=DownloadBudget(tmp_path/'ledger',10,interval=0)
    result=b.get('secret',tmp_path/'x',source={'job':1},maximum=5,expected_size=5)
    assert result['sha256']==sha256(b'hello').hexdigest() and calls[1]['Range']=='bytes=2-'
    assert b.state['charged_bytes']==5


def test_unavailable_sources_are_not_repeated(tmp_path,monkeypatch):
    import firesight.data.auxiliary_full as mod
    calls=[]
    class Reply:
        status_code=403;headers={}
        def __enter__(self):return self
        def __exit__(self,*a):pass
    monkeypatch.setattr(mod.requests,'get',lambda *a,**k:(calls.append(1) or Reply()))
    b=DownloadBudget(tmp_path/'ledger',10,interval=0)
    for _ in range(2):
        with pytest.raises(FileNotFoundError):b.get('url',tmp_path/'x',source={'url':'url'},maximum=5)
    assert len(calls)==1


def test_negative_plan_enforces_distinct_sites_and_coverage():
    from firesight.data.auxiliary_full import negative_plan
    cfg={'negative':{'cameras':['a','b'],'windows':[{'minutes':45,'start_minute':30}],
                     'maximum_images':90,'maximum_nominal_camera_hours':1.5}}
    m={'cameras':[{'camera_id':c,'site_id':c,'current_exact_match':True} for c in ['a','b']]}
    assert len(negative_plan(cfg,m))==2
    m['cameras'][1]['site_id']='a'
    with pytest.raises(ValueError,match='independent sites'):negative_plan(cfg,m)
    m['cameras'][1]['site_id']='b';cfg['negative']['maximum_images']=89
    with pytest.raises(ValueError,match='budget'):negative_plan(cfg,m)


def test_public_retry_budget_survives_restarts(tmp_path,monkeypatch):
    import firesight.data.auxiliary_full as mod
    import requests
    cache=mod.RetryPublicCache(tmp_path,limit=20)
    cache.ledger['requests']=[{'url':'url','params':None,'status':504},{'url':'url','params':None,'status':504}]
    cache._save = lambda:None
    monkeypatch.setattr(mod.PublicCache,'get',lambda *a,**k:pytest.fail('No third request'))
    with pytest.raises(RuntimeError,match='retry limit'):cache.get('url',tmp_path/'x')

@pytest.mark.parametrize('name',['../bad','/absolute','a/../bad','a\\bad','a//b'])
def test_transfer_rejects_unsafe_names(name):
    from firesight.data.auxiliary_transfer import validate_names
    with pytest.raises(ValueError):validate_names([{'relative':name,'bytes':1}])


def test_transfer_inventory_rejects_partial_and_symlink(tmp_path):
    from firesight.data.auxiliary_transfer import inventory
    (tmp_path/'a.part').write_text('partial')
    with pytest.raises(ValueError,match='Incomplete'):inventory(tmp_path)
    (tmp_path/'a.part').unlink();(tmp_path/'a').write_text('real');(tmp_path/'link').symlink_to(tmp_path/'a')
    with pytest.raises(ValueError,match='Symlink'):inventory(tmp_path)


def test_existing_globus_task_is_monitored_not_replaced(tmp_path,monkeypatch):
    import firesight.data.auxiliary_transfer as mod
    monkeypatch.setattr(mod.time,'sleep',lambda n:None)
    class CLI:
        statuses=iter(['ACTIVE','SUCCEEDED'])
        def status(self,key):
            assert key=='original-task';return {'status':next(self.statuses)}
        def submit(self,*a):pytest.fail('Must not submit on resume')
    state={'task_id':'original-task'};mod.wait_transfer(CLI(),state,tmp_path/'state')
    assert read_json(tmp_path/'state')['globus_status']['status']=='SUCCEEDED'


def test_failed_globus_task_is_not_counted_as_complete(tmp_path):
    from firesight.data.auxiliary_transfer import wait_transfer
    class CLI:
        def status(self,key):return {'status':'FAILED'}
    with pytest.raises(RuntimeError,match='review'):wait_transfer(CLI(),{'task_id':'original'},tmp_path/'state')


def test_failed_dem_does_not_skip_independent_land_cover_or_claim_complete(tmp_path,monkeypatch):
    import firesight.data.auxiliary_full as mod
    import requests
    from PIL import Image,TiffImagePlugin
    root=tmp_path/'metadata';save_json(root/'camera_coordinates_and_history.json',{'cameras':[
        {'camera_id':'one','site_id':'one','latitude':32.7,'longitude':-116.8,'current_exact_match':True}]})
    calls=[];original_read=mod.read_json
    monkeypatch.setattr(mod,'read_json',lambda p:{'features':[]} if str(p).startswith('data/interim/auxiliary_task5/') else original_read(p))
    class Cache:
        def __init__(self,*a,**k):pass
        def get(self,url,path,params=None,**k):
            calls.append((url,params))
            if params and params.get('request')=='DescribeCoverage':return b'<root><timePosition>2015-01-01</timePosition></root>',{'sha256':'description'}
            if params and params.get('f')=='json' and not url.endswith('exportImage'):return b'{}',{'sha256':'service'}
            if url.endswith('exportImage'):
                response=requests.Response();response.status_code=502
                raise requests.HTTPError(response=response)
            tags=TiffImagePlugin.ImageFileDirectory_v2();tags[34735]=(1,1,0,1,3072,0,1,5070);tags[33550]=(30.,30.,0.)
            path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
            Image.new('L',(40,40),52).save(path,tiffinfo=tags)
            return path.read_bytes(),{'sha256':mod.file_hash(path)}
    monkeypatch.setattr(mod,'RetryPublicCache',Cache)
    cfg={'metadata_root':str(root),'raw_root':str(tmp_path/'raw'),'public_max_bytes':1000,
         'geo':{'half_width_degrees':.005,'raster_size':65,'nlcd_years':[2015]}}
    result=mod.acquire_geo(cfg)
    assert not result['complete'] and len(result['records'])==1 and len(result['failures'])==1
    mod.acquire_geo(cfg)
    assert sum(url.endswith('exportImage') for url,p in calls)==1


def test_publication_restart_verifies_saved_task_without_resubmitting(tmp_path,monkeypatch):
    import firesight.data.auxiliary_transfer as mod
    raw=tmp_path/'raw';raw.mkdir();(raw/'a').write_text('source')
    dest='/work/hdd/bidb/mmiovski/firesight/raw/auxiliary_task6/v1';statepath=tmp_path/'state'
    spec={'source_root':str(raw.absolute()),'destination_root':dest,'files':mod.inventory(raw)}
    state=mod.pinned_state(statepath,spec);state['task_id']='saved';save_json(statepath,state)
    class CLI:
        def __init__(self,*a):pass
        def status(self,key):assert key=='saved';return {'status':'SUCCEEDED'}
        def submit(self,*a):pytest.fail('No duplicate task')
        def check(self,*a):pytest.fail('No new submission preflight on existing task')
    monkeypatch.setattr(mod,'GlobusCLI',CLI)
    def remote(ssh,code,payload):
        assert payload['verify'] is True
        return {'verified_files':1,'all_sha256_verified':True}
    monkeypatch.setattr(mod,'remote',remote)
    result=mod.publish_tree(raw,dest,{'automation':{'ssh':{},'cli':'unused','profile':'unused'}},state_path=statepath,run_id='test')
    assert result['complete'] and result['task_id']=='saved'


def test_ambiguous_globus_submission_cannot_start_replacement(tmp_path,monkeypatch):
    import firesight.data.auxiliary_transfer as mod
    raw=tmp_path/'raw';raw.mkdir();(raw/'a').write_text('source')
    statepath=tmp_path/'state';spec={'source_root':str(raw.absolute()),'destination_root':'destination','files':mod.inventory(raw)}
    state=mod.pinned_state(statepath,spec);state['submission_attempted']=True;save_json(statepath,state)
    monkeypatch.setattr(mod,'remote',lambda *a:pytest.fail('Must stop before new remote actions'))
    with pytest.raises(RuntimeError,match='Ambiguous Globus'):mod.publish_tree(raw,'destination',{'automation':{'ssh':{},'cli':'unused','profile':'unused'}},state_path=statepath,run_id='test')
