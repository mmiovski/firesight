"""Run one explicitly configured ablation. Default execution is bounded GPU smoke."""
import argparse,json
from pathlib import Path
import yaml
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--output',required=True);p.add_argument('--steps',type=int,default=5);p.add_argument('--warmup',type=int,default=2);p.add_argument('--batch-size',type=int);p.add_argument('--full-training',action='store_true');p.add_argument('--authorize-full-training',action='store_true');p.add_argument('--resume');a=p.parse_args()
 if a.full_training and not a.authorize_full_training:p.error('Full training is not authorized by Task 9; explicit future authorization is required')
 from firesight.models.training import run
 run(yaml.safe_load(Path(a.config).read_text()),a.output,smoke=not a.full_training,steps=a.steps,warmup=a.warmup,batch_size=a.batch_size,resume=a.resume,authorize_full_training=a.authorize_full_training)
