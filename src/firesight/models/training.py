"""Bounded GPU smoke tests and explicit future training; never submit jobs here."""
from pathlib import Path
import json,os,time,random,math,gc
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from firesight.data.model_dataset import ModelDataset,verify_artifact
from firesight.data.offline_review import sha256
from firesight.evaluation.metrics import classification_metrics
from .multimodal import load_model


def trainable_state(model):
    names={name for name,p in model.named_parameters() if p.requires_grad}
    return {name:value.detach().cpu().clone() for name,value in model.state_dict().items() if name in names}


def restore_trainable(model,state):
    names={name for name,p in model.named_parameters() if p.requires_grad}
    if set(state)!=names:raise ValueError('Checkpoint trainable parameter schema mismatch')
    current=model.state_dict();current.update(state);model.load_state_dict(current,strict=True)


def run(config,output,*,smoke=True,steps=5,warmup=2,batch_size=None,resume=None,authorize_full_training=False):
    if not smoke and not authorize_full_training:raise ValueError('Full training requires explicit future execution authorization')
    if not torch.cuda.is_available():raise RuntimeError('Task 9 smoke test requires an allocated CUDA GPU')
    if smoke and not 1<=steps<=10:raise ValueError('Smoke test is bounded to 1–10 measured optimization steps')
    root=Path(config['dataset_root']);model_root=Path(config['model_root']);out=Path(output)
    if out.exists() and not resume:raise FileExistsError('Do not overwrite an existing experiment')
    out.mkdir(parents=True,exist_ok=bool(resume))
    integrity=verify_artifact(root)
    seed=int(config['seed']);random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark=False;torch.backends.cudnn.deterministic=True
    torch.use_deterministic_algorithms(True,warn_only=True)
    device=torch.device('cuda');dtype=torch.bfloat16;use_amp=torch.cuda.is_bf16_supported()
    mode=config['mode'];cohort=config.get('cohort','common');batch_size=batch_size or config['batch_size']
    training=ModelDataset(root,mode,'train',cohort);validation=ModelDataset(root,mode,'validation',cohort)
    generator=torch.Generator().manual_seed(seed)
    loader=DataLoader(training,batch_size=batch_size,shuffle=True,generator=generator,num_workers=config['workers'],pin_memory=True,
                      persistent_workers=config['workers']>0,drop_last=False,multiprocessing_context='spawn' if config['workers']>0 else None)
    valid_loader=DataLoader(validation,batch_size=batch_size,shuffle=False,num_workers=min(config['workers'],2),pin_memory=True,multiprocessing_context='spawn' if config['workers']>0 else None)
    spec=json.loads((model_root/'model_sources.json').read_text())
    for file in spec['files']:
        if sha256(model_root/file['name'])!=file['sha256']:raise ValueError('Pinned official model artifact changed')
    started=time.perf_counter();load_start=started
    model=load_model(mode,training.geographic.shape[1],model_root,config['lora_rank'],config['lora_alpha']).to(device)
    torch.cuda.synchronize();load_seconds=time.perf_counter()-load_start
    if model.backbone is not None and sum(p.numel() for p in model.backbone.parameters())<300_000_000:raise ValueError('Smoke model is not actual DINOv2-Large')
    lora=[p for name,p in model.named_parameters() if p.requires_grad and name.startswith('backbone.')]
    other=[p for name,p in model.named_parameters() if p.requires_grad and not name.startswith('backbone.')]
    groups=[{'params':other,'lr':config['learning_rate']}]
    if lora:groups.append({'params':lora,'lr':config['lora_learning_rate']})
    optimizer=torch.optim.AdamW(groups,weight_decay=config['weight_decay'])
    counts=np.bincount(training.frame.iloc[training.indices].label.astype(int),minlength=2)
    if np.any(counts==0):raise ValueError('Training split must contain both classes')
    weights=torch.tensor(counts.sum()/(2*counts),device=device,dtype=torch.float32)
    criterion=nn.CrossEntropyLoss(weight=weights,reduction='none')
    binding={'mode':mode,'cohort':cohort,'dataset_checksums_sha256':sha256(root/'checksums.json'),
             'model_spec_sha256':sha256(model_root/'model_sources.json'),'seed':seed,'config':config}
    first_epoch=0;best=-math.inf
    if resume:
        checkpoint=torch.load(resume,map_location='cpu',weights_only=True)
        if checkpoint['binding']!=binding:raise ValueError('Resume input/configuration conflict')
        restore_trainable(model,checkpoint['trainable_state']);optimizer.load_state_dict(checkpoint['optimizer'])
        first_epoch=checkpoint['epoch']+1;best=checkpoint['best_validation_auroc']
        torch.set_rng_state(checkpoint['torch_rng']);generator.set_state(checkpoint['loader_rng'])
        if 'cuda_rng' in checkpoint:torch.cuda.set_rng_state_all(checkpoint['cuda_rng'])
    def device_batch(batch):return {key:value.to(device,non_blocking=True) for key,value in batch.items()}
    def step(batch):
        optimizer.zero_grad(set_to_none=True)
        with torch.autocast('cuda',dtype=dtype,enabled=use_amp):
            logits=model(batch);loss=(criterion(logits.float(),batch['label'])*batch['weight']).mean()
        if not torch.isfinite(loss):raise ValueError('Nonfinite training loss')
        loss.backward();norm=nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1.)
        if not torch.isfinite(norm):raise ValueError('Nonfinite gradients')
        optimizer.step()
        return float(loss.detach())
    def evaluate(limit=None):
        model.eval();labels=[];probabilities=[];t=time.perf_counter()
        with torch.no_grad():
            for j,batch in enumerate(valid_loader):
                if limit is not None and j>=limit:break
                batch=device_batch(batch)
                with torch.autocast('cuda',dtype=dtype,enabled=use_amp):prob=model(batch).float().softmax(-1)[:,1]
                labels.extend(batch['label'].cpu().tolist());probabilities.extend(prob.cpu().tolist())
        torch.cuda.synchronize()
        return classification_metrics(labels,probabilities),time.perf_counter()-t
    torch.cuda.reset_peak_memory_stats();losses=[];durations=[];measured_samples=0
    optimizer_steps=0
    if smoke:
        iterator=iter(loader);model.train()
        before={name:p.detach().clone() for name,p in model.named_parameters() if p.requires_grad}
        for j in range(warmup+steps):
            torch.cuda.synchronize();t=time.perf_counter()
            try:raw=next(iterator)
            except StopIteration:iterator=iter(loader);raw=next(iterator)
            batch=device_batch(raw);loss=step(batch);optimizer_steps+=1;torch.cuda.synchronize()
            if j>=warmup:durations.append(time.perf_counter()-t);measured_samples+=len(batch['label']);losses.append(loss)
        changed=any(not torch.equal(before[name],p.detach()) for name,p in model.named_parameters() if name in before)
        if not changed:raise ValueError('Optimization did not update trainable parameters')
        if mode in ['image_lora','temporal_lora','full_lora_gate'] and not any(not torch.equal(before[name],p.detach()) for name,p in model.named_parameters() if name in before and name.startswith('backbone.')):raise ValueError('LoRA weights did not update')
        validation_result,evaluation_seconds=evaluate(limit=2)
        checkpoint={'binding':binding,'trainable_state':trainable_state(model),'smoke_only':True,'optimizer_steps':optimizer_steps}
        torch.save(checkpoint,out/'smoke-checkpoint.pt')
        saved=torch.load(out/'smoke-checkpoint.pt',weights_only=True,map_location='cpu')['trainable_state']
        with torch.no_grad():
            for p in model.parameters():
                if p.requires_grad:p.zero_()
        restore_trainable(model,saved)
        if any(not torch.equal(value,model.state_dict()[name].cpu()) for name,value in saved.items()):raise ValueError('Checkpoint restoration mismatch')
        best=None
    else:
        history=[];stale=0
        for epoch in range(first_epoch,config['epochs']):
            model.train();epoch_losses=[]
            for raw in loader:
                t=time.perf_counter();batch=device_batch(raw);epoch_losses.append(step(batch));optimizer_steps+=1
                torch.cuda.synchronize();durations.append(time.perf_counter()-t);measured_samples+=len(batch['label'])
            metrics,evaluation_seconds=evaluate();score=metrics['auroc'];score=-math.inf if score is None else score
            improved=score>best
            if improved:best=score;stale=0
            else:stale+=1
            checkpoint={'binding':binding,'trainable_state':trainable_state(model),'optimizer':optimizer.state_dict(),
                        'epoch':epoch,'best_validation_auroc':best,'torch_rng':torch.get_rng_state(),'cuda_rng':torch.cuda.get_rng_state_all(),'loader_rng':generator.get_state()}
            torch.save(checkpoint,out/'latest.pt')
            if improved:torch.save(checkpoint,out/'best.pt')
            history.append({'epoch':epoch,'train_loss':float(np.mean(epoch_losses)),'validation':metrics})
            (out/'history.json').write_text(json.dumps(history,indent=2))
            if stale>=config.get('early_stopping_patience',5):break
        validation_result=history[-1]['validation'];losses=[x['train_loss'] for x in history]
    peak=torch.cuda.max_memory_allocated();total=time.perf_counter()-started
    result={'status':'COMPLETE','mode':mode,'smoke_only':smoke,'actual_backbone':'dinov2_vitl14' if mode!='environment' else None,
            'backbone_source_commit':spec['commit'],'backbone_parameters':sum(p.numel() for p in model.backbone.parameters()) if model.backbone else 0,
            'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad),'lora_layers':model.lora_layers,
            'device':torch.cuda.get_device_name(),'torch_version':torch.__version__,'cuda_version':torch.version.cuda,
            'python_version':__import__('sys').version,'numpy_version':np.__version__,
            'pandas_version':__import__('pandas').__version__,'Pillow_version':__import__('PIL').__version__,'autocast':'bfloat16' if use_amp else 'float32',
            'batch_size':batch_size,'workers':config['workers'],'warmup_steps':warmup if smoke else 0,
            'measured_steps':len(durations),'measured_samples':measured_samples,'optimizer_steps':optimizer_steps,
            'samples_per_second':measured_samples/sum(durations),'step_seconds':durations,'losses':losses,
            'model_load_seconds':load_seconds,'process_work_seconds':total,'peak_allocated_GPU_bytes':peak,
            'validation_probe':validation_result,'validation_probe_seconds':evaluation_seconds,
            'validation_probe_is_scientific_performance_estimate':False if smoke else True,
            'test_split_used_for_training_or_selection':False,'dataset_integrity':integrity,'binding':binding,
            'checkpoint_restoration_passed':True if smoke else None,'full_ablation_run':not smoke}
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='binding'},indent=2),flush=True)
    return result
