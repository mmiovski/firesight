"""Requested uncertain-training / combined-test allocation, with no validation set."""
from pathlib import Path
from collections import Counter
import json,hashlib
import numpy as np
import pandas as pd
from .multimodal import UnionFind,temporal_windows,fit_scalers,write_array,write_parquet
from .human_review_import import save,immutable
from .offline_review import sha256
from .model_dataset import verify_artifact
from .expanded_dataset import APPROVED_MODES
from .alignment_assessment import hourly_context

POLICY='task9-two-split-soft-supervision-v4'


def soft_weights(probability, human, outside_support=None, isolated=None, scientific_hold=None):
    p=np.asarray(probability,float);human=np.asarray(human,bool)
    if not np.isfinite(p).all() or ((p<0)|(p>1)).any():raise ValueError('Invalid preserved teacher probabilities')
    weights=.25*(.25+.75*np.abs(2*p-1))
    for flag in [outside_support,isolated,scientific_hold]:
        if flag is not None:weights*=np.where(np.asarray(flag,bool),.5,1.)
    return np.where(human,1.,np.maximum(.01,weights)).astype('float32')


def complete_groups(frame):
    union=UnionFind();seen={};edges=Counter()
    cols=['source_split_group_id','member_sha256','rgb_pixel_sha256','camera_id','capture_epoch_s','physical_event_id']
    for group,encoded,pixels,camera,epoch,event in frame[cols].itertuples(index=False,name=None):
        if not isinstance(group,str) or not group:raise ValueError('Missing original leakage component')
        union.find(group)
        identities=[('encoded',encoded),('pixels',pixels),('camera_epoch',(camera,int(epoch)))]
        if isinstance(event,str) and event:identities.append(('physical_event',event))
        for basis,value in identities:
            if value is None or isinstance(value,float) and pd.isna(value):continue
            key=(basis,value)
            if key in seen:union.union(group,seen[key]);edges[basis]+=1
            else:seen[key]=group
    components={}
    for group in sorted(set(frame.source_split_group_id)):
        components.setdefault(union.find(group),[]).append(group)
    names={root:'alloc4-'+hashlib.sha256(json.dumps(groups).encode()).hexdigest()[:16] for root,groups in components.items()}
    return frame.source_split_group_id.map(lambda g:names[union.find(g)]),{'components':[{'allocation_group_id':names[k],'original_components':v} for k,v in components.items()], 'edges':dict(edges),'physical_independence_not_inferred_from_component_count':True}


def canonical(frame, indices):
    """Human first, then lexical image identity; encoded/pixel aliases count once."""
    order=frame.loc[indices].sort_values(['human_annotation_available','image_key'],ascending=[False,True])
    seen={};keep=[];aliases={}
    for r in order[['image_key','member_sha256','rgb_pixel_sha256']].itertuples():
        keys=[('sha',r.member_sha256),('pixel',r.rgb_pixel_sha256)]
        prior=next((seen[k] for k in keys if k in seen),None)
        if prior is None:
            keep.append(r.Index)
            for key in keys:seen[key]=r.Index
        else:aliases[r.Index]=frame.at[prior,'image_key']
    return sorted(keep),aliases


