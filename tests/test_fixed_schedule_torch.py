"""CPU-only synthetic fixtures. Never load or change any trained project weights."""
import copy
from pathlib import Path
import pytest,yaml
import numpy as np
torch=pytest.importorskip('torch')
from torch import nn
from firesight.models.multimodal import MultiModalClassifier
from firesight.models.fixed_schedule import (binary_soft_loss,checkpoint_states,transfer_parent,run,
 configure_trainability,frozen_representations,assert_frozen_unchanged)
from firesight.models.representation_cache import cache_binding,materialize_cache,load_cache,representation_digest


class FixtureBackbone(nn.Module):
 num_features=1024
 def __init__(self):
  super().__init__();self.blocks=nn.ModuleList([nn.ModuleDict({'qkv':nn.Linear(3,3)}) for _ in range(24)])
  self.dropout=nn.Dropout(.2);self.project=nn.Linear(3,1024)
 def forward(self,x):
  x=x.mean((-1,-2))
  for block in self.blocks:x=x+block['qkv'](x)*.01
  return self.project(self.dropout(x))


def config(mode):
 return yaml.safe_load((Path(__file__).resolve().parents[1]/'configs/ablations/two_split'/f'{mode}.yaml').read_text())


def model(mode):
 # Mimic the real loader's identical official base across independently built stages.
 with torch.random.fork_rng():
  torch.manual_seed(314159);backbone=FixtureBackbone()
 return MultiModalClassifier(mode,27,backbone=backbone)


def checkpoint(source,mode):
 state,rep=checkpoint_states(source)
 return {'kind':'fixed_schedule_final','training_complete':True,'smoke_only':False,'epochs_completed':20,
 'stage_policy':'frozen_staged_v1','frozen_representations_unchanged':True,'representation_state':rep,
 'binding':{'mode':mode,'dataset_sha256':'data','model_spec_sha256':'model','config':config(mode)}}


def batch():
 return {'images':torch.randn(2,4,3,8,8),'temporal_mask':torch.tensor([[False,True,True,True],[True,True,True,True]]),
 'temporal_ages':torch.tensor([[0.,-.66,-.33,0.],[-1.,-.66,-.33,0.]]),'weather':torch.randn(2,24,8),
 'weather_mask':torch.ones(2,24,8,dtype=torch.bool),'geographic':torch.randn(2,27),'geographic_mask':torch.ones(2,27,dtype=torch.bool)}


def test_binary_soft_loss_retains_ambiguity_and_positive_weight():
 logits=torch.zeros((2,2),requires_grad=True);loss=binary_soft_loss(logits,torch.tensor([.5,1.]),torch.tensor([.1,1.]))
 assert loss.item()==pytest.approx(.55*torch.log(torch.tensor(2.)).item());loss.backward()
 assert torch.equal(logits.grad[0],torch.zeros(2)) and logits.grad[1,1]<0
 with pytest.raises(ValueError):binary_soft_loss(logits,torch.tensor([.5,1.]),torch.tensor([0.,1.]))


@pytest.mark.parametrize('mode',['image','image_lora','temporal_lora','full_lora_gate'])
def test_exact_gradient_and_optimizer_membership_and_frozen_weights(mode):
 torch.manual_seed(7);m=model(mode);names=configure_trainability(m,config(mode));m.train()
 assert m.backbone.training==(mode=='image_lora')
 if mode=='full_lora_gate':assert not m.time_gru.training
 saved={n:p.detach().clone() for n,p in m.named_parameters() if not p.requires_grad};frozen=frozen_representations(m)
 optimizer=torch.optim.AdamW([p for p in m.parameters() if p.requires_grad],lr=.01,weight_decay=.01)
 actual={id(p) for g in optimizer.param_groups for p in g['params']}
 assert actual=={id(p) for n,p in m.named_parameters() if n in names}
 loss=binary_soft_loss(m(batch()),torch.tensor([.3,1.]),torch.tensor([.1,1.]));loss.backward()
 for n,p in m.named_parameters():
  assert (p.grad is not None)==p.requires_grad,n
 optimizer.step() # Only this newly generated tiny fixture is updated.
 for n,p in m.named_parameters():
  if n in saved:assert torch.equal(p,saved[n]),n
 assert_frozen_unchanged(m,frozen)


