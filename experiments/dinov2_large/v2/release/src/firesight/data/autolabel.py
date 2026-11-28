"""Binary automatic labels, selective confidence and immutable human authority."""
from datetime import datetime
from zoneinfo import ZoneInfo
import json
import numpy as np
import pandas as pd
from .multimodal import hourly_context


def sigmoid(x):
    x=np.clip(np.asarray(x,dtype=float),-60,60)
    return 1/(1+np.exp(-x))


def binary_metrics(y,p):
    from firesight.evaluation.metrics import classification_metrics
    y=np.asarray(y,int);p=np.asarray(p,float)
    result=classification_metrics(y,p)
    result['brier']=float(np.mean((p-y)**2)) if len(y) else None
    result['log_loss']=float(-np.mean(y*np.log(np.clip(p,1e-7,1-1e-7))+(1-y)*np.log(np.clip(1-p,1e-7,1-1e-7)))) if len(y) else None
    bins=[];ece=0.
    for lo in np.arange(0,1,.1):
        mask=(p>=lo)&(p<lo+.1 if lo<.89 else p<=1)
        if mask.any():
            observed=float(y[mask].mean());mean=float(p[mask].mean());ece+=mask.mean()*abs(observed-mean)
            bins.append(dict(lower=float(lo),count=int(mask.sum()),mean_probability=mean,observed_smoke_fraction=observed))
    result.update(ece_10_bins=float(ece),reliability_bins=bins)
    return result


def confidence_threshold(y,p,groups,cls,precision_target=.95,min_support=20,min_groups=2,minimum_confidence=.5):
    """Validation-only precision/recall selection; uncertain is never a class."""
    y=np.asarray(y,int);p=np.asarray(p,float);groups=np.asarray(groups)
    confidence=p if cls==1 else 1-p;truth=y==cls;curve=[]
    for cut in np.unique(np.r_[minimum_confidence,confidence[confidence>=minimum_confidence]]):
        selected=confidence>=cut;n=int(selected.sum());correct=int(truth[selected].sum())
        if not n:continue
        precision=correct/n;recall=correct/max(1,int(truth.sum()));z=1.96
        lower=(precision+z*z/(2*n)-z*np.sqrt(precision*(1-precision)/n+z*z/(4*n*n)))/(1+z*z/n)
        curve.append(dict(confidence_threshold=float(cut),accepted=n,precision=precision,recall=recall,
                          wilson95_lower=float(lower),components=int(len(set(groups[selected])))))
    valid=[r for r in curve if r['precision']>=precision_target and r['accepted']>=min_support and r['components']>=min_groups and r['wilson95_lower']>=.8]
    chosen=max(valid,key=lambda r:(r['accepted'],r['precision'])) if valid else None
    return {'class':int(cls),'selected':chosen,'confidence_threshold':chosen['confidence_threshold'] if chosen else 1.000001,
            'precision_target':precision_target,'minimum_class_confidence_floor':minimum_confidence,'minimum_support':min_support,'minimum_components':min_groups,
            'selection_source':'held_out_validation_group_cross_fitted_calibration','precision_recall_curve':curve}


def high_confidence(p,thresholds):
    p=np.asarray(p,float)
    return ((p>=thresholds['1']['confidence_threshold'])& (p>=.5)) | (((1-p)>=thresholds['0']['confidence_threshold'])&(p<.5))


def isolated_flips(frame,p,max_gap=90):
    binary=np.asarray(p)>=.5;flags=np.zeros(len(frame),bool)
    for _,rr in frame.groupby(['kind','sequence_id','camera_id'],dropna=False):
        indices=rr.sort_values(['capture_epoch_s','image_key']).index.to_numpy()
        for a,b,c in zip(indices,indices[1:],indices[2:]):
            if 0<frame.at[b,'capture_epoch_s']-frame.at[a,'capture_epoch_s']<=max_gap and 0<frame.at[c,'capture_epoch_s']-frame.at[b,'capture_epoch_s']<=max_gap:
                flags[b]=binary[a]==binary[c] and binary[b]!=binary[a]
    return flags


