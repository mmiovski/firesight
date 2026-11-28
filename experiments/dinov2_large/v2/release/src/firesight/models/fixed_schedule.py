"""Future execution only: binary soft supervision, fixed epochs, no validation access."""
from pathlib import Path
import json,os,time
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from firesight.data.model_dataset import ModelDataset,verify_artifact
from firesight.data.offline_review import sha256
from .multimodal import load_model
from .experiment_plan import validate_configuration,STAGE_POLICY,TRAINABLE
from .representation_cache import prepare_frozen_cache

MODES=('image','image_lora','temporal_lora','full_lora_gate')
PARENTS={'temporal_lora':'image_lora','full_lora_gate':'temporal_lora'}


def binary_soft_loss(logits,target,weights):
    if logits.ndim!=2 or logits.shape[1]!=2 or target.shape!=weights.shape or target.shape!=(len(logits),):raise ValueError('Strict binary target shape required')
    if not torch.isfinite(target).all() or not torch.all((target>=0)&(target<=1)):raise ValueError('Binary probability targets must be in [0,1]')
    if not torch.isfinite(weights).all() or not torch.all(weights>0):raise ValueError('Every training example requires positive weight')
    loss=nn.functional.binary_cross_entropy_with_logits(logits[:,1].float()-logits[:,0].float(),target.float(),reduction='none')
    # Fixed batch mean preserves weak-label attenuation, even in an all-uncertain minibatch.
    return (loss*weights).mean()


def representation_keys(model):
    return {k for k in model.state_dict() if k.startswith('backbone.') and k.endswith(('.a','.b')) or k.startswith('time_gru.')}


def checkpoint_states(model):
    names={n for n,p in model.named_parameters() if p.requires_grad}|representation_keys(model)
    state={k:v.detach().cpu().clone() for k,v in model.state_dict().items() if k in names}
    return state,{k:v for k,v in state.items() if k in representation_keys(model)}


def apply_state(model,state,expected_keys):
    if set(state)!=set(expected_keys):raise ValueError('Checkpoint parameter membership mismatch')
    current=model.state_dict()
    for key,value in state.items():
        if key not in current or current[key].shape!=value.shape or current[key].dtype!=value.dtype:raise ValueError('Checkpoint shape/dtype mismatch: '+key)
    current.update(state);model.load_state_dict(current,strict=True)


def transfer_parent(model,checkpoint,mode,dataset_sha,model_spec_sha,required_epochs,lora_rank=8,lora_alpha=16,expected_control=None):
    expected=PARENTS.get(mode)
    if expected is None:raise ValueError('This stage has no predecessor')
    binding=checkpoint.get('binding',{})
    if checkpoint.get('kind')!='fixed_schedule_final' or not checkpoint.get('training_complete') or checkpoint.get('smoke_only',False):raise ValueError('A complete final fixed-schedule predecessor is required')
    if binding.get('mode')!=expected or binding.get('dataset_sha256')!=dataset_sha or binding.get('model_spec_sha256')!=model_spec_sha:raise ValueError('Predecessor mode/data/model identity mismatch')
    parent_config=binding.get('config',{})
    if parent_config.get('controlled_supervision')!=expected_control:raise ValueError('Cross-arm supervision lineage mismatch')
    validate_configuration(parent_config)
    if parent_config['mode']!=expected or checkpoint.get('stage_policy')!=STAGE_POLICY:raise ValueError('Predecessor stage policy mismatch')
    if expected=='temporal_lora' and checkpoint.get('frozen_representations_unchanged') is not True:raise ValueError('Predecessor freezing proof missing')
    if parent_config.get('lora_rank')!=lora_rank or parent_config.get('lora_alpha')!=lora_alpha:raise ValueError('Predecessor LoRA configuration mismatch')
    if checkpoint.get('epochs_completed')!=required_epochs:raise ValueError('Predecessor schedule incomplete')
    keys=representation_keys(model)
    if mode=='temporal_lora':keys={k for k in keys if k.startswith('backbone.')}
    state=checkpoint['representation_state']
    if set(state)!=keys:raise ValueError('Missing/extra transferred LoRA or temporal representation')
    apply_state(model,state,keys)
    model.configure_frozen_stage()
    return {'from_mode':expected,'copied_keys':sorted(keys),'heads_reinitialized':True,'continued_joint_adaptation':False,'inherited_representations_frozen':True}


def configure_trainability(model,config):
    validate_configuration(config);model.configure_frozen_stage()
    names=[];parts=set()
    for name,param in model.named_parameters():
        if not param.requires_grad:continue
        part='backbone_lora' if name.startswith('backbone.') and name.endswith(('.a','.b')) else name.split('.')[0]
        if part not in TRAINABLE[config['mode']]:raise ValueError('Unexpected trainable parameter: '+name)
        parts.add(part);names.append(name)
    if parts!=set(TRAINABLE[config['mode']]):raise ValueError('Required trainable component missing')
    return names


