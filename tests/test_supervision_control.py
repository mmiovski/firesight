import copy,importlib.util,json,subprocess
from pathlib import Path
import numpy as np,pandas as pd,pytest,yaml
from firesight.models.supervision_control import VERSION,validate_control,weight_plan,calibration_audit,require_valid_calibration,fit_calibrator,EpochDiagnostics
from firesight.models.experiment_plan import validate_configuration

ROOT=Path(__file__).resolve().parents[1]
def cfg(arm='arm_b_weak_half',mode='image'):return yaml.safe_load((ROOT/'configs/ablations/large_v2'/arm/(mode+'.yaml')).read_text())
def frame():return pd.DataFrame({'split':['train']*4,'human_annotation_available':[True,True,False,False],'label':[0,1,0,1],'sample_weight':[1.,1.,.2,.1],'target_probability':[0.,1.,.4,.6],'image_key':['a','b','c','d'],'split_group_id':['g1','g2','g3','g4']})

@pytest.mark.parametrize('arm',['arm_a_control','arm_b_weak_half'])
@pytest.mark.parametrize('mode',['image','image_lora','temporal_lora','full_lora_gate'])
def test_configs_keep_all_original_scientific_settings(arm,mode):
 c=cfg(arm,mode);old=yaml.safe_load((ROOT/'configs/ablations/two_split'/(mode+'.yaml')).read_text());assert validate_configuration(c)
 for key,value in old.items():
  if key not in ['initialize_from','feature_cache_root']:assert c[key]==value
 assert 'two_split_frozen_v1' not in c['feature_cache_root']


def test_control_identical_and_half_weak_mass_normalized():
 f=frame();before=f.copy(deep=True);a=weight_plan(f,cfg('arm_a_control')['controlled_supervision']);b=weight_plan(f,cfg()['controlled_supervision'])
 assert a['objective_normalizer']==1 and b['objective_normalizer']==pytest.approx(2.3/2.15)
 assert b['effective_weight_sum']==pytest.approx(a['effective_weight_sum']) and b['human_effective_mass_fraction']>a['human_effective_mass_fraction']
 pd.testing.assert_frame_equal(f,before)

@pytest.mark.parametrize('change',[{'learning_rate':.001},{'epochs':30},{'seed':1},{'batch_size':4},{'pos_weight':3}])
def test_unapproved_factors_rejected(change):
 c=cfg();c.update(change)
 with pytest.raises(ValueError):validate_control(c)


def test_cross_arm_and_v1_dependency_paths_rejected():
 c=cfg(mode='temporal_lora');c['initialize_from']['path']=cfg('arm_a_control',mode='temporal_lora')['initialize_from']['path']
 with pytest.raises(ValueError):validate_control(c)
 c=cfg();c['controlled_supervision']['pseudo_multiplier']=.25
 with pytest.raises(ValueError):validate_control(c)


def test_weights_refuse_test_rows_or_changed_human_weights():
 f=frame();f.loc[0,'split']='test'
 with pytest.raises(ValueError):weight_plan(f,cfg()['controlled_supervision'])
 f=frame();f.loc[0,'sample_weight']=.8
 with pytest.raises(ValueError):weight_plan(f,cfg()['controlled_supervision'])


def test_teacher_exposure_and_context_leak_block_calibration():
 f=frame();temporal=np.arange(4).reshape(4,1)
 audit=calibration_audit(f,{'a','b'},temporal,teacher_sha='teacher',dataset_sha='data',context_groups=f.split_group_id.to_numpy())
 assert not audit['valid_out_of_fold_calibration'] and audit['candidate_status']=='NOT_FITTED' and not audit['test_labels_used']
 with pytest.raises(ValueError):require_valid_calibration(audit)
 temporal[2]=0;audit=calibration_audit(f,set(),temporal,teacher_sha='t',dataset_sha='d',context_groups=f.split_group_id.to_numpy())
 assert audit['folds'][0]['fit_context_intersects_held_component'] and not audit['valid_out_of_fold_calibration']
 f.loc[0,'split']='test'
 with pytest.raises(ValueError):calibration_audit(f,set(),temporal,teacher_sha='t',dataset_sha='d')


def test_calibrator_primitives_are_binary_regularized_and_not_threshold_search():
 for method in ['bias_only','regularized_platt']:
  c=fit_calibrator([-2,-1,1,2],[0,0,1,1],method);assert c['decision_threshold']==.5 and c['scale']>0 and abs(c['bias'])<1e-7
 with pytest.raises(ValueError):fit_calibrator([1,2],[1,1],'bias_only')


def test_online_diagnostics_handle_saturated_logits_without_nan():
 f=frame();d=EpochDiagnostics(f,1.);z=np.array([-100.,100.,0.,0.]);q=f.target_probability.to_numpy();w=f.sample_weight.to_numpy();bce=(q*np.logaddexp(0,-z)+(1-q)*np.logaddexp(0,z))*w
 d.add(range(4),z,q,w,bce,2.);d.gate(np.ones((4,224))*.1);r=d.finish();assert r['gradient_clip_fraction']==1 and len(r['strata'])==4
 for s in r['strata']:assert s['weighted_loss_sum']==pytest.approx(s['soft_positive_loss_sum']+s['soft_negative_loss_sum'])
 json.dumps(r,allow_nan=False)


def submit_module():
 spec=importlib.util.spec_from_file_location('submit_v2',ROOT/'scripts/submit_large_v2.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def test_exact_ten_submissions_dependencies_and_no_monitoring(tmp_path):
 m=submit_module();plan=json.loads((ROOT/'experiments/dinov2_large/v2/provenance/experimental_plan.json').read_text());jobs=m.render(plan,'/release',tmp_path)
 for j in jobs:(tmp_path/j['script_name']).write_text(j['body'])
 calls=[]
 def runner(cmd,**kw):calls.append(cmd);return subprocess.CompletedProcess(cmd,0,str(100+len(calls))+'\n','')
 records=m.submit_once(jobs,tmp_path,runner=runner);assert len(records)==10 and all(c[0]=='sbatch' for c in calls)
 assert records[0]['dependencies']==[] and records[1]['dependencies']==['101'] and records[5]['dependencies']==[]
 assert records[9]['dependencies']==['109','105']
 with pytest.raises(FileExistsError):m.submit_once(jobs,tmp_path,runner=runner)
 assert len(calls)==10


def test_submission_failure_preserves_receipt_without_retry(tmp_path):
 m=submit_module();plan=json.loads((ROOT/'experiments/dinov2_large/v2/provenance/experimental_plan.json').read_text());jobs=m.render(plan,'/release',tmp_path)
 for j in jobs:(tmp_path/j['script_name']).write_text(j['body'])
 def fail(cmd,**kw):raise subprocess.CalledProcessError(1,cmd)
 with pytest.raises(subprocess.CalledProcessError):m.submit_once(jobs,tmp_path,runner=fail)
 receipt=json.loads((tmp_path/'submission.json').read_text());assert receipt['status']=='STOPPED' and len(receipt['jobs'])==1
