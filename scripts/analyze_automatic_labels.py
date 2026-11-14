"""Audit binary predictions and expanded eligibility without fitting to held-out labels."""
from pathlib import Path
import argparse
import json,numpy as np,pandas as pd
from firesight.data.autolabel import binary_metrics
from firesight.data.human_review_import import save
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--metadata',default='data/interim/automatic_labeling/v1');parser.add_argument('--dataset',default='data/processed/multimodal/v3_auto');parser.add_argument('--output');args=parser.parse_args()
meta=Path(args.metadata);labels=meta/'labels_selective_v2'
f=pd.read_parquet(labels/'all_predictions.parquet');d=pd.read_parquet(Path(args.dataset)/'samples.parquet');fig=d[d.kind.eq('figlib')]
performance=json.loads((labels/'performance.json').read_text());thresholds=json.loads((labels/'thresholds.json').read_text())
unknown=~fig.human_annotation_available
categories={'human_authoritative_figlib':int(fig.human_annotation_available.sum()),'model_generated_figlib':int(unknown.sum()),
 'model_generated_training_eligible':int((unknown&fig.training_label_eligible).sum()),
 'model_generated_uncertain':int((unknown&fig.uncertain_prediction).sum()),
 'model_generated_reliable_but_not_training_eligible':int((unknown&~fig.uncertain_prediction&~fig.training_label_eligible).sum()),
 'threshold_high_confidence_model_generated':int((unknown&fig.high_confidence_prediction).sum()),
 'all_decoded_binary_records':len(fig),'undecodable_members':len(pd.read_parquet(meta/'undecodable_members.parquet')),
 'human_annotations_total':int(d.human_annotation_available.sum()),'human_followup_revisions':505,
 'human_figlib_training_eligible':int((fig.human_annotation_available&fig.training_label_eligible).sum())}
assert categories['model_generated_figlib']==categories['model_generated_training_eligible']+categories['model_generated_uncertain']+categories['model_generated_reliable_but_not_training_eligible']
postfilters={}
for split in ['validation','test']:
 rr=f[f.split.eq(split)&f.human_label.isin([0,1])&f.human_evaluation_eligible]
 accepted=rr.high_confidence_prediction & rr.within_training_feature_support & ~rr.temporal_isolated_flip
 result={}
 for cls in [0,1]:
  r=rr[accepted&rr.binary_prediction.eq(cls)];correct=int(r.human_label.eq(cls).sum())
  result[str(cls)]={'selected':len(r),'precision':correct/len(r) if len(r) else None,'recall':correct/max(1,int(rr.human_label.eq(cls).sum()))}
 postfilters[split]=result
byyear=[]
for year,rr in fig.groupby(pd.to_datetime(fig.capture_epoch_s,unit='s',utc=True).dt.year):
 byyear.append({'year':int(year),'records':len(rr),'predicted_smoke':int(rr.binary_prediction.sum()),'uncertain_prediction':int(rr.uncertain_prediction.sum()),'training_eligible':int(rr.training_label_eligible.sum())})
# Group-bootstrap intervals describe the small held-out sample only, never corpus-wide guarantees.
rng=np.random.default_rng(20261114);rr=f[f.split.eq('test')&f.human_label.isin([0,1])&f.human_evaluation_eligible];groups=sorted(set(rr.split_group_id));boot={k:[] for k in ['precision','recall','auroc','brier']}
for _ in range(500):
 sample=pd.concat([rr[rr.split_group_id.eq(g)] for g in rng.choice(groups,len(groups),replace=True)])
 scores=binary_metrics(sample.human_label.to_numpy(),sample.smoke_probability.to_numpy())
 for key in boot:
  if scores[key] is not None:boot[key].append(scores[key])
intervals={k:{'lower':float(np.quantile(v,.025)),'upper':float(np.quantile(v,.975)),'resamples_defined':len(v),'groups':len(groups)} for k,v in boot.items() if v}
report={'counts':categories,'post_confidence_support_temporal_filter_performance':postfilters,'by_year':byyear,
 'heldout_component_bootstrap_95_percentile':intervals,'bootstrap_note':'Only three held-out components; descriptive instability, not a population precision guarantee',
 'train_classes':{str(k):int(v) for k,v in d[d.training_label_eligible].label.value_counts().items()},
 'training_figlib_classes':{str(k):int(v) for k,v in fig[fig.training_label_eligible].label.value_counts().items()},
 'prediction_disagreement_duplicate_pixel_groups':int((fig.groupby('rgb_pixel_sha256').binary_prediction.nunique()>1).sum()),
 'uncertain_human_targets':int((d.human_annotation_available & ~d.human_label.isin([0,1])).sum()),
 'timing_holds':int(fig.timing_hold.sum()),'scientific_holds':int(fig.scientific_hold.sum()),
 'outside_prior_scientific_candidate_scope':int((~fig.candidate_review_pool).sum()),'training_eligible_components':int(fig[fig.training_label_eligible].split_group_id.nunique()),
 'eligibility_reason_counts':fig.eligibility_reasons.str.split(';').explode().value_counts().to_dict()}
save(Path(args.output) if args.output else meta/'quality_analysis.json',report);print(json.dumps(report,indent=2))
