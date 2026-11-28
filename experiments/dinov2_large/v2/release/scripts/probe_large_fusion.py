"""INFERENCE ONLY: cached frozen Large v1 representations, no optimizer/backward.

A bounded allocated GPU probe. Never writes a checkpoint or feature cache. Perturbations
are out-of-distribution sensitivity checks, not retrained ablations or causal effects.
"""
import argparse,json,hashlib,time
from pathlib import Path
import numpy as np,pandas as pd
import torch
from torch import nn

MODES=['image','image_lora','temporal_lora','full_lora_gate']
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def digest(state,kind):
 h=hashlib.sha256()
 for name,v in sorted(state.items()):
  if name.startswith('backbone.') and name.endswith(('.a','.b')) or kind=='temporal' and name.startswith('time_gru.'):
   a=v.detach().cpu().contiguous().numpy();h.update(name.encode());h.update(str(a.dtype).encode());h.update(str(a.shape).encode());h.update(a.tobytes())
 return h.hexdigest()
def head(d):return nn.Sequential(nn.LayerNorm(d),nn.Linear(d,128),nn.GELU(),nn.Dropout(.1),nn.Linear(128,2))
def load_modules(state,mode,device):
 modules={'head':head(224 if mode=='full_lora_gate' else 128 if mode=='temporal_lora' else 1024)}
 if mode in ['temporal_lora','full_lora_gate']:modules['time_gru']=nn.GRU(1026,128,batch_first=True)
 if mode=='full_lora_gate':modules.update(weather_gru=nn.GRU(16,64,batch_first=True),geo_encoder=nn.Sequential(nn.Linear(54,32),nn.GELU()),fusion_gate=nn.Sequential(nn.Linear(224,224),nn.Sigmoid()))
 expected={prefix+'.'+k for prefix,m in modules.items() for k in m.state_dict()};actual={k for k in state if not k.startswith('backbone.')}
 if expected!=actual:raise ValueError('Unexpected non-vision checkpoint schema')
 for prefix,m in modules.items():
  m.load_state_dict({k[len(prefix)+1:]:v for k,v in state.items() if k.startswith(prefix+'.')},strict=True);m.to(device).eval().requires_grad_(False)
 return modules

