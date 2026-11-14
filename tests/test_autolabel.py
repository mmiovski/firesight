import numpy as np
import pandas as pd
import pytest
from firesight.data.autolabel import confidence_threshold,apply_predictions,binary_metrics,isolated_flips


def frame():
 return pd.DataFrame(dict(image_key=['a','b','c','d'],kind=['figlib']*4,sequence_id=['s']*4,camera_id=['c']*4,
 capture_epoch_s=[0,60,120,180],human_label=[1,-1,-1,0],human_annotation_available=[True,False,True,True],
 human_training_eligible=[True,False,False,True],human_evaluation_eligible=[True,False,False,True],
 scientific_hold=[False]*4,candidate_review_pool=[True]*4,split=['train','train','train','test'],expansion_training_blocked=[False,False,False,True]))


def test_binary_predictions_preserve_uncertain_human_and_reserved_test():
 f=frame();cuts={str(k):{'confidence_threshold':.9} for k in [0,1]}
 out=apply_predictions(f,np.array([.01,.99,.99,.99]),cuts,np.ones(4),.5)
 assert set(out.binary_prediction)<={0,1}
 assert out.label.tolist()==[1,1,-1,0]
 assert out.label_source.tolist()==['reviewer_A','dinov2_supervised_binary_v1','reviewer_A','reviewer_A']
 assert out.training_label_eligible.tolist()==[True,True,False,False]
 assert out.evaluation_label_eligible.tolist()==[False,False,False,True]


def test_low_confidence_ood_temporal_and_hold_are_not_training_labels():
 f=frame();f['human_annotation_available']=False;f['human_label']=-1;f['scientific_hold']=[False,False,True,False]
 out=apply_predictions(f,np.array([.2,.8,.2,.6]),{str(k):{'confidence_threshold':.75} for k in [0,1]},np.array([1,1,0,1]),.5)
 assert out.temporal_isolated_flip.iloc[1]
 assert not out.training_label_eligible.iloc[1:].any()
 assert out.binary_prediction.notna().all()


def test_threshold_requires_validation_precision_support_and_multiple_groups():
 y=np.array([1]*30+[0]*30);p=np.array([.95]*30+[.05]*30);groups=np.array(['g1','g2']*30)
 r=confidence_threshold(y,p,groups,1)
 assert r['selected']['precision']==1 and r['selected']['recall']==1
 bad=confidence_threshold(y,p,np.array(['same']*60),1)
 assert bad['confidence_threshold']>1 and bad['selected'] is None


def test_threshold_cannot_promote_bad_precision_or_missing_class():
 y=np.array([1]*5+[0]*40);p=np.array([.99]*45);groups=np.array(['a','b','c']*15)
 assert confidence_threshold(y,p,groups,1)['selected'] is None
 assert confidence_threshold(np.zeros(40),np.zeros(40),np.array(['a','b']*20),1)['selected'] is None


def test_calibration_and_binary_metrics():
 r=binary_metrics([0,1],[.1,.9]);assert r['precision']==1 and r['recall']==1 and r['brier']==pytest.approx(.01)
 assert r['ece_10_bins']==pytest.approx(.1)


def test_temporal_gap_does_not_force_monotonic_labels():
 f=frame();f.capture_epoch_s=[0,60,120,900]
 assert isolated_flips(f,[.8,.1,.8,.1]).tolist()==[False,True,False,False]


def test_conservative_floor_does_not_call_low_margin_binary_outputs_confident():
 y=np.array([0]*30+[1]*30);p=np.array([.05]*30+[.7]*30);groups=np.array(['a','b']*30)
 negative=confidence_threshold(y,p,groups,0,minimum_confidence=.9)
 positive=confidence_threshold(y,p,groups,1,minimum_confidence=.8)
 assert negative['selected']['precision']==1 and negative['confidence_threshold']>=.9
 assert positive['selected'] is None and positive['confidence_threshold']>1
