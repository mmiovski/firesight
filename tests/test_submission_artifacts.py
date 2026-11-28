"""Checks for the curated public study, without images or model execution."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from firesight.data.offline_review import sha256
from firesight.data.model_dataset import verify_artifact
from firesight.evaluation.experiment_archive import verify_inventory, reproduce_evaluation
from firesight.models.experiment_plan import MODES, validate_configuration
from firesight.models.supervision_control import DATASET_SHA

ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/'experiments/dinov2_large'


def test_curated_payloads_and_compact_checkpoint_bindings():
    for name in ['v1','v2','diagnostics_v1']:
        package=STUDY/name
        result=verify_inventory(package,json.loads((package/'CHECKSUMS.json').read_text()))
        assert result['all_sha256_verified']
    families=[(STUDY/'v1/models',STUDY/'v1/provenance/checkpoint_audit.json')]
    families += [(STUDY/'v2/compact'/arm/'models',STUDY/'v2/compact'/arm/'checkpoint_audit.json') for arm in ['arm_a_control','arm_b_weak_half']]
    count=0
    for models,audit_path in families:
        audit=json.loads(audit_path.read_text())
        assert set(audit['models'])==set(MODES)
        for mode,evidence in audit['models'].items():
            checkpoint=models/(mode+'.pt')
            assert checkpoint.stat().st_size==evidence['compact_checkpoint_bytes']
            assert sha256(checkpoint)==evidence['compact_checkpoint_sha256']
            count+=1
    assert count==12


def test_shared_dataset_counts_splits_masks_and_configuration_identity():
    dataset=STUDY/'v1/data/v4_two_split'
    assert sha256(dataset/'checksums.json')==DATASET_SHA
    assert verify_artifact(dataset)['samples']==42416
    frame=pd.read_parquet(dataset/'samples.parquet')
    train=frame[frame.split.eq('train')];test=frame[frame.split.eq('test')]
    assert (len(train),len(test))==(15945,7928)
    assert (int(train.human_annotation_available.sum()),int(test.human_annotation_available.sum()))==(762,667)
    assert train.label.value_counts().to_dict()=={0:14962,1:983}
    assert test.label.value_counts().to_dict()=={0:7006,1:922}
    assert not set(train.split_group_id)&set(test.split_group_id)
    for key in ['image_key','member_sha256','rgb_pixel_sha256']:
        assert not set(train[key].dropna())&set(test[key].dropna())
    assert not frame.split.eq('validation').any()
    subsets=json.loads((dataset/'subsets.json').read_text())
    for mode in MODES:
        assert subsets[mode]['two_split']['train']==train.index.tolist()
        assert subsets[mode]['two_split']['test']==test.index.tolist()
    weights=np.load(dataset/'sample_weights.npy',allow_pickle=False)
    assert (weights[train.index]>0).all() and (weights[test.index]==0).all()
    spec=STUDY/'v1/dependencies/model_sources.json'
    for family in ['two_split','large_v2/arm_a_control','large_v2/arm_b_weak_half']:
        for mode in MODES:
            config=yaml.safe_load((ROOT/'configs/ablations'/family/(mode+'.yaml')).read_text())
            assert validate_configuration(config)
            if family=='two_split':result=STUDY/'v1/results'/mode/'result.json'
            else:result=STUDY/'v2/run'/family.split('/')[-1]/mode/'result.json'
            binding=json.loads(result.read_text())['binding']
            assert config==binding['config']
            assert binding['model_spec_sha256']==sha256(spec)
            assert binding['dataset_sha256']==DATASET_SHA
    reference=json.loads((STUDY/'v2/dataset_reference.json').read_text())
    assert (STUDY/'v2'/reference['dataset_directory']).resolve()==dataset.resolve()
    assert reference['checksums_sha256']==DATASET_SHA


def test_v1_metric_replay_matches_original_reference_artifacts():
    result=reproduce_evaluation(STUDY/'v1/data/v4_two_split',STUDY/'v1/results')
    assert result['status']=='PASSED'
    assert all(r['human_references']==667 and r['pseudo_references']==7261 for r in result['models'].values())
