"""Supervised binary DINOv2 feature head; no uncertain output class or test fitting."""
from pathlib import Path
import hashlib,io,json,time,os
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import Dataset,DataLoader,Subset
from firesight.data.model_dataset import image_tensor
from firesight.data.offline_review import sha256
from firesight.data.human_review_import import save,immutable
from firesight.data.autolabel import sigmoid,binary_metrics,confidence_threshold,apply_predictions
from .multimodal import load_model


class NativeImages(Dataset):
    def __init__(self,frame,policy):self.frame=frame;self.policy=policy
    def __len__(self):return len(self.frame)
    def __getitem__(self,i):
        row=self.frame.iloc[i];body=Path(row.native_path).read_bytes()
        if hashlib.sha256(body).hexdigest()!=row.member_sha256:raise ValueError('Native image checksum conflict: '+row.image_key)
        return i,image_tensor(io.BytesIO(body),self.policy)


def extract_features(plan,policy,model_root,out,batch_size=16,workers=8):
    if not torch.cuda.is_available() or not os.getenv('SLURM_JOB_ID'):raise RuntimeError('An allocated GPU is required')
    plan=Path(plan);out=Path(out);out.mkdir(parents=True,exist_ok=True);frame=pd.read_parquet(plan)
    binding={'plan_sha256':sha256(plan),'preprocessing':policy,'model_sources_sha256':sha256(Path(model_root)/'model_sources.json'),'rows':len(frame)}
    save(out/'binding.json',binding)
    if (out/'summary.json').exists():
        old=json.loads((out/'summary.json').read_text())
        if old['binding']!=binding or sha256(out/'features.npy')!=old['sha256']:raise ValueError('Completed feature cache conflict')
        return np.load(out/'features.npy',allow_pickle=False)
    spec=json.loads((Path(model_root)/'model_sources.json').read_text())
    for x in spec['files']:
        if sha256(Path(model_root)/x['name'])!=x['sha256']:raise ValueError('Official model artifacts changed')
    model=load_model('image',27,model_root).backbone.eval().cuda()
    if sum(p.numel() for p in model.parameters())<300_000_000:raise ValueError('Real DINOv2-Large required')
    dataset=NativeImages(frame,policy);shards=[];started=time.perf_counter();device=torch.cuda.get_device_name();use_amp=torch.cuda.is_bf16_supported()
    for start in range(0,len(frame),1024):
        end=min(start+1024,len(frame));path=out/f'features-{start:06d}.npy';receipt=path.with_suffix('.json')
        if receipt.exists():
            r=json.loads(receipt.read_text())
            if r['start']!=start or r['end']!=end or sha256(path)!=r['sha256']:raise ValueError('Existing feature shard conflict')
        else:
            loader=DataLoader(Subset(dataset,range(start,end)),batch_size=batch_size,num_workers=workers,pin_memory=True,multiprocessing_context='spawn' if workers else None)
            values=[];seen=[]
            with torch.inference_mode():
                for indices,images in loader:
                    with torch.autocast('cuda',dtype=torch.bfloat16,enabled=use_amp):features=model(images.cuda(non_blocking=True))
                    values.append(features.float().cpu().numpy());seen.extend(indices.tolist())
            if seen!=list(range(start,end)):raise ValueError('Feature row order mismatch')
            arr=np.concatenate(values)
            if arr.shape!=(end-start,1024) or not np.isfinite(arr).all():raise ValueError('Invalid DINOv2 feature shard')
            stream=io.BytesIO();np.save(stream,arr,allow_pickle=False);body=stream.getvalue()
            # A completed unreceipted shard is checked, never silently overwritten.
            immutable(path,body);r={'start':start,'end':end,'sha256':sha256(path)};save(receipt,r)
        shards.append(r);print(json.dumps({'stage':'feature_extraction','rows_complete':end,'rows':len(frame),'elapsed_s':time.perf_counter()-started}),flush=True)
    combined=np.concatenate([np.load(out/f"features-{r['start']:06d}.npy",allow_pickle=False) for r in shards])
    stream=io.BytesIO();np.save(stream,combined,allow_pickle=False);immutable(out/'features.npy',stream.getvalue())
    summary={'status':'COMPLETE','rows':len(frame),'device':device,'batch_size':batch_size,'workers':workers,'seconds_this_attempt':time.perf_counter()-started,
             'sha256':sha256(out/'features.npy'),'binding':binding,'shards':shards,'native_hashes_verified':len(frame)}
    save(out/'summary.json',summary);return combined


