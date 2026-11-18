"""Compact, dependency-bound inference exports; no optimization or training."""
from pathlib import Path
import json,hashlib,importlib,sys,zipfile
import torch
from .multimodal import MultiModalClassifier,load_model
from .fixed_schedule import configure_trainability,apply_state,representation_keys
from firesight.data.offline_review import sha256
from firesight.models.experiment_plan import validate_configuration,STAGE_POLICY

FORMAT='firesight-dinov2-large-inference-v1'
MODES=('image','image_lora','temporal_lora','full_lora_gate')


def official_blueprint(config,model_root):
    """Actual pinned ViT-L architecture on the meta device; no 1.2GB allocation."""
    root=Path(model_root);spec=json.loads((root/'model_sources.json').read_text());source=root/('dinov2-'+spec['commit'])
    sys.path.insert(0,str(source));entry=importlib.import_module('dinov2.hub.backbones')
    if not Path(entry.__file__).resolve().is_relative_to(source.resolve()):raise ValueError('Unexpected architecture source')
    with torch.device('meta'):
        # Zero drop-path is unchanged; uniform avoids CPU .item() on meta linspace.
        backbone=entry.dinov2_vitl14(pretrained=False,drop_path_uniform=True)
        model=MultiModalClassifier(config['mode'],27,backbone=backbone,rank=config['lora_rank'],alpha=config['lora_alpha'])
        configure_trainability(model,config)
    return model


def required_keys(model):
    return {n for n,p in model.named_parameters() if p.requires_grad}|representation_keys(model)


def check_parameter_state(model,state):
    keys=required_keys(model);blueprint=model.state_dict()
    if set(state)!=keys:raise ValueError('Incomplete/extra inference parameter membership')
    for name,tensor in state.items():
        if not isinstance(tensor,torch.Tensor) or tensor.shape!=blueprint[name].shape or tensor.dtype!=blueprint[name].dtype or tensor.device.type!='cpu' or not torch.isfinite(tensor).all():
            raise ValueError('Invalid inference tensor: '+name)
    if any(k.startswith('backbone.') and not k.endswith(('.a','.b')) for k in state):raise ValueError('Redundant pretrained base weights in export')


def compact_payload(checkpoint,*,original_sha,training_commit,model_spec,model_spec_sha):
    if checkpoint.get('kind')!='fixed_schedule_final' or checkpoint.get('training_complete') is not True or checkpoint.get('epochs_completed')!=20 or checkpoint.get('stage_policy')!=STAGE_POLICY or checkpoint.get('test_or_validation_used_for_selection') is not False:
        raise ValueError('Only completed approved fixed final checkpoints may be exported')
    return {'format':FORMAT,'mode':checkpoint['binding']['mode'],'training_commit':training_commit,'source_checkpoint_sha256':original_sha,
            'training_binding':checkpoint['binding'],'epochs_completed':20,'label_map':{'0':'no_visible_smoke','1':'smoke_present'},'decision_threshold':.5,
            'official_model_sources':model_spec,'official_model_spec_sha256':model_spec_sha,
            'predecessor_representations_embedded':True,'optimizer_included':False,'pretrained_base_included':False,
            'parameter_state':{k:v.detach().cpu().contiguous() for k,v in checkpoint['parameter_state'].items()}}


