"""Construct provenance-bound multimodal alignment. Reuses acquired sources; never launches training."""
import argparse,json
from pathlib import Path
import yaml
from firesight.data.multimodal import construct
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',default='configs/multimodal.yaml');p.add_argument('--prepared-samples');p.add_argument('--output');p.add_argument('--metadata');a=p.parse_args()
 repo=Path(__file__).resolve().parents[1];cfg=yaml.safe_load((repo/a.config).read_text());construct(repo,cfg,prepared_samples=a.prepared_samples,output=a.output,metadata=a.metadata)
