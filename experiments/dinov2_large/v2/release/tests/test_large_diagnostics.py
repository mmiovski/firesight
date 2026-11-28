"""Diagnostic calculations must not fit or select against final test labels."""
import numpy as np
import pandas as pd
import pytest
from firesight.evaluation.large_diagnostics import curves,threshold_scores,supervision,grouped_intervals,FIXED_THRESHOLDS
from firesight.evaluation.experiment_archive import MODES


def test_average_precision_ties_are_grouped():
 c,ap=curves([1,0,1,0],[.8,.8,.3,.1]);assert len(c)==3
 assert ap==pytest.approx(.5*.5+.5*2/3)
 assert c.iloc[0].recall==.5 and c.iloc[0].precision==.5


def test_curve_ranking_invariance_but_fixed_threshold_changes():
 y=[1,1,0,0];p=np.array([.8,.6,.4,.2]);q=p*.5
 assert curves(y,p)[1]==curves(y,q)[1]==1
 assert threshold_scores(y,p,.5)['f1']==1
 assert threshold_scores(y,q,.5)['recall']==0
 assert FIXED_THRESHOLDS==(.1,.2,.3,.4,.5,.6,.7,.8,.9)


@pytest.mark.parametrize('y,p',[([],[]),([1,2],[.1,.9]),([0,1],[.2,float('nan')])])
def test_invalid_curve_input_rejected(y,p):
 with pytest.raises(ValueError):curves(y,p)


def test_soft_weight_mass_not_hard_class_frequency():
 f=pd.DataFrame({'split':['train']*4+['test'],'human_annotation_available':[True,True,False,False,True],'label':[0,1,0,1,1],'sample_weight':[1,1,.2,.1,1000],'target_probability':[0,1,.4,.6,1],'split_group_id':['a','b','c','d','e']})
 s=supervision(f);assert s['training_n']==4 and s['human_n']==2
 assert s['human_weight_fraction']==pytest.approx(2/2.3)
 assert s['counterfactual_weight_mass_only'][0]['soft_positive_fraction']==pytest.approx(1.14/2.3)
 assert s['counterfactual_weight_mass_only'][1]['human_mass_fraction']>s['human_weight_fraction']
 assert s['uniform_batch_probability_any_human_positive']==pytest.approx(1-.75**2)


def test_cluster_resamples_keep_paired_identical_models_identical():
 rows=[]
 for i in range(6):
  for y in ([0,1] if i<4 else [0,0]):rows.append({'split_group_id':str(i),'label':y,**{m:.8 if y else .2 for m in MODES}})
 r=grouped_intervals(pd.DataFrame(rows));assert r['resamples']==1024
 assert r['models']['image']['auroc']=={'lower':1,'upper':1}
 for pair in r['paired_differences'].values():
  assert all(x=={'lower':0,'upper':0} for x in pair.values())


def test_cluster_analysis_refuses_wrong_frozen_cohort():
 with pytest.raises(ValueError):grouped_intervals(pd.DataFrame({'split_group_id':['a'],'label':[1],'image':[.9]}))


def test_grouped_intervals_supports_explicit_paired_experiment_arms():
 rows=[]
 for i in range(6):
  for y in ([0,1] if i<4 else [0,0]):rows.append({'split_group_id':str(i),'label':y,'arm_A':.8 if y else .2,'arm_B':.3 if y else .2})
 r=grouped_intervals(pd.DataFrame(rows),modes=['arm_A','arm_B'],pairs=[('arm_A','arm_B')])
 assert r['models']['arm_A']['f1']=={'lower':1.,'upper':1.}
 assert r['paired_differences']['arm_A__to__arm_B']['f1']=={'lower':-1.,'upper':-1.}