def apply_predictions(frame,p,thresholds,similarity,support_cut):
    """Keep all binary outputs, but never substitute model output for a human."""
    f=frame.copy();p=np.asarray(p,float)
    if len(p)!=len(f) or not np.isfinite(p).all() or ((p<0)|(p>1)).any():raise ValueError('Invalid binary probabilities')
    f['smoke_probability']=p;f['binary_prediction']=(p>=.5).astype('int8')
    f['predicted_label']=np.where(p>=.5,'smoke_present','no_visible_smoke')
    f['calibrated_confidence']=np.maximum(p,1-p)
    f['high_confidence_prediction']=high_confidence(p,thresholds)
    f['nearest_training_similarity']=similarity;f['within_training_feature_support']=np.asarray(similarity)>=support_cut
    f['temporal_isolated_flip']=isolated_flips(f,p)
    human=f.human_label.isin([0,1]);authoritative=f.human_annotation_available;f['human_model_disagreement']=human & (f.human_label!=f.binary_prediction)
    f['label']=np.where(authoritative,f.human_label,f.binary_prediction).astype('int64')
    f['label_name']=np.where(f.label<0,'uncertain',np.where(f.label==1,'smoke_present','no_visible_smoke'))
    f['label_source']=np.where(authoritative,'reviewer_A','dinov2_supervised_binary_v1')
    f['uncertain_prediction']=~f.high_confidence_prediction | ~f.within_training_feature_support | f.temporal_isolated_flip
    valid=(f.high_confidence_prediction & f.within_training_feature_support & ~f.temporal_isolated_flip & ~f.scientific_hold & f.candidate_review_pool)
    f['pseudo_label_eligible']=~authoritative & valid
    f['training_label_eligible']=((human & f.human_training_eligible) | f.pseudo_label_eligible) & f.split.eq('train') & ~f.expansion_training_blocked & ~f.scientific_hold
    f['evaluation_label_eligible']=human & f.human_evaluation_eligible & f.split.isin(['validation','test']) & ~f.scientific_hold
    f['sample_weight']=np.where(human,1.,.25).astype('float32')
    reasons=[]
    for r in f.itertuples():
        issues=[]
        if r.scientific_hold:issues.append('scientific_hold')
        if not r.candidate_review_pool:issues.append('prior_scientific_scope_not_eligible')
        if r.human_label not in (0,1):
            if not r.high_confidence_prediction:issues.append('below_validation_precision_threshold')
            if not r.within_training_feature_support:issues.append('outside_human_training_feature_support')
            if r.temporal_isolated_flip:issues.append('isolated_temporal_flip')
        if r.split!='train' or r.expansion_training_blocked:issues.append('reserved_human_evaluation_component_or_context')
        reasons.append(';'.join(issues))
    f['eligibility_reasons']=reasons
    return f


