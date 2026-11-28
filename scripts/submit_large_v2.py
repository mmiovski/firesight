"""Render/submit two frozen-stage chains ONCE. Never query or monitor Slurm status."""
import argparse,json,os,re,subprocess
from pathlib import Path
from firesight.models.experiment_plan import MODES
from firesight.data.offline_review import sha256

TIMES={'image':'02:00:00','image_lora':'07:00:00','temporal_lora':'02:30:00','full_lora_gate':'01:15:00','evaluation':'02:00:00'}

def render(plan,release,metadata):
    release=Path(release);metadata=Path(metadata);jobs=[]
    for arm in plan['arms']:
        name=Path(arm['root']).name
        for mode in [*MODES,'evaluation']:
            key=name+'_'+mode;output=arm['root']+'/logs/%x-%j';config_dir='configs/ablations/large_v2/'+name
            if mode=='evaluation':
                command=f'"$PY" scripts/evaluate_large_v2.py --configs {config_dir}'
                if arm['arm']=='B':command+=' --control-root '+plan['arms'][0]['root']
            else:command=f'"$PY" scripts/train_fixed_ablation.py --config {config_dir}/{mode}.yaml --output {arm["root"]}/{mode} --execute-training --authorize-full-training'
            body=f'''#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4,gpuA100x4
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time={TIMES[mode]}
#SBATCH --job-name=firesight-v2-{arm['arm']}-{mode}
#SBATCH --output={output}.out
#SBATCH --error={output}.err
set -euo pipefail
unset FIRESIGHT_PREPARATION_ONLY
export PYTHONDONTWRITEBYTECODE=1
module load pytorch-conda/2.8
cd {release}
export PYTHONPATH={release}/src
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1
PY=/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python
"$PY" scripts/verify_large_v2_release.py --release {release} --manifest {metadata}/release_manifest.json --policy {metadata}/calibration_policy.json
{command}
'''
            jobs.append({'key':key,'arm':arm['arm'],'mode':mode,'script_name':key+'.sbatch','body':body,'resources':{'account':'bidb-delta-gpu','partitions':['gpuA40x4','gpuA100x4'],'gpus':1,'cpus':8,'memory_GB':48,'walltime':TIMES[mode]},'output_root':arm['root']})
    return jobs


def submit_once(jobs,folder,*,runner=subprocess.run):
    """Durable receipt before/after each sbatch. Ambiguous failures never auto-retry."""
    folder=Path(folder);receipt=folder/'submission.json'
    with receipt.open('x') as f:json.dump({'status':'STARTED','jobs':[],'monitoring':False},f)
    records=[];ids={}
    def persist(status):
        tmp=receipt.with_suffix('.json.part');tmp.write_text(json.dumps({'status':status,'jobs':records,'monitoring':False},indent=2)+'\n');tmp.replace(receipt)
    for job in jobs:
        arm=job['arm'];mode=job['mode'];prefix=Path(job['output_root']).name;dependencies=[]
        if mode=='evaluation':
            dependencies=[ids[prefix+'_full_lora_gate']]
            if arm=='B':dependencies.append(ids['arm_a_control_evaluation'])
        elif mode!='image':dependencies=[ids[prefix+'_'+MODES[MODES.index(mode)-1]]]
        script=folder/job['script_name']
        if script.read_text()!=job['body']:raise ValueError('Submitted script differs from validated plan')
        command=['sbatch','--parsable']+(['--dependency=afterok:'+':'.join(dependencies)] if dependencies else [])+[str(script)]
        record={k:v for k,v in job.items() if k!='body'};record.update(command=command,dependencies=dependencies,script_sha256=sha256(script),status='SUBMITTING');records.append(record);persist('SUBMITTING')
        try:
            answer=runner(command,capture_output=True,text=True,check=True);value=answer.stdout.strip().split(';')[0]
            if not re.fullmatch('[0-9]+',value):raise RuntimeError('Ambiguous sbatch response: '+answer.stdout)
        except Exception as error:
            record.update(status='FAILED_OR_AMBIGUOUS_NO_RETRY',error=str(error),acceptance_stdout=getattr(error,'stdout',None),acceptance_stderr=getattr(error,'stderr',None));persist('STOPPED');raise
        ids[job['key']]=value;record.update(status='ACCEPTED',job_id=value,acceptance_stdout=answer.stdout,acceptance_stderr=answer.stderr);persist('SUBMITTING')
    persist('ALL_SUBMISSIONS_ACCEPTED');return records

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--release',required=True);p.add_argument('--metadata',required=True);p.add_argument('--execute',action='store_true');a=p.parse_args()
    plan=json.loads((Path(a.release)/'experiments/dinov2_large/v2/provenance/experimental_plan.json').read_text());folder=Path(a.metadata);folder.mkdir(parents=True,exist_ok=True);jobs=render(plan,a.release,a.metadata)
    for job in jobs:
        path=folder/job['script_name']
        if path.exists() and path.read_text()!=job['body']:raise FileExistsError(path)
        if not path.exists():path.write_text(job['body'])
    if a.execute:print(json.dumps(submit_once(jobs,folder),indent=2))
    else:print(json.dumps([{k:v for k,v in j.items() if k!='body'} for j in jobs],indent=2))
