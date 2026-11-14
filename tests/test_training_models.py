import pytest
import numpy as np

torch=pytest.importorskip('torch',reason='Training checks run in the isolated Delta PyTorch environment')
from torch import nn
from firesight.models.multimodal import MultiModalClassifier,LoRALinear
from firesight.models.training import trainable_state,restore_trainable


class Block(nn.Module):
    def __init__(self):super().__init__();self.qkv=nn.Linear(4,12)
    def forward(self,x):return x+self.qkv(x)[...,:4]*.01
class SmallTestEncoder(nn.Module):
    num_features=1024
    def __init__(self):super().__init__();self.input=nn.Linear(3,4);self.blocks=nn.ModuleList([Block() for _ in range(24)]);self.output=nn.Linear(4,1024)
    def forward(self,x):
        x=self.input(x.mean(dim=(-1,-2)))
        for b in self.blocks:x=b(x)
        return self.output(x)


@pytest.mark.parametrize('mode',['image','image_lora','temporal','environment','image_environment','full'])
def test_ablation_shapes_gradients_and_checkpoint(mode):
    encoder=None if mode=='environment' else SmallTestEncoder()
    model=MultiModalClassifier(mode,27,backbone=encoder);temporal=mode in ['temporal','full'];t=4 if temporal else 1
    batch={'images':torch.randn(2,t,3,28,28),'temporal_mask':torch.ones(2,t,dtype=torch.bool),'temporal_ages':torch.zeros(2,t),
           'weather':torch.randn(2,24,8),'weather_mask':torch.ones(2,24,8,dtype=torch.bool),
           'geographic':torch.randn(2,27),'geographic_mask':torch.ones(2,27,dtype=torch.bool)}
    out=model(batch);assert out.shape==(2,2) and torch.isfinite(out).all()
    nn.functional.cross_entropy(out,torch.tensor([0,1])).backward()
    assert any(p.grad is not None for p in model.head.parameters())
    if mode=='image_lora':assert model.lora_layers==24 and any(p.grad is not None for n,p in model.named_parameters() if n.endswith('.b'))
    elif encoder:assert all(p.grad is None for p in encoder.parameters())
    state=trainable_state(model)
    with torch.no_grad():
        for p in model.parameters():
            if p.requires_grad:p.zero_()
    restore_trainable(model,state)
    assert all(torch.equal(v,model.state_dict()[k]) for k,v in state.items())


def test_lora_starts_as_exact_frozen_base():
    base=nn.Linear(5,7);wrapped=LoRALinear(base,rank=2,alpha=4);x=torch.randn(3,5)
    assert torch.equal(wrapped(x),base(x)) and not base.weight.requires_grad


@pytest.mark.parametrize('mode',['temporal_lora','full_lora_gate'])
def test_approved_temporal_lora_and_concatenate_gate(mode):
    model=MultiModalClassifier(mode,27,backbone=SmallTestEncoder())
    assert model.lora_layers==24
    batch={'images':torch.randn(2,4,3,28,28),'temporal_mask':torch.ones(2,4,dtype=torch.bool),'temporal_ages':torch.zeros(2,4),
           'weather':torch.randn(2,24,8),'weather_mask':torch.ones(2,24,8,dtype=torch.bool),
           'geographic':torch.randn(2,27),'geographic_mask':torch.ones(2,27,dtype=torch.bool)}
    logits=model(batch);nn.functional.cross_entropy(logits,torch.tensor([0,1])).backward()
    assert logits.shape==(2,2) and model.frozen_vision
    assert all(p.grad is None and not p.requires_grad for p in model.backbone.parameters())
    assert any(p.grad is not None for p in model.head.parameters())
    if mode=='temporal_lora':assert all(p.grad is not None for p in model.time_gru.parameters())
    else:assert all(p.grad is None and not p.requires_grad for p in model.time_gru.parameters())
    if mode=='full_lora_gate':
        assert model.fusion_gate is not None and all(p.grad is not None for p in model.fusion_gate.parameters())
    else:assert model.fusion_gate is None
