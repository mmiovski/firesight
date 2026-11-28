from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from firesight.data.multimodal import temporal_windows,weather_qc,component_groups,fit_scalers,choose_splits,acquired_file,geographic_features
from firesight.data.offline_review import sha256
from firesight.evaluation.metrics import classification_metrics,false_alarm_camera_hours,onset_delay_bounds


def test_temporal_jitter_past_only_nearest_and_missing():
    f=pd.DataFrame([{'sample_id':i,'kind':'figlib','sequence_id':'s','interval_id':'','camera_id':'c','capture_epoch_s':t} for i,t in enumerate([100,161,219,281,500])])
    idx,mask,ages=temporal_windows(f)
    assert mask[3].all() and idx[3].tolist()==[0,1,2,3]
    assert (ages[3]<=0).all()
    assert not mask[0,:3].any() and not mask[4,:3].any()
    assert all(f.iloc[k].capture_epoch_s<=f.iloc[i].capture_epoch_s for i in range(len(f)) for k in idx[i] if k>=0)


def test_weather_negative_values_are_masked_not_clipped():
    x=np.array([[290,285,1,2,100000,0,10,.3],[290,300,1,2,100000,-1e-8,-1e-5,.3]],np.float32)
    original=x.copy();valid=weather_qc(x)
    assert valid[0].all() and not valid[1,1] and not valid[1,5] and not valid[1,6]
    assert np.array_equal(x,original)


def test_global_unlabelled_duplicate_bridge_cannot_leak():
    h='a'*64;p='b'*64
    pool=pd.DataFrame([{'image_key':'one','leakage_group_id':'g1','member_sha256':h,'rgb_pixel_sha256':'c'*64,'camera_id':'c1','capture_epoch_s':1,'physical_event_id':None},
                       {'image_key':'unlabelled','leakage_group_id':'g2','member_sha256':h,'rgb_pixel_sha256':p,'camera_id':'c2','capture_epoch_s':2,'physical_event_id':None}])
    samples=pd.DataFrame([{'source_risk_group':'g1','local_capture_day':'2017-01-01','member_sha256':h,'rgb_pixel_sha256':'c'*64,'grid_latitude':np.nan,'timing_hold':False},
                          {'source_risk_group':'g2','local_capture_day':'2018-01-01','member_sha256':'d'*64,'rgb_pixel_sha256':p,'grid_latitude':np.nan,'timing_hold':False}])
    groups,evidence=component_groups(samples,pool)
    assert groups[0]==groups[1]


def test_train_scaler_excludes_test_and_deduplicates_hours():
    frame=pd.DataFrame({'sample_id':[0,1,2],'split':['train','train','test'],'training_label_eligible':[True]*3,'site_id':['a','a','b'],'nlcd_year':[2015]*3})
    weather=np.ones((3,24,8),np.float32);weather[2]=999
    wi=np.array([np.arange(24),np.arange(24),np.arange(24,48)])
    geo=np.array([[5.,6.],[5.,6.],[900,900]])
    s=fit_scalers(frame,weather,np.ones_like(weather,bool),wi,geo,np.ones_like(geo,bool))
    assert s['weather_unique_atoms']==24 and s['weather']['mean']==[1.]*8
    assert s['geographic']['mean']==[5.,6.]


def test_grouped_split_reproducible_common_both_classes():
    records=[]
    for g in range(12):
        for label in [0,1]:
            records.append({'split_group_id':f'fire{g}','kind':'figlib','label':label,'evaluation_label_eligible':True,'common_eligible':True})
    for g in range(3):records.append({'split_group_id':f'negative{g}','kind':'candidate_negative','label':0,'evaluation_label_eligible':True,'common_eligible':True})
    f=pd.DataFrame(records);one,_=choose_splits(f,seed=4,attempts=20);two,_=choose_splits(f,seed=4,attempts=20)
    assert one==two;f['split']=one
    assert f.groupby('split_group_id').split.nunique().max()==1
    assert all(set(f[f.split==s].label)=={0,1} for s in ['train','validation','test'])


def test_portable_acquired_path(tmp_path):
    p=tmp_path/'raw/x.tif';p.parent.mkdir();p.write_bytes(b'x')
    assert acquired_file(tmp_path,'data/raw/x.tif')==p


def test_metric_terrain_and_categorical_valid_denominator(tmp_path):
    import rasterio
    from rasterio.transform import from_origin
    from pyproj import Transformer
    lat,lon=33.3,-116.8;cx,cy=Transformer.from_crs(4326,32611,always_xy=True).transform(lon,lat)
    dem=tmp_path/'dem.tif';a=np.tile(np.arange(65,dtype=np.float32)*20+1000,(65,1))
    with rasterio.open(dem,'w',driver='GTiff',width=65,height=65,count=1,dtype='float32',crs=32611,transform=from_origin(cx-650,cy+650,20,20),nodata=-9999) as dst:dst.write(a,1)
    nlcd=tmp_path/'nlcd.tif';b=np.array([[11,11,21,0]]*4,np.uint8)
    with rasterio.open(nlcd,'w',driver='GTiff',width=4,height=4,count=1,dtype='uint8',crs=32611,transform=from_origin(cx-40,cy+40,20,20),nodata=0) as dst:dst.write(b,1)
    rd={'path':str(dem),'sha256':sha256(dem),'kind':'terrain'};rn={'path':str(nlcd),'sha256':sha256(nlcd),'kind':'land_cover','nodata_classes':[0,255]}
    values,mask,names,prov=geographic_features(rd,rn,tmp_path,lat,lon,[11,21])
    assert values[4]==pytest.approx(45,abs=.1)
    assert values[9]==pytest.approx(2/3) and values[10]==pytest.approx(1/3)
    assert values[-1]==pytest.approx(.75)
    assert prov['terrain_metric_crs']=='EPSG:32611'


def test_metric_interfaces_refuse_uncertified_exposure_and_onsets():
    assert not false_alarm_camera_hours([],[])['available']
    onset={'sequence_id':'s','status':'interval_supported','timing_hold':False,'lower_exclusive_epoch_s':100,'upper_inclusive_epoch_s':160,'independently_certified':False}
    assert not onset_delay_bounds({'s':200},[onset])['available']
    r=onset_delay_bounds({'s':200},[onset],allow_single_human=True)
    assert r['rows'][0]['delay_lower_s']==40 and r['rows'][0]['delay_upper_exclusive_s']==100
    assert classification_metrics([0,1],[.5,.5])['auroc']==.5
    assert classification_metrics([0,1],[.1,.9])['auroc']==1.
