import hashlib,json,math
from pathlib import Path
import pytest
from firesight.evaluation.experiment_archive import verify_inventory,assert_equivalent,validate_history


def test_inventory_checks_bytes_hash_and_rejects_path_aliases(tmp_path):
 p=tmp_path/'weight.pt';p.write_bytes(b'synthetic-placeholder')
 entry={'relative_path':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 assert verify_inventory(tmp_path,{'files':[entry]})['files']==1
 with pytest.raises(ValueError):verify_inventory(tmp_path,{'files':[entry,entry]})
 with pytest.raises(ValueError):verify_inventory(tmp_path,{'files':[dict(entry,relative_path='../outside')]})
 p.write_bytes(b'changed')
 with pytest.raises(ValueError):verify_inventory(tmp_path,{'files':[entry]})


def test_numerical_reproduction_strict_schema_but_floating_tolerance():
 assert_equivalent({'metrics':[.1,None,3]},{'metrics':[.1+1e-15,None,3]})
 with pytest.raises(ValueError):assert_equivalent({'x':.1},{'x':.2})
 with pytest.raises(ValueError):assert_equivalent({'x':.1,'extra':1},{'x':.1})
 with pytest.raises(ValueError):assert_equivalent({'x':float('nan')},{'x':.1})


def test_fixed_history_rejects_partial_nonfinite_or_wrong_steps():
 h=[{'epoch':i,'training_loss':.2,'seconds':2.} for i in range(1,21)]
 result={'status':'COMPLETE','fixed_epochs':20,'optimizer_steps':40,'training_samples':3,'binding':{'config':{'batch_size':2}},'no_validation_or_test_selection':True,'frozen_representations_unchanged':True}
 assert validate_history(h,result)['epoch_seconds']==40
 with pytest.raises(ValueError):validate_history(h[:-1],result)
 with pytest.raises(ValueError):validate_history(h,dict(result,optimizer_steps=39))
 h[0]['training_loss']=float('nan')
 with pytest.raises(ValueError):validate_history(h,result)


def test_metric_replay_and_tampered_predictions_fail(tmp_path):
 import pandas as pd
 from firesight.evaluation.combined_test import metrics
 from firesight.evaluation.experiment_archive import sha256,reproduce_evaluation,MODES
 dataset=tmp_path/'dataset';dataset.mkdir();run=tmp_path/'run';run.mkdir()
 frame=pd.DataFrame({'image_key':['a','b'],'split':['test','test'],'label':[0,1],'human_annotation_available':[True,False],'reference_provenance':['human_reference','pseudo_reference'],'split_group_id':['event-a','event-b'],'physical_event_id':[None,None]})
 frame.to_parquet(dataset/'samples.parquet',index=False);(dataset/'checksums.json').write_text(json.dumps({'samples.parquet':sha256(dataset/'samples.parquet')}))
 for mode in MODES:
  folder=run/mode;folder.mkdir();(folder/'final.pt').write_bytes(b'fixture-only')
  prediction=pd.DataFrame({'image_key':['a','b'],'student_probability':[.2,.8]});prediction.to_parquet(folder/'test_predictions.parquet',index=False)
  binding={'checkpoint_kind':'fixed_schedule_final','mode':mode,'epochs_completed':20,'decision_threshold':.5,'no_test_selection':True,'checkpoint_sha256':sha256(folder/'final.pt'),'dataset_sha256':sha256(dataset/'checksums.json'),'prediction_sha256':sha256(folder/'test_predictions.parquet')}
  (folder/'test_predictions.binding.json').write_text(json.dumps(binding));result=metrics(frame,prediction.student_probability.to_numpy());result.update(dataset_checksums_sha256=binding['dataset_sha256'],prediction_file_sha256=binding['prediction_sha256'])
  (folder/'combined_test_metrics.json').write_text(json.dumps(result))
  history=[{'epoch':i,'training_loss':.1,'seconds':1.} for i in range(1,21)];(folder/'training_history.json').write_text(json.dumps(history))
  training={'status':'COMPLETE','fixed_epochs':20,'training_samples':3,'optimizer_steps':40,'binding':{'mode':mode,'dataset_sha256':binding['dataset_sha256'],'config':{'batch_size':2}},'no_validation_or_test_selection':True,'frozen_representations_unchanged':True}
  (folder/'result.json').write_text(json.dumps(training))
 assert reproduce_evaluation(dataset,run)['status']=='PASSED'
 # Public replay uses the checksum-bound compact export, without restart checkpoints.
 provenance=tmp_path/'provenance';provenance.mkdir();models=tmp_path/'models';models.mkdir()
 original=run/'image/final.pt';original_sha=sha256(original);original.rename(run/'image/original-restart.fixture')
 compact=models/'image.pt';compact.write_bytes(b'compact-fixture')
 (provenance/'checkpoint_audit.json').write_text(json.dumps({'format':'firesight-dinov2-large-inference-v1','models':{'image':{'original_checkpoint_sha256':original_sha,'compact_checkpoint_sha256':sha256(compact)}}}))
 assert reproduce_evaluation(dataset,run)['status']=='PASSED'
 compact.write_bytes(b'wrong')
 with pytest.raises(ValueError):reproduce_evaluation(dataset,run)
 compact.write_bytes(b'compact-fixture')
 p=run/'image/test_predictions.parquet';prediction.loc[0,'student_probability']=.9;prediction.to_parquet(p,index=False)
 with pytest.raises(ValueError):reproduce_evaluation(dataset,run)
