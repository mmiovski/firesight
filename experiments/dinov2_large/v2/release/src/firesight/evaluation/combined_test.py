"""Fixed-threshold, provenance-stratified reporting; pseudo references are not truth."""
import numpy as np
from firesight.data.autolabel import binary_metrics


def metrics(frame,probability):
    p=np.asarray(probability,float)
    if len(p)!=len(frame) or not np.isfinite(p).all() or ((p<0)|(p>1)).any():raise ValueError('Invalid test probability vector')
    result={'decision_threshold':.5,'calibration_fit_performed':False,'checkpoint_selection_performed':False}
    for name,mask in [('combined_reference',np.ones(len(frame),bool)),('human_reference',frame.human_annotation_available.to_numpy()),('pseudo_reference',~frame.human_annotation_available.to_numpy())]:
        r=frame[mask];s=binary_metrics(r.label.to_numpy(),p[mask]);s.pop('label_assurance',None)
        s['confusion_matrix_true_by_predicted']=[[s['tn'],s['fp']],[s['fn'],s['tp']]]
        s['interpretation']='Single-human reference classification; not independent human certification' if name=='human_reference' else 'Agreement with model-generated/mixed references; not independently verified accuracy or probability calibration'
        s['calibration_interpretation']='Descriptive Brier/ECE against human annotations, no recalibration' if name=='human_reference' else 'Reference-agreement diagnostic only, not true-label calibration'
        result[name]=s
    groups=[]
    local=frame.copy();local['student_probability']=p
    for (group,provenance),r in local.groupby(['split_group_id','reference_provenance'],sort=True):
        s=binary_metrics(r.label.to_numpy(),r.student_probability.to_numpy());s.pop('label_assurance',None);s['reference_assurance']=provenance
        groups.append({'component':group,'provenance':provenance,'metrics':s,'reviewed_frame_presence':bool(r.label.eq(1).any()),
            'predicted_frame_presence':bool(r.student_probability.ge(.5).any()),'physical_incident_presence_inferred':False})
    result['component_metrics']=groups
    result['macro_component_metrics']={provenance:{key:float(np.mean(values)) if (values:=[g['metrics'][key] for g in groups if g['provenance']==provenance and g['metrics'][key] is not None]) else None for key in ['accuracy','precision','recall','f1','auroc','brier']} for provenance in ['human_reference','pseudo_reference']}
    result['physical_event_metrics']=[]
    if 'physical_event_id' in local:
        for (event,provenance),r in local.dropna(subset=['physical_event_id']).groupby(['physical_event_id','reference_provenance']):
            scores=binary_metrics(r.label.to_numpy(),r.student_probability.to_numpy());scores.pop('label_assurance',None)
            result['physical_event_metrics'].append({'physical_event_id':event,'reference_provenance':provenance,'metrics':scores,'identity_status':'preserved source association; not newly verified','scope':'classification of observed frames, not physical incident detection certification'})
    result['unsupported_metrics']={'certified_false_alarms_per_camera_hour':None,'independent_ignition_or_onset_delay':None}
    return result