def test_vision_and_temporal_transfer_exact_frozen_and_heads_new():
 source=model('temporal_lora');configure_trainability(source,config('temporal_lora'));target=model('full_lora_gate')
 with torch.no_grad():
  for n,p in source.named_parameters():
   if n.startswith('time_gru.') or n.endswith(('.a','.b')):p.fill_(.123)
 head=target.head[-1].weight.detach().clone();cp=checkpoint(source,'temporal_lora')
 result=transfer_parent(target,cp,'full_lora_gate','data','model',20)
 for key,value in cp['representation_state'].items():assert torch.equal(target.state_dict()[key],value)
 assert torch.equal(head,target.head[-1].weight) and result['heads_reinitialized']
 assert result['continued_joint_adaptation'] is False and result['inherited_representations_frozen']
 assert not any(p.requires_grad for p in target.backbone.parameters()) and not any(p.requires_grad for p in target.time_gru.parameters())
 # A final stage checkpoint must still carry both frozen representations for inference.
 state,rep=checkpoint_states(target);assert set(rep)==set(cp['representation_state']) and set(rep)<=set(state)


@pytest.mark.parametrize('change',[{'kind':'smoke'},{'epochs_completed':19},{'training_complete':False},{'stage_policy':'old_joint'}])
def test_nonfinal_or_legacy_predecessors_rejected(change):
 source=model('image_lora');target=model('temporal_lora');cp=checkpoint(source,'image_lora');cp.update(change)
 with pytest.raises(ValueError):transfer_parent(target,cp,'temporal_lora','data','model',20)


def test_wrong_data_or_missing_temporal_or_missing_freeze_proof_rejected():
 source=model('temporal_lora');target=model('full_lora_gate');cp=checkpoint(source,'temporal_lora')
 with pytest.raises(ValueError):transfer_parent(target,cp,'full_lora_gate','wrong','model',20)
 cp['frozen_representations_unchanged']=False
 with pytest.raises(ValueError):transfer_parent(target,cp,'full_lora_gate','data','model',20)
 cp['frozen_representations_unchanged']=True
 cp['representation_state'].pop(next(k for k in cp['representation_state'] if k.startswith('time_gru.')))
 with pytest.raises(ValueError):transfer_parent(target,cp,'full_lora_gate','data','model',20)


@pytest.mark.parametrize('mode',['image','temporal_lora','full_lora_gate'])
def test_cached_and_uncached_logits_match_and_caches_detach_gradients(mode):
 m=model(mode);configure_trainability(m,config(mode));m.eval();b=batch()
 direct=m(b)
 with torch.no_grad():vision=m.encode_vision(b['images'].flatten(0,1)).reshape(2,4,1024)
 cached=dict(b,vision_embeddings=vision.clone().requires_grad_(True));via_vision=m(cached)
 assert torch.allclose(direct,via_vision,atol=1e-6)
 if mode=='full_lora_gate':
  temporal=m.encode_temporal(vision,b['temporal_mask'],b['temporal_ages'])
  cached=dict(b,temporal_representation=temporal.clone().requires_grad_(True));assert torch.allclose(direct,m(cached),atol=1e-6)
 m(cached).sum().backward()
 assert cached.get('temporal_representation',cached.get('vision_embeddings')).grad is None


def test_trainable_representations_reject_cache_shortcut():
 m=model('image_lora');configure_trainability(m,config('image_lora'))
 with pytest.raises(ValueError):m(dict(batch(),vision_embeddings=torch.zeros(2,4,1024)))
 m=model('temporal_lora');configure_trainability(m,config('temporal_lora'))
 with pytest.raises(ValueError):m(dict(batch(),temporal_representation=torch.zeros(2,128)))


def test_cache_binding_replay_corruption_and_partial_recovery_fail_closed(tmp_path):
 m=model('temporal_lora');configure_trainability(m,config('temporal_lora'));ids=np.array([1,4],np.int64)
 identity={'dataset_sha256':'data','model_spec_sha256':'official'};binding=cache_binding(m,'vision',ids,identity,'train')
 path,(loaded,values)=materialize_cache(tmp_path,binding,ids,1024,lambda out:out.fill(.25))
 assert np.array_equal(loaded,ids) and np.all(values==.25)
 # Existing proven cache is read without recomputation.
 materialize_cache(tmp_path,binding,ids,1024,lambda out:pytest.fail('cache should be reused'))
 other=dict(binding,partition='test')
 with pytest.raises(ValueError):load_cache(path,other,ids,1024)
 with pytest.raises(ValueError):load_cache(path,binding,np.array([1,5]),1024)
 with (path/'values.npy').open('r+b') as f:f.seek(-1,2);f.write(b'\xff')
 with pytest.raises(ValueError):load_cache(path,binding,ids,1024)
 key=representation_digest(m,'vision')
 with torch.no_grad():next(p for n,p in m.named_parameters() if n.endswith('.b')).add_(.1)
 assert representation_digest(m,'vision')!=key
 partial=tmp_path/'partial';partial.mkdir()
 import hashlib,json
 folder=partial/hashlib.sha256(json.dumps(binding,sort_keys=True).encode()).hexdigest();folder.mkdir()
 with pytest.raises(ValueError):materialize_cache(partial,binding,ids,1024,lambda out:out.fill(0))


