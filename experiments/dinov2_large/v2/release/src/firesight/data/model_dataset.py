"""Portable NumPy/Pillow dataset; PyTorch DataLoader can collate it directly."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from PIL import Image, ImageOps
from .offline_review import sha256


def image_tensor(path,policy):
    size=int(policy['image_size']);mean=np.asarray(policy['normalization_mean'],np.float32);std=np.asarray(policy['normalization_std'],np.float32)
    with Image.open(path) as image:
        image=image.convert('RGB');height=int(round(image.height*policy.get('top_banner_mask_fraction',0)))
        if height:image.paste(tuple(policy['padding_rgb']),(0,0,image.width,height))
        image=ImageOps.contain(image,(size,size),Image.Resampling.BICUBIC)
        canvas=Image.new('RGB',(size,size),tuple(policy['padding_rgb']));canvas.paste(image,((size-image.width)//2,(size-image.height)//2))
        pixels=np.asarray(canvas,dtype=np.float32)/255.
    return ((pixels-mean)/std).transpose(2,0,1).copy()


class ModelDataset:
    """All learned scaling is frozen from training. No clock/offset/site-ID inputs."""
    def __init__(self,root,mode,split,cohort='common',image_package=None,load_images=True):
        self.root=Path(root);self.frame=pd.read_parquet(self.root/'samples.parquet')
        subsets=json.loads((self.root/'subsets.json').read_text())
        if split not in subsets[mode][cohort]:raise ValueError('Partition not defined: '+split)
        self.indices=subsets[mode][cohort][split]
        self.items=self.frame[['native_path','local_review_path','label','sample_weight']].copy()
        self.items['target_probability']=self.frame['target_probability'] if 'target_probability' in self.frame else self.frame.label.astype('float32')
        self.load_images=load_images;self.mode=mode;self.image_package=Path(image_package) if image_package else None
        self.schema=json.loads((self.root/'feature_schema.json').read_text());self.policy=self.schema['preprocessing']
        normalization_file='normalization_human_only.json' if cohort=='human_only' else 'normalization.json'
        self.normalization=json.loads((self.root/normalization_file).read_text())
        for name in ['weather','weather_mask','geographic','geographic_mask','temporal_indices','temporal_mask','temporal_ages_s']:
            setattr(self,name,np.load(self.root/(name+'.npy'),mmap_mode='r',allow_pickle=False))
    def __len__(self):return len(self.indices)
    def path(self,row):return self.image_package/row.local_review_path if self.image_package else Path(row.native_path)
    def __getitem__(self,index):
        sample=int(self.indices[index]);row=self.items.iloc[sample]
        temporal=self.mode in ['temporal','full','temporal_lora','full_lora_gate'];indices=self.temporal_indices[sample] if temporal else np.array([sample])
        valid=indices>=0;size=self.policy['image_size']
        images=[]
        if self.mode!='environment' and self.load_images:
            for k in indices:
                images.append(image_tensor(self.path(self.items.iloc[int(k)]),self.policy) if k>=0 else np.zeros((3,size,size),np.float32))
        images=np.stack(images) if images else np.zeros((0,3,size,size),np.float32)
        def normalized(values,mask,name):
            s=self.normalization[name];mean=np.asarray(s['mean'],np.float32);std=np.asarray(s['std'],np.float32)
            return np.where(mask,(values-mean)/std,0).astype(np.float32)
        wm=np.array(self.weather_mask[sample]);gm=np.array(self.geographic_mask[sample])
        return {'images':images,'temporal_mask':valid.copy(),'temporal_ages':np.nan_to_num(self.temporal_ages_s[sample] if temporal else np.array([0],np.float32))/180.,
                'weather':normalized(self.weather[sample],wm,'weather'),'weather_mask':wm,
                'geographic':normalized(self.geographic[sample],gm,'geographic'),'geographic_mask':gm,
                'target_probability':np.float32(row.target_probability),'label':np.int64(row.label),'weight':np.float32(row.sample_weight),'sample_id':np.int64(sample)}


def verify_artifact(root,*,native_images=False,image_package=None):
    root=Path(root);checks=json.loads((root/'checksums.json').read_text())
    for name,expected in checks.items():
        if Path(name).name!=name or sha256(root/name)!=expected:raise ValueError('Dataset artifact integrity failed: '+name)
    frame=pd.read_parquet(root/'samples.parquet')
    if native_images:
        for row in frame.itertuples():
            path=Path(image_package)/row.local_review_path if image_package else Path(row.native_path)
            if sha256(path)!=row.member_sha256:raise ValueError('Native source image changed: '+row.image_key)
    return {'files':len(checks),'samples':len(frame),'native_images_verified':len(frame) if native_images else 0,'passed':True}
