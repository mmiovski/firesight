"""Retrospective diagnostics. Never select a test-set operating threshold or fit a model."""
from pathlib import Path
from itertools import product
import json,hashlib,math
import numpy as np,pandas as pd
from .experiment_archive import sha256,MODES
from firesight.data.autolabel import binary_metrics

FIXED_THRESHOLDS=(.1,.2,.3,.4,.5,.6,.7,.8,.9)


def curves(y,p):
    y=np.asarray(y,int);p=np.asarray(p,float)
    if not len(y) or not np.isin(y,[0,1]).all() or not np.isfinite(p).all():raise ValueError('Invalid binary observations')
    order=np.argsort(-p,kind='stable');scores=p[order];truth=y[order];ends=np.r_[np.flatnonzero(np.diff(scores)),len(scores)-1]
    tp=np.cumsum(truth)[ends];fp=ends+1-tp;npos=int(y.sum());nneg=len(y)-npos
    recall=tp/npos if npos else np.full(len(tp),np.nan);precision=tp/(tp+fp);fpr=fp/nneg if nneg else np.full(len(tp),np.nan)
    ap=float(np.sum(np.diff(np.r_[0,recall])*precision)) if npos else None
    return pd.DataFrame({'threshold':scores[ends],'precision':precision,'recall':recall,'false_positive_rate':fpr,'tp':tp,'fp':fp}),ap


