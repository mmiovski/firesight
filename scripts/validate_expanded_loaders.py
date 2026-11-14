"""Exercise all four approved models' dataset indexes and report paired support."""
import argparse,json
from pathlib import Path
import numpy as np
from firesight.data.model_dataset import ModelDataset,verify_artifact
from firesight.data.expanded_dataset import APPROVED_MODES
from firesight.data.human_review_import import save
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--output',required=True);a=p.parse_args();probes=[]
 for mode in APPROVED_MODES:
  for cohort in ['expanded','human_only']:
   for split in ['train','validation','test']:
    dataset=ModelDataset(a.root,mode,split,cohort)
    if not len(dataset):raise ValueError('Empty approved-model partition '+mode+' '+cohort+' '+split)
    for k in sorted(set([0,len(dataset)//2,len(dataset)-1])):
     sample=dataset[k]
     if not all(np.isfinite(sample[n]).all() for n in ['images','weather','geographic','temporal_ages']):raise ValueError('Nonfinite model input')
     if sample['label'] not in (0,1):raise ValueError('Nonbinary supervised target')
    probes.append({'mode':mode,'cohort':cohort,'split':split,'samples':len(dataset),'probes':3})
 save(Path(a.output),{'status':'PASSED','integrity':verify_artifact(a.root),'partitions':probes});print(json.dumps(probes,indent=2))
