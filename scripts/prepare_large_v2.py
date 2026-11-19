"""Build versioned controlled-arm configs and a training-only calibration audit; no jobs."""
from pathlib import Path
import json
import numpy as np,pandas as pd,yaml
from firesight.data.offline_review import sha256
from firesight.models.supervision_control import DATASET_SHA,VERSION,weight_plan,calibration_audit
from firesight.models.experiment_plan import MODES,validate_configuration

ROOT='/work/hdd/bidb/mmiovski/firesight/experiments/dinov2_large_v2_supervision_20261118'
META='/projects/bidb/mmiovski/firesight/manifests/training/dinov2_large_v2_supervision_20261118'

def main():
 out=Path('experiments/dinov2_large/v2_supervision');out.mkdir(exist_ok=True)
 dataset=Path('experiments/dinov2_large/v1/data/v4_two_split');assert sha256(dataset/'checksums.json')==DATASET_SHA
 frame=pd.read_parquet(dataset/'samples.parquet');train=frame[frame.split.eq('train')]
 assert len(train)==15945 and frame.split.eq('test').sum()==7928
 teacher=Path('data/interim/automatic_labeling/v1/labels_selective_v2/model_binding.json');binding=json.loads(teacher.read_text());keys=set(binding['teacher_train_image_keys'])
 audit=calibration_audit(train,keys,np.load(dataset/'temporal_indices.npy'),teacher_sha=sha256(teacher),dataset_sha=DATASET_SHA,context_groups=frame.split_group_id.to_numpy())
 assert not audit['valid_out_of_fold_calibration'] and sum(f['held_teacher_exposed_n'] for f in audit['folds'])==762
 # Raw probabilities/threshold stay fixed; no test labels or in-sample logits used to fit.
 (out/'calibration_policy.json').write_text(json.dumps(audit,indent=2)+'\n');receipt_sha=sha256(out/'calibration_policy.json');arms=[]
 for arm,name,multiplier in [('A','arm_a_control',1.),('B','arm_b_weak_half',.5)]:
  root=ROOT+'/'+name;control={'version':VERSION,'arm':arm,'pseudo_multiplier':multiplier,'normalization':'preserve_v1_weight_sum','dataset_sha256':DATASET_SHA,'arm_root':root,'calibration_policy_path':META+'/calibration_policy.json','calibration_policy_sha256':receipt_sha};configs=[]
  for mode in MODES:
   source=Path('configs/ablations/two_split')/(mode+'.yaml');c=yaml.safe_load(source.read_text());c['feature_cache_root']=root+'/representation_cache'
   if c['initialize_from']:c['initialize_from']['path']=root+'/'+c['initialize_from']['mode']+'/final.pt'
   c['controlled_supervision']=control;assert validate_configuration(c)
   path=Path('configs/ablations/large_v2')/name/(mode+'.yaml');path.write_text(yaml.safe_dump(c,sort_keys=False));configs.append({'mode':mode,'path':str(path),'sha256':sha256(path),'original_config_sha256':sha256(source)})
  arms.append({'arm':arm,'root':root,'configs':configs,'supervision':weight_plan(train,control)})
 (out/'plan.json').write_text(json.dumps({'experiment':'dinov2-large-v2-controlled-supervision','root':ROOT,'metadata_root':META,'dataset_sha256':DATASET_SHA,'training_n':15945,'combined_test_n':7928,'seed':20261113,'epochs':20,'no_monitoring_after_submission':True,'arms':arms,'calibration_policy_sha256':receipt_sha,'calibrated_metrics_available':False,'test_interpretation':'already examined exploratory cohort; pseudo reference agreement is not independent accuracy'},indent=2)+'\n')
 print(json.dumps({'arms':[a['supervision'] for a in arms],'calibration_status':audit['status']},indent=2))
if __name__=='__main__':main()
