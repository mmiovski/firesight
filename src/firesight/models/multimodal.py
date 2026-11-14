"""DINOv2-Large ablations. Imported only in the isolated PyTorch runtime."""
from pathlib import Path
import math
import torch
from torch import nn


class LoRALinear(nn.Module):
    def __init__(self,base,rank=8,alpha=16):
        super().__init__();self.base=base
        for p in base.parameters():p.requires_grad=False
        self.a=nn.Parameter(torch.empty(rank,base.in_features));self.b=nn.Parameter(torch.zeros(base.out_features,rank));self.scale=alpha/rank
        nn.init.kaiming_uniform_(self.a,a=math.sqrt(5))
    def forward(self,x):return self.base(x)+(x@self.a.T@self.b.T)*self.scale


def add_lora(module,rank=8,alpha=16):
    count=0
    for name,child in list(module.named_children()):
        if isinstance(child,nn.Linear) and name=='qkv':setattr(module,name,LoRALinear(child,rank,alpha));count+=1
        else:count+=add_lora(child,rank,alpha)
    return count


class MultiModalClassifier(nn.Module):
    def __init__(self,mode,geographic_dim,*,backbone=None,rank=8,alpha=16):
        super().__init__();self.mode=mode;self.backbone=backbone
        self.frozen_vision=False;self.frozen_temporal=False
        self.temporal_mode=mode in ['temporal','full','temporal_lora','full_lora_gate']
        self.environment_mode=mode in ['environment','image_environment','full','full_lora_gate']
        self.geo_mode=mode in ['full','full_lora_gate']
        if mode!='environment':
            if backbone is None:raise ValueError('Actual DINOv2-Large backbone required')
            self.feature_dim=backbone.num_features
            if self.feature_dim!=1024:raise ValueError('Expected DINOv2 ViT-L/14 1024-dimensional features')
            for p in backbone.parameters():p.requires_grad=False
            self.lora_layers=add_lora(backbone,rank,alpha) if mode in ['image_lora','temporal_lora','full_lora_gate'] else 0
            if mode in ['image_lora','temporal_lora','full_lora_gate'] and self.lora_layers!=24:raise ValueError('Expected LoRA qkv in all 24 ViT-L blocks')
        else:self.feature_dim=0;self.lora_layers=0
        dim=0
        if self.temporal_mode:self.time_gru=nn.GRU(1024+2,128,batch_first=True);dim+=128
        elif mode!='environment':dim+=1024
        if self.environment_mode:self.weather_gru=nn.GRU(16,64,batch_first=True);dim+=64
        if self.geo_mode:self.geo_encoder=nn.Sequential(nn.Linear(geographic_dim*2,32),nn.GELU());dim+=32
        self.fusion_gate=nn.Sequential(nn.Linear(dim,dim),nn.Sigmoid()) if mode=='full_lora_gate' else None
        self.head=nn.Sequential(nn.LayerNorm(dim),nn.Linear(dim,128),nn.GELU(),nn.Dropout(.1),nn.Linear(128,2))
        # Approved downstream stages are frozen even before the fixed runner checks them.
        if mode in ['temporal_lora','full_lora_gate']:self.configure_frozen_stage()
    def configure_frozen_stage(self):
        """Applied only by the fixed staged protocol, leaving legacy modes intact."""
        if self.mode not in ['image','image_lora','temporal_lora','full_lora_gate']:
            raise ValueError('Unsupported fixed stage')
        self.frozen_vision=self.mode!='image_lora'
        self.frozen_temporal=self.mode=='full_lora_gate'
        for name,param in self.named_parameters():
            if name.startswith('backbone.'):
                param.requires_grad=not self.frozen_vision and name.endswith(('.a','.b'))
            elif name.startswith('time_gru.'):
                param.requires_grad=not self.frozen_temporal
            else:param.requires_grad=True
        self.train(self.training)
        return self

    def train(self,mode=True):
        super().train(mode)
        if self.frozen_vision and self.backbone is not None:self.backbone.eval()
        if self.frozen_temporal and hasattr(self,'time_gru'):self.time_gru.eval()
        return self

    def encode_vision(self,images):
        if self.frozen_vision:
            # Same FP32 frozen computation for cached and uncached execution.
            with torch.no_grad(),torch.autocast(device_type=images.device.type,enabled=False):
                return self.backbone(images.float())
        return self.backbone(images)

    def encode_temporal(self,embedding,mask,ages):
        valid=mask.unsqueeze(-1).to(embedding.dtype)
        seq=torch.cat([embedding*valid,valid,ages.unsqueeze(-1)],-1)
        def encode():
            with torch.autocast(device_type=seq.device.type,enabled=False):
                _,state=self.time_gru(seq.float())
            return state[-1]
        if self.frozen_temporal:
            with torch.no_grad():return encode()
        return encode()

    def forward(self,batch):
        parts=[]
        if self.mode!='environment':
            if 'temporal_representation' in batch:
                if not self.frozen_temporal:raise ValueError('Cannot cache a trainable temporal representation')
                temporal=batch['temporal_representation'].detach()
                if temporal.ndim!=2 or temporal.shape[1]!=128:raise ValueError('Invalid cached temporal shape')
                parts.append(temporal)
            else:
                if 'vision_embeddings' in batch:
                    if not self.frozen_vision:raise ValueError('Cannot cache a trainable vision representation')
                    embedding=batch['vision_embeddings'].detach()
                    if embedding.ndim!=3 or embedding.shape[-1]!=1024:raise ValueError('Invalid cached vision shape')
                else:
                    b,t,c,h,w=batch['images'].shape;x=batch['images'].reshape(b*t,c,h,w)
                    if self.mode in ['image_lora','temporal_lora','full_lora_gate'] or self.frozen_vision:
                        embedding=self.encode_vision(x)
                    else:
                        self.backbone.eval()
                        with torch.no_grad():embedding=self.backbone(x)
                    embedding=embedding.reshape(b,t,-1)
                if self.temporal_mode:
                    parts.append(self.encode_temporal(embedding,batch['temporal_mask'],batch['temporal_ages']))
                else:parts.append(embedding[:,-1])
        if self.environment_mode:
            context=torch.cat([batch['weather'],batch['weather_mask'].to(batch['weather'].dtype)],-1)
            with torch.autocast(device_type=context.device.type,enabled=False):_,state=self.weather_gru(context.float())
            parts.append(state[-1])
        if self.geo_mode:parts.append(self.geo_encoder(torch.cat([batch['geographic'],batch['geographic_mask'].to(batch['geographic'].dtype)],-1)))
        combined=torch.cat(parts,-1)
        if self.fusion_gate is not None:combined=combined*self.fusion_gate(combined)
        return self.head(combined)


