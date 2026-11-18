"""Reproduce saved metrics and produce figures/tables. No models or training loaded."""
import argparse,json,csv,os
from pathlib import Path
import numpy as np,pandas as pd
from firesight.evaluation.experiment_archive import MODES,reproduce_evaluation,verify_inventory,sha256
from firesight.data.autolabel import binary_metrics

NAMES={'image':'1 Frozen vision','image_lora':'2 LoRA','temporal_lora':'3 Frozen LoRA + temporal','full_lora_gate':'4 Gated multimodal'}


def save_json(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);body=json.dumps(value,indent=2,allow_nan=False)+'\n'
 if path.exists() and path.read_text()!=body:raise FileExistsError('Preserve existing analysis: '+str(path))
 path.write_text(body)


def analyze(archive,output):
 archive=Path(archive);output=Path(output);output.mkdir(parents=True,exist_ok=True)
 inventory=json.loads((archive/'source_inventory.json').read_text());transfer=verify_inventory(archive,inventory)
 validation=reproduce_evaluation(archive/'dataset',archive/'run');save_json(output/'metric_reproduction.json',validation);save_json(output/'transfer_reverification.json',transfer)
 frame=pd.read_parquet(archive/'dataset/samples.parquet');test=frame[frame.split.eq('test')];rows=[];histories=[];sources=[];pairwise=[];saved={};predictions={}
 for mode in MODES:
  metrics=json.loads((archive/'run'/mode/'combined_test_metrics.json').read_text());saved[mode]=metrics
  for provenance in ['combined_reference','human_reference','pseudo_reference']:
   row={key:metrics[provenance].get(key) for key in ['n','accuracy','precision','recall','f1','auroc','balanced_accuracy','tn','fp','fn','tp','brier','ece_10_bins','log_loss']};row.update(mode=mode,reference=provenance);rows.append(row)
  for row in json.loads((archive/'run'/mode/'training_history.json').read_text()):histories.append({'mode':mode,**row})
  prediction=pd.read_parquet(archive/'run'/mode/'test_predictions.parquet');joined=test.merge(prediction,on='image_key',validate='one_to_one');predictions[mode]=joined
  for (human,kind),group in joined.groupby(['human_annotation_available','kind']):
   metric=binary_metrics(group.label.to_numpy(),group.student_probability.to_numpy())
   sources.append({'mode':mode,'human_reference':bool(human),'source_kind':kind,**{k:metric[k] for k in ['n','accuracy','precision','recall','f1','auroc','tn','fp','fn','tp']}})
 pd.DataFrame(rows).to_csv(output/'metrics.csv',index=False,float_format='%.12g');pd.DataFrame(histories).to_csv(output/'training_histories.csv',index=False,float_format='%.12g');pd.DataFrame(sources).to_csv(output/'source_strata.csv',index=False,float_format='%.12g')
 for parent,child in [('image','image_lora'),('image_lora','temporal_lora'),('temporal_lora','full_lora_gate')]:
  for reference in ['human_reference','pseudo_reference','combined_reference']:
   pairwise.append({'from_mode':parent,'to_mode':child,'reference':reference,**{key+'_difference':saved[child][reference][key]-saved[parent][reference][key] for key in ['accuracy','recall','f1','auroc','brier','ece_10_bins']}})
 pd.DataFrame(pairwise).to_csv(output/'sequential_changes.csv',index=False,float_format='%.12g')
 diagnostic={'test_components':int(test.split_group_id.nunique()),'human_components':int(test[test.human_annotation_available].split_group_id.nunique()),'pseudo_components':int(test[~test.human_annotation_available].split_group_id.nunique()),'resolved_physical_event_ids':int(test.physical_event_id.nunique()),'physical_event_rows':int(test.physical_event_id.notna().sum()),'by_mode':{m:{'component_metric_rows':len(saved[m]['component_metrics']),'physical_event_metrics':saved[m]['physical_event_metrics'],'macro_component_metrics':saved[m]['macro_component_metrics']} for m in MODES}}
 save_json(output/'event_summary.json',diagnostic)
 os.environ.setdefault('MPLCONFIGDIR',str(archive/'analysis_runtime/matplotlib'))
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.hashsalt':'firesight-large-v1'})
 figures=output/'figures';figures.mkdir(exist_ok=True)
 def figure(name,fig):
  fig.savefig(figures/(name+'.png'),dpi=180,bbox_inches='tight');fig.savefig(figures/(name+'.svg'),bbox_inches='tight',metadata={'Date':None});plt.close(fig)
 colors=['#3f6c8f','#d18b32','#3d8c74','#9a5d85']
 fig,ax=plt.subplots(figsize=(8.6,4.4))
 for mode,color in zip(MODES,colors):
  h=[r for r in histories if r['mode']==mode];ax.plot([r['epoch'] for r in h],[r['training_loss'] for r in h],label=NAMES[mode],color=color,marker='.',linewidth=1.8)
 ax.set(xlabel='Fixed training epoch',ylabel='Mean confidence-weighted minibatch BCE',title='DINOv2-Large: training loss (no validation phase)',xticks=[1,5,10,15,20]);ax.grid(alpha=.2);ax.legend(fontsize=9);figure('training_loss',fig)
 fig,axs=plt.subplots(1,3,figsize=(12,4.1))
 for ax,key,title in zip(axs,['recall','f1','auroc'],['Smoke recall','Smoke F1','AUROC']):
  values=[saved[m]['human_reference'][key] for m in MODES];bars=ax.bar(range(4),values,color=colors,width=.65)
  ax.set(ylim=(0,1.07),xticks=range(4),xticklabels=['Frozen','LoRA','Temporal','Fusion'],title=title,ylabel='Human-reference score');ax.tick_params(axis='x',rotation=18)
  for b,v in zip(bars,values):ax.text(b.get_x()+b.get_width()/2,v+.025,f'{v:.3f}',ha='center',fontsize=10)
 fig.suptitle('667 human references; fixed threshold 0.5; single reviewer',y=1.03);fig.tight_layout();figure('human_comparison',fig)
 fig,axs=plt.subplots(3,4,figsize=(11.5,8.2))
 for row,(reference,n) in enumerate([('human_reference',667),('combined_reference',7928),('pseudo_reference',7261)]):
  for col,mode in enumerate(MODES):
   ax=axs[row,col];matrix=np.asarray(saved[mode][reference]['confusion_matrix_true_by_predicted']);ax.imshow(np.log1p(matrix),cmap='Blues',vmin=0,vmax=np.log1p(7006))
   for i in range(2):
    for j in range(2):ax.text(j,i,str(matrix[i,j]),ha='center',va='center',color='white' if matrix[i,j]>900 else '#162d40',fontsize=12)
   ax.set(xticks=[0,1],yticks=[0,1],xticklabels=['No smoke','Smoke'],yticklabels=['No smoke','Smoke']);ax.tick_params(labelsize=8)
   if row==0:ax.set_title(NAMES[mode],fontsize=9)
   if col==0:ax.set_ylabel(reference.replace('_reference','').title()+f' (n={n})\nReference label',fontsize=9)
   if row==2:ax.set_xlabel('Predicted label')
 fig.suptitle('Confusion matrices at 0.5; pseudo rows measure reference agreement',fontsize=12);fig.tight_layout();figure('confusion_matrices',fig)
 fig,axs=plt.subplots(1,4,figsize=(12,3.4))
 for ax,mode,color in zip(axs,MODES,colors):
  metric=saved[mode]['human_reference'];bins=metric['reliability_bins'];ax.plot([0,1],[0,1],ls='--',color='.6',lw=1)
  ax.plot([b['mean_probability'] for b in bins],[b['observed_smoke_fraction'] for b in bins],color=color,lw=1)
  ax.scatter([b['mean_probability'] for b in bins],[b['observed_smoke_fraction'] for b in bins],s=[20+3*np.sqrt(b['count']) for b in bins],color=color)
  ax.set(xlim=(0,1),ylim=(0,1.02),title=NAMES[mode],xlabel='Mean smoke probability');ax.text(.04,.92,f'Brier {metric["brier"]:.3f}\nECE {metric["ece_10_bins"]:.3f}',transform=ax.transAxes,va='top',fontsize=9)
 axs[0].set_ylabel('Observed human smoke fraction');fig.suptitle('Human-reference reliability: ten fixed bins; no calibration fitting',y=1.03);fig.tight_layout();figure('human_calibration',fig)
 fig,ax=plt.subplots(figsize=(6.2,5.0))
 for mode,color in zip(MODES,colors):
  r=predictions[mode];r=r[r.human_annotation_available];order=np.argsort(-r.student_probability.to_numpy(),kind='stable');scores=r.student_probability.to_numpy()[order];truth=r.label.to_numpy()[order]
  ends=np.r_[np.flatnonzero(np.diff(scores)),len(scores)-1];tp=np.cumsum(truth)[ends];fp=(ends+1)-tp
  ax.plot(np.r_[0,fp/(truth==0).sum()],np.r_[0,tp/(truth==1).sum()],label=f'{NAMES[mode]} ({saved[mode]["human_reference"]["auroc"]:.3f})',color=color)
 ax.plot([0,1],[0,1],ls='--',c='.6',lw=1);ax.set(xlim=(0,1),ylim=(0,1.02),xlabel='False-positive fraction among human absence images',ylabel='Smoke recall',title='Human-reference ROC (not fire-free camera-hours)');ax.legend(fontsize=8,loc='lower right');figure('human_roc',fig)
 save_json(output/'analysis_summary.json',{'status':'PASSED','training_commit':inventory['training_commit'],'source_inventory_sha256':sha256(archive/'source_inventory.json'),'metric_reproduction':'all original metrics reproduced','human_reference_n':667,'pseudo_reference_n':7261,'threshold':.5,'training_or_threshold_tuning_performed':False,'figures':5})
 return validation

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--archive',required=True);parser.add_argument('--output',required=True);a=parser.parse_args();print(json.dumps(analyze(a.archive,a.output),indent=2))
