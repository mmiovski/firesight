"""Construct expanded training data; preserve human-only evaluation and v1 artifacts."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from .human_review_import import save
from .offline_review import sha256
from .multimodal import align_weather,align_geographic,temporal_windows,fit_scalers,write_array,write_parquet

APPROVED_MODES=('image','image_lora','temporal_lora','full_lora_gate')


def duplicate_training_mask(frame):
    eligible=frame[frame.training_label_eligible].copy()
    eligible['human_first']=eligible.human_label.isin([0,1]).astype(int)
    eligible=eligible.sort_values(['human_first','calibrated_confidence','image_key'],ascending=[False,False,True])
    keep=eligible.drop_duplicates('rgb_pixel_sha256').index
    return frame.index.isin(keep)


def validate_expanded(frame,arrays,parent,subsets,expected_figlib=41669):
    if len(frame[frame.kind.eq('figlib')])!=expected_figlib or frame.image_key.duplicated().any():raise ValueError('Full corpus reconciliation failed')
    f=frame.set_index('image_key');h=parent.set_index('image_key')
    for key,r in h.iterrows():
        if f.at[key,'label']!=r.label or f.at[key,'split']!=r.split or f.at[key,'member_sha256']!=r.member_sha256:raise ValueError('Authoritative human annotation/split changed')
    if not set(frame.binary_prediction)<={0,1}:raise ValueError('Inference must be strictly binary')
    if not np.isfinite(frame.smoke_probability).all() or not frame.smoke_probability.between(0,1).all():raise ValueError('Invalid probabilities')
    training=frame[frame.training_label_eligible];evaluation=frame[frame.evaluation_label_eligible]
    if not evaluation.human_label.isin([0,1]).all():raise ValueError('Model prediction used as evaluation truth')
    for col in ['split_group_id','member_sha256','rgb_pixel_sha256','local_capture_day']:
        if set(training[col])&set(evaluation[col]):raise ValueError('Training/evaluation leakage '+col)
    if training.scientific_hold.any() or training.expansion_training_blocked.any():raise ValueError('Training hold ignored')
    for a,m in [('weather','weather_mask'),('geographic','geographic_mask')]:
        if not np.array_equal(np.isfinite(arrays[a]),arrays[m]):raise ValueError('Missingness-mask inconsistency')
    used={}
    for r in frame.loc[frame.training_label_eligible|frame.evaluation_label_eligible,['sample_id','split','training_label_eligible']].itertuples():
        for atom in arrays['weather_atom_indices'][r.sample_id]:
            if atom<0:continue
            used.setdefault(int(atom),set()).add('train' if r.training_label_eligible else r.split)
    if any('train' in splits and len(splits)>1 for splits in used.values()):raise ValueError('Shared held-out environmental hour')
    ti=arrays['temporal_indices'];valid=ti>=0;safe=np.maximum(ti,0)
    epochs=frame.capture_epoch_s.to_numpy();groups=frame.split_group_id.to_numpy()
    if np.any(valid & ((epochs[safe]>epochs[:,None]) | (groups[safe]!=groups[:,None]))):raise ValueError('Future/cross-component temporal image')
    for mode in APPROVED_MODES:
        for split in ['validation','test']:
            a=subsets[mode]['expanded'][split];b=subsets[mode]['human_only'][split]
            if a!=b or not frame.iloc[a].human_label.isin([0,1]).all():raise ValueError('Unpaired or predicted-label evaluation')
    return {'status':'PASSED','human_labels_and_splits_preserved':len(parent),'decoded_figlib_records':int(frame.kind.eq('figlib').sum()),
            'binary_outputs_for_all_decoded_images':True,'human_only_paired_evaluation':True,
            'group_hash_pixel_day_weather_training_leakage':False,'masks_and_temporal_order_verified':True}


def construct_expanded(predictions,parent_root,parent_meta,config,output,metadata,feature_parent=None,feature_metadata=None):
    predictions=Path(predictions);out=Path(output);meta=Path(metadata);parent_root=Path(parent_root);parent_meta=Path(parent_meta)
    out.mkdir(parents=True,exist_ok=True);meta.mkdir(parents=True,exist_ok=True)
    binding={'prediction_manifest_sha256':sha256(predictions),'parent_checksums_sha256':sha256(parent_root/'checksums.json'),'config':config,'implementation_sha256':sha256(Path(__file__))}
    if feature_parent:binding['feature_parent_checksums_sha256']=sha256(Path(feature_parent)/'checksums.json')
    save(meta/'binding.json',binding)
    if (out/'checksums.json').exists():
        checks=json.loads((out/'checksums.json').read_text())
        if any(sha256(out/name)!=value for name,value in checks.items()):raise ValueError('Completed expanded artifact changed')
        return json.loads((out/'summary.json').read_text())
    frame=pd.read_parquet(predictions).reset_index(drop=True);frame['sample_id']=np.arange(len(frame))
    original_train=frame.training_label_eligible.copy();frame['training_duplicate_canonical']=duplicate_training_mask(frame)
    frame['training_label_eligible'] &= frame.training_duplicate_canonical
    parent=pd.read_parquet(parent_root/'samples.parquet')
    data_root=Path(config['source']['acquired_data_root'])
    if feature_parent:
        if not feature_metadata:raise ValueError('Feature metadata is required with a cache')
        from .model_dataset import verify_artifact
        cache=Path(feature_parent);fm=Path(feature_metadata);verify_artifact(cache)
        previous=pd.read_parquet(cache/'samples.parquet')
        identity=['image_key','member_sha256','human_label','split_group_id','split','capture_epoch_s']
        if frame[identity].to_dict('records')!=previous[identity].to_dict('records'):raise ValueError('Feature cache row identity/split mismatch')
        read=lambda n:np.load(cache/(n+'.npy'),allow_pickle=False)
        weather,wm,wi=read('weather'),read('weather_mask'),read('weather_atom_indices')
        geo,gm=read('geographic'),read('geographic_mask');ti,tm,ages=read('temporal_indices'),read('temporal_mask'),read('temporal_ages_s')
        names=json.loads((cache/'feature_schema.json').read_text())['geographic_features']
        atom_frame=pd.read_parquet(fm/'weather_atoms.parquet');atoms=atom_frame.to_dict('records')
        weather_sources=json.loads((fm/'weather_sources.json').read_text());geo_sources=json.loads((fm/'geographic_sources.json').read_text())
        print('Reused checksum-verified aligned features; refitting training-only scalers for new eligibility',flush=True)
    else:
        weather,wm,wi,atoms,weather_sources=align_weather(frame[['sample_id','grid_latitude','grid_longitude','timing_hold','capture_epoch_s']],json.loads(Path(config['source']['weather_manifest']).read_text()),data_root)
        geo,gm,names,geo_sources=align_geographic(frame[['site_id','nlcd_year','latitude','longitude']],json.loads(Path(config['source']['geographic_manifest']).read_text()),data_root,config['geographic']['nlcd_classes'])
        ti,tm,ages=temporal_windows(frame[['sample_id','kind','sequence_id','interval_id','camera_id','capture_epoch_s']],4,60,30)
    # Multimodal contexts cannot depend on scientifically held or timing-unresolved observations.
    safe=np.maximum(ti,0);holds=(frame.scientific_hold|frame.timing_hold).to_numpy()
    invalid=(ti>=0)&holds[safe];ti[invalid]=-1;tm[invalid]=False;ages[invalid]=np.nan
    supported=frame.training_label_eligible|frame.evaluation_label_eligible
    frame['image_eligible']=supported
    frame['temporal_eligible']=supported & tm.all(axis=1) & ~frame.timing_hold
    frame['environment_eligible']=supported & wm.any(axis=1).all(axis=1)&(wi>=0).all(axis=1)&~frame.timing_hold
    frame['geo_eligible']=supported&gm[:,0]&gm[:,4]&(geo[:,8]>=.8)&(geo[:,-1]>=.8)
    frame['common_eligible']=frame.image_eligible&frame.temporal_eligible&frame.environment_eligible&frame.geo_eligible
    frame['weather_valid_fraction']=wm.mean(axis=(1,2));frame['geographic_valid_fraction']=gm.mean(axis=1)
    arrays={'weather':weather,'weather_mask':wm,'weather_atom_indices':wi,'geographic':geo,'geographic_mask':gm,'temporal_indices':ti,'temporal_mask':tm,'temporal_ages_s':ages,'labels':frame.label.to_numpy('int64')}
    scaling=fit_scalers(frame,weather,wm,wi,geo,gm)
    # A human-only comparator must fit preprocessing on human training observations only.
    comparison=frame.copy();comparison['training_label_eligible'] &= comparison.human_label.isin([0,1])
    human_scaling=fit_scalers(comparison,weather,wm,wi,geo,gm)
    parent_subsets=json.loads((parent_root/'subsets.json').read_text());fixed_eval={s:set(parent.iloc[parent_subsets['image']['common'][s]].image_key) for s in ['validation','test']}
    subsets={};stats={}
    masks={'image':frame.image_eligible,'image_lora':frame.image_eligible,'temporal_lora':frame.temporal_eligible,'full_lora_gate':frame.common_eligible}
    for mode in APPROVED_MODES:
        subsets[mode]={};stats[mode]={}
        for cohort in ['expanded','human_only','common','modality_specific']:
            subsets[mode][cohort]={};stats[mode][cohort]={}
            for split in ['train','validation','test']:
                mask=frame.common_eligible if cohort in ['expanded','human_only','common'] else masks[mode]
                select=mask & frame.split.eq(split)
                if split=='train':
                    select &= frame.training_label_eligible
                    if cohort=='human_only':select &= frame.human_label.isin([0,1])
                else:select &= frame.evaluation_label_eligible & frame.image_key.isin(fixed_eval[split])
                rr=frame[select];subsets[mode][cohort][split]=rr.sample_id.tolist()
                stats[mode][cohort][split]={'samples':len(rr),'classes':{str(k):int(v) for k,v in rr.label.value_counts().items()},
                    'human':int(rr.human_label.isin([0,1]).sum()),'model_generated':int((~rr.human_label.isin([0,1])).sum()),'components':int(rr.split_group_id.nunique())}
    validation=validate_expanded(frame,arrays,parent,subsets)
    for name,a in arrays.items():write_array(out/(name+'.npy'),a)
    write_parquet(out/'samples.parquet',frame);save(out/'normalization.json',scaling);save(out/'normalization_human_only.json',human_scaling)
    schema=json.loads((parent_root/'feature_schema.json').read_text());schema['training_target_provenance']='Human authoritative; selective binary model targets only in training';save(out/'feature_schema.json',schema)
    save(out/'subsets.json',subsets);save(out/'config.json',config);save(out/'onsets.json',json.loads((parent_root/'onsets.json').read_text()))
    if not feature_parent:atom_frame=pd.DataFrame([{**{k:v for k,v in r.items() if k!='values'},**dict(zip(schema['weather_variables'],r['values']))} for r in atoms])
    write_parquet(meta/'weather_atoms.parquet',atom_frame)
    save(meta/'weather_sources.json',weather_sources);save(meta/'geographic_sources.json',geo_sources);save(meta/'validation.json',validation)
    summary={'status':'COMPLETE','total_rows':len(frame),'figlib_inference_records':int(frame.kind.eq('figlib').sum()),'human_annotations':int(frame.human_annotation_available.sum()),
             'training_eligible_rows':int(frame.training_label_eligible.sum()),'training_eligible_figlib':int((frame.training_label_eligible&frame.kind.eq('figlib')).sum()),
             'pseudo_training_rows':int((frame.training_label_eligible&~frame.human_annotation_available).sum()),
             'training_duplicate_rows_suppressed':int((original_train&~frame.training_label_eligible).sum()),
             'common_eligible_rows':int(frame.common_eligible.sum()),'weather_atoms':len(atoms),'geographic_site_year_patches':len(geo_sources),
             'unresolved_location_rows':int(frame.location_status.eq('unresolved_camera_location').sum()),'ablations':stats,'validation':validation,
             'full_ablation_experiments_launched':False,'evaluation_prediction_ground_truth':False,'false_alarm_camera_hours_available':False,'certified_onset_delay_available':False}
    save(out/'summary.json',summary);save(meta/'summary.json',summary)
    save(out/'checksums.json',{p.name:sha256(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='checksums.json'})
    print(json.dumps({k:v for k,v in summary.items() if k!='ablations'},indent=2),flush=True)
    return summary
