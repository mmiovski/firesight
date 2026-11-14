"""Validate metadata, soft targets and image inputs only; never load a vision model."""
import argparse,json,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np,pandas as pd
from firesight.data.model_dataset import ModelDataset,verify_artifact
from firesight.data.two_split import validate
from firesight.data.expanded_dataset import APPROVED_MODES
from firesight.data.human_review_import import save
from firesight.data.offline_review import sha256
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',required=True);p.add_argument('--parent',required=True);p.add_argument('--metadata',required=True);p.add_argument('--output',required=True);p.add_argument('--native-check',action='store_true');a=p.parse_args()
 root=Path(a.root);meta=Path(a.metadata);integrity=verify_artifact(root);source=pd.read_parquet(Path(a.parent)/'samples.parquet');frame=pd.read_parquet(root/'samples.parquet')
 arrays={n:np.load(root/(n+'.npy'),allow_pickle=False) for n in ['weather','weather_mask','weather_atom_indices','geographic','geographic_mask','temporal_indices','temporal_mask','temporal_ages_s']}
 subsets=json.loads((root/'subsets.json').read_text());atoms=pd.read_parquet(meta/'weather_atoms.parquet');result=validate(frame,source,arrays,atoms,subsets)
 result['artifact_integrity']=integrity;result['model_loaded']=False;result['training_executed']=False;probes=[]
 if a.native_check:
  targets=frame.split.isin(['train','test']).to_numpy();indices=np.unique(arrays['temporal_indices'][targets][arrays['temporal_indices'][targets]>=0])
  paths=frame.native_path.to_numpy();hashes=frame.member_sha256.to_numpy();keys=frame.image_key.to_numpy()
  def check(i):
   if sha256(Path(paths[i]))!=hashes[i]:raise ValueError('Native image checksum changed: '+keys[i])
   return 1
  with ThreadPoolExecutor(max_workers=4) as pool:result['native_images_verified']=sum(pool.map(check,indices))
  for mode in APPROVED_MODES:
   for split in ['train','test']:
    dataset=ModelDataset(root,mode,split,'two_split')
    for i in sorted({0,len(dataset)//2,len(dataset)-1}):
     sample=dataset[i]
     if sample['label'] not in (0,1) or not 0<=sample['target_probability']<=1:raise ValueError('Invalid model target')
     if split=='train' and sample['weight']<=0 or split=='test' and sample['weight']!=0:raise ValueError('Loss weight mismatch')
     for key in ['images','weather','geographic','temporal_ages']:
      if not np.isfinite(sample[key]).all():raise ValueError('Nonfinite normalized loader values')
    probes.append({'mode':mode,'split':split,'count':len(dataset),'probes':3})
  result['image_loader_probes']=probes
 save(Path(a.output),result);print(json.dumps(result,indent=2))
