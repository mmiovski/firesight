"""Bounded setup checks and NEW per-arm official cache copies. No Slurm calls."""
from pathlib import Path
import argparse,hashlib,json,shutil,time
import numpy as np,pandas as pd,yaml
from firesight.data.model_dataset import verify_artifact
from firesight.data.offline_review import sha256
from firesight.models.experiment_plan import validate_configuration
from firesight.models.supervision_control import DATASET_SHA,weight_plan


def main(a):
    started=time.time();plan=json.loads(Path(a.plan).read_text());root=Path(plan['root']);metadata=Path(a.output).parent
    # No existing stage may be touched or reused; previous completion cannot be mistaken for v2.
    for arm in plan['arms']:
        for c in arm['configs']:
            config=yaml.safe_load(Path(c['path']).read_text());validate_configuration(config)
            if sha256(Path(c['path']))!=c['sha256']:raise ValueError('Configuration changed')
            if (Path(arm['root'])/config['mode']).exists():raise FileExistsError('Existing v2 stage: '+config['mode'])
    cfg=yaml.safe_load(Path(plan['arms'][0]['configs'][0]['path']).read_text());dataset=Path(cfg['dataset_root']);assert sha256(dataset/'checksums.json')==DATASET_SHA;data=verify_artifact(dataset);frame=pd.read_parquet(dataset/'samples.parquet');tr=frame[frame.split.eq('train')]
    if len(tr)!=15945 or frame.split.eq('test').sum()!=7928:raise ValueError('Dataset allocation changed')
    if shutil.disk_usage(root.parent).free<8*1024**3:raise RuntimeError('At least 8 GiB free storage required')
    model=Path(cfg['model_root']);spec=json.loads((model/'model_sources.json').read_text());model_files=[]
    for f in spec['files']:
        if sha256(model/f['name'])!=f['sha256']:raise ValueError('Pretrained source changed')
        model_files.append({'name':f['name'],'sha256':f['sha256'],'bytes':(model/f['name']).stat().st_size})
    weights=[]
    for arm in plan['arms']:
        control=yaml.safe_load(Path(arm['configs'][0]['path']).read_text())['controlled_supervision'];weights.append(weight_plan(tr,control));(Path(arm['root'])/'logs').mkdir(parents=True,exist_ok=True)
    # Native data were previously fully validated; only bounded representative reads here.
    native=[]
    for (_,group) in frame[frame.split.isin(['train','test'])].groupby(['split','kind','human_annotation_available']):
        r=group.iloc[0];p=Path(r.native_path)
        if sha256(p)!=r.member_sha256:raise ValueError('Representative source image changed')
        native.append({'image_key':r.image_key,'sha256':r.member_sha256})
    caches=[];source=Path('/work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/representation_cache')
    for f in source.glob('*/manifest.json'):
        m=json.loads(f.read_text());b=m['binding']
        if b['kind']!='vision' or b['representation_sha256']!=hashlib.sha256(b'').hexdigest():continue
        if b['dataset_sha256']!=DATASET_SHA or b['model_spec_sha256']!=sha256(model/'model_sources.json'):raise ValueError('Official cache binding changed')
        for name,h in m['checksums'].items():
            if sha256(f.parent/name)!=h:raise ValueError('Source official cache changed')
        for arm in plan['arms']:
            dest=Path(arm['root'])/'representation_cache'/f.parent.name
            if not dest.exists():shutil.copytree(f.parent,dest)
            if sha256(dest/'manifest.json')!=sha256(f) or any(sha256(dest/n)!=h for n,h in m['checksums'].items()):raise ValueError('Copied cache differs')
            caches.append({'arm':arm['arm'],'partition':b['partition'],'source':str(f.parent),'destination':str(dest),'bytes':sum(p.stat().st_size for p in dest.iterdir() if p.is_file()),'source_unmodified':True,'official_unsupervised_features_only':True})
    if len(caches)!=4:raise ValueError('Two official frozen cache partitions required per arm')
    result={'status':'PASSED','dataset':data,'dataset_sha256':DATASET_SHA,'model_spec_sha256':sha256(model/'model_sources.json'),'model_files':model_files,'native_checks':native,'arms':weights,'cache_copies':caches,'storage':{'free_bytes':shutil.disk_usage(root).free,'required_headroom_bytes':8*1024**3},'seconds':time.time()-started,'jobs_submitted':False}
    path=Path(a.output)
    if path.exists():raise FileExistsError('Preserve preflight receipt')
    path.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ['model_files','cache_copies','native_checks']}))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plan',default='experiments/dinov2_large/v2_supervision/plan.json');p.add_argument('--output',required=True);main(p.parse_args())
