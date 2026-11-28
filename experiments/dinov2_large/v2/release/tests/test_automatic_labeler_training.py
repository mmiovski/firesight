import numpy as np
import pytest
torch=pytest.importorskip('torch')
from firesight.models.automatic_labeler import fit_head,fit_calibration,support_similarity


def test_supervised_binary_head_and_uncertain_exclusion_boundary():
 x=np.array([[-1.,0.],[-2.,0.],[1.,0.],[2.,0.]])
 w,b=fit_head(x,np.array([0,0,1,1]),.01,max_iter=30)
 assert w.shape==(2,) and np.all((x@w+b>=0)==[False,False,True,True])
 with pytest.raises(ValueError):fit_head(x,np.array([0,-1,1,1]),.1)


def test_calibration_monotone_and_finite():
 a,b=fit_calibration(np.array([-2.,-1.,1.,2.]),np.array([0,0,1,1]))
 assert a>0 and np.isfinite(a+b)


def test_feature_support_uses_other_training_groups():
 x=np.array([[1.,0.],[0.,1.]])
 best,cut=support_similarity(x,x,np.array(['a','b']))
 assert best.tolist()==[1,1] and cut==0


def test_cli_string_paths_and_test_labels_never_fit_model(tmp_path):
 import json,pandas as pd
 from firesight.models.automatic_labeler import train_and_predict
 n=14;split=['train']*6+['validation']*4+['test']*4;group=['a']*3+['b']*3+['v']*4+['t']*4;y=np.array([0,1]*7)
 f=pd.DataFrame({'image_key':[str(i) for i in range(n)],'kind':['figlib']*n,'sequence_id':[g for g in group],'camera_id':['c']*n,
 'capture_epoch_s':np.arange(n)*60,'human_label':y,'human_annotation_available':[True]*n,'human_training_eligible':[True]*n,
 'human_evaluation_eligible':[True]*n,'split':split,'split_group_id':group,'scientific_hold':[False]*n,
 'candidate_review_pool':[True]*n,'expansion_training_blocked':[False]*6+[True]*8})
 rng=np.random.default_rng(4);x=rng.normal(size=(n,1024)).astype('float32')*.01;x[:,0]=y*2-1
 path=tmp_path/'plan.parquet';features=tmp_path/'features.npy';f.to_parquet(path,index=False);np.save(features,x)
 train_and_predict(str(path),str(features),tmp_path/'first')
 f.loc[f.split.eq('test'),'human_label']=1-f.loc[f.split.eq('test'),'human_label'];second=tmp_path/'second.parquet';f.to_parquet(second,index=False)
 train_and_predict(str(second),str(features),tmp_path/'second')
 a=np.load(tmp_path/'first/binary_head.npz');b=np.load(tmp_path/'second/binary_head.npz')
 for key in a.files:assert np.array_equal(a[key],b[key])
 assert json.loads((tmp_path/'first/thresholds.json').read_text())==json.loads((tmp_path/'second/thresholds.json').read_text())
