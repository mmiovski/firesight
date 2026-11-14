"""Immutable, split-specific caches of frozen representations, built only at execution.

Cache keys bind the approved dataset, official source, exact representation tensors,
and row membership. Classification heads are deliberately not part of a feature key.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib,json,os
import numpy as np
import torch
from firesight.data.model_dataset import image_tensor
from firesight.data.offline_review import sha256


def representation_digest(model,kind):
    if kind not in ['vision','temporal']:raise ValueError('Unknown representation kind')
    selected={k:v for k,v in model.state_dict().items() if k.startswith('backbone.') and k.endswith(('.a','.b')) or kind=='temporal' and k.startswith('time_gru.')}
    digest=hashlib.sha256()
    for name,value in sorted(selected.items()):
        a=value.detach().cpu().contiguous().numpy()
        digest.update(name.encode());digest.update(str(a.dtype).encode());digest.update(str(a.shape).encode());digest.update(a.tobytes())
    return digest.hexdigest()


def cache_binding(model,kind,indices,identity,split):
    if set(identity)!={'dataset_sha256','model_spec_sha256'}:raise ValueError('Cache source identities required')
    return {'format':'firesight-frozen-features-v1','kind':kind,'partition':split,**identity,
            'representation_sha256':representation_digest(model,kind),'indices_sha256':hashlib.sha256(np.asarray(indices,dtype='<i8').tobytes()).hexdigest(),
            'compute_dtype':'float32','frozen_eval_mode':True}


def load_cache(path,binding,indices,dimension):
    path=Path(path);manifest=json.loads((path/'manifest.json').read_text())
    if manifest['binding']!=binding:raise ValueError('Frozen cache identity mismatch')
    if set(manifest['checksums'])!={'indices.npy','values.npy'}:raise ValueError('Frozen cache membership mismatch')
    for name,expected in manifest['checksums'].items():
        if sha256(path/name)!=expected:raise ValueError('Frozen cache checksum mismatch')
    ids=np.load(path/'indices.npy',allow_pickle=False,mmap_mode='r');values=np.load(path/'values.npy',allow_pickle=False,mmap_mode='r')
    if ids.dtype!=np.int64 or not np.array_equal(ids,indices) or values.dtype!=np.float32 or values.shape!=(len(ids),dimension) or not np.isfinite(values).all():
        raise ValueError('Frozen cache row/shape/value mismatch')
    return ids,values


def materialize_cache(root,binding,indices,dimension,build):
    key=hashlib.sha256(json.dumps(binding,sort_keys=True).encode()).hexdigest()
    path=Path(root)/key
    if (path/'manifest.json').exists():return path,load_cache(path,binding,indices,dimension)
    # Never overwrite or reuse an unproven partial cache after interruption.
    if path.exists():raise ValueError('Incomplete frozen cache; preserve and inspect: '+str(path))
    path.mkdir(parents=True,exist_ok=False)
    with (path/'indices.npy').open('xb') as file:np.save(file,np.asarray(indices,np.int64),allow_pickle=False)
    values=np.lib.format.open_memmap(path/'values.npy',mode='w+',dtype=np.float32,shape=(len(indices),dimension))
    build(values);values.flush();del values
    manifest={'binding':binding,'rows':len(indices),'dimension':dimension,
              'checksums':{name:sha256(path/name) for name in ['indices.npy','values.npy']}}
    partial=path/'manifest.json.part'
    with partial.open('x') as file:json.dump(manifest,file,indent=2);file.write('\n')
    os.replace(partial,path/'manifest.json')
    return path,load_cache(path,binding,indices,dimension)


class CachedModelDataset:
    """Return metadata plus frozen inputs; never decode images during cache training."""
    def __init__(self,base,*,vision=None,temporal=None):
        if (vision is None)==(temporal is None):raise ValueError('Exactly one cached representation required')
        self.base=base;self.indices=base.indices;self.frame=base.frame;self.geographic=base.geographic
        self.vision=vision;self.temporal=temporal;base.load_images=False
    def __len__(self):return len(self.base)
    def __getitem__(self,index):
        item=self.base[index];sample=int(item['sample_id'])
        ids,values=self.temporal if self.temporal is not None else self.vision
        wanted=np.array([sample],np.int64) if self.temporal is not None or self.base.mode=='image' else np.asarray(self.base.temporal_indices[sample])
        valid=wanted>=0;positions=np.searchsorted(ids,wanted[valid])
        if np.any(positions>=len(ids)) or not np.array_equal(ids[positions],wanted[valid]):raise ValueError('Frozen cache missing an actual input')
        if self.temporal is not None:item['temporal_representation']=np.array(values[positions[0]],copy=True)
        else:
            embedding=np.zeros((len(wanted),1024),np.float32);embedding[valid]=values[positions];item['vision_embeddings']=embedding
        return item


def prepare_frozen_cache(model,data,cache_root,identity,split,*,batch_size=16,workers=4):
    if not model.frozen_vision:raise ValueError('Trainable vision cannot be cached')
    if split not in ['train','test']:raise ValueError('No validation cache is permitted')
    if not 1<=batch_size<=32 or not 1<=workers<=8:raise ValueError('Unbounded feature-cache resources')
    anchors=np.asarray(data.indices,np.int64)
    used=np.unique(data.temporal_indices[anchors][data.temporal_indices[anchors]>=0]) if model.temporal_mode else np.sort(anchors)
    binding=cache_binding(model,'vision',used,identity,split);device=next(model.parameters()).device
    old_mode=model.training;model.eval()
    def encode(values):
        def image(i):
            row=data.frame.iloc[int(i)];path=data.path(row)
            if sha256(path)!=row.member_sha256:raise ValueError('Native image changed before feature caching')
            return image_tensor(path,data.policy)
        with ThreadPoolExecutor(max_workers=workers) as pool,torch.no_grad():
            for offset in range(0,len(used),batch_size):
                images=np.stack(list(pool.map(image,used[offset:offset+batch_size])))
                features=model.encode_vision(torch.from_numpy(images).to(device)).float().cpu().numpy()
                if features.shape!=(len(images),1024) or not np.isfinite(features).all():raise ValueError('Invalid frozen vision output')
                values[offset:offset+len(features)]=features
    try:
        vision_path,vision=materialize_cache(cache_root,binding,used,1024,encode)
        cached=CachedModelDataset(data,vision=vision)
        paths={'vision':str(vision_path),'partition':split,'cached_vision_rows':len(used)}
        if model.frozen_temporal:
            ids=np.sort(anchors);tbinding=cache_binding(model,'temporal',ids,identity,split)
            lookup={int(sample):i for i,sample in enumerate(anchors)}
            def temporal(values):
                with torch.no_grad():
                    for offset in range(0,len(ids),batch_size):
                        rows=[cached[lookup[int(i)]] for i in ids[offset:offset+batch_size]]
                        embeddings=torch.from_numpy(np.stack([r['vision_embeddings'] for r in rows])).to(device)
                        mask=torch.from_numpy(np.stack([r['temporal_mask'] for r in rows])).to(device)
                        ages=torch.from_numpy(np.stack([r['temporal_ages'] for r in rows])).to(device)
                        features=model.encode_temporal(embeddings,mask,ages).float().cpu().numpy()
                        if not np.isfinite(features).all():raise ValueError('Invalid frozen temporal output')
                        values[offset:offset+len(features)]=features
            temporal_path,tvalues=materialize_cache(cache_root,tbinding,ids,128,temporal)
            paths.update(temporal=str(temporal_path),cached_temporal_rows=len(ids))
            cached=CachedModelDataset(data,temporal=tvalues)
        return cached,paths
    finally:model.train(old_mode)