def allocate(source,human_test_keys,weather_indices):
    f=source.copy().reset_index(drop=True)
    for key in ['split','split_group_id','training_label_eligible','evaluation_label_eligible','sample_weight']:
        f['source_'+key]=f[key]
    f['split_group_id'],evidence=complete_groups(f)
    uncertain=f.kind.eq('figlib') & ~f.human_annotation_available & f.uncertain_prediction
    human=f.human_annotation_available & f.source_training_label_eligible & f.human_label.isin([0,1])
    pseudo=f.kind.eq('figlib') & ~f.human_annotation_available & f.source_training_label_eligible
    test_human=f.image_key.isin(human_test_keys)
    if not f.loc[test_human,'human_annotation_available'].all() or int(test_human.sum())!=len(human_test_keys):raise ValueError('Human test identity missing')
    if (uncertain & pseudo).any():raise ValueError('Requested pools overlap by image')
    f['requested_role']=np.select([test_human,pseudo,uncertain,human],['test_human','test_pseudo','train_uncertain','train_human'],default='not_requested')
    test_seed=np.flatnonzero(test_human|pseudo);test_ids,test_duplicates=canonical(f,test_seed)
    # Reserve complete groups for all requested test observations, including duplicate aliases.
    test_groups=set(f.loc[test_seed,'split_group_id'])
    test_atoms=set(np.asarray(weather_indices)[test_ids].ravel())-{-1}
    overlaps=np.isin(weather_indices,np.array(sorted(test_atoms),dtype=np.int64)).any(axis=1)
    weather_groups=set(f.loc[overlaps,'split_group_id'])-test_groups
    candidates=uncertain|human
    f['allocation_reason']='not_requested'
    f.loc[candidates,'allocation_reason']='train_candidate'
    event_conflict=candidates&f.split_group_id.isin(test_groups)
    weather_conflict=candidates&~event_conflict&f.split_group_id.isin(weather_groups)
    f.loc[event_conflict,'allocation_reason']='test_event_or_duplicate_component_reserved'
    f.loc[weather_conflict,'allocation_reason']='test_weather_context_reserved'
    train_ids,train_duplicates=canonical(f,np.flatnonzero(candidates&~event_conflict&~weather_conflict))
    for i in train_duplicates:f.at[i,'allocation_reason']='training_duplicate_suppressed'
    f['duplicate_of_image_key']=None
    for i,key in {**test_duplicates,**train_duplicates}.items():f.at[i,'duplicate_of_image_key']=key
    f['split']='unused';f.loc[candidates,'split']='excluded'
    f.loc[train_ids,'split']='train';f.loc[test_ids,'split']='test'
    f.loc[train_ids,'allocation_reason']='included_uncertainty_weighted'  # low confidence never excludes a candidate
    f.loc[f.index.isin(train_ids)&f.human_annotation_available,'allocation_reason']='included_human_training'
    f.loc[test_ids,'allocation_reason']='included_combined_test'
    for i in test_duplicates:f.at[i,'allocation_reason']='test_duplicate_suppressed'
    train_groups=set(f.loc[train_ids,'split_group_id'])
    f['context_partition']=np.select([f.split_group_id.isin(test_groups),f.split_group_id.isin(train_groups)],['test','train'],default='unused')
    f['training_label_eligible']=f.split.eq('train');f['evaluation_label_eligible']=f.split.eq('test')
    f['target_probability']=np.where(f.human_annotation_available,f.human_label,f.smoke_probability).astype('float32')
    weight=soft_weights(f.smoke_probability,f.human_annotation_available,~f.within_training_feature_support,f.temporal_isolated_flip,f.scientific_hold)
    f['sample_weight']=np.where(f.split.eq('train'),weight,0.).astype('float32')
    f['supervision_kind']=np.where(f.human_annotation_available,'human_hard_binary','teacher_soft_binary')
    f['reference_provenance']=np.where(f.human_annotation_available,'human_reference','pseudo_reference')
    f['weak_scientific_hold_override']=f.split.eq('train')&~f.human_annotation_available&f.scientific_hold
    f['allocation_policy']=POLICY
    return f,evidence,{'uncertain_training_requested':int(uncertain.sum()),'human_training_requested':int(human.sum()),
        'pseudo_test_requested':int(pseudo.sum()),'human_test_requested':int(test_human.sum()),'test_before_deduplication':len(test_seed),
        'test_duplicate_exclusions':len(test_duplicates),'event_conflict_exclusions':int(event_conflict.sum()),
        'weather_context_exclusions':int(weather_conflict.sum()),'training_duplicate_exclusions':len(train_duplicates),
        'excluded_for_low_confidence':0}