def prepare_plan(parent_metadata,parent_dataset):
    """Preserve frozen human evaluation; reserve linked full-corpus observations."""
    from pathlib import Path
    from .auxiliary import grid_point
    meta=Path(parent_metadata);base=pd.read_parquet(Path(parent_dataset)/'samples.parquet')
    full=pd.read_parquet(meta/'full_catalog_index.parquet').copy()
    full=full.rename(columns={'label':'prior_assessment_label'})
    sites_path=meta/'source_evidence/sites.js'
    sites=json.JSONDecoder().raw_decode(sites_path.read_text().split('=',1)[1].lstrip())[0]
    registry={}
    for sid,site in sites.items():
        for cam in site.get('cams',{}):registry.setdefault(cam,[]).append((sid,site))
    human=base.set_index('image_key');human_keys=set(human.index)
    records=[]
    for r in full.to_dict('records'):
        key=r['image_key'];known=key in human_keys
        h=human.loc[key].to_dict() if known else {}
        if known and (h['member_sha256']!=r['member_sha256'] or h['rgb_pixel_sha256']!=r['rgb_pixel_sha256']):raise ValueError('Human/corpus identity mismatch')
        matches=registry.get(r['camera_id'],[]);mapped=len(matches)==1
        sid,site=matches[0] if mapped else (None,{})
        lat,lon=site.get('lat'),site.get('long');grid=grid_point(lat,lon) if mapped else (np.nan,np.nan)
        epoch=int(r['capture_epoch_s']);reference=r.get('reference_epoch_s');ref=reference if pd.notna(reference) else epoch
        records.append({**r,**h,'kind':'figlib','human_label':int(h['label']) if known else -1,
            'human_annotation_available':known,'human_training_eligible':bool(h.get('training_label_eligible',False)),
            'human_evaluation_eligible':bool(h.get('evaluation_label_eligible',False)),
            'human_review_round':h.get('review_round'),
            'site_id':sid,'latitude':lat,'longitude':lon,'grid_latitude':grid[0],'grid_longitude':grid[1],
            'location_status':'current_site_proxy' if mapped else 'unresolved_camera_location',
            'historical_coordinates_verified':False,'interval_id':'','local_review_path':h.get('local_review_path',''),
            'source_risk_group':r['leakage_group_id'],'nlcd_year':datetime.fromtimestamp(ref,ZoneInfo('America/Los_Angeles')).year-1,
            'local_capture_day':datetime.fromtimestamp(epoch,ZoneInfo('America/Los_Angeles')).date().isoformat(),
            'candidate_review_pool':bool(r['candidate_review_pool']),
            'scientific_hold':bool(r['scientific_hold']) or bool(pd.notna(r['scientific_quarantine'])),
            'timing_hold':bool(r['timing_hold'])})
    for h in base[base.kind.eq('candidate_negative')].to_dict('records'):
        records.append({**h,'human_annotation_available':True,'human_label':int(h['label']),'human_training_eligible':bool(h['training_label_eligible']),
             'human_evaluation_eligible':bool(h['evaluation_label_eligible']),'human_review_round':h['review_round'],
             'candidate_review_pool':True,'scientific_quarantine':None,'leakage_group_id':h['source_risk_group']})
    f=pd.DataFrame(records).reset_index(drop=True);f['sample_id']=np.arange(len(f));f['human_label']=f.human_label.astype(int)
    reserved={r['split_group_id']:r['split'] for r in base.to_dict('records')}
    f['split']=f.split_group_id.map(reserved).fillna('train')
    # Protect entire original leakage component if any of its expanded weather/day contexts overlaps frozen evaluation.
    evaluation=base[base.split.isin(['validation','test'])];days=set(evaluation.local_capture_day)
    atoms={(r.grid_latitude,r.grid_longitude,hour) for r in evaluation.itertuples() if pd.notna(r.grid_latitude) for hour in hourly_context(r.capture_epoch_s)}
    blocked=set()
    for r in f.itertuples():
        if r.split!='train':blocked.add(r.split_group_id);continue
        if r.local_capture_day in days or (pd.notna(r.grid_latitude) and any((r.grid_latitude,r.grid_longitude,hour) in atoms for hour in hourly_context(r.capture_epoch_s))):blocked.add(r.split_group_id)
    f['expansion_training_blocked']=f.split_group_id.isin(blocked)
    if f.image_key.duplicated().any() or len(f[f.kind.eq('figlib')])!=41669:raise ValueError('Corpus cardinality mismatch')
    # Human targets can never silently change when metadata is merged.
    for r in base.itertuples():
        actual=f[f.image_key.eq(r.image_key)].iloc[0]
        if actual.human_label!=r.label or actual.split!=r.split:raise ValueError('Frozen human target/split changed')
    return f
