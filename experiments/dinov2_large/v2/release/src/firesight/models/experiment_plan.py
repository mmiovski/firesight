"""Pure metadata planning. No Torch import, model loading, or job submission."""
from pathlib import Path
import json,math
from firesight.data.offline_review import sha256

MODES=('image','image_lora','temporal_lora','full_lora_gate')
PARENTS={'temporal_lora':'image_lora','full_lora_gate':'temporal_lora'}
STAGE_POLICY='frozen_staged_v1'
FROZEN={'image':['vision'],'image_lora':[],'temporal_lora':['vision'],'full_lora_gate':['vision','temporal']}
TRAINABLE={'image':['head'],'image_lora':['backbone_lora','head'],'temporal_lora':['time_gru','head'],
           'full_lora_gate':['weather_gru','geo_encoder','fusion_gate','head']}


def validate_configuration(config):
    if config.get('schedule_type')!='fixed_no_validation' or config.get('mode') not in MODES:raise ValueError('Only four fixed-schedule experiments are supported')
    if config.get('validation_phase') is not False or config.get('early_stopping') is not False or 'early_stopping_patience' in config:raise ValueError('Validation/early stopping is forbidden')
    if config.get('checkpoint_selection')!='final_fixed_epoch' or config.get('decision_threshold')!=.5:raise ValueError('Final epoch and fixed 0.5 threshold are mandatory')
    if int(config['epochs'])<1 or config['cohort']!='two_split':raise ValueError('Invalid schedule/cohort')
    mode=config['mode']
    if config.get('stage_policy')!=STAGE_POLICY or config.get('frozen_representations')!=FROZEN[mode] or config.get('trainable_parts')!=TRAINABLE[mode]:
        raise ValueError('Exact frozen-stage contract required')
    if config.get('use_frozen_cache')!=(mode!='image_lora'):raise ValueError('Only immutable representations can be cached')
    parent=config.get('initialize_from')
    if config['mode'] in PARENTS:
        if not parent or parent.get('mode')!=PARENTS[config['mode']] or parent.get('epochs')!=config['epochs']:raise ValueError('Required staged checkpoint dependency missing')
        if parent.get('jointly_finetune_transferred') is not False:raise ValueError('Inherited representations must remain frozen')
    elif parent:raise ValueError('Image baselines initialize independently from official pretrained weights')
    if 'controlled_supervision' in config:
        from .supervision_control import validate_control
        validate_control(config)
    return True


def describe(config):
    validate_configuration(config)
    return {'mode':config['mode'],'schedule_type':'fixed_no_validation','epochs':config['epochs'],'dataset_root':config['dataset_root'],
            'initialize_from':config.get('initialize_from'),'checkpoint_selection':'final_fixed_epoch','decision_threshold':.5,
            'stage_policy':STAGE_POLICY,'frozen_representations':FROZEN[config['mode']],'trainable_parts':TRAINABLE[config['mode']],
            'use_frozen_cache':config['use_frozen_cache'],'validation_dataset':None,'training_executed':False,'authorization_required_before_execution':True}


def resources(summary,measurements,epochs=20,cache_counts=None):
    """Planning only. Cached-stage speeds are explicit assumptions, not benchmarks."""
    n=summary['partitions']['train']['samples'];test=summary['partitions']['test']['samples']
    if cache_counts is None:raise ValueError('Exact anchor/context counts required for frozen-stage planning')
    required={'train_anchors','test_anchors','train_context_images','test_context_images'}
    if set(cache_counts)!=required or cache_counts['train_anchors']!=n or cache_counts['test_anchors']!=test:raise ValueError('Cache inventory mismatch')
    for m in measurements.values():
        if not math.isfinite(float(m['samples_per_second'])) or m['samples_per_second']<=0:raise ValueError('Invalid historical throughput')
    vision_rate=float(measurements['image']['samples_per_second'])
    # Conservative native file hashing + decode/read allowance; must be measured later.
    native_io_seconds_per_image=.05
    cache_rates={'image':1000.,'temporal_lora':500.,'full_lora_gate':500.}
    unique_contexts=cache_counts['train_context_images']+cache_counts['test_context_images']
    rows=[]
    for mode in MODES:
        m=measurements[mode];native_reads=0;frozen_compute=0.;cached_training=0.
        if mode=='image_lora':training=epochs*n/float(m['samples_per_second']);test_seconds=test/float(m['samples_per_second'])
        else:
            cached_training=epochs*n/cache_rates[mode];training=cached_training;test_seconds=test/cache_rates[mode]
            if mode=='image':native_reads=n+test;frozen_compute=native_reads/vision_rate
            elif mode=='temporal_lora':native_reads=unique_contexts;frozen_compute=native_reads/(vision_rate/1.25)
            else:frozen_compute=(n+test)/500. # One frozen temporal-cache pass; LoRA vision cache reused.
        io_seconds=native_reads*native_io_seconds_per_image
        seconds=training+test_seconds+frozen_compute+io_seconds+600
        rows.append({'mode':mode,'epochs':epochs,'train_samples':n,'test_samples_once':test,
            'historical_joint_samples_per_second':float(m['samples_per_second']),'historical_device':m['device'],
            'cached_training_samples_per_second_assumption':cache_rates.get(mode),'native_images_read_once':native_reads,
            'cache_build_compute_seconds':frozen_compute,'native_read_hash_decode_seconds_assumption':io_seconds,
            'cached_training_seconds_assumption':cached_training,'point_GPU_hours':seconds/3600,
            'planning_GPU_hours':[seconds*1.5/3600,seconds*3/3600],
            'reservation_minutes':math.ceil(seconds*3/900)*15,'new_model_execution_performed':False})
    # Official vision features for stage 1; adapted features shared by stages 3/4;
    # stage 4 additionally caches frozen temporal state. FP32 plus int64 row keys.
    feature_bytes=(n+test+unique_contexts)*1024*4+(n+test)*128*4
    row_key_bytes=(n+test+unique_contexts+n+test)*8
    return {'stage_policy':STAGE_POLICY,'cache_counts':cache_counts,'modes':rows,
        'total_point_GPU_hours':sum(x['point_GPU_hours'] for x in rows),
        'total_reserved_GPU_hours':sum(x['reservation_minutes']/60 for x in rows),
        'separate_final_evaluation_reservation_GPU_hours':2,
        'total_reservation_including_evaluation_GPU_hours':sum(x['reservation_minutes']/60 for x in rows)+2,
        'frozen_feature_payload_bytes':feature_bytes,'row_index_bytes':row_key_bytes,
        'assumptions':'No new model benchmark. Stage 2 uses historical A100 joint-LoRA throughput; frozen DINO uses historical stage-1 rate with 25% overhead for adapted vision. Cached head/temporal/full rates of 1000/500/500 rows/s and 50ms native I/O+hash+decode per unique image are unmeasured planning assumptions. Includes one cache per partition, reused adapted vision for stage 4, 600s setup per stage, one final test pass, and 1.5–3x allowances (not confidence intervals). Separate evaluation reservation adds conservative headroom; queue time excluded.'}
