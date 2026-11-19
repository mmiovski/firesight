"""Tiny CPU fixtures; never use pretrained weights or execute project training."""
from pathlib import Path
import copy
import numpy as np,pandas as pd,pytest,yaml
torch=pytest.importorskip('torch')
from firesight.models.fixed_schedule import binary_soft_loss,transfer_parent
from firesight.models.supervision_control import EpochDiagnostics
from test_fixed_schedule_torch import model,batch,checkpoint

ROOT=Path(__file__).resolve().parents[1]
def cfg(arm,mode):return yaml.safe_load((ROOT/'configs/ablations/large_v2'/arm/(mode+'.yaml')).read_text())


def test_control_scalar_is_exact_identity_and_b_preserves_weight_mass():
 logits=torch.tensor([[0.,1.],[1.,0.]],requires_grad=True);q=torch.tensor([1.,.2]);w=torch.tensor([1.,.2]);old=binary_soft_loss(logits,q,w);control=binary_soft_loss(logits,q,w)
 assert torch.equal(old,control)
 attenuated=torch.tensor([1.,.1]);scale=w.sum()/attenuated.sum();assert torch.allclose((attenuated*scale).sum(),w.sum())
 b=binary_soft_loss(logits,q,attenuated)*scale;old_grad=torch.autograd.grad(old,logits,retain_graph=True)[0];new_grad=torch.autograd.grad(control,logits,retain_graph=True)[0]
 assert torch.equal(old_grad,new_grad) and not torch.equal(old,b)


@pytest.mark.parametrize('mode',['image','image_lora','temporal_lora','full_lora_gate'])
def test_instrumentation_does_not_change_dropout_rng_logits_or_gradients(mode):
 m=model(mode);m.train();b=batch();frame=pd.DataFrame({'human_annotation_available':[True,False],'label':[1,0],'split_group_id':['g1','g2']});q=torch.tensor([1.,.2]);w=torch.tensor([1.,.1])
 torch.manual_seed(123);old=m(b);loss=binary_soft_loss(old,q,w);loss.backward();reference={n:p.grad.clone() for n,p in m.named_parameters() if p.grad is not None};rng=torch.get_rng_state().clone();m.zero_grad()
 d=EpochDiagnostics(frame,1.);handle=m.fusion_gate.register_forward_hook(lambda mod,args,out:d.gate(out.detach().numpy())) if m.fusion_gate is not None else None
 torch.manual_seed(123);new=m(b);loss=binary_soft_loss(new,q,w);loss.backward()
 assert torch.equal(old,new) and torch.equal(rng,torch.get_rng_state())
 assert all(torch.equal(reference[n],p.grad) for n,p in m.named_parameters() if n in reference)
 if handle:handle.remove()
 margin=(new[:,1]-new[:,0]).detach();terms=torch.nn.functional.binary_cross_entropy_with_logits(margin,q,reduction='none')*w;d.add([0,1],margin.tolist(),q.tolist(),w.tolist(),terms.tolist(),1.)
 result=d.finish();assert len(result['strata'])==2 and bool(result['gates'])==(mode=='full_lora_gate')


def test_cross_arm_parent_rejected_before_transferring_any_weights():
 source=model('image_lora');target=model('temporal_lora');cp=checkpoint(source,'image_lora');cp['binding']['config']=cfg('arm_a_control','image_lora');before={n:p.detach().clone() for n,p in target.named_parameters()}
 with pytest.raises(ValueError,match='Cross-arm'):transfer_parent(target,cp,'temporal_lora','data','model',20,expected_control=cfg('arm_b_weak_half','temporal_lora')['controlled_supervision'])
 assert all(torch.equal(before[n],p) for n,p in target.named_parameters())
 transfer_parent(target,cp,'temporal_lora','data','model',20,expected_control=cfg('arm_a_control','temporal_lora')['controlled_supervision'])
 assert all(not p.requires_grad for p in target.backbone.parameters())