def load_model(mode,geographic_dim,model_root,rank=8,alpha=16):
    import json
    root=Path(model_root);spec=json.loads((root/'model_sources.json').read_text())
    backbone=None
    if mode!='environment':
        source=root/('dinov2-'+spec['commit'])
        if not source.is_dir():raise ValueError('Pinned official DINOv2 source must be staged before starting GPU job')
        import sys,importlib,zipfile,hashlib
        # Import only the official backbone entry point, avoiding unrelated Hub
        # text/medical-model dependencies and any network-dependent Hub lookup.
        with zipfile.ZipFile(root/'dinov2-source.zip') as archive:
            prefix='dinov2-'+spec['commit']+'/'
            for item in archive.infolist():
                if item.filename.endswith('.py'):
                    relative=Path(item.filename).relative_to(prefix)
                    if hashlib.sha256((source/relative).read_bytes()).digest()!=hashlib.sha256(archive.read(item)).digest():raise ValueError('Pinned backbone source changed')
        sys.path.insert(0,str(source))
        entry=importlib.import_module('dinov2.hub.backbones')
        if not Path(entry.__file__).resolve().is_relative_to(source.resolve()):raise ValueError('Unexpected DINOv2 import origin')
        backbone=entry.dinov2_vitl14(pretrained=False)
        weights=torch.load(root/'dinov2_vitl14_pretrain.pth',map_location='cpu',weights_only=True)
        backbone.load_state_dict(weights,strict=True)
    return MultiModalClassifier(mode,geographic_dim,backbone=backbone,rank=rank,alpha=alpha)
