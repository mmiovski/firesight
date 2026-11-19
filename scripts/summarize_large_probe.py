"""Summarize inference-only cached-representation stress tests; never tune thresholds."""
import argparse,json,os
from pathlib import Path
import numpy as np,pandas as pd
from firesight.evaluation.large_diagnostics import threshold_scores
from firesight.evaluation.experiment_archive import MODES


def main(root,probe,output,figures):
 root,probe,output,figures=map(Path,[root,probe,output,figures]);df=pd.read_parquet(root/'data/v4_two_split/samples.parquet');raw=pd.read_parquet(probe/'probe_predictions.parquet');assert len(raw)==4*(15945+7928)
 merged=raw.merge(df.drop(columns=['split']).reset_index(names='row_index'),on=['row_index','image_key'],validate='many_to_one');assert len(merged)==len(raw)
 metrics=[];consistency=[];residuals=[];gates=[];training_scores=[]
 variants=['reference','anchor_only','weather_missing','geo_missing','both_missing','gate_unity']
 for mode,g in merged.groupby('mode'):
  test=g[g.split.eq('test')];archived=pd.read_parquet(root/'results'/mode/'test_predictions.parquet');comp=test.merge(archived,on='image_key',validate='one_to_one');delta=comp.reference-comp.student_probability
  consistency.append({'mode':mode,'n':len(comp),'mean_absolute_probability_difference':float(abs(delta).mean()),'max_absolute_probability_difference':float(abs(delta).max()),'decision_flips':int(comp.reference.ge(.5).ne(comp.student_probability.ge(.5)).sum())})
  for ref,part in [('human',test[test.human_annotation_available]),('pseudo',test[~test.human_annotation_available])]:
   for variant in variants:
    if variant not in part or part[variant].isna().all():continue
    assert part[variant].notna().all()
    for level,subset in [('all',part)]+[(str(k),v) for k,v in part.groupby('split_group_id')]:
     d=subset[variant]-subset.reference
     metrics.append({'mode':mode,'reference_provenance':ref,'group':level,'variant':variant,'mean_probability_change':float(d.mean()),'mean_absolute_probability_change':float(abs(d).mean()),'decision_changes_from_probe':int(subset[variant].ge(.5).ne(subset.reference.ge(.5)).sum()),**threshold_scores(subset.label,subset[variant],.5)})
  tr=g[g.split.eq('train')].copy();tr['margin_loss_residual']=tr.sample_weight*(tr.reference-tr.target_probability)
  for human,p in tr.groupby('human_annotation_available'):
   training_scores.append({'mode':mode,'human':bool(human),**threshold_scores(p.label,p.reference,.5),'positive_min_probability':float(p.loc[p.label.eq(1),'reference'].min()),'negative_max_probability':float(p.loc[p.label.eq(0),'reference'].max()),'in_sample_not_generalization':True})
  for (human,label),p in tr.groupby(['human_annotation_available','label']):residuals.append({'mode':mode,'human':bool(human),'binary_label':int(label),'n':len(p),'mean_weighted_margin_residual':float(p.margin_loss_residual.mean()),'absolute_residual_sum':float(abs(p.margin_loss_residual).sum()),'signed_residual_sum':float(p.margin_loss_residual.sum()),'note':'Inference-mode w*(p-q) residual proxy; not an archived training gradient or backbone gradient'})
 full=merged[merged['mode'].eq('full_lora_gate')&merged.split.eq('test')]
 for ref,part in [('human',full[full.human_annotation_available]),('pseudo',full[~full.human_annotation_available])]:
  for level,g in [('all',part)]+[(str(k),v) for k,v in part.groupby('split_group_id')]:
   for block in ['temporal','weather','geo']:
    v=g[block+'_gate_mean'];gates.append({'reference':ref,'group':level,'block':block,'n':len(g),'gate_mean':float(v.mean()),'mean_gate_q10':float(v.quantile(.1)),'mean_gate_q90':float(v.quantile(.9)),'dimension_saturation_fraction':float(g[block+'_gate_saturated_fraction'].mean()),'gated_rms_mean':float(g[block+'_gated_rms'].mean()),'not_causal_importance':True})
 for name,rows in [('probe_consistency',consistency),('probe_sensitivity',metrics),('training_residual_proxy',residuals),('gate_summaries',gates),('training_endpoint_scores',training_scores)]:pd.DataFrame(rows).to_csv(output/(name+'.csv'),index=False)
 os.environ.setdefault('MPLCONFIGDIR',str(Path('.cache/dinov2_large_diagnostics/matplotlib')))
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 fig,axs=plt.subplots(1,2,figsize=(10,4))
 for ref,color in [('human','#3f6c8f'),('pseudo','#d18b32')]:
  g=pd.DataFrame(gates);g=g[g.reference.eq(ref)&g['group'].eq('all')];x=np.arange(3)+(-.17 if ref=='human' else .17);axs[0].bar(x,g.gate_mean,width=.32,label=ref,color=color)
 axs[0].set(xticks=range(3),xticklabels=['Temporal','Weather','Geospatial'],ylabel='Mean sigmoid gate',ylim=(0,1),title='Gate magnitude ≠ causal importance');axs[0].legend()
 m=pd.DataFrame(metrics);m=m[m['mode'].eq('full_lora_gate')&m.reference_provenance.eq('human')&m['group'].eq('all')];axs[1].bar(range(len(m)),m.recall,color='#3f6c8f');axs[1].set(xticks=range(len(m)),xticklabels=m.variant,ylim=(0,1),ylabel='Human recall @0.5',title='Inference stress tests, not trained ablations');axs[1].tick_params(axis='x',rotation=45)
 fig.tight_layout();fig.savefig(figures/'gate_sensitivity.png',dpi=180,bbox_inches='tight');plt.close(fig)
 print(pd.DataFrame(consistency).to_string(index=False));print(m.to_string(index=False));print(pd.DataFrame(gates).query('group=="all"').to_string(index=False))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',default='experiments/dinov2_large/v1');p.add_argument('--probe',default='experiments/dinov2_large/diagnostics_v1/cached_probe');p.add_argument('--output',default='experiments/dinov2_large/diagnostics_v1');p.add_argument('--figures',default='reports/experiments/figures/dinov2_large_diagnostics');a=p.parse_args();main(a.root,a.probe,a.output,a.figures)