def fit_head(x,y,regularization,max_iter=200):
    """One logit => exactly two classes. Caller filters uncertain labels."""
    x=torch.as_tensor(x,dtype=torch.float64);y=torch.as_tensor(y,dtype=torch.float64)
    if not torch.isfinite(x).all() or not set(y.tolist())<={0.,1.} or len(set(y.tolist()))!=2:raise ValueError('Binary labeled targets with both classes required')
    weight=nn.Parameter(torch.zeros(x.shape[1],dtype=torch.float64));bias=nn.Parameter(torch.zeros((),dtype=torch.float64))
    counts=torch.bincount(y.long(),minlength=2);cw=len(y)/(2*counts.double());sw=cw[y.long()]
    optimizer=torch.optim.LBFGS([weight,bias],max_iter=max_iter,line_search_fn='strong_wolfe',tolerance_grad=1e-8)
    def closure():
        optimizer.zero_grad();loss=(nn.functional.binary_cross_entropy_with_logits(x@weight+bias,y,reduction='none')*sw).mean()+regularization*weight.square().sum()/2
        loss.backward();return loss
    optimizer.step(closure)
    return weight.detach().numpy(),float(bias.detach())


def fit_calibration(logits,y):
    z=torch.tensor(logits,dtype=torch.float64);target=torch.tensor(y,dtype=torch.float64)
    a=nn.Parameter(torch.zeros((),dtype=torch.float64));b=nn.Parameter(torch.zeros((),dtype=torch.float64))
    optimizer=torch.optim.LBFGS([a,b],max_iter=150,line_search_fn='strong_wolfe')
    def closure():
        optimizer.zero_grad();scale=torch.nn.functional.softplus(a)+.001
        loss=nn.functional.binary_cross_entropy_with_logits(scale*z+b,target)+.001*(scale-1).square()
        loss.backward();return loss
    optimizer.step(closure)
    return float(torch.nn.functional.softplus(a).detach()+.001),float(b.detach())


def support_similarity(x,train,groups):
    best=np.concatenate([(x[start:start+2048]@train.T).max(axis=1) for start in range(0,len(x),2048)])
    dot=train@train.T;dot[groups[:,None]==groups[None,:]]=-np.inf
    leave_group=dot.max(axis=1)
    if not np.isfinite(leave_group).all():raise ValueError('Need independent training groups for support assessment')
    return best,float(np.quantile(leave_group,.05))