def threshold_scores(y,p,threshold):
    y=np.asarray(y,int);pred=np.asarray(p)>=threshold;tp=int((pred&(y==1)).sum());fp=int((pred&(y==0)).sum());fn=int((~pred&(y==1)).sum());tn=int((~pred&(y==0)).sum())
    return {'n':len(y),'tp':tp,'fp':fp,'fn':fn,'tn':tn,'precision':tp/(tp+fp) if tp+fp else 0.,'recall':tp/(tp+fn) if tp+fn else None,
            'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.,'false_positive_rate':fp/(fp+tn) if fp+tn else None,'accuracy':(tp+tn)/len(y) if len(y) else None}


def grouped_intervals(frame,*,modes=MODES,pairs=None):
    """Exact ordered resamples of four positive-containing and two absence groups.

    Conditional percentile cluster-bootstrap intervals; exploratory with six groups.
    Matrix-weighted AUC counts ties exactly, without resampling individual frames.
    """
    groups=sorted(frame.split_group_id.unique());parts=[frame[frame.split_group_id.eq(g)] for g in groups]
    pos=[i for i,g in enumerate(parts) if g.label.eq(1).any()];neg=[i for i,g in enumerate(parts) if not g.label.eq(1).any()]
    if len(pos)!=4 or len(neg)!=2:raise ValueError('Expected frozen six-group human cohort')
    weights=[]
    for a in product(pos,repeat=len(pos)):
        for b in product(neg,repeat=len(neg)):weights.append(np.bincount(a+b,minlength=len(groups)))
    weights=np.array(weights);result={};replicates={}
    for mode in modes:
        counts=np.array([[threshold_scores(g.label,g[mode],.5)[k] for k in ['tp','fp','fn','tn']] for g in parts]);c=weights@counts;tp,fp,fn,tn=c.T
        f1=np.divide(2*tp,2*tp+fp+fn,out=np.zeros(len(tp),float),where=2*tp+fp+fn>0);recall=tp/(tp+fn);accuracy=(tp+tn)/(tp+fp+fn+tn)
        pair_counts=np.zeros((len(parts),len(parts)))
        for i,positive in enumerate(parts):
            ps=positive.loc[positive.label.eq(1),mode].to_numpy()
            for j,negative in enumerate(parts):
                ns=np.sort(negative.loc[negative.label.eq(0),mode].to_numpy());pair_counts[i,j]=sum(np.searchsorted(ns,ps,side='left')+.5*(np.searchsorted(ns,ps,side='right')-np.searchsorted(ns,ps,side='left')))
        auc=np.einsum('bi,ij,bj->b',weights,pair_counts,weights)/((tp+fn)*(tn+fp))
        replicates[mode]={'f1':f1,'recall':recall,'accuracy':accuracy,'auroc':auc}
        result[mode]={k:{'lower':float(np.quantile(v,.025)),'upper':float(np.quantile(v,.975))} for k,v in replicates[mode].items()}
    paired={}
    if pairs is None:pairs=[('image','image_lora'),('image_lora','temporal_lora'),('temporal_lora','full_lora_gate')]
    for a,b in pairs:
        paired[a+'__to__'+b]={k:{'lower':float(np.quantile(replicates[b][k]-replicates[a][k],.025)),'upper':float(np.quantile(replicates[b][k]-replicates[a][k],.975))} for k in ['f1','recall','auroc']}
    return {'method':'Exact 1024 ordered stratified component resamples, 4 positive-containing + 2 absence-only groups; percentile 95% descriptive intervals','resamples':len(weights),'groups':groups,'human_positive_groups':len(pos),'human_absence_only_groups':len(neg),'not_confirmatory_population_intervals':True,'models':result,'paired_differences':paired}


def supervision(frame):
    tr=frame[frame.split.eq('train')].copy();human=tr.human_annotation_available;w=tr.sample_weight.to_numpy(float);q=tr.target_probability.to_numpy(float)
    records=[]
    for (h,label),g in tr.groupby(['human_annotation_available','label']):
        records.append({'human':bool(h),'binary_label':int(label),'n':len(g),'weight_sum':float(g.sample_weight.sum()),'soft_positive_mass':float((g.sample_weight*g.target_probability).sum()),'probability_quantiles':{str(x):float(g.target_probability.quantile(x)) for x in [0,.1,.25,.5,.75,.9,1]},'weight_quantiles':{str(x):float(g.sample_weight.quantile(x)) for x in [0,.1,.25,.5,.75,.9,1]}})
    hp=human&tr.label.eq(1);hn=human&tr.label.eq(0);ratio=float(hn.sum()/hp.sum());scenarios=[]
    for name,scale,posweight in [('v1',1.,1.),('pseudo_weights_times_0.5',.5,1.),('pseudo_weights_times_0.25',.25,1.),('human_positive_weight_training_ratio',1.,ratio)]:
        weight=w*np.where(human,1,scale)*np.where(hp,posweight,1);total=weight.sum()
        scenarios.append({'scenario':name,'pseudo_multiplier':scale,'human_positive_multiplier':posweight,'weighted_mass':float(total),'human_mass_fraction':float(weight[human].sum()/total),'soft_positive_fraction':float((weight*q).sum()/total),'does_not_predict_performance':True})
    return {'training_n':len(tr),'human_n':int(human.sum()),'human_positive_n':int(hp.sum()),'human_negative_n':int(hn.sum()),'model_n':int((~human).sum()),'human_components':int(tr.loc[human,'split_group_id'].nunique()),'human_positive_components':int(tr.loc[hp,'split_group_id'].nunique()),'human_weight_fraction':float(w[human].sum()/w.sum()),'batch_size':2,'uniform_batch_probability_any_human_positive':float(1-(1-hp.mean())**2),'uniform_batch_probability_any_human':float(1-(1-human.mean())**2),'human_positive_ratio_from_training_only':ratio,'strata':records,'counterfactual_weight_mass_only':scenarios}


def training_dynamics(root):
    rows=[]
    for mode in MODES:
        history=json.loads((Path(root)/mode/'training_history.json').read_text());loss=np.array([r['training_loss'] for r in history]);slope=float(np.polyfit(np.arange(11,21),loss[-10:],1)[0])
        rows.append({'mode':mode,'first':loss[0],'last':loss[-1],'mean_epochs_6_10':float(loss[5:10].mean()),'mean_epochs_11_15':float(loss[10:15].mean()),'mean_epochs_16_20':float(loss[15:20].mean()),'late_improvement_percent':float(100*(loss[10:15].mean()-loss[15:20].mean())/loss[10:15].mean()),'last10_slope_per_epoch':slope,'last10_std':float(loss[-10:].std()),'training_loss_min_epoch':int(loss.argmin()+1),'training_loss_min':float(loss.min()),'validation_learning_curve_available':False})
    return rows
