import numpy as np
import pandas as pd
from firesight.data.expanded_dataset import duplicate_training_mask,APPROVED_MODES


def test_duplicates_prefer_human_and_never_promote_excluded_rows():
 f=pd.DataFrame({'training_label_eligible':[True,True,False,True], 'human_label':[-1,1,-1,-1],
 'calibrated_confidence':[.999,.6,1.,.97],'image_key':['a','b','c','d'],'rgb_pixel_sha256':['same','same','other','last']})
 mask=duplicate_training_mask(f)
 assert mask.tolist()==[False,True,False,True]


def test_exact_four_approved_experiments():
 assert APPROVED_MODES==('image','image_lora','temporal_lora','full_lora_gate')


def fixture():
 f=pd.DataFrame({'image_key':['a','b','c'],'kind':['figlib']*3,'label':[1,0,0],'human_label':[1,-1,0],
  'member_sha256':['ha','hb','hc'],'rgb_pixel_sha256':['pa','pb','pc'],'split_group_id':['ga','gb','gc'],
  'split':['train','train','test'],'training_label_eligible':[True,True,False],'evaluation_label_eligible':[False,False,True],
  'local_capture_day':['d1','d2','d3'],'binary_prediction':[1,0,1],'smoke_probability':[.9,.1,.8],
  'scientific_hold':[False]*3,'expansion_training_blocked':[False,False,True], 'capture_epoch_s':[1,2,3], 'sample_id':[0,1,2]})
 arrays={'weather':np.full((3,24,8),np.nan),'weather_mask':np.zeros((3,24,8),bool),'weather_atom_indices':np.full((3,24),-1),
 'geographic':np.full((3,27),np.nan),'geographic_mask':np.zeros((3,27),bool),'temporal_indices':np.full((3,4),-1)}
 parent=f.iloc[[0,2]].copy();subsets={m:{c:{'validation':[],'test':[2]} for c in ['expanded','human_only']} for m in APPROVED_MODES}
 return f,arrays,parent,subsets


def test_full_manifest_validation_keeps_model_labels_out_of_evaluation():
 from firesight.data.expanded_dataset import validate_expanded
 f,a,h,s=fixture();assert validate_expanded(f,a,h,s,expected_figlib=3)['status']=='PASSED'
 # Deliberate model/human disagreement on test remains valid: human target is authoritative.
 assert f.iloc[2].label==0 and f.iloc[2].binary_prediction==1


def test_cross_event_pixel_leakage_fails():
 import pytest
 from firesight.data.expanded_dataset import validate_expanded
 f,a,h,s=fixture();f.loc[1,'rgb_pixel_sha256']='pc'
 with pytest.raises(ValueError,match='leakage'):validate_expanded(f,a,h,s,expected_figlib=3)


def test_training_cannot_share_test_weather_context():
 import pytest
 from firesight.data.expanded_dataset import validate_expanded
 f,a,h,s=fixture();a['weather_atom_indices'][1,0]=7;a['weather_atom_indices'][2,0]=7
 with pytest.raises(ValueError,match='environmental hour'):validate_expanded(f,a,h,s,expected_figlib=3)
