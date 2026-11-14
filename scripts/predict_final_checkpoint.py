"""Future inference only from a fixed final checkpoint; never optimize or select one."""
import argparse,json,os
from pathlib import Path
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--checkpoint',required=True);p.add_argument('--output',required=True);p.add_argument('--authorize-inference',action='store_true');a=p.parse_args()
 if not a.authorize_inference or os.getenv('FIRESIGHT_PREPARATION_ONLY')=='1':p.error('No actual model inference is allowed during preparation; explicit future inference authorization is required')
 import yaml,torch,pandas as pd
 from torch.utils.data import DataLoader
 from firesight.data.model_dataset import ModelDataset,verify_artifact
 from firesight.models.multimodal import load_model
 from firesight.models.fixed_schedule import apply_state,checkpoint_states,configure_trainability
 from firesight.models.representation_cache import prepare_frozen_cache
 from firesight.models.experiment_plan import validate_configuration
 from firesight.data.offline_review import sha256
 if not torch.cuda.is_available() or not os.getenv('SLURM_JOB_ID'):raise RuntimeError('Future inference requires an allocated GPU')
 cfg=yaml.safe_load(Path(a.config).read_text());validate_configuration(cfg);root=Path(cfg['dataset_root']);verify_artifact(root)
 checkpoint=torch.load(a.checkpoint,map_location='cpu',weights_only=True);binding=checkpoint['binding']
 if checkpoint.get('kind')!='fixed_schedule_final' or not checkpoint.get('training_complete') or checkpoint.get('epochs_completed')!=cfg['epochs'] or binding['config']!=cfg or binding['dataset_sha256']!=sha256(root/'checksums.json'):raise ValueError('Use only the predetermined final checkpoint for this exact experiment')
 model_root=Path(cfg['model_root'])
 if binding['model_spec_sha256']!=sha256(model_root/'model_sources.json'):raise ValueError('Pretrained source identity mismatch')
 spec=json.loads((model_root/'model_sources.json').read_text())
 if any(sha256(model_root/f['name'])!=f['sha256'] for f in spec['files']):raise ValueError('Model artifact checksum mismatch')
 data=ModelDataset(root,cfg['mode'],'test','two_split');model=load_model(cfg['mode'],data.geographic.shape[1],model_root,cfg['lora_rank'],cfg['lora_alpha'])
 configure_trainability(model,cfg)
 expected,_=checkpoint_states(model);apply_state(model,checkpoint['parameter_state'],set(expected));model=model.cuda().eval();rows=[]
 if cfg['use_frozen_cache']:
  data,_=prepare_frozen_cache(model,data,cfg['feature_cache_root'],{'dataset_sha256':binding['dataset_sha256'],'model_spec_sha256':binding['model_spec_sha256']},'test',batch_size=cfg['cache_batch_size'],workers=cfg['workers'])
 with torch.inference_mode():
  for raw in DataLoader(data,batch_size=cfg['batch_size'],num_workers=cfg['workers'],multiprocessing_context='spawn' if cfg['workers'] else None):
   batch={k:v.cuda() for k,v in raw.items()}
   with torch.autocast('cuda',dtype=torch.bfloat16,enabled=torch.cuda.is_bf16_supported()):prob=model(batch).float().softmax(-1)[:,1].cpu().numpy()
   for i,value in zip(raw['sample_id'].tolist(),prob):rows.append({'image_key':data.frame.at[i,'image_key'],'student_probability':float(value)})
 out=Path(a.output)
 if out.exists():raise FileExistsError('Preserve existing predictions')
 out.parent.mkdir(parents=True,exist_ok=True);pd.DataFrame(rows).to_parquet(out,index=False)
 sidecar={'checkpoint_sha256':sha256(Path(a.checkpoint)),'checkpoint_kind':'fixed_schedule_final','epochs_completed':cfg['epochs'],'mode':cfg['mode'],'dataset_sha256':sha256(root/'checksums.json'),'prediction_sha256':sha256(out),'decision_threshold':.5,'no_test_selection':True}
 out.with_suffix('.binding.json').write_text(json.dumps(sidecar,indent=2)+'\n')