def test_preparation_guard_before_loading_models_or_creating_output(tmp_path,monkeypatch):
 monkeypatch.setenv('FIRESIGHT_PREPARATION_ONLY','1')
 with pytest.raises(PermissionError):run({},tmp_path/'no-model',authorize_training=True)
 assert not (tmp_path/'no-model').exists()


def test_stage3_vision_cache_reused_by_stage4_with_no_image_reads(tmp_path):
 import json,pandas as pd
 from PIL import Image
 from firesight.data.model_dataset import ModelDataset
 from firesight.data.offline_review import sha256
 from firesight.models.representation_cache import prepare_frozen_cache
 root=tmp_path/'dataset';root.mkdir();native=tmp_path/'one.jpg';Image.new('RGB',(16,12),'red').save(native)
 pd.DataFrame([{'sample_id':0,'native_path':str(native),'local_review_path':'one.jpg','member_sha256':sha256(native),'label':1,'sample_weight':1.}]).to_parquet(root/'samples.parquet')
 (root/'subsets.json').write_text(json.dumps({mode:{'two_split':{'train':[0],'test':[0]}} for mode in ['temporal_lora','full_lora_gate']}))
 policy={'image_size':8,'padding_rgb':[124,116,104],'normalization_mean':[.485,.456,.406],'normalization_std':[.229,.224,.225]}
 (root/'feature_schema.json').write_text(json.dumps({'preprocessing':policy}))
 (root/'normalization.json').write_text(json.dumps({'weather':{'mean':[0]*8,'std':[1]*8},'geographic':{'mean':[0]*27,'std':[1]*27}}))
 for name,a in {'weather':np.ones((1,24,8),np.float32),'weather_mask':np.ones((1,24,8),bool),'geographic':np.ones((1,27),np.float32),'geographic_mask':np.ones((1,27),bool),
  'temporal_indices':np.array([[-1,-1,-1,0]],np.int64),'temporal_mask':np.array([[False,False,False,True]]),'temporal_ages_s':np.array([[np.nan,np.nan,np.nan,0]],np.float32)}.items():np.save(root/(name+'.npy'),a)
 source=model('temporal_lora');configure_trainability(source,config('temporal_lora'))
 identity={'dataset_sha256':'synthetic-data','model_spec_sha256':'synthetic-model'}
 first=ModelDataset(root,'temporal_lora','train','two_split');cached3,info3=prepare_frozen_cache(source,first,tmp_path/'cache',identity,'train',batch_size=2,workers=1)
 assert cached3[0]['vision_embeddings'].shape==(4,1024) and not cached3[0]['vision_embeddings'][:3].any()
 target=model('full_lora_gate');transfer_parent(target,checkpoint(source,'temporal_lora'),'full_lora_gate','data','model',20);target.eval()
 raw=ModelDataset(root,'full_lora_gate','train','two_split')
 def tensorize(item):return {k:torch.as_tensor(np.array(v)).unsqueeze(0) for k,v in item.items()}
 expected=target(tensorize(raw[0]));native.unlink()
 # Stage 4 must find the exact Stage 3 frozen vision cache; no fallback image read.
 cached4,info4=prepare_frozen_cache(target,raw,tmp_path/'cache',identity,'train',batch_size=2,workers=1)
 assert info3['vision']==info4['vision'] and info4['cached_temporal_rows']==1
 assert cached4[0]['images'].shape[0]==0
 assert torch.allclose(target(tensorize(cached4[0])),expected,atol=1e-6)
 # Cache-only loader also works in a spawned DataLoader worker.
 loaded=next(iter(torch.utils.data.DataLoader(cached4,batch_size=1,num_workers=1,multiprocessing_context='spawn')))
 assert loaded['temporal_representation'].shape==(1,128)