def main(a):
 started=time.time();root=Path(a.dataset);out=Path(a.output)
 if out.exists():raise FileExistsError('Preserve existing diagnostic run')
 out.mkdir(parents=True);checks={root/k:v for k,v in json.loads((root/'checksums.json').read_text()).items()}
 states={};checkpoint_paths={m:Path(a.models)/(m+'.pt') for m in MODES}
 for m,p in checkpoint_paths.items():
  checks[p]=sha(p);states[m]=torch.load(p,map_location='cpu',weights_only=True)['parameter_state']
 caches={}
 for p in Path(a.cache).glob('*/manifest.json'):
  manifest=json.loads(p.read_text());checks[p]=sha(p)
  for name,h in manifest['checksums'].items():checks[p.parent/name]=h
  ids=np.load(p.parent/'indices.npy');values=np.load(p.parent/'values.npy',mmap_mode='r');b=manifest['binding']
  if b['dataset_sha256']!=sha(root/'checksums.json'):raise ValueError('Cache dataset binding')
  if values.shape!=(len(ids),manifest['dimension']) or not np.isfinite(values).all() or len(np.unique(ids))!=len(ids):raise ValueError('Invalid frozen cache')
  if hashlib.sha256(np.asarray(ids,dtype='<i8').tobytes()).hexdigest()!=b['indices_sha256']:raise ValueError('Cache row digest')
  full=np.full((42416,manifest['dimension']),np.nan,np.float32);full[ids]=values;caches[b['kind'],b['partition'],b['representation_sha256']]=full
 for p,h in checks.items():
  if sha(p)!=h:raise ValueError('Input checksum: '+str(p))
 df=pd.read_parquet(root/'samples.parquet');assert len(df)==42416
 arrays={k:np.load(root/(k+'.npy'),mmap_mode='r') for k in ['weather','weather_mask','geographic','geographic_mask','temporal_indices','temporal_ages_s']};norm=json.loads((root/'normalization.json').read_text())
 device='cuda' if torch.cuda.is_available() else 'cpu';torch.set_num_threads(4);torch.manual_seed(20261118)
 rows=[];summaries=[]
 with torch.inference_mode():
  for mode in MODES:
   modules=load_modules(states[mode],mode,device)
   for split in ['train','test']:
    indices=np.flatnonzero(df.split.eq(split));vision=caches.get(('vision',split,digest(states[mode],'vision')));temporal=caches.get(('temporal',split,digest(states[mode],'temporal')))
    if mode in ['image','image_lora'] and vision is None or mode in ['temporal_lora','full_lora_gate'] and temporal is None:raise ValueError('Representation binding mismatch')
    # Downstream causal-removal check uses the identical frozen LoRA representation.
    if mode in ['temporal_lora','full_lora_gate'] and vision is None:raise ValueError('Missing context vision cache')
    for start in range(0,len(indices),2):
     ids=indices[start:start+2]
     def tensor(x):return torch.as_tensor(np.array(x),device=device)
     x=tensor(vision[ids]) if mode in ['image','image_lora'] else tensor(temporal[ids])
     probes={'reference':x}
     if mode in ['temporal_lora','full_lora_gate'] and split=='test':
      ctx=arrays['temporal_indices'][ids];mask=ctx>=0;emb=vision[np.maximum(ctx,0)];emb=np.where(mask[...,None],emb,0);ages=np.nan_to_num(arrays['temporal_ages_s'][ids])/180.
      if not np.isfinite(emb).all():raise ValueError('Missing causal cached frame')
      mask[:,:-1]=False;ages=np.array(ages);ages[:,:-1]=0
      seq=torch.cat([tensor(emb)*tensor(mask)[...,None],tensor(mask)[...,None],tensor(ages)[...,None]],-1).float();_,s=modules['time_gru'](seq);probes['anchor_only']=s[-1]
     def encoded(name,missing=False):
      values=np.array(arrays[name][ids]);mask=np.array(arrays[name+'_mask'][ids]);n=norm[name]
      values=np.where(mask,(values-np.array(n['mean'],np.float32))/np.array(n['std'],np.float32),0).astype(np.float32)
      if missing:values[:]=0;mask[:]=False
      cat=torch.cat([tensor(values),tensor(mask).to(torch.float32)],-1)
      return modules['weather_gru'](cat)[1][-1] if name=='weather' else modules['geo_encoder'](cat)
     with torch.autocast('cuda',dtype=torch.bfloat16,enabled=device=='cuda'):
      if mode=='full_lora_gate':
       # GRU weather is explicitly FP32 in original model.
       with torch.autocast('cuda',enabled=False):weather=encoded('weather');weather_missing=encoded('weather',True)
       geo=encoded('geographic');geo_missing=encoded('geographic',True)
       combined=torch.cat([x,weather,geo],-1);gate=modules['fusion_gate'](combined);base=modules['head'](combined*gate).float().softmax(-1)[:,1]
       candidates={'reference':base}
       if split=='test':
        for key,w,g,t in [('weather_missing',weather_missing,geo,x),('geo_missing',weather,geo_missing,x),('both_missing',weather_missing,geo_missing,x),('anchor_only',weather,geo,probes['anchor_only'])]:
         z=torch.cat([t,w,g],-1);candidates[key]=modules['head'](z*modules['fusion_gate'](z)).float().softmax(-1)[:,1]
        candidates['gate_unity']=modules['head'](combined).float().softmax(-1)[:,1]
       gate_np=gate.float().cpu().numpy();z_np=(combined*gate).float().cpu().numpy()
      else:candidates={key:modules['head'](value).float().softmax(-1)[:,1] for key,value in probes.items()}
     for j,idx in enumerate(ids):
      r={'row_index':int(idx),'image_key':df.iloc[idx].image_key,'split':split,'mode':mode,**{key:float(v[j]) for key,v in candidates.items()}}
      if mode=='full_lora_gate':
       for name,l,h in [('temporal',0,128),('weather',128,192),('geo',192,224)]:
        g=gate_np[j,l:h];r.update({name+'_gate_mean':float(g.mean()),name+'_gate_p10':float(np.quantile(g,.1)),name+'_gate_p90':float(np.quantile(g,.9)),name+'_gate_saturated_fraction':float(((g<.05)|(g>.95)).mean()),name+'_gated_rms':float(np.sqrt(np.mean(z_np[j,l:h]**2)))})
      rows.append(r)
   del modules
 for p,h in checks.items():
  if sha(p)!=h:raise ValueError('Input changed during probe: '+str(p))
 result=pd.DataFrame(rows);result.to_parquet(out/'probe_predictions.parquet',index=False)
 binding={'training':False,'optimizer_or_backward':False,'checkpoint_writes':False,'input_hashes_before_and_after':{str(p):h for p,h in checks.items()},'input_count':len(checks),'all_input_hashes_unchanged':True,'device':device,'gpu':torch.cuda.get_device_name() if device=='cuda' else None,'seconds':time.time()-started,'probe_rows':len(result),'notes':'Cached FP32 vision for Stage 2 differs from original BF16 forward. Compare probe vs original; perturbations use probe reference. Dropout off. Not retrained ablations or causal modality importance.'}
 (out/'binding.json').write_text(json.dumps(binding,indent=2)+'\n');print(json.dumps({k:v for k,v in binding.items() if k!='input_hashes_before_and_after'}))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for key in ['dataset','models','cache','output']:p.add_argument('--'+key,required=True)
 main(p.parse_args())
