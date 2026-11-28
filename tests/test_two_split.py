import hashlib
import numpy as np
import pandas as pd
from firesight.data.two_split import allocate,soft_weights,causal_context


def fixture():
 rows=[]
 for i,(group,human,eligible,uncertain,prob,label) in enumerate([
  ('event_test',False,False,True,.49,0),('event_test',False,True,False,.95,1),
  ('event_train',False,False,True,.49,0),('human_train',True,True,False,.1,1),
  ('human_test',True,False,False,.9,0),('weather_conflict',False,False,True,.3,0),
  ('duplicate_train',False,False,True,.49,0)]):
  digest=hashlib.sha256(str(i).encode()).hexdigest()
  rows.append(dict(sample_id=i,image_key=f'i{i}',kind='figlib',sequence_id=group,interval_id='',camera_id='c'+str(i),capture_epoch_s=1000+i*60,
   split_group_id=group,split='train' if eligible else 'unused',training_label_eligible=eligible,evaluation_label_eligible=False,sample_weight=1.,
   human_annotation_available=human,human_label=label if human else -1,label=label,smoke_probability=prob,binary_prediction=int(prob>=.5),
   uncertain_prediction=uncertain,within_training_feature_support=True,temporal_isolated_flip=False,scientific_hold=False,timing_hold=False,
   member_sha256=digest,rgb_pixel_sha256=digest,physical_event_id=None))
 f=pd.DataFrame(rows);f.loc[6,'rgb_pixel_sha256']=f.loc[2,'rgb_pixel_sha256']
 wi=np.full((len(f),24),-1);wi[4,0]=88;wi[5,0]=88
 return f,wi


def test_test_priority_event_weather_duplicates_and_all_low_confidence_retained_elsewhere():
 f,wi=fixture();out,_,counts=allocate(f,{'i4'},wi)
 assert out[out.split.eq('test')].image_key.tolist()==['i1','i4']
 assert out[out.split.eq('train')].image_key.tolist()==['i2','i3']
 assert out.loc[0,'allocation_reason']=='test_event_or_duplicate_component_reserved'
 assert out.loc[5,'allocation_reason']=='test_weather_context_reserved'
 assert out.loc[6,'allocation_reason']=='training_duplicate_suppressed'
 assert counts['excluded_for_low_confidence']==0
 assert out.loc[2,'target_probability']==np.float32(.49) and out.loc[2,'sample_weight']>0
 assert out.loc[3,'target_probability']==1 and out.loc[3,'label']==1
 assert (out.loc[out.split.eq('test'),'sample_weight']==0).all()
 for field in ['smoke_probability','binary_prediction','human_label','label']:assert out[field].tolist()==f[field].tolist()


def test_minimum_weight_nonzero_at_maximum_uncertainty_and_all_flags():
 w=soft_weights([.5,.1],[False,True],[True,True],[True,True],[True,True])
 assert w[0]>=np.float32(.01) and w[1]==1


def test_duplicate_human_reference_wins_test_canonicalization():
 f,wi=fixture();f.loc[4,'rgb_pixel_sha256']=f.loc[1,'rgb_pixel_sha256']
 out,_,counts=allocate(f,{'i4'},wi)
 assert out[out.split.eq('test')].image_key.tolist()==['i4']
 assert counts['test_duplicate_exclusions']==1 and out.loc[1,'duplicate_of_image_key']=='i4'


def test_context_clock_hold_keeps_real_anchor_and_masks_history():
 f,wi=fixture();out,_,_=allocate(f,{'i4'},wi);out.loc[2,'timing_hold']=True
 ti,mask,ages=causal_context(out)
 assert ti[2].tolist()==[-1,-1,-1,2] and mask[2].tolist()==[False,False,False,True]
 assert ages[2,-1]==0
