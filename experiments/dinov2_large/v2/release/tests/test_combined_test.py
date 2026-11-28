import numpy as np
import pandas as pd
from firesight.evaluation.combined_test import metrics


def test_reference_strata_and_no_false_ground_truth_or_calibration_claim():
 f=pd.DataFrame({'label':[0,1,0,1],'human_annotation_available':[True,True,False,False],
 'split_group_id':['h','h','p','p'],'reference_provenance':['human_reference']*2+['pseudo_reference']*2})
 out=metrics(f,np.array([.1,.9,.8,.7]))
 assert out['combined_reference']['n']==4 and out['human_reference']['accuracy']==1
 assert out['pseudo_reference']['accuracy']==.5
 assert out['combined_reference']['confusion_matrix_true_by_predicted']==[[1,1],[0,2]]
 assert 'not true-label calibration' in out['pseudo_reference']['calibration_interpretation']
 assert out['calibration_fit_performed'] is False and out['decision_threshold']==.5
 assert all(not r['physical_incident_presence_inferred'] for r in out['component_metrics'])