def causal_context(frame):
    cols=['sample_id','kind','sequence_id','interval_id','camera_id','capture_epoch_s']
    ti,tm,ages=temporal_windows(frame[cols],4,60,30)
    safe=np.maximum(ti,0);owner=frame.context_partition.to_numpy();groups=frame.split_group_id.to_numpy();hold=frame.timing_hold.to_numpy()
    invalid=(ti>=0)&((owner[safe]!=owner[:,None])|(groups[safe]!=groups[:,None])|hold[safe]|hold[:,None])
    ti[invalid]=-1;tm[invalid]=False;ages[invalid]=np.nan
    # A decoded anchor is valid visual input even when its temporal clock is unresolved.
    ti[:,-1]=np.arange(len(frame));tm[:,-1]=True;ages[:,-1]=0
    return ti,tm,ages


def summary_stats(frame):
    out={}
    for split in ['train','test']:
        r=frame[frame.split.eq(split)];classes={str(k):int(v) for k,v in r.label.value_counts().items()}
        out[split]={'samples':len(r),'classes':classes,'human':int(r.human_annotation_available.sum()),'model_generated':int((~r.human_annotation_available).sum()),
            'components':int(r.split_group_id.nunique()),'cameras':int(r.camera_id.nunique()),'scientific_hold_flags':int(r.scientific_hold.sum()),
            'weight_min':float(r.sample_weight.min()),'weight_max':float(r.sample_weight.max()),'weight_sum':float(r.sample_weight.sum()),
            'soft_positive_mass':float((r.target_probability*r.sample_weight).sum()),
            'by_provenance':{str(p):{'samples':len(g),'classes':{str(k):int(v) for k,v in g.label.value_counts().items()}} for p,g in r.groupby('reference_provenance')}}
    return out


def validate(frame,source,arrays,atoms,subsets):
    for col in ['image_key','member_sha256','rgb_pixel_sha256','smoke_probability','binary_prediction','human_label','label','label_source']:
        a=frame[col].fillna('').to_numpy();b=source[col].fillna('').to_numpy()
        if not np.array_equal(a,b):raise ValueError('Preserved source changed: '+col)
    train=frame.split.eq('train').to_numpy();test=frame.split.eq('test').to_numpy()
    if not train.any() or not test.any():raise ValueError('Empty requested partition')
    for col in ['split_group_id','member_sha256','rgb_pixel_sha256']:
        if set(frame.loc[train,col])&set(frame.loc[test,col]):raise ValueError('Train/test leakage: '+col)
    if not (frame.loc[train,'sample_weight']>0).all():raise ValueError('Uncertain target silently zeroed')
    if not frame.loc[test,'sample_weight'].eq(0).all():raise ValueError('Test examples have training weights')
    if not frame.target_probability.between(0,1).all():raise ValueError('Nonbinary probability target')
    for name,mask in [('weather','weather_mask'),('geographic','geographic_mask')]:
        if not np.array_equal(np.isfinite(arrays[name]),arrays[mask]):raise ValueError('Feature masks inconsistent')
    wi=arrays['weather_atom_indices'];ta=set(wi[train].ravel())-{-1};te=set(wi[test].ravel())-{-1}
    if ta&te:raise ValueError('Shared train/test weather observations')
    valid=wi>=0;safe=np.maximum(wi,0);epochs=frame.capture_epoch_s.to_numpy()
    hours=epochs[:,None]//3600*3600-3600*np.arange(23,-1,-1)[None,:]
    if not np.all(atoms.epoch_s.to_numpy()[safe][valid]==hours[valid]):raise ValueError('Weather UTC alignment changed')
    lat=np.asarray(frame.grid_latitude,float);lon=np.asarray(frame.grid_longitude,float)
    if not np.allclose(atoms.grid_latitude.to_numpy()[safe][valid],np.broadcast_to(lat[:,None],wi.shape)[valid]) or not np.allclose(atoms.grid_longitude.to_numpy()[safe][valid],np.broadcast_to(lon[:,None],wi.shape)[valid]):raise ValueError('Weather spatial mapping changed')
    ti=arrays['temporal_indices'];mask=ti>=0;safe_t=np.maximum(ti,0)
    if not np.array_equal(mask,arrays['temporal_mask']):raise ValueError('Temporal mask mismatch')
    if np.any(mask&(epochs[safe_t]>epochs[:,None])):raise ValueError('Future temporal image')
    if not np.array_equal(ti[:,-1],np.arange(len(frame))):raise ValueError('Decoded anchor missing')
    owner=frame.context_partition.to_numpy();group=frame.split_group_id.to_numpy()
    if np.any(mask&((owner[safe_t]!=owner[:,None])|(group[safe_t]!=group[:,None]))):raise ValueError('Cross-partition temporal context')
    if not np.allclose(arrays['temporal_ages_s'][mask],(epochs[safe_t]-epochs[:,None])[mask]):raise ValueError('Temporal ages inconsistent')
    # Inspect every actual image input, not just labelled anchors.
    used={}
    for name,index in [('train',train),('test',test)]:
        ids=np.unique(ti[index][ti[index]>=0]);used[name]=set(frame.iloc[ids].rgb_pixel_sha256)
    if used['train']&used['test']:raise ValueError('Duplicate temporal input leakage')
    train_ids=np.flatnonzero(train).tolist();test_ids=np.flatnonzero(test).tolist()
    for mode,cohorts in subsets.items():
        if set(cohorts['two_split'])!={'train','test'} or cohorts['two_split']['train']!=train_ids or cohorts['two_split']['test']!=test_ids:raise ValueError('Inconsistent ablation cohort or validation split')
    return {'status':'PASSED','source_probabilities_labels_hashes_unchanged':True,'two_partitions_only':True,
            'event_duplicate_context_weather_separation':True,'past_only_temporal_windows_and_UTC_weather':True,
            'all_training_weights_positive':True,'test_training_weights_zero':True,'same_cohort_all_four_modes':True}


