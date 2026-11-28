"""Run six small, isolated real-GPU smoke processes; estimate later full runs."""
import argparse,json,subprocess,time,os
from pathlib import Path
import yaml
from firesight.data.offline_review import sha256
from firesight.data.human_review_import import save
from firesight.models.resources import estimate_training

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--configs',default='configs/ablations/task9');p.add_argument('--output',required=True);p.add_argument('--steps',type=int,default=5);p.add_argument('--resume',action='store_true');a=p.parse_args()
 out=Path(a.output)
 if out.exists() and not a.resume:raise FileExistsError('Preserve previous smoke attempt; use a new attempt path')
 out.mkdir(parents=True,exist_ok=a.resume);results=[];started=time.perf_counter()
 source_hashes={str(x):sha256(x) for x in [Path('src/firesight/models/training.py'),Path('src/firesight/models/multimodal.py'),Path('src/firesight/data/model_dataset.py')]}
 for mode in ['image','image_lora','temporal','environment','image_environment','full']:
  cfg_path=Path(a.configs)/(mode+'.yaml');cfg=yaml.safe_load(cfg_path.read_text());dest=out/mode
  if a.resume and (dest/'result.json').exists():
   result=json.loads((dest/'result.json').read_text())
   if result['binding']['config']!=cfg:raise ValueError('Resume smoke configuration conflict')
  else:
   if dest.exists():raise ValueError('Unfinished smoke mode retained; use a new attempt path after investigation')
   command=[os.sys.executable,'scripts/train_ablation.py','--config',str(cfg_path),'--output',str(dest),'--steps',str(a.steps),'--warmup','2','--batch-size','2']
   with (out/(mode+'.log')).open('x') as log:
    run=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=False,timeout=900)
   if run.returncode:raise RuntimeError(f'{mode} smoke failed; inspect {out/(mode+".log")}')
   result=json.loads((dest/'result.json').read_text())
  results.append(result);print(mode,result['samples_per_second'],'samples/s','peak GPU',result['peak_allocated_GPU_bytes'],flush=True)
 estimates=[]
 for r in results:
  cfg=r['binding']['config'];dataset=Path(cfg['dataset_root']);summary=json.loads((dataset/'summary.json').read_text())['ablations'][r['mode']][cfg['cohort']]
  estimates.append(estimate_training(r,summary,cfg['epochs']))
 summary={'status':'COMPLETE','smoke_only':True,'full_ablation_runs_launched':False,'source_hashes':source_hashes,
          'slurm_job_id':os.getenv('SLURM_JOB_ID'),'wall_seconds':time.perf_counter()-started,'modes':[r['mode'] for r in results],
          'results':results,'training_estimates':estimates,'all_six_point_estimate_GPU_hours':sum(r['point_estimate_GPU_hours'] for r in estimates)}
 save(out/'summary.json',summary);print(json.dumps({k:v for k,v in summary.items() if k!='results'},indent=2))
