"""Render four fixed-schedule jobs and post-training evaluation. Plan only by default."""
import argparse,json,subprocess,math
from pathlib import Path
import yaml
from firesight.data.human_review_import import immutable
from firesight.models.experiment_plan import MODES,validate_configuration
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',default='configs/two_split.yaml');p.add_argument('--output',required=True);p.add_argument('--resources',required=True);p.add_argument('--submit',action='store_true');p.add_argument('--authorize-full-training',action='store_true');a=p.parse_args()
 if a.submit and not a.authorize_full_training:p.error('Full training is forbidden during dataset preparation')
 cfg=yaml.safe_load(Path(a.config).read_text());modes=tuple(cfg['training']['ablation_order'])
 if modes!=MODES:raise ValueError('Exactly four approved experiments required')
 estimates=json.loads(Path(a.resources).read_text());budget={r['mode']:r['reservation_minutes'] for r in estimates['modes']}
 out=Path(a.output);out.mkdir(parents=True,exist_ok=True);plan=[];previous=None
 prefix='''#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4,gpuA100x4
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
'''
 environment='''set -euo pipefail
cd /u/mmiovski/firesight
module load pytorch-conda/2.8
export PYTHONPATH=/u/mmiovski/firesight/src
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1
'''
 runroot='/work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1'
 for mode in modes:
  config=cfg['training']['config_root']+'/'+mode+'.yaml';current=yaml.safe_load(Path(config).read_text());validate_configuration(current)
  minutes=budget[mode];wall=f'{minutes//60:02d}:{minutes%60:02d}:00'
  script=prefix+f'#SBATCH --time={wall}\n#SBATCH --job-name=firesight-v4-{mode}\n'+environment+f'/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python scripts/train_fixed_ablation.py --config {config} --output {runroot}/{mode} --execute-training --authorize-full-training\n'
  path=out/(mode+'.sbatch');immutable(path,script);entry={'mode':mode,'script':str(path),'submitted':False,'epochs':20,'depends_on_representation':current['initialize_from'],'wall_minutes':minutes}
  if a.submit:
   command=['sbatch','--parsable']+(['--dependency=afterok:'+previous] if previous else [])+[str(path)]
   previous=subprocess.check_output(command,text=True).strip().split(';')[0];entry.update(submitted=True,job_id=previous)
  plan.append(entry)
 # Test evaluation is deferred until ALL fixed training jobs finish; never feeds subsequent stages.
 evaluation=prefix+'#SBATCH --time=02:00:00\n#SBATCH --job-name=firesight-v4-final-evaluation\n'+environment
 for mode in modes:
  config=cfg['training']['config_root']+'/'+mode+'.yaml';pred=runroot+'/'+mode+'/test_predictions.parquet'
  evaluation+=f'/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python scripts/predict_final_checkpoint.py --config {config} --checkpoint {runroot}/{mode}/final.pt --output {pred} --authorize-inference\n'
  evaluation+=f'/u/mmiovski/firesight/.venv/bin/python scripts/evaluate_combined_test.py --dataset /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split --predictions {pred} --output {runroot}/{mode}/combined_test_metrics.json\n'
 evalpath=out/'final_evaluation.sbatch';immutable(evalpath,evaluation);entry={'phase':'evaluation_only_after_all_training','script':str(evalpath),'submitted':False}
 if a.submit:
  jid=subprocess.check_output(['sbatch','--parsable','--dependency=afterok:'+previous,str(evalpath)],text=True).strip().split(';')[0];entry.update(submitted=True,job_id=jid)
 plan.append(entry);immutable(out/'plan.json',json.dumps(plan,indent=2)+'\n');print(json.dumps(plan,indent=2))
