import json,numpy as np,pandas as pd,pytest
from firesight.data.autolabel import apply_predictions
from firesight.data.selective_labels import revise_labels
from firesight.data.offline_review import sha256


def original(tmp_path):
 p=tmp_path/'original';p.mkdir();n=62;human=[True]*60+[False]*2
 f=pd.DataFrame(dict(image_key=[str(i) for i in range(n)],kind=['figlib']*n,sequence_id=['val']*60+['new']*2,camera_id=['c']*n,
 capture_epoch_s=np.arange(n)*60,human_label=[0]*30+[1]*30+[-1]*2,human_annotation_available=human,
 human_training_eligible=[True]*n,human_evaluation_eligible=[True]*n,scientific_hold=[False]*n,
 candidate_review_pool=[True]*n,split=['validation']*60+['train']*2,split_group_id=['a','b']*30+['new']*2,expansion_training_blocked=[True]*60+[False]*2))
 f=apply_predictions(f,np.array([.05]*30+[.85]*30+[.55,.95]),{str(c):{'confidence_threshold':.5} for c in [0,1]},np.ones(n),.1)
 f.to_parquet(p/'all_predictions.parquet',index=False)
 for name,value in [('model_binding.json',{'support_cosine_cut':.1}),('performance.json',{}),('run_binding.json',{}),('summary.json',{})]:
  (p/name).write_text(json.dumps(value))
 np.savez(p/'binary_head.npz',weight=np.ones(2))
 (p/'output_checksums.json').write_text(json.dumps({x.name:sha256(x) for x in p.iterdir()}))
 return p,f


def test_stricter_policy_is_idempotent_preserves_all_predictions_and_human_targets(tmp_path):
 root,before=original(tmp_path);out=tmp_path/'revised';revise_labels(root,out)
 after=pd.read_parquet(out/'all_predictions.parquet')
 assert after.smoke_probability.tolist()==before.smoke_probability.tolist()
 assert after.binary_prediction.tolist()==before.binary_prediction.tolist()
 assert after.loc[after.human_annotation_available,'label'].tolist()==before.loc[before.human_annotation_available,'label'].tolist()
 assert after.iloc[-2].uncertain_prediction and not after.iloc[-2].training_label_eligible
 assert after.iloc[-1].training_label_eligible
 checks=(out/'output_checksums.json').read_bytes();revise_labels(root,out);assert checks==(out/'output_checksums.json').read_bytes()


def test_original_source_parameter_conflict_fails_even_with_cached_policy(tmp_path):
 root,_=original(tmp_path);out=tmp_path/'revised';revise_labels(root,out)
 (root/'binary_head.npz').write_bytes(b'changed')
 with pytest.raises(ValueError,match='teacher evidence changed'):revise_labels(root,out)
