"""Independently validate model-ready data and optionally reproduce acquired features."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from firesight.data.model_dataset import verify_artifact
from firesight.data.multimodal import validate_dataset,construct
from firesight.data.human_review_import import save
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',required=True);p.add_argument('--metadata',required=True);p.add_argument('--image-package');p.add_argument('--reproduce-config');p.add_argument('--work');a=p.parse_args()
 root=Path(a.root);meta=Path(a.metadata);f=pd.read_parquet(root/'samples.parquet')
 arrays={name:np.load(root/(name+'.npy'),allow_pickle=False) for name in ['weather','weather_mask','weather_atom_indices','geographic','geographic_mask','temporal_indices','temporal_mask','temporal_ages_s']}
 atoms=pd.read_parquet(meta/'weather_atoms.parquet').to_dict('records')
 native=verify_artifact(root,native_images=True,image_package=a.image_package)
 validate_dataset(f,arrays['weather'],arrays['weather_mask'],arrays['weather_atom_indices'],atoms,arrays['geographic'],arrays['geographic_mask'],arrays['temporal_indices'],arrays['temporal_mask'],arrays['temporal_ages_s'])
 result={'status':'PASSED','integrity':native,'feature_reproduction':None}
 if a.reproduce_config:
  if not a.work:p.error('--work is required for separate reproduction outputs')
  cfg=yaml.safe_load(Path(a.reproduce_config).read_text());work=Path(a.work)
  construct(Path(__file__).resolve().parents[1],cfg,prepared_samples=meta,output=work/'dataset',metadata=work/'metadata')
  check={}
  for file in root.glob('*.npy'):
   x=np.load(file,allow_pickle=False);y=np.load(work/'dataset'/file.name,allow_pickle=False)
   good=np.allclose(x,y,rtol=1e-5,atol=1e-4,equal_nan=True) if file.name=='geographic.npy' else np.array_equal(x,y,equal_nan=True)
   check[file.name]=bool(good)
   if not good:raise ValueError('Independent reproduction differs: '+file.name)
  second=pd.read_parquet(work/'dataset/samples.parquet')
  columns=['sample_id','image_key','member_sha256','label','split','split_group_id','common_eligible']
  if f[columns].to_dict('records')!=second[columns].to_dict('records'):raise ValueError('Reproduced sample/split mismatch')
  result['feature_reproduction']={'checks':check,'sample_splits_identical':True,'geographic_tolerance':'rtol 1e-5, atol 1e-4; masks exact','all_other_arrays_exact':True}
  save(work/'validation_result.json',result)
 print(json.dumps(result,indent=2))
