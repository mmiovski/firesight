"""Report supplied final-checkpoint predictions. Never fit a model or tune a threshold."""
import argparse,json
from pathlib import Path
import pandas as pd
from firesight.data.model_dataset import verify_artifact
from firesight.evaluation.combined_test import metrics
from firesight.data.human_review_import import save
from firesight.data.offline_review import sha256
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dataset',required=True);p.add_argument('--predictions',required=True);p.add_argument('--output',required=True);a=p.parse_args()
 root=Path(a.dataset);verify_artifact(root);frame=pd.read_parquet(root/'samples.parquet');test=frame[frame.split.eq('test')].copy()
 binding=json.loads(Path(a.predictions).with_suffix('.binding.json').read_text())
 if binding.get('checkpoint_kind')!='fixed_schedule_final' or binding.get('dataset_sha256')!=sha256(root/'checksums.json') or binding.get('prediction_sha256')!=sha256(Path(a.predictions)) or binding.get('decision_threshold')!=.5:raise ValueError('Predictions must bind to a fixed final checkpoint and this dataset')
 prediction=pd.read_parquet(a.predictions)
 if set(prediction.columns)!= {'image_key','student_probability'} or prediction.image_key.duplicated().any() or set(prediction.image_key)!=set(test.image_key):raise ValueError('Test predictions must exactly cover the combined test identities')
 test=test.merge(prediction,on='image_key',validate='one_to_one',how='left')
 result=metrics(test,test.student_probability.to_numpy());result['dataset_checksums_sha256']=sha256(root/'checksums.json');result['prediction_file_sha256']=sha256(Path(a.predictions))
 save(Path(a.output),result);print(json.dumps({k:v for k,v in result.items() if k!='component_metrics'},indent=2))
