import copy
from pathlib import Path
import pytest,yaml
from firesight.models.experiment_plan import validate_configuration,describe


def config(mode='image'):
 return yaml.safe_load((Path(__file__).resolve().parents[1]/'configs/ablations/two_split'/f'{mode}.yaml').read_text())


@pytest.mark.parametrize('mode',['image','image_lora','temporal_lora','full_lora_gate'])
def test_exact_four_fixed_schedules(mode):
 c=config(mode);assert validate_configuration(c)
 assert describe(c)['training_executed'] is False and describe(c)['validation_dataset'] is None
 assert describe(c)['trainable_parts']==c['trainable_parts']


@pytest.mark.parametrize('field,value',[('early_stopping',True),('decision_threshold',.4),('checkpoint_selection','best_test_auroc'),('validation_phase',True)])
def test_test_driven_selection_forbidden(field,value):
 c=config();c[field]=value
 with pytest.raises(ValueError):validate_configuration(c)


def test_missing_stage_dependency_rejected():
 c=config('full_lora_gate');c['initialize_from']=None
 with pytest.raises(ValueError):validate_configuration(c)


@pytest.mark.parametrize('mode',['temporal_lora','full_lora_gate'])
def test_joint_retraining_or_wrong_frozen_contract_forbidden(mode):
 c=config(mode);c['initialize_from']['jointly_finetune_transferred']=True
 with pytest.raises(ValueError):validate_configuration(c)
 c=config(mode);c['frozen_representations']=[]
 with pytest.raises(ValueError):validate_configuration(c)
 c=config(mode);c['trainable_parts'].append('backbone_lora')
 with pytest.raises(ValueError):validate_configuration(c)


def test_trainable_lora_cannot_use_cache_and_legacy_policy_rejected():
 c=config('image_lora');c['use_frozen_cache']=True
 with pytest.raises(ValueError):validate_configuration(c)
 c=config();c['stage_policy']='joint_adaptation'
 with pytest.raises(ValueError):validate_configuration(c)


def test_frozen_cache_resource_inventory_and_no_new_measurements():
 from firesight.models.experiment_plan import resources
 summary={'partitions':{'train':{'samples':10},'test':{'samples':5}}}
 measurements={mode:{'samples_per_second':20.,'device':'historical_fixture'} for mode in ['image','image_lora','temporal_lora','full_lora_gate']}
 counts={'train_anchors':10,'test_anchors':5,'train_context_images':12,'test_context_images':7}
 r=resources(summary,measurements,cache_counts=counts)
 assert r['modes'][3]['native_images_read_once']==0
 assert r['modes'][2]['native_images_read_once']==19
 assert r['frozen_feature_payload_bytes']==(15+19)*1024*4+15*128*4
 assert r['total_reservation_including_evaluation_GPU_hours']==r['total_reserved_GPU_hours']+2
 assert not any(v['new_model_execution_performed'] for v in r['modes'])
 with pytest.raises(ValueError):resources(summary,measurements)
