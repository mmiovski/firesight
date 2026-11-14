"""Classification plus explicitly scoped exposure/interval-delay interfaces."""
import numpy as np


def classification_metrics(labels,probability,threshold=.5):
    y=np.asarray(labels,dtype=int);p=np.asarray(probability,dtype=float)
    if y.shape!=p.shape or not set(y)<={0,1} or not np.isfinite(p).all():raise ValueError('Invalid binary predictions')
    pred=p>=threshold;tp=int(((y==1)&pred).sum());fp=int(((y==0)&pred).sum());tn=int(((y==0)&~pred).sum());fn=int(((y==1)&~pred).sum())
    pos=tp+fn;neg=tn+fp
    recall=tp/pos if pos else None;specificity=tn/neg if neg else None
    precision=tp/(tp+fp) if tp+fp else 0.
    auroc=None
    if pos and neg:
        # Tie-aware U statistic: equal scores receive half credit.
        order=np.argsort(p);rank=np.empty(len(p),float);start=0
        while start<len(p):
            end=start+1
            while end<len(p) and p[order[end]]==p[order[start]]:end+=1
            rank[order[start:end]]=(start+1+end)/2;start=end
        auroc=float((rank[y==1].sum()-pos*(pos+1)/2)/(pos*neg))
    return {'n':len(y),'accuracy':float((pred==y).mean()) if len(y) else None,'precision':precision,'recall':recall,
            'balanced_accuracy':(recall+specificity)/2 if recall is not None and specificity is not None else None,
            'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.,'auroc':auroc,'tp':tp,'fp':fp,'tn':tn,'fn':fn,
            'label_assurance':'single_human; no independent certification implied'}


def false_alarm_camera_hours(predictions,intervals,threshold=.5,max_gap_s=90):
    accepted=[x for x in intervals if x.get('certification_status')=='adjudicated_fire_free' and x.get('camera_clock_verified') and x.get('visibility_mask_verified') and x.get('coverage_scope')=='minute_sampled']
    if not accepted:return {'available':False,'false_alarms_per_camera_hour':None,'certified_hours':0.,'reason':'No independently adjudicated fire-free/visibility/clock interval evidence'}
    alarms=hours=0
    for interval in accepted:
        rows=sorted([r for r in predictions if r['interval_id']==interval['interval_id'] and r.get('observable',False)],key=lambda r:r['epoch_s'])
        previous=None
        for r in rows:
            if previous and 0<r['epoch_s']-previous['epoch_s']<=max_gap_s:hours+=(r['epoch_s']-previous['epoch_s'])/3600
            alarm=r['probability']>=threshold
            if alarm and (not previous or previous['probability']<threshold or r['epoch_s']-previous['epoch_s']>max_gap_s):alarms+=1
            previous=r
    return {'available':hours>0,'false_alarms_per_camera_hour':alarms/hours if hours else None,'alarm_episodes':alarms,'certified_hours':hours,'scope':'minute-sampled observed intervals, no subminute continuous claim'}


def onset_delay_bounds(detections,onsets,*,allow_single_human=False):
    rows=[]
    for onset in onsets:
        if onset.get('timing_hold') or onset.get('status')!='interval_supported':continue
        if not onset.get('independently_certified') and not allow_single_human:continue
        detected=detections.get(onset['sequence_id'])
        rows.append({'sequence_id':onset['sequence_id'],'detected':detected is not None,
                     'delay_lower_s':detected-onset['upper_inclusive_epoch_s'] if detected is not None else None,
                     'delay_upper_exclusive_s':detected-onset['lower_exclusive_epoch_s'] if detected is not None else None,
                     'onset_assurance':'independent' if onset.get('independently_certified') else 'single_human_provisional',
                     'missed_detection_censored':detected is None})
    return {'available':bool(rows),'scope':'interval-censored per-view delay, never ignition-time or point-delay truth',
            'independent_benchmark':not allow_single_human,'rows':rows,
            'reason':None if rows else 'No onset rows meeting requested assurance/timing policy'}