def frozen_representations(model):
    parameters=dict(model.named_parameters())
    return {k:v.detach().cpu().clone() for k,v in model.state_dict().items() if k in representation_keys(model) and not parameters[k].requires_grad}


def assert_frozen_unchanged(model,reference):
    current=model.state_dict()
    if any(not torch.equal(current[k].detach().cpu(),v) for k,v in reference.items()):
        raise ValueError('Inherited frozen representation changed')


def run(config,output,*,authorize_training=False,resume=None):
    if not authorize_training or os.getenv('FIRESIGHT_PREPARATION_ONLY')=='1':raise PermissionError('Actual model training is not authorized in preparation mode')
    validate_configuration(config)
    control=config.get('controlled_supervision');weighting=None;diagnostic_history=[]
    if control:
        from .supervision_control import weight_plan,EpochDiagnostics
        if Path(output)!=Path(control['arm_root'])/config['mode']:raise ValueError('Arm output identity mismatch')
        calibration_path=Path(control['calibration_policy_path'])
        if sha256(calibration_path)!=control['calibration_policy_sha256']:raise ValueError('Calibration policy changed')
        calibration=json.loads(calibration_path.read_text())
        if calibration['status']!='UNAVAILABLE_UPSTREAM_TEACHER_EXPOSURE' or calibration['decision_threshold']!=.5 or calibration['candidate_status']!='NOT_FITTED':raise ValueError('Unreviewed calibration policy')
    if not torch.cuda.is_available() or not os.getenv('SLURM_JOB_ID'):raise RuntimeError('Allocated GPU required for future training')
    root=Path(config['dataset_root']);out=Path(output);model_root=Path(config['model_root'])
    verify_artifact(root);dataset_sha=sha256(root/'checksums.json');spec_sha=sha256(model_root/'model_sources.json')
    spec=json.loads((model_root/'model_sources.json').read_text())
    for f in spec['files']:
        if sha256(model_root/f['name'])!=f['sha256']:raise ValueError('Official model source changed')
    if out.exists() and not resume:raise FileExistsError('Do not overwrite an experiment')
    out.mkdir(parents=True,exist_ok=bool(resume));seed=int(config['seed']);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark=False;torch.backends.cudnn.deterministic=True;torch.use_deterministic_algorithms(True,warn_only=True)
    data=ModelDataset(root,config['mode'],'train','two_split')  # No test/validation loader is constructed here.
    if control:
        if dataset_sha!=control['dataset_sha256'] or len(data)!=15945:raise ValueError('Approved training corpus changed')
        weighting=weight_plan(data.frame.loc[data.indices],control)
        (out/'supervision.json').write_text(json.dumps(weighting,indent=2)+'\n')
        if control['pseudo_multiplier']!=1:
            training_rows=data.frame.loc[data.indices]
            pseudo_ids=training_rows.index[~training_rows.human_annotation_available]
            data.items.loc[pseudo_ids,'sample_weight']*=control['pseudo_multiplier']
    gen=torch.Generator().manual_seed(seed)
    model=load_model(config['mode'],data.geographic.shape[1],model_root,config['lora_rank'],config['lora_alpha'])
    parent_sha=None;transfer=None
    if config.get('initialize_from'):
        parent=Path(config['initialize_from']['path']);parent_sha=sha256(parent)
        checkpoint=torch.load(parent,map_location='cpu',weights_only=True)
        transfer=transfer_parent(model,checkpoint,config['mode'],dataset_sha,spec_sha,config['initialize_from']['epochs'],config['lora_rank'],config['lora_alpha'],expected_control=control)
    trainable_names=configure_trainability(model,config)
    frozen_reference=frozen_representations(model)
    model=model.cuda();lora=[p for n,p in model.named_parameters() if p.requires_grad and n.startswith('backbone.')]
    heads=[p for n,p in model.named_parameters() if p.requires_grad and not n.startswith('backbone.')]
    groups=[{'params':heads,'lr':config['learning_rate']}]
    if lora:groups.append({'params':lora,'lr':config['lora_learning_rate']})
    optimizer=torch.optim.AdamW(groups,weight_decay=config['weight_decay'])
    binding={'mode':config['mode'],'dataset_sha256':dataset_sha,'model_spec_sha256':spec_sha,'config':config,'parent_checkpoint_sha256':parent_sha}
    start_epoch=0;steps=0
    if resume:
        c=torch.load(resume,map_location='cpu',weights_only=True)
        if c.get('binding')!=binding or c.get('kind') not in ['fixed_schedule_latest','fixed_schedule_final']:raise ValueError('Resume provenance/schedule mismatch')
        current,_=checkpoint_states(model);apply_state(model,c['parameter_state'],set(current));optimizer.load_state_dict(c['optimizer'])
        start_epoch=c['epochs_completed'];steps=c['optimizer_steps'];torch.set_rng_state(c['torch_rng']);torch.cuda.set_rng_state_all(c['cuda_rng']);gen.set_state(c['loader_rng'])
    assert_frozen_unchanged(model,frozen_reference)
    cache_info=None
    if config['use_frozen_cache']:
        data,cache_info=prepare_frozen_cache(model,data,config['feature_cache_root'],
            {'dataset_sha256':dataset_sha,'model_spec_sha256':spec_sha},'train',
            batch_size=config['cache_batch_size'],workers=config['workers'])
    loader=DataLoader(data,batch_size=config['batch_size'],shuffle=True,generator=gen,num_workers=config['workers'],pin_memory=True,
        persistent_workers=config['workers']>0,multiprocessing_context='spawn' if config['workers'] else None)
    amp=torch.cuda.is_bf16_supported();history=[];run_started=time.perf_counter();torch.cuda.reset_peak_memory_stats()
    if resume and control:
        history=json.loads((out/'training_history.json').read_text());diagnostic_history=json.loads((out/'training_diagnostics.json').read_text())
        if len(history)!=start_epoch or len(diagnostic_history)!=start_epoch:raise ValueError('Interrupted history/checkpoint mismatch')
    for epoch in range(start_epoch,config['epochs']):
        model.train();losses=[];started=time.perf_counter();diag=EpochDiagnostics(data.frame,weighting['objective_normalizer']) if control else None
        hook=model.fusion_gate.register_forward_hook(lambda module,args,output:diag.gate(output.detach().float().cpu().numpy())) if diag and model.fusion_gate is not None else None
        for raw in loader:
            batch={k:v.cuda(non_blocking=True) for k,v in raw.items()};optimizer.zero_grad(set_to_none=True)
            with torch.autocast('cuda',dtype=torch.bfloat16,enabled=amp):
                logits=model(batch);loss=binary_soft_loss(logits,batch['target_probability'],batch['weight'])
                if control and weighting['objective_normalizer']!=1:loss=loss*weighting['objective_normalizer']
            if not torch.isfinite(loss):raise ValueError('Nonfinite binary loss')
            loss.backward();norm=nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],config['gradient_clip'])
            if not torch.isfinite(norm):raise ValueError('Nonfinite gradient')
            optimizer.step();steps+=1;losses.append(float(loss.detach()))
            if diag:
                margin=(logits[:,1].float()-logits[:,0].float()).detach()
                terms=nn.functional.binary_cross_entropy_with_logits(margin,batch['target_probability'].float(),reduction='none')*batch['weight']*weighting['objective_normalizer']
                diag.add(raw['sample_id'].tolist(),margin.cpu().tolist(),batch['target_probability'].cpu().tolist(),batch['weight'].cpu().tolist(),terms.cpu().tolist(),norm.detach().cpu())
        if hook:hook.remove()
        torch.cuda.synchronize();assert_frozen_unchanged(model,frozen_reference);state,representations=checkpoint_states(model)
        final=epoch+1==config['epochs'];checkpoint={'kind':'fixed_schedule_final' if final else 'fixed_schedule_latest','training_complete':final,'smoke_only':False,
            'binding':binding,'parameter_state':state,'representation_state':representations,'optimizer':optimizer.state_dict(),
            'epochs_completed':epoch+1,'optimizer_steps':steps,'torch_rng':torch.get_rng_state(),'cuda_rng':torch.cuda.get_rng_state_all(),'loader_rng':gen.get_state(),
            'test_or_validation_used_for_selection':False,'transfer':transfer,'stage_policy':STAGE_POLICY,
            'trainable_parameter_names':trainable_names,'frozen_representations_unchanged':True,'feature_cache':cache_info}
        name='final.pt' if final else 'latest.pt';temp=out/(name+'.part');torch.save(checkpoint,temp);temp.replace(out/name)
        if control:
            epoch_path=out/f'epoch-{epoch+1:04d}.pt'
            os.link(out/name,epoch_path)
            diagnostic_history.append({'epoch':epoch+1,**diag.finish()})
            temp=out/'training_diagnostics.json.part';temp.write_text(json.dumps(diagnostic_history,indent=2,allow_nan=False)+'\n');temp.replace(out/'training_diagnostics.json')
        history.append({'epoch':epoch+1,'training_loss':float(np.mean(losses)),'seconds':time.perf_counter()-started})
        (out/'training_history.json').write_text(json.dumps(history,indent=2)+'\n')
    result={'status':'COMPLETE','fixed_epochs':config['epochs'],'training_samples':len(data),'optimizer_steps':steps,'binding':binding,
        'final_checkpoint':str(out/'final.pt'),'no_validation_or_test_selection':True,'actual_training_executed':True,'frozen_representations_unchanged':True,'feature_cache':cache_info}
    if control:
        result.update(supervision=weighting,training_diagnostics=str(out/'training_diagnostics.json'),resource_measurements={'seconds_training_loop_this_attempt':time.perf_counter()-run_started,'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated(),'device':torch.cuda.get_device_name(),'SLURM_JOB_ID':os.environ['SLURM_JOB_ID']},calibration_status=calibration['status'])
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n');return result