def train_and_predict(plan,feature_path,out):
    plan=Path(plan);feature_path=Path(feature_path);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    binding={'plan_sha256':sha256(plan),'features_sha256':sha256(feature_path),'implementation_sha256':sha256(Path(__file__))}
    save(out/'run_binding.json',binding)
    if (out/'output_checksums.json').exists():
        checks=json.loads((out/'output_checksums.json').read_text())
        if any(sha256(out/name)!=value for name,value in checks.items()):raise ValueError('Completed labeling output conflict')
        return json.loads((out/'summary.json').read_text())
    if (out/'all_predictions.parquet').exists():raise ValueError('Partial labeling results retained; investigate before a new attempt')
    frame=pd.read_parquet(plan);raw=np.load(feature_path,allow_pickle=False)
    if raw.shape!=(len(frame),1024) or not np.isfinite(raw).all():raise ValueError('Feature/manifest mismatch')
    torch.set_num_threads(4);x=raw.astype('float64');x/=np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-12)
    human=frame.human_label.isin([0,1]) & ~frame.scientific_hold
    train=np.flatnonzero(human & frame.split.eq('train') & frame.human_training_eligible)
    val=np.flatnonzero(human & frame.split.eq('validation') & frame.human_evaluation_eligible)
    test=np.flatnonzero(human & frame.split.eq('test') & frame.human_evaluation_eligible)
    groups=frame.split_group_id.to_numpy();y=frame.human_label.to_numpy()
    if set(groups[train])&set(groups[val]) or set(groups[train])&set(groups[test]) or set(groups[val])&set(groups[test]):raise ValueError('Teacher event split leakage')
    mean=x[train].mean(axis=0);centered=x-mean;candidates=[];heads={}
    for l2 in [.0001,.001,.01,.1]:
        w,b=fit_head(centered[train],y[train],l2);p=sigmoid(centered[val]@w+b);score=binary_metrics(y[val],p)
        heads[l2]=(w,b);candidates.append({'l2':l2,'validation':score})
    selected=max(candidates,key=lambda r:(r['validation']['auroc'],-r['validation']['brier']))['l2'];w,b=heads[selected]
    oof=np.full(len(train),np.nan)
    for group in sorted(set(groups[train])):
        held=groups[train]==group;ww,bb=fit_head(centered[train[~held]],y[train[~held]],selected)
        oof[held]=centered[train[held]]@ww+bb
    if not np.isfinite(oof).all():raise ValueError('Incomplete training-group cross-fit calibration')
    a,cb=fit_calibration(oof,y[train]);logits=centered@w+b;p=sigmoid(a*logits+cb)
    thresholds={str(cls):confidence_threshold(y[val],p[val],groups[val],cls) for cls in [0,1]}
    similarity,cut=support_similarity(x,x[train],groups[train]);pred=apply_predictions(frame,p,thresholds,similarity,cut)
    # Test labels affect reporting only, never fitting, calibration, thresholds or pseudo-label decisions.
    performance={}
    for split,indices in [('train',train),('validation',val),('test',test)]:
        report={'calibrated':binary_metrics(y[indices],p[indices]),'uncalibrated':binary_metrics(y[indices],sigmoid(logits[indices])),
                'groups':len(set(groups[indices])),'selected_predictions':{}}
        for cls in [0,1]:
            accepted=(p[indices]>=thresholds['1']['confidence_threshold']) if cls else ((1-p[indices])>=thresholds['0']['confidence_threshold'])
            n=int(accepted.sum());correct=int((y[indices][accepted]==cls).sum())
            report['selected_predictions'][str(cls)]={'count':n,'precision':correct/n if n else None,'recall':correct/max(1,int((y[indices]==cls).sum()))}
        report['by_camera']={str(cam):binary_metrics(y[rr],p[rr]) for cam in sorted(set(frame.iloc[indices].camera_id)) if len(rr:=indices[frame.iloc[indices].camera_id.to_numpy()==cam])}
        report['by_component']={str(g):binary_metrics(y[rr],p[rr]) for g in sorted(set(groups[indices])) if len(rr:=indices[groups[indices]==g])}
        fig=indices[frame.iloc[indices].kind.eq('figlib').to_numpy()];report['figlib_only']=binary_metrics(y[fig],p[fig]);performance[split]=report
    pred['label_model_version']='dinov2-supervised-binary-v1';pred['model_only_evaluation_ground_truth']=False
    pred.to_parquet(out/'all_predictions.parquet',index=False);fig=pred[pred.kind.eq('figlib')];fig.to_parquet(out/'figlib_labels.parquet',index=False)
    pred[pred.human_model_disagreement].to_parquet(out/'human_model_disagreements.parquet',index=False)
    np.savez(out/'binary_head.npz',weight=w,bias=np.array(b),feature_mean=mean,calibration_scale=np.array(a),calibration_bias=np.array(cb))
    save(out/'model_binding.json',{'plan_sha256':sha256(plan),'features_sha256':sha256(feature_path),'head_sha256':sha256(out/'binary_head.npz'),
          'teacher_train_image_keys':frame.iloc[train].image_key.tolist(),'validation_image_keys':frame.iloc[val].image_key.tolist(),
          'test_image_keys':frame.iloc[test].image_key.tolist(),'selected_l2':selected,'binary_classes':{'0':'no_visible_smoke','1':'smoke_present'},
          'uncertain_human_labels_in_loss':0,'calibration_source':'leave_one_training_component_out_logits','test_used_for_selection':False,
          'validation_label_assurance':'single_human_reconciled','support_cosine_cut':cut,'pretrained_model_spec_sha256':None})
    save(out/'thresholds.json',thresholds);save(out/'performance.json',{'regularization_search':candidates,'selected_l2':selected,'splits':performance})
    summary={'status':'COMPLETE','decoded_figlib_inference_records':len(fig),'human_annotations_total':int(human.sum()),'human_figlib_labels':int(fig.human_label.isin([0,1]).sum()),
             'automated_figlib_labels':int((~fig.human_label.isin([0,1])).sum()),'high_confidence_predictions':int(fig.high_confidence_prediction.sum()),
             'uncertain_predictions':int(fig.uncertain_prediction.sum()),'pseudo_eligible_before_split':int(fig.pseudo_label_eligible.sum()),
             'training_eligible_figlib':int(fig.training_label_eligible.sum()),'pseudo_training_eligible_figlib':int((fig.training_label_eligible & ~fig.human_label.isin([0,1])).sum()),
             'prediction_class_balance':{str(k):int(v) for k,v in fig.binary_prediction.value_counts().items()},
             'human_model_disagreements':int(pred.human_model_disagreement.sum()),'isolated_temporal_flips':int(fig.temporal_isolated_flip.sum()),
             'scientific_holds':int(fig.scientific_hold.sum()),'test_metrics':performance['test']['calibrated'],
             'all_predictions_are_binary':bool(set(fig.binary_prediction)<={0,1}),'uncertainty_is_not_a_class':True,'full_ablation_runs_launched':False}
    save(out/'summary.json',summary);save(out/'output_checksums.json',{p.name:sha256(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='output_checksums.json'});print(json.dumps(summary,indent=2),flush=True)
    return summary
