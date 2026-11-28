import copy
import pandas as pd
import pytest
from firesight.evaluation.large_v2_results import canonical_configuration, join_predictions, paired_changes


def config(arm):
    root='/runs/'+arm
    return {'epochs':20,'feature_cache_root':root+'/representation_cache',
            'initialize_from':{'mode':'image_lora','path':root+'/image_lora/final.pt'},
            'controlled_supervision':{'arm':arm,'arm_root':root,'pseudo_multiplier':1 if arm=='A' else .5,'normalization':'fixed'}}


def test_identical_design_and_wrong_parent_or_schedule():
    a=config('A');b=config('B')
    assert canonical_configuration(a)==canonical_configuration(b)
    assert a['controlled_supervision']['arm']=='A'
    b['epochs']=19
    assert canonical_configuration(a)!=canonical_configuration(b)
    b=config('B');b['initialize_from']['path']='/runs/A/image_lora/final.pt'
    with pytest.raises(ValueError):canonical_configuration(b)


def test_complete_identity_probability_and_pairing():
    t=pd.DataFrame({'image_key':['a','b','c','d'],'label':[1,1,0,0]})
    p=pd.DataFrame({'image_key':['d','c','b','a'],'student_probability':[.1,.5,.2,.9]})
    joined=join_predictions(t,p)
    assert joined.student_probability.tolist()==[.9,.2,.5,.1]
    for bad in [p.iloc[:3],pd.concat([p,p.iloc[:1]]),p.assign(student_probability=[.1,float('nan'),.2,.9]),p.assign(student_probability=[.1,2,.2,.9])]:
        with pytest.raises(ValueError):join_predictions(t,bad)
    joined['a']=[.2,.9,.8,.1];joined['b']=[.8,.2,.1,.8]
    assert paired_changes(joined,'a','b')=={'smoke_corrected':1,'smoke_regressed':1,'absence_corrected':1,'absence_regressed':1,'unchanged_decisions':0,'n':4}


def test_entropy_floor_accounts_for_soft_labels_and_ignores_test():
    import numpy as np
    from firesight.evaluation.large_v2_results import supervision_entropy
    f=pd.DataFrame({'split':['train','train','test'],'target_probability':[1.,.5,float('nan')],
                    'sample_weight':[1.,1.,999.],'human_annotation_available':[True,False,True],'label':[1,0,0]})
    a=supervision_entropy(f,'A');b=supervision_entropy(f,'B')
    assert sum(r['n'] for r in a)==2
    assert sum(r['weight_sum'] for r in b)==pytest.approx(2)
    assert sum(r['soft_target_entropy_sum'] for r in a)==pytest.approx(np.log(2))
    assert sum(r['soft_target_entropy_sum'] for r in b)==pytest.approx(2*np.log(2)/3)
    assert next(r for r in b if r['human'])['soft_target_entropy_sum']==0


def test_public_copy_conflicts_do_not_overwrite(tmp_path):
    import importlib.util
    from pathlib import Path
    p=Path(__file__).resolve().parents[1]/'scripts/package_large_v2_results.py'
    spec=importlib.util.spec_from_file_location('package_v2',p);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    source=tmp_path/'source';dest=tmp_path/'out/file';source.write_bytes(b'original')
    module.copy_exact(source,dest);module.copy_exact(source,dest)
    source.write_bytes(b'changed')
    with pytest.raises(FileExistsError):module.copy_exact(source,dest)
    assert dest.read_bytes()==b'original'
    result=module.checksums(dest.parent)
    assert result['all_sha256_verified'] and result['files']==1


def test_teacher_fit_and_development_exposure_are_distinct():
    from firesight.evaluation.large_v2_results import teacher_exposure
    f=pd.DataFrame({'image_key':['fit','neighbor','pseudo_test','human_test','human_dev'],
                    'split':['train','excluded','test','test','test'],
                    'split_group_id':['train','pseudo_held','pseudo_held','human_held','dev_held'],
                    'human_annotation_available':[True,True,False,True,True]})
    b={'teacher_train_image_keys':['fit','neighbor'],'validation_image_keys':['human_dev'],
       'test_image_keys':['human_test'],'test_used_for_selection':False}
    r=teacher_exposure(f,b)['partitions']
    assert r['teacher_train_image_keys']['current_human_test_exact_image_overlap']==0
    assert r['teacher_train_image_keys']['current_human_test_component_overlap']==[]
    assert r['teacher_train_image_keys']['current_all_test_component_member_overlap_n']==1
    assert r['validation_image_keys']['current_human_test_exact_image_overlap']==1