def construct(parent,parent_metadata,human_parent,output,metadata):
    parent=Path(parent);pm=Path(parent_metadata);hp=Path(human_parent);out=Path(output);meta=Path(metadata)
    verify_artifact(parent);out.mkdir(parents=True,exist_ok=True);meta.mkdir(parents=True,exist_ok=True)
    binding={'policy':POLICY,'source_dataset_checksums_sha256':sha256(parent/'checksums.json'),'human_parent_checksums_sha256':sha256(hp/'checksums.json'),
             'implementation_sha256':sha256(Path(__file__)),'test_precedence':True,'no_confidence_exclusions':True}
    save(meta/'binding.json',binding)
    if (out/'checksums.json').exists():verify_artifact(out);return json.loads((out/'summary.json').read_text())
    source=pd.read_parquet(parent/'samples.parquet');base=pd.read_parquet(hp/'samples.parquet');old=json.loads((hp/'subsets.json').read_text())
    keys=set(base.iloc[old['image']['common']['validation']+old['image']['common']['test']].image_key)
    arrays={n:np.load(parent/(n+'.npy'),allow_pickle=False) for n in ['weather','weather_mask','weather_atom_indices','geographic','geographic_mask','labels']}
    frame,groups,reconciliation=allocate(source,keys,arrays['weather_atom_indices'])
    expected={'uncertain_training_requested':23742,'human_training_requested':965,'pseudo_test_requested':7261,'human_test_requested':667,'test_before_deduplication':7928}
    if any(reconciliation[k]!=v for k,v in expected.items()):raise ValueError('Requested frozen pool counts changed')
    ti,tm,ages=causal_context(frame);arrays.update(temporal_indices=ti,temporal_mask=tm,temporal_ages_s=ages,
        target_probabilities=frame.target_probability.to_numpy('float32'),sample_weights=frame.sample_weight.to_numpy('float32'))
    arrays['labels']=frame.label.to_numpy('int64')
    frame['temporal_context_count']=tm.sum(axis=1);frame['weather_valid_fraction']=arrays['weather_mask'].mean(axis=(1,2));frame['geographic_valid_fraction']=arrays['geographic_mask'].mean(axis=1)
    frame['modality_mask_policy']='anchor_valid; unavailable context/weather/geography explicitly masked; never fabricate measurements'
    indices={s:frame[frame.split.eq(s)].sample_id.tolist() for s in ['train','test']}
    subsets={m:{'two_split':indices} for m in APPROVED_MODES}
    atoms=pd.read_parquet(pm/'weather_atoms.parquet');validation=validate(frame,source,arrays,atoms,subsets)
    geo_sources=json.loads((pm/'geographic_sources.json').read_text());geo_keys={(r['site_id'],int(r['nlcd_year'])):r for r in geo_sources}
    for row in frame.loc[frame.split.isin(['train','test']),['site_id','nlcd_year','latitude','longitude']].drop_duplicates().itertuples():
        if pd.isna(row.site_id):continue
        r=geo_keys[(row.site_id,int(row.nlcd_year))]
        if not np.allclose([r['latitude'],r['longitude']],[row.latitude,row.longitude]):raise ValueError('Static feature coordinate mismatch')
    normalization=fit_scalers(frame,arrays['weather'],arrays['weather_mask'],arrays['weather_atom_indices'],arrays['geographic'],arrays['geographic_mask'])
    for name,value in arrays.items():write_array(out/(name+'.npy'),value)
    write_parquet(out/'samples.parquet',frame);save(out/'subsets.json',subsets);save(out/'normalization.json',normalization)
    schema=json.loads((parent/'feature_schema.json').read_text());schema['supervision']={'human':'hard binary target, weight 1','uncertain':'preserved smoke probability, positive confidence/reason weighted loss','class_count':2,'validation_partition':False};save(out/'feature_schema.json',schema)
    immutable(out/'onsets.json',(parent/'onsets.json').read_bytes())
    write_parquet(meta/'training_manifest.parquet',frame[frame.split.eq('train')]);write_parquet(meta/'combined_test_manifest.parquet',frame[frame.split.eq('test')])
    write_parquet(meta/'allocation_decisions.parquet',frame[['image_key','requested_role','split','split_group_id','source_split_group_id','allocation_reason','duplicate_of_image_key','weak_scientific_hold_override']])
    for name in ['weather_atoms.parquet','geographic_sources.json','weather_sources.json']:immutable(meta/name,(pm/name).read_bytes())
    save(meta/'groups.json',groups);save(meta/'validation.json',validation);save(meta/'requested_pool_reconciliation.json',reconciliation)
    stats=summary_stats(frame);coverage={}
    for split in ['train','test']:
        r=frame[frame.split.eq(split)];coverage[split]={'four_actual_frames':int(r.temporal_context_count.eq(4).sum()),'anchor_only':int(r.temporal_context_count.eq(1).sum()),
            'complete_weather_values':int((r.weather_valid_fraction==1).sum()),'any_weather_values':int((r.weather_valid_fraction>0).sum()),
            'complete_geographic_values':int((r.geographic_valid_fraction==1).sum()),'any_geographic_values':int((r.geographic_valid_fraction>0).sum()),
            'unresolved_locations':int(r.location_status.eq('unresolved_camera_location').sum()),'timing_hold':int(r.timing_hold.sum()),'historically_verified_locations':int(r.historical_coordinates_verified.sum())}
    summary={'status':'COMPLETE','policy':POLICY,'partitions':stats,'reconciliation':reconciliation,'coverage':coverage,'validation':validation,
        'exclusion_reasons':frame[frame.requested_role.str.startswith('train')&~frame.split.eq('train')].allocation_reason.value_counts().to_dict(),
        'all_four_eligibility':{m:{s:len(indices[s]) for s in indices} for m in APPROVED_MODES},'no_validation_set':True,
        'weak_scientific_hold_training_rows':int(frame.weak_scientific_hold_override.sum()),'training_or_model_weight_updates_performed':False}
    save(out/'summary.json',summary);save(meta/'summary.json',summary)
    save(out/'checksums.json',{p.name:sha256(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='checksums.json'})
    print(json.dumps(summary,indent=2),flush=True);return summary
