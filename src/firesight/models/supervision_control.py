"""Versioned Large v2 supervision, training-only provenance audit and diagnostics.

No test labels are used in weighting or calibration decisions. The dataset is immutable.
"""
from pathlib import Path
import json
import numpy as np
from firesight.data.offline_review import sha256

VERSION='large-v2-controlled-supervision-v1'
DATASET_SHA='80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202'
ARMS={'A':1.,'B':.5}

def validate_control(config):
    policy=config.get('controlled_supervision')
    if not policy:return None
    if policy.get('version')!=VERSION or policy.get('arm') not in ARMS:raise ValueError('Unknown controlled supervision arm')
    if policy.get('pseudo_multiplier')!=ARMS[policy['arm']] or policy.get('normalization')!='preserve_v1_weight_sum':raise ValueError('Invalid one-factor supervision policy')
    exact={'epochs':20,'seed':20261113,'batch_size':2,'workers':4,'learning_rate':.0003,'lora_learning_rate':.0001,'lora_rank':8,'lora_alpha':16,'weight_decay':.01,'gradient_clip':1.,'pos_weight':1.,'loss':'binary_soft_target_confidence_weighted_batch_mean','cache_batch_size':16}
    if any(config.get(k)!=v for k,v in exact.items()):raise ValueError('Controlled experiment changes original optimization')
    if policy.get('dataset_sha256')!=DATASET_SHA:raise ValueError('Approved dataset identity required')
    root=Path(policy['arm_root']);cache=Path(config['feature_cache_root'])
    if not root.is_absolute() or root.name!= {'A':'arm_a_control','B':'arm_b_weak_half'}[policy['arm']]:raise ValueError('Versioned arm root required')
    if cache!=root/'representation_cache':raise ValueError('Separate per-arm cache required')
    parent=config.get('initialize_from')
    if parent and Path(parent['path'])!=root/parent['mode']/'final.pt':raise ValueError('Cross-arm checkpoint lineage forbidden')
    return policy


def weight_plan(frame,policy):
    if frame.empty or set(frame.split)!={'train'}:raise ValueError('Weights require training rows only')
    if policy['arm'] not in ARMS or policy['pseudo_multiplier']!=ARMS[policy['arm']]:raise ValueError('Unapproved weight multiplier')
    human=frame.human_annotation_available.to_numpy(bool);base=frame.sample_weight.to_numpy(np.float64);target=frame.target_probability.to_numpy(np.float64)
    if not np.isfinite(base).all() or (base<=0).any() or not np.isfinite(target).all() or ((target<0)|(target>1)).any():raise ValueError('Invalid immutable supervision')
    if not np.all(base[human]==1) or not np.isin(target[human],[0,1]).all():raise ValueError('Human labels/weights must remain authoritative')
    attenuated=base*np.where(human,1,policy['pseudo_multiplier']);normalizer=float(base.sum()/attenuated.sum())
    effective=attenuated*normalizer
    return {'arm':policy['arm'],'training_samples':len(frame),'human_samples':int(human.sum()),'pseudo_samples':int((~human).sum()),'v1_weight_sum':float(base.sum()),'attenuated_weight_sum':float(attenuated.sum()),'objective_normalizer':normalizer,'effective_weight_sum':float(effective.sum()),'human_raw_weights_unchanged':True,'targets_unchanged':True,'all_pseudo_rows_retained':True,'human_effective_mass_fraction':float(effective[human].sum()/effective.sum()),'soft_positive_fraction':float((effective*target).sum()/effective.sum())}


def calibration_audit(train,teacher_keys,temporal_indices,*,teacher_sha,dataset_sha,context_groups=None):
    if set(train.split)!={'train'} or not train.image_key.is_unique:raise ValueError('Calibration audit accepts only unique training identities')
    human=train[train.human_annotation_available];folds=[];indices=set(train.index)
    for group,held in human.groupby('split_group_id',sort=True):
        held_ids=set(train[train.split_group_id.eq(group)].index);fit=train[~train.split_group_id.eq(group)]
        context=set(int(i) for i in np.asarray(temporal_indices)[fit.index].ravel() if i>=0)
        exposed=held.image_key.isin(teacher_keys)
        context_leak=bool(context&held_ids) if context_groups is None else any(str(context_groups[i])==str(group) for i in context)
        folds.append({'held_group':str(group),'held_human_n':len(held),'held_smoke_n':int(held.label.sum()),'held_teacher_exposed_n':int(exposed.sum()),'fit_context_intersects_held_component':context_leak,'fit_anchor_n_after_component_exclusion':len(fit),'upstream_teacher_fully_excludes_held_group':bool(not exposed.any()),'valid':bool(not exposed.any() and not context_leak)})
    valid=bool(folds and all(f['valid'] for f in folds))
    return {'version':'training-component-calibration-audit-v1','dataset_sha256':dataset_sha,'teacher_binding_sha256':teacher_sha,'training_human_n':len(human),'training_human_groups':len(folds),'folds':folds,'valid_out_of_fold_calibration':valid,'status':'NEEDS_NEW_FOLD_SPECIFIC_PREDICTIONS' if valid else 'UNAVAILABLE_UPSTREAM_TEACHER_EXPOSURE','candidate_methods':['bias_only','regularized_platt'],'candidate_status':'NOT_FITTED','objective':'training-side held-out Brier, bias-only wins ties','platt_regularization':.1,'operating_rule':'fixed 0.5 after valid training-only calibration; otherwise raw 0.5','decision_threshold':.5,'test_labels_used':False,'fallback':'raw_probability_fixed_0.5','explanation':'Every fitting path must exclude held component anchors, temporal neighbors, duplicate groups and teacher exposure. Fixed existing pseudo targets come from one teacher; its original OOF calibration does not make final pseudo targets fold-specific. No in-sample training logits or test labels may substitute for missing valid OOF student predictions.'}


