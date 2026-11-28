"""Conservative binary-label eligibility; preserve the fitted model and first audit."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from .autolabel import confidence_threshold,apply_predictions,binary_metrics
from .human_review_import import save
from .offline_review import sha256

POLICY='validation-selective-class-floors-v2'
FLOORS={'0':.9,'1':.8}


def revise_labels(original,output):
    original=Path(original);out=Path(output);out.mkdir(parents=True,exist_ok=True)
    save(out/'binding.json',{'policy':POLICY,'parent_output_checksums_sha256':sha256(original/'output_checksums.json'),
        'parent_prediction_sha256':sha256(original/'all_predictions.parquet'),'class_confidence_floors':FLOORS,
        'model_parameters_unchanged':True,'human_labels_unchanged':True,
        'development_note':'Initial held-out audit motivated stricter safety floors; numerical threshold search remains validation-only. Test reporting is exploratory, not an untouched confirmatory claim.'})
    checks=json.loads((original/'output_checksums.json').read_text())
    if any(sha256(original/k)!=v for k,v in checks.items()):raise ValueError('Original teacher evidence changed')
    if (out/'output_checksums.json').exists():
        checks=json.loads((out/'output_checksums.json').read_text())
        if any(sha256(out/k)!=v for k,v in checks.items()):raise ValueError('Revised labels changed')
        return json.loads((out/'summary.json').read_text())
    frame=pd.read_parquet(original/'all_predictions.parquet');p=frame.smoke_probability.to_numpy();v=frame.split.eq('validation')&frame.human_label.isin([0,1])&frame.human_evaluation_eligible
    thresholds={str(cls):confidence_threshold(frame.loc[v,'human_label'],p[v],frame.loc[v,'split_group_id'],cls,minimum_confidence=FLOORS[str(cls)]) for cls in [0,1]}
    binding=json.loads((original/'model_binding.json').read_text())
    result=apply_predictions(frame,p,thresholds,frame.nearest_training_similarity.to_numpy(),binding['support_cosine_cut'])
    result['label_policy_version']=POLICY
    if not np.array_equal(result.smoke_probability,frame.smoke_probability) or not np.array_equal(result.binary_prediction,frame.binary_prediction):raise ValueError('Policy revision changed inference')
    human=frame.human_annotation_available
    if not np.array_equal(result.loc[human,'label'],frame.loc[human,'label']):raise ValueError('Human target changed')
    result.to_parquet(out/'all_predictions.parquet',index=False);fig=result[result.kind.eq('figlib')];fig.to_parquet(out/'figlib_labels.parquet',index=False)
    result[result.human_model_disagreement].to_parquet(out/'human_model_disagreements.parquet',index=False)
    for name in ['performance.json','model_binding.json','binary_head.npz','run_binding.json']:
        from .human_review_import import immutable
        immutable(out/name,(original/name).read_bytes())
    # Numerical fitting and raw classification metrics are frozen; update selective precision/recall separately.
    selective={}
    for split in ['validation','test']:
        rr=result[result.split.eq(split)&result.human_label.isin([0,1])&result.human_evaluation_eligible];selective[split]={}
        for cls in [0,1]:
            accepted=(rr.smoke_probability if cls else 1-rr.smoke_probability)>=thresholds[str(cls)]['confidence_threshold']
            correct=int(rr.loc[accepted,'human_label'].eq(cls).sum());n=int(accepted.sum())
            selective[split][str(cls)]={'count':n,'precision':correct/n if n else None,'recall':correct/max(1,int(rr.human_label.eq(cls).sum()))}
    save(out/'thresholds.json',thresholds);save(out/'selective_performance.json',selective)
    summary=json.loads((original/'summary.json').read_text());summary.update(label_policy_version=POLICY,high_confidence_predictions=int(fig.high_confidence_prediction.sum()),
        uncertain_predictions=int(fig.uncertain_prediction.sum()),pseudo_eligible_before_split=int(fig.pseudo_label_eligible.sum()),
        training_eligible_figlib=int(fig.training_label_eligible.sum()),pseudo_training_eligible_figlib=int((fig.training_label_eligible&~fig.human_annotation_available).sum()),
        parent_policy_preserved=True,parameters_and_probabilities_unchanged=True)
    save(out/'summary.json',summary);save(out/'output_checksums.json',{p.name:sha256(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='output_checksums.json'})
    print(json.dumps(summary,indent=2),flush=True);return summary
