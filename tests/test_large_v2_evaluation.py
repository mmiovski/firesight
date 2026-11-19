"""Synthetic evaluation smoke test; no acquired images, labels or model execution."""
import importlib.util,json
from pathlib import Path
from types import SimpleNamespace
import pandas as pd,yaml
from firesight.evaluation.combined_test import metrics
from firesight.data.offline_review import sha256


def test_complete_evaluation_and_archived_ap_with_synthetic_predictions(tmp_path,monkeypatch):
 repo=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('eval_v2',repo/'scripts/evaluate_large_v2.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);monkeypatch.chdir(tmp_path)
 dataset=tmp_path/'dataset';dataset.mkdir();(dataset/'checksums.json').write_text('{}');rows=[]
 for i in range(7928):
  human=i<667;group=i%6 if human else 6+i%8;label=int((group<4 and (i//6)%2==1) if human else i%7==0)
  rows.append({'split':'test','image_key':'fixture-'+str(i),'label':label,'human_annotation_available':human,'split_group_id':'g'+str(group),'reference_provenance':'human_reference' if human else 'pseudo_reference'})
 frame=pd.DataFrame(rows);frame.to_parquet(dataset/'samples.parquet');arm=tmp_path/'arm_a_control';configs=tmp_path/'configs';configs.mkdir();policy=tmp_path/'calibration.json';policy.write_text(json.dumps({'status':'UNAVAILABLE_UPSTREAM_TEACHER_EXPOSURE','candidate_status':'NOT_FITTED','test_labels_used':False}))
 control={'arm':'A','arm_root':str(arm),'calibration_policy_path':str(policy),'calibration_policy_sha256':sha256(policy)}
 p=pd.DataFrame({'image_key':frame.image_key,'student_probability':frame.label*.6+.2});archive=tmp_path/'experiments/dinov2_large/v1/results'
 for mode in module.MODES:
  (configs/(mode+'.yaml')).write_text(yaml.safe_dump({'dataset_root':str(dataset),'controlled_supervision':control}));stage=archive/mode;stage.mkdir(parents=True);p.to_parquet(stage/'test_predictions.parquet');joined=frame.merge(p,on='image_key');report=metrics(joined,joined.student_probability.to_numpy());(stage/'combined_test_metrics.json').write_text(json.dumps(report))
 def predict(command,check):
  assert command[1]=='scripts/predict_final_checkpoint.py';output=Path(command[command.index('--output')+1]);output.parent.mkdir(parents=True);p.to_parquet(output);output.with_suffix('.binding.json').write_text(json.dumps({'prediction_sha256':sha256(output),'dataset_sha256':sha256(dataset/'checksums.json')}))
 monkeypatch.setattr(module,'verify_artifact',lambda p:None);monkeypatch.setattr(module.subprocess,'run',predict);module.main(SimpleNamespace(configs=str(configs),control_root=None))
 assert json.loads((arm/'evaluation_complete.json').read_text())['status']=='COMPLETE'
 result=pd.read_csv(arm/'comparison_metrics.csv');assert len(result)==24 and result.average_precision.eq(1).all()
 assert json.loads((arm/'comparison_uncertainty.json').read_text())['paired_differences']['v1_image__to__A_image']['f1']=={'lower':0.,'upper':0.}

 # Complete the independent B arm and exercise the afterok-gated joint comparison.
 arm_b=tmp_path/'arm_b_weak_half';configs_b=tmp_path/'configs_b';configs_b.mkdir();control_b=dict(control,arm='B',arm_root=str(arm_b))
 for mode in module.MODES:(configs_b/(mode+'.yaml')).write_text(yaml.safe_dump({'dataset_root':str(dataset),'controlled_supervision':control_b}))
 module.main(SimpleNamespace(configs=str(configs_b),control_root=str(arm)))
 assert len(pd.read_csv(arm_b/'comparison_metrics.csv'))==36
 comparison=json.loads((arm_b/'comparison_uncertainty.json').read_text())
 assert comparison['paired_differences']['A_image__to__B_image']['f1']=={'lower':0.,'upper':0.}
