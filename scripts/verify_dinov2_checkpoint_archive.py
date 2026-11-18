"""Export and verify completed Large checkpoints; inference only, never optimize."""
import argparse,json,os,gc,platform,importlib.metadata
from pathlib import Path
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run-root',required=True);p.add_argument('--model-root',required=True);p.add_argument('--dataset-root',required=True);p.add_argument('--output',required=True);p.add_argument('--training-commit',required=True);p.add_argument('--gpu-roundtrip',action='store_true');a=p.parse_args()
 import numpy as np,torch
 from torch.utils.data import DataLoader
 from firesight.models.inference_checkpoint import export_all,load_inference_checkpoint,MODES
 from firesight.models.multimodal import load_model
 from firesight.models.fixed_schedule import configure_trainability,apply_state
 from firesight.data.model_dataset import ModelDataset
 from firesight.data.offline_review import sha256
 out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 audit=export_all(a.run_root,a.model_root,a.dataset_root,out/'models',a.training_commit)
 audit['runtime']={'python':platform.python_version(),'torch':str(torch.__version__),'CUDA_runtime':str(torch.version.cuda),'packages':{name:importlib.metadata.version(name) for name in ['numpy','pandas','pyarrow','Pillow','PyYAML']},'snapshot_scope':'export-time environment; original scripts pinned pytorch-conda/2.8 and the training-task9 environment'}
 if a.gpu_roundtrip:
  if not torch.cuda.is_available() or not os.getenv('SLURM_JOB_ID'):raise RuntimeError('Bounded allocated GPU required')
  audit['inference_validation_device']=torch.cuda.get_device_name();audit['inference_validation_job_id']=os.environ['SLURM_JOB_ID']
  for mode in MODES:
   original_path=Path(a.run_root)/mode/'final.pt';before=sha256(original_path);c=torch.load(original_path,map_location='cpu',weights_only=True);cfg=c['binding']['config']
   dataset=ModelDataset(a.dataset_root,mode,'test','two_split');raw=next(iter(DataLoader(dataset,batch_size=2,num_workers=0)));batch={k:v.cuda() for k,v in raw.items()}
   model=load_model(mode,27,a.model_root,cfg['lora_rank'],cfg['lora_alpha']);configure_trainability(model,cfg);apply_state(model,c['parameter_state'],set(c['parameter_state']));model=model.cuda().eval()
   with torch.inference_mode(),torch.autocast('cuda',dtype=torch.bfloat16,enabled=torch.cuda.is_bf16_supported()):expected=model(batch).float().cpu()
   del model;gc.collect();torch.cuda.empty_cache()
   restored,metadata=load_inference_checkpoint(out/'models'/(mode+'.pt'),a.model_root);restored=restored.cuda().eval()
   with torch.inference_mode(),torch.autocast('cuda',dtype=torch.bfloat16,enabled=torch.cuda.is_bf16_supported()):actual=restored(batch).float().cpu()
   delta=float(torch.max(torch.abs(expected-actual)))
   if not torch.equal(actual,expected):raise ValueError('Checkpoint inference round-trip differs: '+mode)
   if sha256(original_path)!=before:raise ValueError('Original checkpoint changed')
   audit['models'][mode]['actual_gpu_model_reconstruction']={'status':'PASSED','samples':len(actual),'max_absolute_logit_difference':delta,'bitwise_identical_logits':True,'original_checkpoint_unchanged':True,'optimizer_steps_executed':0}
   del restored,batch,c;gc.collect();torch.cuda.empty_cache()
 audit['status']='PASSED'
 path=out/'checkpoint_audit.json'
 if path.exists() and json.loads(path.read_text())!=audit:raise FileExistsError('Preserve prior audit')
 path.write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit,indent=2))