def require_valid_calibration(audit):
    if audit.get('valid_out_of_fold_calibration') is not True or audit.get('test_labels_used') is not False:raise ValueError('No valid training-only calibration provenance')
    if any(not f['valid'] for f in audit['folds']):raise ValueError('Invalid calibration fold')


def fit_calibrator(logits,labels,method,*,regularization=.1):
    """Candidate primitive for independently evidenced training-only data; never called on current test."""
    z=np.asarray(logits,np.float64);y=np.asarray(labels,np.float64)
    if z.ndim!=1 or z.shape!=y.shape or not len(z) or not np.isfinite(z).all() or not np.isin(y,[0,1]).all() or len(np.unique(y))<2:raise ValueError('Binary calibration data required')
    if method not in ['bias_only','regularized_platt'] or regularization!=.1:raise ValueError('Predeclared calibration method required')
    x=np.ones((len(z),1)) if method=='bias_only' else np.column_stack([z,np.ones(len(z))]);beta=np.zeros(x.shape[1]);prior=beta.copy()
    if method=='regularized_platt':beta[0]=prior[0]=1.
    for _ in range(100):
        margin=z+x@beta if method=='bias_only' else x@beta;p=1/(1+np.exp(-np.clip(margin,-40,40)));grad=x.T@(p-y)/len(y)+regularization*(beta-prior);hessian=(x.T*(p*(1-p)))@x/len(y)+regularization*np.eye(len(beta));step=np.linalg.solve(hessian,grad);beta-=step
        if method=='regularized_platt':beta[0]=np.clip(beta[0],.1,10)
        if np.max(abs(step))<1e-9:break
    return {'method':method,'scale':1. if method=='bias_only' else float(beta[0]),'bias':float(beta[-1]),'regularization':regularization,'decision_threshold':.5}


class EpochDiagnostics:
    """Online pre-update training predictions; no extra forward/RNG consumption."""
    def __init__(self,frame,normalizer):self.frame=frame;self.normalizer=normalizer;self.records=[];self.gate_sum=np.zeros(3);self.gate_sat=np.zeros(3);self.gate_rows=0
    def add(self,ids,margin,targets,base_weights,weighted_losses,gradient_norm):
        for i,p,q,w,l in zip(ids,margin,targets,base_weights,weighted_losses):self.records.append((int(i),float(p),float(q),float(w)*self.normalizer,float(l)))
        self.last_gradient_norm=float(gradient_norm)
        self.gradient_norms=getattr(self,'gradient_norms',[]);self.gradient_norms.append(float(gradient_norm))
    def gate(self,array):
        for j,(lo,hi) in enumerate([(0,128),(128,192),(192,224)]):
            a=np.asarray(array)[:,lo:hi];self.gate_sum[j]+=a.mean(1).sum();self.gate_sat[j]+=((a<.05)|(a>.95)).mean(1).sum()
        self.gate_rows+=len(array)
    def finish(self):
        import pandas as pd
        values=pd.DataFrame(self.records,columns=['row_id','logit','q','w','loss']);values['p']=1/(1+np.exp(-np.clip(values.logit,-700,700)));metadata=self.frame.loc[values.row_id,['human_annotation_available','label','split_group_id']].reset_index(drop=True);values=pd.concat([values.reset_index(drop=True),metadata],axis=1);rows=[]
        for (human,label),g in values.groupby(['human_annotation_available','label']):
            rows.append({'human':bool(human),'binary_reference':int(label),'n':len(g),'weight_sum':float(g.w.sum()),'weighted_loss_sum':float(g.loss.sum()),'mean_unweighted_bce':float(np.mean(g.loss/g.w)),'soft_positive_loss_sum':float((g.w*g.q*np.logaddexp(0,-g.logit)).sum()),'soft_negative_loss_sum':float((g.w*(1-g.q)*np.logaddexp(0,g.logit)).sum()),'probability_quantiles':{str(k):float(g.p.quantile(k)) for k in [0,.1,.5,.9,1]}})
        grouped=[]
        for group,g in values[values.human_annotation_available].groupby('split_group_id'):
            grouped.append({'group':str(group),'n':len(g),'in_sample_online_brier':float(((g.p-g.q)**2).mean()),'in_sample_online_bce':float(np.mean(g.loss/g.w)),'not_out_of_fold_calibration':True})
        return {'measurement':'single online pre-update training forward, dropout active; not endpoint or held-out performance','strata':rows,'human_groups':grouped,'last_clipped_input_gradient_norm':getattr(self,'last_gradient_norm',None),'mean_gradient_norm':float(np.mean(self.gradient_norms)) if self.records else None,'gradient_clip_fraction':float(np.mean(np.asarray(self.gradient_norms)>1)) if self.records else None,'gates':{name:{'mean':float(self.gate_sum[j]/self.gate_rows),'saturated_fraction':float(self.gate_sat[j]/self.gate_rows)} for j,name in enumerate(['temporal','weather','geo'])} if self.gate_rows else None}
