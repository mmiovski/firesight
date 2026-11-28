"""Plan a fixed-schedule experiment by default. Execution requires explicit training authorization."""
import argparse,json
from pathlib import Path
import yaml
from firesight.models.experiment_plan import describe
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--output');p.add_argument('--execute-training',action='store_true');p.add_argument('--authorize-full-training',action='store_true');p.add_argument('--resume');a=p.parse_args()
 cfg=yaml.safe_load(Path(a.config).read_text());plan=describe(cfg)
 if not a.execute_training:print(json.dumps(plan,indent=2))
 else:
  if not a.authorize_full_training or not a.output:p.error('Future full-training authorization and a new output path are required')
  from firesight.models.fixed_schedule import run
  run(cfg,a.output,authorize_training=True,resume=a.resume)
