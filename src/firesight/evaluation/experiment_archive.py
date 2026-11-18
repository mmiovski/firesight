"""Read-only verification and prediction-based reproduction of completed experiments."""
from pathlib import Path
import hashlib,json,math
import numpy as np
import pandas as pd
from .combined_test import metrics
from firesight.data.model_dataset import verify_artifact

MODES=('image','image_lora','temporal_lora','full_lora_gate')


def sha256(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as file:
        for block in iter(lambda:file.read(4*1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def verify_inventory(root,inventory):
    root=Path(root);seen=set();total=0
    for entry in inventory['files']:
        relative=Path(entry['relative_path'])
        if relative.is_absolute() or '..' in relative.parts or relative.as_posix() in seen:raise ValueError('Unsafe/duplicate inventory path')
        seen.add(relative.as_posix());path=root/relative
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=entry['bytes'] or sha256(path)!=entry['sha256']:
            raise ValueError('Archive checksum mismatch: '+str(relative))
        total+=entry['bytes']
    return {'status':'PASSED','files':len(seen),'bytes':total,'all_sha256_verified':True}


def assert_equivalent(actual,expected,trail='root'):
    if isinstance(expected,dict):
        if not isinstance(actual,dict) or set(actual)!=set(expected):raise ValueError('Result schema mismatch: '+trail)
        for key in expected:assert_equivalent(actual[key],expected[key],trail+'.'+str(key))
    elif isinstance(expected,list):
        if not isinstance(actual,list) or len(actual)!=len(expected):raise ValueError('Result length mismatch: '+trail)
        for i,(a,b) in enumerate(zip(actual,expected)):assert_equivalent(a,b,trail+f'[{i}]')
    elif isinstance(expected,float):
        if not isinstance(actual,(float,int)) or not math.isfinite(actual) or not math.isclose(actual,expected,rel_tol=1e-10,abs_tol=1e-12):
            raise ValueError('Numerical result mismatch: '+trail)
    elif actual!=expected:raise ValueError('Result mismatch: '+trail)


def validate_history(history,result):
    if result['status']!='COMPLETE' or result['fixed_epochs']!=20 or len(history)!=20 or [r['epoch'] for r in history]!=list(range(1,21)):
        raise ValueError('Incomplete fixed training schedule')
    for row in history:
        if not math.isfinite(row['training_loss']) or row['training_loss']<0 or not math.isfinite(row['seconds']) or row['seconds']<=0:
            raise ValueError('Invalid epoch measurement')
    if result['optimizer_steps']!=20*math.ceil(result['training_samples']/result['binding']['config']['batch_size']):raise ValueError('Unexpected optimizer step count')
    if result.get('no_validation_or_test_selection') is not True or result.get('frozen_representations_unchanged') is not True:
        raise ValueError('Missing fixed-schedule/frozen policy evidence')
    return {'epochs':20,'epoch_seconds':sum(r['seconds'] for r in history),'first_loss':history[0]['training_loss'],'final_loss':history[-1]['training_loss']}


def reproduce_evaluation(dataset_root,run_root):
    dataset_root=Path(dataset_root);run_root=Path(run_root);integrity=verify_artifact(dataset_root)
    frame=pd.read_parquet(dataset_root/'samples.parquet');test=frame[frame.split.eq('test')].copy();report={'dataset_integrity':integrity,'models':{}}
    if test.image_key.duplicated().any():raise ValueError('Duplicate combined test observations')
    for mode in MODES:
        directory=run_root/mode;prediction=pd.read_parquet(directory/'test_predictions.parquet')
        if set(prediction.columns)!={'image_key','student_probability'} or prediction.image_key.duplicated().any() or set(prediction.image_key)!=set(test.image_key):
            raise ValueError('Predictions do not exactly match combined test: '+mode)
        binding=json.loads((directory/'test_predictions.binding.json').read_text())
        if binding['checkpoint_kind']!='fixed_schedule_final' or binding['mode']!=mode or binding['epochs_completed']!=20 or binding['decision_threshold']!=.5 or binding['no_test_selection'] is not True:
            raise ValueError('Wrong evaluation policy: '+mode)
        if binding['dataset_sha256']!=sha256(dataset_root/'checksums.json') or binding['prediction_sha256']!=sha256(directory/'test_predictions.parquet'):
            raise ValueError('Evaluation provenance mismatch: '+mode)
        original=directory/'final.pt'
        if original.is_file():
            if binding['checkpoint_sha256']!=sha256(original):raise ValueError('Original producer checkpoint changed: '+mode)
        else:
            # A public package deliberately omits optimizer-bearing restart files.
            # Require the audited original-to-compact link AND the actual compact bytes.
            audit=json.loads((run_root.parent/'provenance/checkpoint_audit.json').read_text())
            if audit.get('format')!='firesight-dinov2-large-inference-v1':raise ValueError('Unrecognized compact provenance')
            evidence=audit['models'][mode];compact=run_root.parent/'models'/(mode+'.pt')
            if evidence['original_checkpoint_sha256']!=binding['checkpoint_sha256'] or sha256(compact)!=evidence['compact_checkpoint_sha256']:
                raise ValueError('Public compact checkpoint provenance mismatch: '+mode)
        joined=test.merge(prediction,on='image_key',how='left',validate='one_to_one');recomputed=metrics(joined,joined.student_probability.to_numpy())
        recomputed['dataset_checksums_sha256']=sha256(dataset_root/'checksums.json');recomputed['prediction_file_sha256']=sha256(directory/'test_predictions.parquet')
        archived=json.loads((directory/'combined_test_metrics.json').read_text());assert_equivalent(recomputed,archived,mode)
        result=json.loads((directory/'result.json').read_text());history=json.loads((directory/'training_history.json').read_text())
        if result['binding']['mode']!=mode or result['binding']['dataset_sha256']!=sha256(dataset_root/'checksums.json'):raise ValueError('Training dataset/mode mismatch')
        report['models'][mode]={'status':'ALL_ARCHIVED_METRICS_REPRODUCED','test_observations':len(test),'human_references':int(test.human_annotation_available.sum()),'pseudo_references':int((~test.human_annotation_available).sum()),'history':validate_history(history,result)}
    report['status']='PASSED';return report
