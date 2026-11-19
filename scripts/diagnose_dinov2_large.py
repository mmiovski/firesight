"""Read archived Large v1 predictions; fixed diagnostic grids, never threshold selection.

Run: .venv/bin/python scripts/diagnose_dinov2_large.py --review-root ~/Downloads/FireSight_Reviewer_A
"""
import argparse,json,os
from pathlib import Path
import numpy as np,pandas as pd
from firesight.evaluation.large_diagnostics import curves,threshold_scores,grouped_intervals,supervision,training_dynamics,FIXED_THRESHOLDS
from firesight.evaluation.experiment_archive import MODES,sha256
from firesight.data.autolabel import binary_metrics

NAMES=['Frozen','LoRA','Temporal','Fusion'];COLORS=['#3f6c8f','#d18b32','#3d8c74','#9a5d85']

def write_json(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')

def main(root,output,figures,review_root):
 root,output,figures=map(Path,[root,output,figures]);output.mkdir(parents=True,exist_ok=True);figures.mkdir(parents=True,exist_ok=True)
 dataset=root/'data/v4_two_split';frame=pd.read_parquet(dataset/'samples.parquet');test=frame[frame.split.eq('test')].copy();inputs={}
 for f in [dataset/'checksums.json',dataset/'samples.parquet',root/'CHECKSUMS.json']:
  inputs[str(f)]=sha256(f)
 for mode in MODES:
  f=root/'results'/mode/'test_predictions.parquet';inputs[str(f)]=sha256(f);pred=pd.read_parquet(f)
  assert len(pred)==7928 and pred.image_key.is_unique
  test=test.merge(pred.rename(columns={'student_probability':mode}),on='image_key',validate='one_to_one')
 human=test[test.human_annotation_available].copy();assert len(human)==667 and len(test)==7928
 rows=[];thresholds=[];probabilities=[];curve_data=[]
 for cohort,g in [('human',human),('pseudo',test[~test.human_annotation_available]),('combined',test)]:
  for mode in MODES:
   metric=binary_metrics(g.label.to_numpy(),g[mode].to_numpy());curve,ap=curves(g.label,g[mode]);curve['mode']=mode;curve['cohort']=cohort;curve_data.append(curve)
   rows.append({'cohort':cohort,'mode':mode,'average_precision':ap,**{k:metric[k] for k in ['n','accuracy','precision','recall','f1','auroc','brier','ece_10_bins','tn','fp','fn','tp']}})
   for t in FIXED_THRESHOLDS:thresholds.append({'cohort':cohort,'mode':mode,'threshold':t,**threshold_scores(g.label,g[mode],t)})
   for label,part in g.groupby('label'):
    probabilities.append({'cohort':cohort,'mode':mode,'label':int(label),'n':len(part),**{f'q{q}':float(part[mode].quantile(q)) for q in [0,.1,.25,.5,.75,.9,1]},'between_04_06':int(part[mode].between(.4,.6).sum())})
 pd.DataFrame(rows).to_csv(output/'metrics.csv',index=False);pd.DataFrame(thresholds).to_csv(output/'fixed_threshold_grid.csv',index=False);pd.DataFrame(probabilities).to_csv(output/'probability_quantiles.csv',index=False);pd.concat(curve_data).to_parquet(output/'roc_pr_points.parquet',index=False)
 write_json(output/'grouped_uncertainty.json',grouped_intervals(human));write_json(output/'supervision.json',supervision(frame));dynamics=training_dynamics(root/'results');pd.DataFrame(dynamics).to_csv(output/'training_dynamics.csv',index=False)
 summaries=[]
 test['reference']=np.where(test.human_annotation_available,'human','pseudo');test['weather_complete']=np.where(test.weather_valid_fraction.eq(1),'complete','incomplete');test['temporal_coverage']=test.temporal_context_count.astype(str)
 test['source_offset_bin']=pd.cut(test.offset_from_visible_plume_s,[-np.inf,0,300,900,np.inf],right=False,labels=['pre_reference','0_to_299s','300_to_899s','900s_or_later']).astype(str)
 for field in ['split_group_id','sequence_id','camera_id','weather_complete','temporal_coverage','location_status','source_offset_bin']:
  for (reference,value),g in test.groupby(['reference',field],dropna=False):
   for mode in MODES:summaries.append({'field':field,'reference':reference,'value':str(value),'mode':mode,'positive_n':int(g.label.sum()),**threshold_scores(g.label,g[mode],.5)})
 pd.DataFrame(summaries).to_csv(output/'stratified_errors.csv',index=False)
 disagreement=[]
 for a,b in [('image','image_lora'),('image_lora','temporal_lora'),('temporal_lora','full_lora_gate')]:
  for ref,g in test.groupby('reference'):
   ca=g[a].ge(.5).eq(g.label);cb=g[b].ge(.5).eq(g.label)
   disagreement.append({'reference':ref,'from':a,'to':b,'prediction_changes':int(g[a].ge(.5).ne(g[b].ge(.5)).sum()),'correct_to_wrong':int((ca&~cb).sum()),'wrong_to_correct':int((~ca&cb).sum()),'probability_increases':int(g[b].gt(g[a]).sum()),'mean_probability_change':float((g[b]-g[a]).mean())})
 pd.DataFrame(disagreement).to_csv(output/'paired_changes.csv',index=False)
 loo=[]
 for group in sorted(human.split_group_id.unique()):
  g=human[human.split_group_id.ne(group)]
  for mode in MODES:loo.append({'omitted_group':group,'mode':mode,**threshold_scores(g.label,g[mode],.5)})
 pd.DataFrame(loo).to_csv(output/'leave_one_group_out.csv',index=False)
 human.to_parquet(output/'human_error_index.parquet',index=False)
 # Every original human image is SHA-verified before producing photometric proxies.
 if review_root:
  from PIL import Image,ImageOps,ImageDraw
  photometry=[]
  for r in human.itertuples():
   path=Path(review_root)/r.local_review_path
   if sha256(path)!=r.member_sha256:raise ValueError('Review image differs: '+r.image_key)
   with Image.open(path) as im:
    im.load();a=np.asarray(im.convert('L').resize((256,144)),float);photometry.append({'image_key':r.image_key,'width':im.width,'height':im.height,'grayscale_mean':float(a.mean()),'grayscale_std':float(a.std()),'p10':float(np.quantile(a,.1)),'p90':float(np.quantile(a,.9))})
  photo=pd.DataFrame(photometry);photo.to_csv(output/'human_photometric_proxies.csv',index=False)
  # Deterministic representative diagnostic selection, not a labeling operation.
  chosen=[]
  for seq,g in human[human.kind.eq('figlib')].groupby('sequence_id'):
   positive=g[g.label.eq(1)].sort_values('capture_epoch_s');negative=g[g.label.eq(0)].sort_values('capture_epoch_s')
   pools=[('positive_early',positive.head(1)),('positive_late',positive.tail(1)),('baseline_to_lora_miss',positive[positive.image.ge(.5)&positive.image_lora.lt(.5)].iloc[:1]),('fusion_regression',positive[positive.temporal_lora.ge(.5)&positive.full_lora_gate.lt(.5)].iloc[:1]),('near_threshold',positive.iloc[np.argsort(abs(positive.full_lora_gate.to_numpy()-.5))[:1]]),('absence_control',negative.tail(1))]
   seen=set()
   for reason,part in pools:
    for idx,r in part.iterrows():
     if r.image_key not in seen:chosen.append({**r.to_dict(),'selection_reason':reason});seen.add(r.image_key)
  extra=[('diagnostic_FP_at_0.3',human[human.label.eq(0)&human.sequence_id.eq('20180706_FIRE_sm-n-mobo-c')].nlargest(1,'image_lora')),('diagnostic_FP_at_0.2',human[human.label.eq(0)&human.kind.ne('figlib')].nlargest(1,'image_lora')),('HP_absence_control',human[human.kind.ne('figlib')&human.camera_id.eq('hp-n-mobo-m')].sort_values('capture_epoch_s').head(1))]
  for reason,part in extra:
   for _,r in part.iterrows():
    if r.image_key not in {v['image_key'] for v in chosen}:chosen.append({**r.to_dict(),'selection_reason':reason})
  selection=pd.DataFrame(chosen).reset_index(drop=True);selection['review_id']=[f'D{i+1:02}' for i in range(len(selection))];selection.to_parquet(output/'visual_review_selection.parquet',index=False)
  for page,start in enumerate(range(0,len(selection),8),1):
   chunk=selection.iloc[start:start+8];sheet=Image.new('RGB',(1280,4*440),'white');draw=ImageDraw.Draw(sheet)
   for k,r in enumerate(chunk.itertuples()):
    with Image.open(Path(review_root)/r.local_review_path) as im:thumb=ImageOps.contain(im.convert('RGB'),(630,350))
    x=(k%2)*640;y=(k//2)*440;sheet.paste(thumb,(x,y));text=f'{r.review_id} {r.sequence_id}\n{r.filename} human={r.label} ({r.selection_reason})\np1/2/3/4: '+ '/'.join(f'{getattr(r,m):.3f}' for m in MODES)
    draw.multiline_text((x+5,y+354),text,fill='black',spacing=3)
   sheet.save(figures/f'visual_contact_sheet_{page}.jpg',quality=93)
  inputs['review_images_sha_verified']=len(human)
 os.environ.setdefault('MPLCONFIGDIR',str(Path('.cache/dinov2_large_diagnostics/matplotlib')))
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
 def save(name,fig):fig.savefig(figures/(name+'.png'),dpi=180,bbox_inches='tight');plt.close(fig)
 fig,axs=plt.subplots(1,2,figsize=(11,4.3))
 for mode,name,color in zip(MODES,NAMES,COLORS):
  c,ap=curves(human.label,human[mode]);axs[0].plot(np.r_[0,c.false_positive_rate],np.r_[0,c.recall],color=color,label=name);axs[1].step(np.r_[0,c.recall],np.r_[1,c.precision],where='post',color=color,label=f'{name} AP={ap:.3f}')
 axs[0].plot([0,1],[0,1],'--',c='.7');axs[0].set(xlabel='False-positive fraction',ylabel='Recall',title='Human ROC');axs[1].set(xlabel='Recall',ylabel='Precision',title='Human precision–recall');axs[1].axhline(human.label.mean(),c='.7',ls='--')
 for ax in axs:ax.set(xlim=(0,1),ylim=(0,1.02));ax.legend(fontsize=8)
 fig.suptitle('Archived test predictions; curves do not select an operating threshold');fig.tight_layout();save('roc_pr_human',fig)
 fig,axs=plt.subplots(2,4,figsize=(13,6))
 for col,(m,n,c) in enumerate(zip(MODES,NAMES,COLORS)):
  for row,label in enumerate([0,1]):axs[row,col].hist(human.loc[human.label.eq(label),m],bins=np.linspace(0,1,21),color=c);axs[row,col].axvline(.5,c='black',ls='--');axs[row,col].set(title=f'{n}: human '+['absence','smoke'][label],xlabel='Smoke probability',ylabel='Images')
 fig.tight_layout();save('probability_distributions',fig)
 fig,axs=plt.subplots(1,4,figsize=(13,3.4))
 for ax,key in zip(axs,['precision','recall','f1','false_positive_rate']):
  for m,n,c in zip(MODES,NAMES,COLORS):
   g=pd.DataFrame(thresholds);g=g[g.cohort.eq('human')&g['mode'].eq(m)];ax.plot(g.threshold,g[key],'.-',c=c,label=n)
  ax.axvline(.5,c='.7',ls='--');ax.set(title=key.replace('_',' ').title(),xlabel='Fixed diagnostic threshold',ylim=(0,1.05));ax.grid(alpha=.2)
 axs[-1].legend(fontsize=8);fig.suptitle('Predeclared grid 0.1–0.9: no threshold selected');fig.tight_layout();save('fixed_thresholds',fig)
 fig,axs=plt.subplots(1,4,figsize=(13,3.6))
 for ax,m,n,c in zip(axs,MODES,NAMES,COLORS):
  metric=binary_metrics(human.label.to_numpy(),human[m].to_numpy());b=metric['reliability_bins'];ax.plot([0,1],[0,1],'--',c='.7');ax.plot([x['mean_probability'] for x in b],[x['observed_smoke_fraction'] for x in b],'.-',c=c);ax.set(xlim=(0,1),ylim=(0,1),title=n,xlabel='Mean smoke probability');ax.text(.04,.92,f'Brier={metric["brier"]:.3f}\nECE={metric["ece_10_bins"]:.3f}',va='top',transform=ax.transAxes)
 axs[0].set_ylabel('Observed smoke fraction');fig.suptitle('10 fixed bins; no calibrator fitted on the test set');fig.tight_layout();save('reliability',fig)
 fig,ax=plt.subplots(figsize=(8,4))
 for m,n,c in zip(MODES,NAMES,COLORS):
  h=json.loads((root/'results'/m/'training_history.json').read_text());ax.plot([x['epoch'] for x in h],[x['training_loss'] for x in h],'.-',label=n,c=c)
 ax.set(xlabel='Epoch',ylabel='Weighted minibatch BCE',title='Training objectives; no held-out learning curves');ax.legend();save('training_losses',fig)
 fig,axs=plt.subplots(1,2,figsize=(10,4))
 for ax,key in zip(axs,['f1','auroc']):
  ci=grouped_intervals(human)['models']
  values=[next(x[key] for x in rows if x['cohort']=='human' and x['mode']==m) for m in MODES];lower=[ci[m][key]['lower'] for m in MODES];upper=[ci[m][key]['upper'] for m in MODES]
  ax.errorbar(range(4),values,yerr=[np.array(values)-lower,np.array(upper)-values],fmt='o',capsize=5);ax.set(xticks=range(4),xticklabels=NAMES,ylim=(0,1.02),title=key.upper())
 fig.suptitle('Conditional component-bootstrap 95% intervals; only six human groups');fig.tight_layout();save('grouped_uncertainty',fig)
 write_json(output/'input_binding.json',{'inputs':inputs,'test_observations':len(test),'human_observations':len(human),'threshold_selection':False,'calibration_fitting':False,'training':False})
 print(json.dumps({'test':len(test),'human':len(human),'figures':len(list(figures.glob('*.png'))),'visual_selection':len(selection) if review_root else 0}))

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',default='experiments/dinov2_large/v1');p.add_argument('--output',default='experiments/dinov2_large/diagnostics_v1');p.add_argument('--figures',default='reports/experiments/figures/dinov2_large_diagnostics');p.add_argument('--review-root');a=p.parse_args();main(a.root,a.output,a.figures,a.review_root)
