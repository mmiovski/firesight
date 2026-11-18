import pytest
torch=pytest.importorskip('torch')
from torch import nn
from firesight.models.inference_checkpoint import compact_payload,check_parameter_state
from firesight.models.multimodal import LoRALinear
from firesight.models.fixed_schedule import checkpoint_states

class Blueprint(nn.Module):
 def __init__(self):
  super().__init__();self.backbone=nn.Module();self.backbone.qkv=LoRALinear(nn.Linear(3,9),2,4);self.head=nn.Linear(3,2)


def test_compact_keeps_inherited_representations_without_optimizer_or_base():
 m=Blueprint()
 for p in m.backbone.parameters():p.requires_grad=False
 state,rep=checkpoint_states(m)
 c={'kind':'fixed_schedule_final','training_complete':True,'epochs_completed':20,'stage_policy':'frozen_staged_v1','test_or_validation_used_for_selection':False,
 'binding':{'mode':'image_lora'},'parameter_state':state,'optimizer':{'private_restart_state':1}}
 compact=compact_payload(c,original_sha='original',training_commit='training',model_spec={},model_spec_sha='spec')
 assert set(compact['parameter_state'])==set(state) and 'optimizer' not in compact and compact['optimizer_included'] is False
 assert 'backbone.qkv.a' in compact['parameter_state']
 check_parameter_state(m,compact['parameter_state'])
 with pytest.raises(ValueError):check_parameter_state(m,{k:v for k,v in state.items() if k!='backbone.qkv.a'})
 with pytest.raises(ValueError):compact_payload(dict(c,epochs_completed=19),original_sha='x',training_commit='x',model_spec={},model_spec_sha='x')