def export_all(run_root,model_root,dataset_root,output,training_commit):
    run_root=Path(run_root);model_root=Path(model_root);dataset_root=Path(dataset_root);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    spec=json.loads((model_root/'model_sources.json').read_text());spec_sha=sha256(model_root/'model_sources.json');dataset_sha=sha256(dataset_root/'checksums.json')
    for item in spec['files']:
        if sha256(model_root/item['name'])!=item['sha256']:raise ValueError('Official model dependency changed')
    audit={'format':FORMAT,'training_commit':training_commit,'models':{},'optimization_performed':False};previous={}
    for mode in MODES:
        path=run_root/mode/'final.pt';c=torch.load(path,map_location='cpu',weights_only=True);cfg=c['binding']['config'];validate_configuration(cfg)
        if cfg['mode']!=mode or c['binding']['dataset_sha256']!=dataset_sha or c['binding']['model_spec_sha256']!=spec_sha:raise ValueError('Training binding mismatch')
        if c.get('frozen_representations_unchanged') is not True:raise ValueError('Missing freezing evidence')
        model=official_blueprint(cfg,model_root);check_parameter_state(model,c['parameter_state'])
        trainable=[n for n,p in model.named_parameters() if p.requires_grad]
        if set(c['trainable_parameter_names'])!=set(trainable):raise ValueError('Wrong trained parameter set')
        reps=representation_keys(model)
        if set(c['representation_state'])!=reps or any(not torch.equal(c['representation_state'][k],c['parameter_state'][k]) for k in reps):raise ValueError('Representation state inconsistent')
        if mode in ['temporal_lora','full_lora_gate']:
            parent_mode='image_lora' if mode=='temporal_lora' else 'temporal_lora';parent=previous[parent_mode]
            if c['binding']['parent_checkpoint_sha256']!=sha256(run_root/parent_mode/'final.pt'):raise ValueError('Predecessor checksum mismatch')
            inherited={k for k in c['parameter_state'] if k.startswith('backbone.') or mode=='full_lora_gate' and k.startswith('time_gru.')}
            if any(not torch.equal(c['parameter_state'][k],parent['parameter_state'][k]) for k in inherited):raise ValueError('Inherited frozen weights changed')
        elif c['binding']['parent_checkpoint_sha256'] is not None:raise ValueError('Baseline must initialize independently')
        parameters=dict(model.named_parameters());heads=[n for n in trainable if not n.startswith('backbone.')];lora=[n for n in trainable if n.startswith('backbone.')];groups=[heads]+([lora] if lora else [])
        opt=c['optimizer'];ids=[]
        if len(opt['param_groups'])!=len(groups):raise ValueError('Optimizer group count mismatch')
        for group,names in zip(opt['param_groups'],groups):
            if len(group['params'])!=len(names):raise ValueError('Optimizer contains wrong/frozen parameters')
            for ident,name in zip(group['params'],names):
                ids.append(ident);state=opt['state'][ident]
                if state['exp_avg'].shape!=parameters[name].shape or state['exp_avg_sq'].shape!=parameters[name].shape or int(state['step'].item())!=c['optimizer_steps']:
                    raise ValueError('Optimizer state mapping mismatch')
        if set(ids)!=set(opt['state']):raise ValueError('Unaccounted optimizer parameters')
        payload=compact_payload(c,original_sha=sha256(path),training_commit=training_commit,model_spec=spec,model_spec_sha=spec_sha)
        dst=output/(mode+'.pt')
        if dst.exists():
            existing=torch.load(dst,map_location='cpu',weights_only=True)
            if existing['source_checkpoint_sha256']!=payload['source_checkpoint_sha256'] or any(not torch.equal(existing['parameter_state'][k],v) for k,v in payload['parameter_state'].items()):raise ValueError('Conflicting inference export')
        else:
            temporary=dst.with_suffix('.pt.part');torch.save(payload,temporary);temporary.replace(dst)
        restored=torch.load(dst,map_location='cpu',weights_only=True);check_parameter_state(model,restored['parameter_state'])
        if any(not torch.equal(restored['parameter_state'][k],v) for k,v in c['parameter_state'].items()):raise ValueError('Export round-trip changed weights')
        audit['models'][mode]={'original_checkpoint_sha256':sha256(path),'original_checkpoint_bytes':path.stat().st_size,
          'compact_checkpoint_sha256':sha256(dst),'compact_checkpoint_bytes':dst.stat().st_size,'parameter_tensor_bytes':sum(t.numel()*t.element_size() for t in c['parameter_state'].values()),
          'trainable_parameters':sum(p.numel() for p in parameters.values() if p.requires_grad),'parameter_tensors':len(restored['parameter_state']),
          'pretrained_backbone_embedded':False,'original_optimizer_present':True,'compact_optimizer_present':False,'original_rng_and_optimizer_retained_on_disk':True,
          'predecessor_frozen_tensors_match':True,'cpu_deserialization_and_official_architecture_schema':'PASSED','parameter_roundtrip':'BITWISE_IDENTICAL'}
        previous[mode]=c;del model
    return audit


def load_inference_checkpoint(path,model_root):
    """Reconstruct using the official pretrained source/weights; no parent CP needed."""
    c=torch.load(path,map_location='cpu',weights_only=True)
    if c.get('format')!=FORMAT:raise ValueError('Unknown inference checkpoint format')
    root=Path(model_root)
    if sha256(root/'model_sources.json')!=c['official_model_spec_sha256']:raise ValueError('Official dependency identity mismatch')
    for item in c['official_model_sources']['files']:
        if sha256(root/item['name'])!=item['sha256']:raise ValueError('Official model file checksum mismatch')
    cfg=c['training_binding']['config'];validate_configuration(cfg)
    model=load_model(c['mode'],27,root,cfg['lora_rank'],cfg['lora_alpha']);configure_trainability(model,cfg);check_parameter_state(model,c['parameter_state'])
    apply_state(model,c['parameter_state'],required_keys(model));model.eval();return model,c
