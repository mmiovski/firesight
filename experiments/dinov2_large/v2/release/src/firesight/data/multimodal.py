"""Task 9: executable, masked retrospective alignment and grouped datasets."""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import hashlib
import io
import json
import math
import itertools
import zipfile
import numpy as np
import pandas as pd

from .human_review_import import load_json, save, immutable, validate_progress
from .offline_review import sha256
from .alignment_assessment import hourly_context

MODES = ('image','image_lora','temporal','environment','image_environment','full')
VARIABLES = ('t2m','d2m','u10','v10','sp','tp','ssrd','swvl1')
PACIFIC = ZoneInfo('America/Los_Angeles')


def digest(values):
    return hashlib.sha256(json.dumps(values,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def acquired_file(root, value):
    path=Path(value)
    if path.is_absolute():return path
    direct=Path(root)/path
    if direct.exists():return direct
    if path.parts and path.parts[0]=='data':return Path(root)/Path(*path.parts[1:])
    return direct


def write_parquet(path, frame):
    stream=io.BytesIO();frame.to_parquet(stream,index=False);immutable(path,stream.getvalue())


def write_array(path, value):
    stream=io.BytesIO();np.save(stream,value,allow_pickle=False);immutable(path,stream.getvalue())


def reconcile(repo, cfg):
    """Latest validated A round supersedes that person's earlier decision only."""
    source=cfg['source'];human=repo/source['human_root']
    manifest_path=repo/source['original_manifest'];base=load_json(manifest_path)
    original_path=human/'source_evidence/reviewer_A_original.json'
    binding=load_json(human/'binding.json')
    if sha256(original_path)!=binding['inputs']['reviewer_A_JSON']['sha256'] or sha256(manifest_path)!=binding['inputs']['reviewer_A_manifest']['sha256']:raise ValueError('Original human review evidence changed')
    original=load_json(original_path)
    base['_manifest_sha256']=sha256(manifest_path)
    first=validate_progress(original,base,base['items'],'reviewer_A')
    follow_path=Path(source['followup_manifest']);follow=load_json(follow_path)
    receipt=load_json(human/'followup_packages/FireSight_Blinded_Followup_v2/receipt.json')
    if follow['package_id']!=receipt['package_id']:raise ValueError('Wrong follow-up assignment version')
    follow['_manifest_sha256']=sha256(follow_path)
    second_path=Path(source['followup_progress']);second_doc=load_json(second_path)
    second=validate_progress(second_doc,follow,follow['items'],'reviewer_A')
    if not set(second)<=set(first):raise ValueError('Follow-up adds unassigned identities')
    history=[]
    for key in sorted(first):
        history.append({'image_key':key,'round_1':first[key],'round_2':second.get(key),
                        'label_changed':key in second and first[key]['label']!=second[key]['label'],
                        'effective_round':2 if key in second else 1,'human_identity':'reviewer_A',
                        'independent_human_count':1})
    current={**first,**second}
    fig=pd.read_parquet(human/'image_labels.parquet')
    neg=pd.read_parquet(human/'negative_labels.parquet')
    source_rows={r['image_key']:r for r in fig.to_dict('records')}
    source_rows.update({r['image_key']:r for r in neg.to_dict('records')})
    items=[]
    for item in base['items']:
        key=item['row']['image_key'];a=current[key];old=source_rows[key]
        if a['member_sha256']!=item['row']['member_sha256'] or old['member_sha256']!=a['member_sha256']:
            raise ValueError('Annotation/catalog/native identity conflict')
        isfig=item['kind']=='positive'
        held=bool(old.get('scientific_hold',False)) if isfig else False
        timing=bool(old.get('timing_hold',False))
        ref=old.get('reference_epoch_s')
        epoch=int(item['row']['capture_epoch_s'])
        year=datetime.fromtimestamp(float(ref) if isfig and pd.notna(ref) else epoch,PACIFIC).year
        native=(source['figlib_root']+'/'+key.replace(':','/',1)) if isfig else item['row']['delta_native_path']
        row={'sample_id':len(items),'image_key':key,'member_sha256':a['member_sha256'],
             'rgb_pixel_sha256':item['decoded_rgb_sha256'],'kind':'figlib' if isfig else 'candidate_negative',
             'sequence_id':item['row'].get('sequence_id',''),'interval_id':item['row'].get('interval_id',''),
             'camera_id':item['row']['camera_id'],'capture_epoch_s':epoch,'native_path':native,
             'local_review_path':item['path'],'label_name':a['label'],
             'label':{'no_visible_smoke':0,'smoke_present':1}.get(a['label'],-1),
             'confidence':a['confidence'],'review_round':2 if key in second else 1,
             'label_source':'reviewer_A','single_human_annotation':True,'independently_certified':False,
             'source_risk_group':old.get('leakage_group_id') if isfig else 'negative-day-'+datetime.fromtimestamp(epoch,PACIFIC).date().isoformat(),
             'physical_event_id':old.get('physical_event_id') if isfig and pd.notna(old.get('physical_event_id')) else None,
             'timing_hold':timing,'scientific_hold':held,'historical_coordinates_verified':False,
             'nlcd_year':year-1,'local_capture_day':datetime.fromtimestamp(epoch,PACIFIC).date().isoformat(),
             'training_label_eligible':not held and a['label'] in ('smoke_present','no_visible_smoke') and a['confidence'] in ('high','medium'),
             'evaluation_label_eligible':not held and a['label'] in ('smoke_present','no_visible_smoke') and a['confidence']=='high' and a['full_context_verified'],
             'sample_weight':1.0 if a['confidence']=='high' else .5}
        items.append(row)
    camera_manifest=load_json(repo/source['camera_manifest'])
    cameras={r['camera_id']:r for r in camera_manifest['cameras']}
    publisher_path=repo/source['publisher_camera_inventory']
    if sha256(publisher_path)!=camera_manifest['retrieval']['sha256']:raise ValueError('Publisher camera snapshot changed')
    publisher=json.JSONDecoder().raw_decode(publisher_path.read_text().split('=',1)[1].lstrip())[0]
    from .auxiliary import grid_point
    for camera_id in {r['camera_id'] for r in items}:
        if cameras.get(camera_id,{}).get('current_exact_match'):continue
        matches=[(sid,site) for sid,site in publisher.items() if camera_id in site.get('cams',{})]
        if len(matches)==1:
            sid,site=matches[0];grid=grid_point(site['lat'],site['long'])
            cameras[camera_id]={'current_exact_match':True,'site_id':sid,'latitude':site['lat'],'longitude':site['long'],
                'era5_grid_latitude':grid[0],'era5_grid_longitude':grid[1],'historical_coordinates_verified':False,
                'source_sha256':sha256(publisher_path),'mapping_basis':'exact_camera_ID_in_same_frozen_publisher_snapshot_added_in_Task9'}
    for r in items:
        c=cameras.get(r['camera_id'],{})
        available=bool(c.get('current_exact_match')) and all(c.get(k) is not None for k in ('latitude','longitude','site_id','era5_grid_latitude','era5_grid_longitude'))
        r.update(site_id=c.get('site_id') if available else None,
                 latitude=c.get('latitude') if available else None,longitude=c.get('longitude') if available else None,
                 grid_latitude=c.get('era5_grid_latitude') if available else None,grid_longitude=c.get('era5_grid_longitude') if available else None,
                 location_status='current_site_proxy' if available else 'unresolved_camera_location',
                 coordinate_source_sha256=c.get('source_sha256'),coordinate_mapping_basis=c.get('mapping_basis','prior_current_camera_manifest'),
                 historical_coordinates_verified=bool(c.get('historical_coordinates_verified',False)))
    return pd.DataFrame(items),history,fig


class UnionFind:
    def __init__(self):self.parent={}
    def find(self,key):
        self.parent.setdefault(key,key)
        if self.parent[key]!=key:self.parent[key]=self.find(self.parent[key])
        return self.parent[key]
    def union(self,a,b):
        a,b=self.find(a),self.find(b)
        if a!=b:self.parent[max(a,b)]=min(a,b)


def component_groups(samples,full_catalog):
    """Global observation equality plus conservative day/weather-context guards."""
    union=UnionFind();seen={};edges=Counter()
    for r in full_catalog.to_dict('records'):
        group=r['leakage_group_id'];union.find(group)
        for field in ('member_sha256','rgb_pixel_sha256'):
            value=r.get(field)
            if isinstance(value,str) and len(value)==64:
                key=(field,value)
                if key in seen:union.union(group,seen[key]);edges[field]+=1
                else:seen[key]=group
        camera_epoch=(r.get('camera_id'),r.get('capture_epoch_s'))
        if all(pd.notna(x) for x in camera_epoch):
            key=('camera_epoch',camera_epoch)
            if key in seen:union.union(group,seen[key]);edges['camera_epoch']+=1
            else:seen[key]=group
        physical=r.get('physical_event_id')
        if isinstance(physical,str) and physical:
            key=('physical_event',physical)
            if key in seen:union.union(group,seen[key]);edges['physical_event']+=1
            else:seen[key]=group
    weather={};days={}
    for r in samples.to_dict('records'):
        group=r['source_risk_group'];union.find(group)
        # Images on the same local acquisition date cannot straddle partitions.
        key=r['local_capture_day']
        if key in days:union.union(group,days[key]);edges['capture_day']+=1
        else:days[key]=group
        for field in ('member_sha256','rgb_pixel_sha256'):
            key=(field,r[field])
            if key in seen:union.union(group,seen[key]);edges[field]+=1
            else:seen[key]=group
        if pd.notna(r['grid_latitude']) and not r['timing_hold']:
            for hour in hourly_context(r['capture_epoch_s']):
                key=(r['grid_latitude'],r['grid_longitude'],hour)
                if key in weather:union.union(group,weather[key]);edges['weather_atom']+=1
                else:weather[key]=group
    members=defaultdict(list)
    for key in sorted(union.parent):members[union.find(key)].append(key)
    identifiers={root:'split-'+digest(names)[:16] for root,names in members.items()}
    groups=[identifiers[union.find(g)] for g in samples.source_risk_group]
    evidence={'policy':'all-catalog duplicates/camera-epochs/known events, plus labelled acquisition days and shared past weather atoms',
              'components':[{'split_group_id':identifiers[root],'source_components':names,'verified_physical_fire':False} for root,names in sorted(members.items())],
              'edge_counts':dict(edges)}
    return groups,evidence


def choose_splits(frame,seed=20261113,attempts=3000):
    """Deterministic group-only search; no model performance informs selection."""
    groups=sorted(frame.split_group_id.unique());rng=np.random.default_rng(seed)
    labelled=frame[frame.label.ge(0)]
    target=np.array([.7,.15,.15]);totals=np.bincount(labelled.label,minlength=2)
    negative=set(frame.loc[frame.kind.eq('candidate_negative'),'split_group_id'])
    candidates=[]
    # Three independent negative acquisition days: keep one per partition.
    positive=[g for g in groups if g not in negative]
    nval=max(1,round(len(positive)*.15));ntest=nval
    if len(positive)-nval-ntest<1:raise ValueError('Not enough independent groups for three splits')
    for _ in range(attempts):
        pp=rng.permutation(positive).tolist();nn=rng.permutation(sorted(negative)).tolist()
        assignment={g:'train' for g in groups}
        for g in pp[:nval]:assignment[g]='validation'
        for g in pp[nval:nval+ntest]:assignment[g]='test'
        if len(nn)>=3:
            assignment[nn[0]]='validation';assignment[nn[1]]='test'
        split=frame.split_group_id.map(assignment)
        counts=[];ok=True
        for name in ('train','validation','test'):
            rr=frame[(split==name)&frame.evaluation_label_eligible]
            cc=np.bincount(rr.label.astype(int),minlength=2)
            common=rr[rr.common_eligible]
            if np.any(cc==0) or set(common.label)!={0,1} or common[common.label.eq(1)].split_group_id.nunique()<2:ok=False;break
            counts.append(cc)
        if not ok:continue
        counts=np.asarray(counts)
        score=float(np.square(counts/totals-target[:,None]).sum())
        candidates.append((score,digest(assignment),assignment))
    if not candidates:raise ValueError('No leakage-safe split supports both classes/common modalities; inspect group evidence')
    score,_,chosen=min(candidates,key=lambda x:(x[0],x[1]))
    return frame.split_group_id.map(chosen).tolist(),{'seed':seed,'attempts':attempts,'objective':score,'group_assignments':chosen,
            'target_fractions':target.tolist(),'selection_uses_model_performance':False}


def temporal_windows(frame,length=4,spacing=60,max_lag=30):
    indices=np.full((len(frame),length),-1,np.int64);ages=np.full((len(frame),length),np.nan,np.float32)
    bygroup=defaultdict(list)
    for r in frame.to_dict('records'):
        bygroup[(r['kind'],r['sequence_id'] or r['interval_id'],r['camera_id'])].append(r)
    for rows in bygroup.values():
        rows=sorted(rows,key=lambda x:(x['capture_epoch_s'],x['sample_id']));epochs=np.array([r['capture_epoch_s'] for r in rows])
        for r in rows:
            used=set()
            for j,offset in enumerate(range(-(length-1)*spacing,1,spacing)):
                target=r['capture_epoch_s']+offset
                candidates=[k for k,epoch in enumerate(epochs) if epoch<=r['capture_epoch_s'] and abs(epoch-target)<=max_lag and k not in used]
                if candidates:
                    k=min(candidates,key=lambda k:(abs(epochs[k]-target),epochs[k]))
                    indices[r['sample_id'],j]=rows[k]['sample_id'];ages[r['sample_id'],j]=epochs[k]-r['capture_epoch_s'];used.add(k)
    return indices,indices>=0,ages


def weather_qc(values):
    values=np.asarray(values,dtype=np.float32);mask=np.isfinite(values)
    limits=[(180,340),(170,340),(-100,100),(-100,100),(20000,110000),(0,None),(0,None),(0,1)]
    for j,(lo,hi) in enumerate(limits):
        mask[...,j]&=values[...,j]>=lo
        if hi is not None:mask[...,j]&=values[...,j]<=hi
    mask[...,1]&=values[...,1]<=values[...,0]+1
    return mask


def align_weather(frame,manifest,repo):
    needed=defaultdict(set)
    for r in frame.to_dict('records'):
        if pd.notna(r['grid_latitude']) and not r['timing_hold']:
            needed[(r['grid_latitude'],r['grid_longitude'])].update(hourly_context(r['capture_epoch_s']))
    records={tuple(r['request']['location'][k] for k in ('latitude','longitude')):r for r in manifest['records'].values()}
    atoms=[];sources=[]
    for location,hours in sorted(needed.items()):
        record=records.get(location)
        if record is None:continue
        path=acquired_file(repo,record['path'])
        if sha256(path)!=record['sha256']:raise ValueError('Weather archive checksum mismatch')
        byhour={h:np.full(8,np.nan,np.float32) for h in sorted(hours)}
        with zipfile.ZipFile(path) as z:
            for member in record['validation']['groups']:
                body=z.read(member['member'])
                if hashlib.sha256(body).hexdigest()!=member['sha256']:raise ValueError('Weather internal member checksum mismatch')
                data=pd.read_csv(io.BytesIO(body));epochs=pd.DatetimeIndex(pd.to_datetime(data.valid_time,utc=True)).as_unit('s').asi8
                if not np.allclose(data.latitude,location[0],atol=1e-6) or not np.allclose(data.longitude,location[1],atol=1e-6):raise ValueError('Weather point coordinates changed')
                selected=data.loc[np.isin(epochs,list(hours))]
                selected_epochs=epochs[np.isin(epochs,list(hours))]
                if len(set(selected_epochs))!=len(selected_epochs):raise ValueError('Duplicate weather hour')
                for hour,row in zip(selected_epochs,selected.to_dict('records')):
                    for j,var in enumerate(VARIABLES):
                        if var in row:byhour[int(hour)][j]=float(row[var])
        for hour,values in sorted(byhour.items()):
            atoms.append({'grid_latitude':location[0],'grid_longitude':location[1],'epoch_s':hour,'values':values.tolist(),'source_sha256':record['sha256']})
        sources.append({'location':list(location),'path':record['path'],'sha256':record['sha256'],'requested_hours':len(hours)})
        print('Aligned weather node',location,'hours',len(hours),flush=True)
    look={(x['grid_latitude'],x['grid_longitude'],x['epoch_s']):i for i,x in enumerate(atoms)}
    raw=np.asarray([x['values'] for x in atoms],np.float32);mask=weather_qc(raw);valid=np.where(mask,raw,np.nan)
    indices=np.full((len(frame),24),-1,np.int64)
    tensor=np.full((len(frame),24,8),np.nan,np.float32);tensor_mask=np.zeros(tensor.shape,bool)
    for r in frame.to_dict('records'):
        if pd.isna(r['grid_latitude']) or r['timing_hold']:continue
        for j,hour in enumerate(hourly_context(r['capture_epoch_s'])):
            k=look.get((r['grid_latitude'],r['grid_longitude'],hour),-1)
            if k>=0:indices[r['sample_id'],j]=k;tensor[r['sample_id'],j]=valid[k];tensor_mask[r['sample_id'],j]=mask[k]
    return tensor,tensor_mask,indices,atoms,sources


def geographic_features(record_dem,record_nlcd,repo,lat,lon,classes):
    """Metric terrain derivatives and native categorical fractions, no hole filling."""
    import rasterio
    from rasterio.warp import calculate_default_transform,reproject,Resampling
    from pyproj import Transformer
    names=['elevation_mean_m','elevation_std_m','elevation_p10_m','elevation_p90_m',
           'slope_mean_deg','slope_std_deg','aspect_sin_mean','aspect_cos_mean','terrain_valid_fraction']
    names += ['nlcd_'+str(c)+'_fraction' for c in classes]+['nlcd_unknown_fraction','nlcd_valid_fraction']
    values=np.full(len(names),np.nan,np.float32);provenance={'latitude':lat,'longitude':lon,'historical_location_verified':False,'sources':[]}
    for record in [record_dem,record_nlcd]:
        if record is not None:
            path=acquired_file(repo,record['path'])
            if sha256(path)!=record['sha256']:raise ValueError('Geographic raster checksum mismatch')
            provenance['sources'].append({'kind':record['kind'],'path':record['path'],'sha256':record['sha256'],
                'native_resolution_m':record.get('native_resolution_m'),
                'source_version':record.get('product_release'),
                'vertical_datum':record.get('vertical_datum','not explicitly established by retained dynamic export'),
                'year':record.get('year')})
    if record_dem:
        with rasterio.open(acquired_file(repo,record_dem['path'])) as src:
            if src.crs is None:raise ValueError('DEM missing CRS')
            cx,cy=Transformer.from_crs(4326,src.crs,always_xy=True).transform(lon,lat)
            if not(src.bounds.left<=cx<=src.bounds.right and src.bounds.bottom<=cy<=src.bounds.top):raise ValueError('DEM does not cover camera coordinate')
            source=src.read(1,masked=True).astype('float32');data=source.filled(np.nan)
            data[(data < -500)|(data >9000)]=np.nan
            utm=f'EPSG:{32600+int((lon+180)//6)+1}'
            transform,width,height=calculate_default_transform(src.crs,utm,src.width,src.height,*src.bounds)
            output=np.full((height,width),np.nan,np.float32);support=np.zeros((height,width),np.float32)
            reproject(data,output,src_transform=src.transform,src_crs=src.crs,dst_transform=transform,dst_crs=utm,
                      src_nodata=np.nan,dst_nodata=np.nan,resampling=Resampling.bilinear)
            reproject(np.isfinite(data).astype('float32'),support,src_transform=src.transform,src_crs=src.crs,
                      dst_transform=transform,dst_crs=utm,resampling=Resampling.bilinear)
            output[support<.99999]=np.nan
            valid=output[np.isfinite(output)]
            if valid.size:
                values[:4]=[valid.mean(),valid.std(),*np.quantile(valid,[.1,.9])]
                gy,gx=np.gradient(output,abs(transform.e),abs(transform.a));magnitude=np.hypot(gx,gy)
                slopes=np.degrees(np.arctan(magnitude));good=np.isfinite(slopes)
                if good.any():values[4:6]=[slopes[good].mean(),slopes[good].std()]
                aspect=good&(magnitude>1e-8)
                if aspect.any():values[6:8]=[(-gx[aspect]/magnitude[aspect]).mean(),(gy[aspect]/magnitude[aspect]).mean()]
                values[8]=np.isfinite(output).mean()
            provenance.update(terrain_metric_crs=utm,terrain_metric_resolution_m=[abs(transform.a),abs(transform.e)],
                              terrain_resampling='bilinear continuous elevations; full support mask; no hole filling')
    if record_nlcd:
        with rasterio.open(acquired_file(repo,record_nlcd['path'])) as src:
            cx,cy=Transformer.from_crs(4326,src.crs,always_xy=True).transform(lon,lat)
            if not(src.bounds.left<=cx<=src.bounds.right and src.bounds.bottom<=cy<=src.bounds.top):raise ValueError('NLCD does not cover camera coordinate')
            raw=src.read(1,masked=True);valid=~np.ma.getmaskarray(raw)
            for nodata in record_nlcd.get('nodata_classes',[0,255]):valid&=raw.data!=nodata
            vals=raw.data[valid];start=9
            if vals.size:
                values[start:start+len(classes)]=[np.mean(vals==c) for c in classes]
                values[-2]=np.mean(~np.isin(vals,classes));values[-1]=valid.mean()
            provenance['landcover_resampling']='none; fractions in native categorical raster; no bilinear class interpolation'
            provenance['landcover_crs']=str(src.crs)
    return values,np.isfinite(values),names,provenance


def align_geographic(frame,manifest,repo,classes):
    records=list(manifest['records'].values());cache={};features=[];masks=[];receipts=[];names=None
    for row in frame.to_dict('records'):
        if pd.isna(row['site_id']):
            if names is None:
                _,_,names,_=geographic_features(None,None,repo,0,0,classes)
            features.append(np.full(len(names),np.nan,np.float32));masks.append(np.zeros(len(names),bool));continue
        key=(row['site_id'],int(row['nlcd_year']))
        if key not in cache:
            dem=next((r for r in records if r['site_id']==key[0] and r['kind']=='terrain'),None)
            land=next((r for r in records if r['site_id']==key[0] and r['kind']=='land_cover' and int(r['year'])==key[1]),None)
            value,mask,names,prov=geographic_features(dem,land,repo,float(row['latitude']),float(row['longitude']),classes)
            cache[key]=(value,mask);receipts.append({'site_id':key[0],'nlcd_year':key[1],**prov})
        features.append(cache[key][0]);masks.append(cache[key][1])
    return np.asarray(features),np.asarray(masks),names,receipts


def fit_scalers(frame,weather,weather_mask,weather_indices,geo,geo_mask):
    """Use training data only; repeated weather hours are counted once."""
    train=frame.split.eq('train').to_numpy()&frame.training_label_eligible.to_numpy()
    unique={}
    for sample in np.flatnonzero(train):
        for j,k in enumerate(weather_indices[sample]):
            if k>=0:unique[int(k)]=(weather[sample,j],weather_mask[sample,j])
    def scaler(values,mask):
        data=np.where(mask,values,np.nan);count=mask.sum(axis=0)
        mean=np.divide(np.nansum(data,axis=0),count,out=np.zeros(data.shape[1],float),where=count>0)
        variance=np.divide(np.nansum(np.where(mask,(data-mean)**2,0),axis=0),count,out=np.ones(data.shape[1],float),where=count>0)
        std=np.sqrt(variance);std[std<1e-6]=1.
        return {'mean':mean.tolist(),'std':std.tolist(),'observed_count':count.tolist()}
    ww=np.asarray([x[0] for x in unique.values()]);wm=np.asarray([x[1] for x in unique.values()])
    # Geography also uses unique site/year rather than weighting repeated frames.
    indices=frame[train].drop_duplicates(['site_id','nlcd_year']).sample_id.to_numpy()
    return {'weather':scaler(ww,wm),'geographic':scaler(geo[indices],geo_mask[indices]),
            'fit_split':'train','weather_unique_atoms':len(unique),'geographic_unique_site_years':len(indices),
            'missing_value_handling':'raw NaN+mask; model receives normalized zero only in masked cells, alongside masks'}


def validate_dataset(frame,weather,weather_mask,wi,atoms,geo,geo_mask,temporal,temporal_mask,ages):
    errors=[]
    def check(condition,name):
        if not condition:errors.append(name)
    n=len(frame);check(frame.sample_id.tolist()==list(range(n)),'sample IDs')
    check(len(set(frame.image_key))==n,'image identity uniqueness')
    check(weather.shape==(n,24,8) and geo.shape[0]==n,'feature dimensions')
    check(np.array_equal(np.isfinite(weather),weather_mask),'weather missingness masks')
    check(np.array_equal(np.isfinite(geo),geo_mask),'geographic missingness masks')
    check(set(frame.split)=={'train','validation','test'},'all partitions present')
    for field in ['split_group_id','source_risk_group','member_sha256','rgb_pixel_sha256','local_capture_day']:
        check(frame.groupby(field).split.nunique().max()==1,'cross-split '+field)
    atom_split=defaultdict(set)
    for i,row in enumerate(frame.to_dict('records')):
        expected=hourly_context(row['capture_epoch_s'])
        for j,k in enumerate(wi[i]):
            if k>=0:
                atom_split[int(k)].add(row['split']);check(atoms[k]['epoch_s']==expected[j],'weather UTC ordering')
                check(atoms[k]['epoch_s']<=row['capture_epoch_s'],'future weather')
                check(np.isclose(atoms[k]['grid_latitude'],row['grid_latitude']) and np.isclose(atoms[k]['grid_longitude'],row['grid_longitude']),'weather spatial mismatch')
        past=temporal[i][temporal_mask[i]]
        check(np.all(frame.iloc[past].capture_epoch_s.to_numpy()<=row['capture_epoch_s']),'future image context')
        check(np.all(frame.iloc[past].split.to_numpy()==row['split']),'cross-split image history')
        check(np.all(np.diff(frame.iloc[past].capture_epoch_s.to_numpy())>0),'temporal order')
        check(not row['scientific_hold'] or not row['training_label_eligible'],'quarantine training leak')
    check(all(len(x)==1 for x in atom_split.values()),'shared weather atoms across splits')
    check(not frame.loc[frame.evaluation_label_eligible,'label'].lt(0).any(),'uncertain evaluation targets')
    for split in ['train','validation','test']:
        check(set(frame[frame.split.eq(split)&frame.common_eligible].label)=={0,1},'common class balance '+split)
    if errors:raise ValueError('Dataset validation failed: '+', '.join(sorted(set(errors))))
    return {'passed':True,'checks':['label/hash identity','whole-catalog component guards','event/day/duplicate split independence',
            'no shared environmental hours across partitions','causal ordered temporal windows','past-only 24-hour UTC weather',
            'camera/grid coordinate consistency','NaN/valid-mask identity','quarantine and definitive-label eligibility','both classes in all common partitions'],
            'samples':n,'independent_human_reviewers':1,'physical_fire_count_not_inferred_from_components':True}


def construct(repo,cfg,*,prepared_samples=None,output=None,metadata=None,verify_images=True):
    repo=Path(repo);out=Path(output) if output else repo/cfg['output_root'];meta=Path(metadata) if metadata else repo/cfg['metadata_root']
    out.mkdir(parents=True,exist_ok=True);meta.mkdir(parents=True,exist_ok=True)
    if prepared_samples is None:
        frame,history,pool=reconcile(repo,cfg)
        write_parquet(meta/'reconciled_samples.parquet',frame);save(meta/'annotation_revisions.json',history)
        poolcols=['image_key','leakage_group_id','member_sha256','rgb_pixel_sha256','camera_id','capture_epoch_s','physical_event_id','decode_status','object_id','member_path','scientific_quarantine']
        write_parquet(meta/'full_catalog_guard_pool.parquet',pool[poolcols])
        inputs={k:sha256(Path(v) if Path(v).is_absolute() else repo/v) for k,v in cfg['source'].items() if k.endswith('manifest') or k in ('followup_progress','publisher_camera_inventory')}
        human_root=repo/cfg['source']['human_root']
        for name in ['reviewer_A_original.json','reviewer_B_original.json']:
            path=human_root/'source_evidence'/name;inputs[name]=sha256(path);immutable(meta/'source_evidence'/name,path.read_bytes())
        for name in ['image_labels.parquet','negative_labels.parquet','binding.json']:
            inputs['parent_human_version/'+name]=sha256(human_root/name)
        save(meta/'input_binding.json',{'config':cfg,'input_sha256':inputs,'implementation_sha256':sha256(Path(__file__)),
             'human_identities':['reviewer_A'],'reviewer_B_AI_assisted_excluded_from_label_decisions':True})
        for key in ['followup_manifest','followup_progress']:
            immutable(meta/'source_evidence'/Path(cfg['source'][key]).name,Path(cfg['source'][key]).read_bytes())
    else:
        frame=pd.read_parquet(Path(prepared_samples)/'reconciled_samples.parquet');pool=pd.read_parquet(Path(prepared_samples)/'full_catalog_guard_pool.parquet')
    # Native images remain immutable in their existing cache; only indexes/features are materialized.
    if verify_images:
        local=Path(cfg['source']['local_image_package'])
        for row in frame.to_dict('records'):
            path=local/row['local_review_path'] if local.exists() else Path(row['native_path'])
            if sha256(path)!=row['member_sha256']:raise ValueError('Native image checksum changed: '+row['image_key'])
        print('Verified native images',len(frame),flush=True)
    frame['split_group_id'],group_evidence=component_groups(frame,pool)
    temporal,tm,ages=temporal_windows(frame,cfg['temporal']['length'],cfg['temporal']['spacing_s'],cfg['temporal']['maximum_lag_s'])
    data_root=Path(cfg['source'].get('acquired_data_root',str(repo)))
    weather,wm,wi,atoms,weather_sources=align_weather(frame,load_json(repo/cfg['source']['weather_manifest']),data_root)
    geo,gm,geo_names,geo_sources=align_geographic(frame,load_json(repo/cfg['source']['geographic_manifest']),data_root,cfg['geographic']['nlcd_classes'])
    frame['image_eligible']=frame.training_label_eligible
    frame['temporal_eligible']=frame.training_label_eligible & tm.all(axis=1) & ~frame.timing_hold
    frame['environment_eligible']=frame.training_label_eligible & wm.any(axis=1).all(axis=1)&(wi>=0).all(axis=1)&~frame.timing_hold
    frame['geo_eligible']=frame.training_label_eligible & gm[:,0]&gm[:,4]&(geo[:,8]>=cfg['geographic']['minimum_valid_fraction'])&(geo[:,-1]>=cfg['geographic']['minimum_valid_fraction'])
    frame['common_eligible']=frame.temporal_eligible&frame.environment_eligible&frame.geo_eligible
    frame['strict_complete_values']=frame.common_eligible&wm.all(axis=(1,2))&gm.all(axis=1)
    frame['weather_valid_fraction']=wm.mean(axis=(1,2));frame['geographic_valid_fraction']=gm.mean(axis=1)
    frame['split'],split_evidence=choose_splits(frame,cfg['seed'],cfg['splits']['attempts'])
    scaling=fit_scalers(frame,weather,wm,wi,geo,gm)
    validation=validate_dataset(frame,weather,wm,wi,atoms,geo,gm,temporal,tm,ages)
    arrays={'weather':weather,'weather_mask':wm,'weather_atom_indices':wi,'geographic':geo,'geographic_mask':gm,
            'temporal_indices':temporal,'temporal_mask':tm,'temporal_ages_s':ages,'labels':frame.label.to_numpy(np.int64)}
    for name,a in arrays.items():write_array(out/(name+'.npy'),a)
    write_parquet(out/'samples.parquet',frame)
    save(out/'normalization.json',scaling);save(out/'feature_schema.json',{'weather_variables':list(VARIABLES),
         'weather_units':['K','K','m s-1','m s-1','Pa','m','J m-2','m3 m-3'],'geographic_features':geo_names,
         'temporal_offsets_s':[-180,-120,-60,0],'preprocessing':cfg['preprocessing'],'label_map':{'no_visible_smoke':0,'smoke_present':1},
         'absolute_timestamps_site_ids_and_publisher_offsets_are_not_model_features':True})
    save(meta/'split_evidence.json',split_evidence);save(meta/'leakage_components.json',group_evidence)
    from .label_adjudication import onset_bracket
    onsets=[]
    for sid,rr in frame[frame.kind.eq('figlib')].groupby('sequence_id',sort=True):
        observations=[{'label':r['label_name'],'capture_epoch_s':r['capture_epoch_s'],'independent_verified':False} for r in rr.to_dict('records')]
        bracket=onset_bracket(observations,timing_hold=bool(rr.timing_hold.any()))
        onsets.append({'sequence_id':sid,'split':rr.split.iloc[0],'split_group_id':rr.split_group_id.iloc[0],**bracket,
                       'timing_hold':bool(rr.timing_hold.any()),'independently_certified':False,
                       'annotation_assurance':'single_human_with_targeted_repeat_QC','all_assigned_sequence_frames_human_reviewed':True})
    save(out/'onsets.json',onsets)
    save(meta/'coordinate_mapping_additions.json',frame[frame.coordinate_mapping_basis.str.contains('added_in_Task9',na=False)][['camera_id','site_id','latitude','longitude','grid_latitude','grid_longitude','coordinate_source_sha256','coordinate_mapping_basis','historical_coordinates_verified']].drop_duplicates().to_dict('records'))
    # Store exact environmental atom provenance separately from numeric feature tensors.
    atom_frame=pd.DataFrame([{**{k:v for k,v in r.items() if k!='values'},**dict(zip(VARIABLES,r['values']))} for r in atoms])
    write_parquet(meta/'weather_atoms.parquet',atom_frame)
    save(meta/'weather_sources.json',weather_sources);save(meta/'geographic_sources.json',geo_sources)
    def mode_mask(name):
        if name in ['image','image_lora']:return frame.image_eligible
        if name=='temporal':return frame.temporal_eligible
        if name=='environment':return frame.environment_eligible
        if name=='image_environment':return frame.image_eligible&frame.environment_eligible
        return frame.image_eligible&frame.environment_eligible&frame.geo_eligible&frame.temporal_eligible
    subsets={};stats={}
    for mode in MODES:
        subsets[mode]={};stats[mode]={}
        for cohort,eligible in [('common',frame.common_eligible),('modality_specific',mode_mask(mode))]:
            subsets[mode][cohort]={};stats[mode][cohort]={}
            for split in ['train','validation','test']:
                select=eligible&frame.split.eq(split)&(frame.training_label_eligible if split=='train' else frame.evaluation_label_eligible)
                rr=frame[select];subsets[mode][cohort][split]=rr.sample_id.tolist()
                stats[mode][cohort][split]={'samples':len(rr),'classes':{str(k):int(v) for k,v in rr.label.value_counts().items()},
                    'leakage_groups':int(rr.split_group_id.nunique()),'figlib_views':int(rr[rr.kind.eq('figlib')].sequence_id.nunique()),
                    'candidate_interval_samples':int(rr.kind.eq('candidate_negative').sum())}
    save(out/'subsets.json',subsets);save(out/'config.json',cfg)
    full_pool=pool[pool.decode_status.eq('passed')].copy();full_pool['native_path']=cfg['source']['figlib_root']+'/'+full_pool.object_id+'/'+full_pool.member_path
    component_map={g:r['split_group_id'] for r in group_evidence['components'] for g in r['source_components']}
    full_pool['split_group_id']=full_pool.leakage_group_id.map(component_map)
    full_pool['split']=full_pool.split_group_id.map(split_evidence['group_assignments']).fillna('unassigned_unlabelled')
    full_pool['human_label_available']=full_pool.image_key.isin(frame[frame.kind.eq('figlib')].image_key)
    write_parquet(meta/'full_catalog_index.parquet',full_pool)
    write_parquet(meta/'unlabelled_pool_index.parquet',full_pool[~full_pool.human_label_available])
    save(out/'eligibility_subsets.json',{'strict_historical_geographic':frame[frame.historical_coordinates_verified&frame.geo_eligible].sample_id.tolist(),
        'unresolved_camera_location':frame[frame.location_status.eq('unresolved_camera_location')].sample_id.tolist(),
        'all_values_complete_common':frame[frame.strict_complete_values].sample_id.tolist(),
        'uncertain_labels':frame[frame.label.lt(0)].sample_id.tolist()})
    save(meta/'software_versions.json',{'python':__import__('sys').version,'numpy':np.__version__,'pandas':pd.__version__,
        'rasterio':__import__('rasterio').__version__,'pyproj':__import__('pyproj').__version__})
    summary={'status':'COMPLETE','samples':len(frame),'labels':frame.label_name.value_counts().to_dict(),
        'definitive_single_human_labels':int(frame.evaluation_label_eligible.sum()),'independently_certified_labels':0,
        'leakage_split_groups':int(frame.split_group_id.nunique()),'positive_risk_groups':int(frame[frame.kind.eq('figlib')].source_risk_group.nunique()),
        'verified_physical_event_ids':sorted(frame.physical_event_id.dropna().unique().tolist()),
        'common_samples':int(frame.common_eligible.sum()),'strict_all_values_complete_samples':int(frame.strict_complete_values.sum()),
        'unresolved_camera_images':int(frame.location_status.eq('unresolved_camera_location').sum()),
        'weather_qc_masked_values':int((~wm & (wi>=0)[...,None]).sum()),'weather_unique_atoms':len(atoms),
        'geographic_site_year_patches':len(geo_sources),'ablations':stats,'validation':validation,
        'false_alarm_camera_hours':{'available':False,'reason':'Image labels do not certify fire-free intervals; certified denominator is zero.'},
        'onset_delay':{'strict_benchmark_available':False,'provisional_interval_interface':True,'supported_provisional_views':sum(x['status']=='interval_supported' for x in onsets),'reason':'Single-human annotation, per-view intervals only; no independent onset certification'},
        'full_training_launched':False}
    save(out/'summary.json',summary);save(meta/'summary.json',summary);save(meta/'validation.json',validation)
    checks={p.name:sha256(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='checksums.json'}
    save(out/'checksums.json',checks)
    print(json.dumps({k:v for k,v in summary.items() if k!='ablations'},indent=2),flush=True)
    return summary
