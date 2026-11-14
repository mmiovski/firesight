"""Temporal review selection and evidence-constrained expansion; no inferred smoke labels."""
from collections import Counter
from hashlib import sha256
import math


def temporal_plan(rows, *, targets=(-600, -120, 120, 900)):
    """One view per leakage component; prioritize a previously visible, unheld view.

    Every component remains represented. Exact decoded-pixel duplicates within a
    component are selected once; neither timestamps nor proximity imply a label.
    """
    groups = {}
    for row in rows:
        if row['priority_sequence'] and row['decode_status'] == 'passed':
            groups.setdefault(row['leakage_group_id'], {}).setdefault(row['sequence_id'], []).append(row)
    items, sequences = [], []
    for group, views in sorted(groups.items()):
        def rank(sid):
            rr = views[sid]
            return (any(r.get('scientific_hold', False) for r in rr),
                    -sum(r.get('label') == 'smoke_present' for r in rr), sid)
        sid = min(views, key=rank)
        rr = sorted(views[sid], key=lambda r: (r['capture_epoch_s'], r['image_key']))
        seen = set()
        for target in targets:
            candidates = [r for r in rr if math.isfinite(float(r['offset_from_visible_plume_s']))]
            if not candidates:
                continue
            row = min(candidates, key=lambda r: (abs(r['offset_from_visible_plume_s']-target), r['image_key']))
            if row['rgb_pixel_sha256'] in seen:
                continue
            seen.add(row['rgb_pixel_sha256'])
            items.append({'item_id': f'S{len(items):04d}', 'image_key': row['image_key'],
                          'selection': 'nearest nominal offset for visual review, never an automatic label',
                          'target_offset_s': target, 'actual_offset_s': int(row['offset_from_visible_plume_s']),
                          'leakage_group_id': group})
        sequences.append({'leakage_group_id': group, 'sequence_id': sid, 'available_views': len(views)})
    return items, sequences


def propagate_exact(rows, direct):
    """Transfer only consistent decisive labels between exact decoded contents.

    Source and target remain separate members in the SAME leakage group. The
    result is explicitly derivative, not direct review or independent evidence.
    Scientific/timing eligibility is assessed separately for each target.
    """
    bykey = {r['image_key']: r for r in rows}
    votes = {}
    for key, decision in direct.items():
        if key not in bykey:
            raise ValueError('Unknown review identity')
        row = bykey[key]
        if row['decode_status'] != 'passed':
            raise ValueError('Undecoded review source')
        if decision['label'] in ('smoke_present', 'no_visible_smoke'):
            group = (row['leakage_group_id'], row['rgb_pixel_sha256'])
            votes.setdefault(group, []).append((key, decision))
    result = {}
    for row in rows:
        key = row['image_key']
        if key in direct or row['decode_status'] != 'passed' or not row.get('rgb_pixel_sha256'):
            continue
        matched = votes.get((row['leakage_group_id'], row['rgb_pixel_sha256']), [])
        if matched and len({d['label'] for _, d in matched}) == 1:
            result[key] = {'label': matched[0][1]['label'], 'evidence_type': 'exact_pixel_duplicate',
                           'source_image_keys': sorted(k for k, _ in matched),
                           'pixel_sha256': row['rgb_pixel_sha256'], 'directly_reviewed': False,
                           'independent_verified': False, 'benchmark_eligible': False}
    return result


def review_workload(intervals, *, seconds_per_frame=4, reviewers=2):
    """Explicit human workload, using measured frame counts, not nominal hours."""
    if reviewers < 1 or seconds_per_frame <= 0:
        raise ValueError('Invalid workload assumptions')
    frames = sum(i['frame_count'] for i in intervals)
    return {'frames_per_reviewer': frames, 'reviewer_count': reviewers,
            'estimated_total_person_hours': frames*seconds_per_frame*reviewers/3600,
            'assumed_seconds_per_frame': seconds_per_frame,
            'certified_camera_hours': 0, 'estimate_not_completed_review': True}


def exposure(epochs, *, maximum_gap_s=90):
    ordered = sorted(set(epochs))
    deltas = [b-a for a,b in zip(ordered, ordered[1:])]
    return {'frames': len(epochs), 'unique_epochs': len(ordered),
            'endpoint_hours': (ordered[-1]-ordered[0])/3600 if ordered else 0,
            'adjacent_observed_hours': sum(d for d in deltas if 0 < d <= maximum_gap_s)/3600,
            'gap_count': sum(d > maximum_gap_s for d in deltas),
            'certified_fire_free_hours': 0,
            'continuous_subminute_coverage_established': False}


def verification_tier(reviews, registry):
    """Project recommendation: two blind humans for held-out labels.

    This is stricter than the Task 8 exploratory assessor agreement flag. Honest
    registration and human identity verification are external prerequisites.
    """
    if not reviews:
        return 'unreviewed'
    by_reviewer = {}
    for r in reviews:
        if r['reviewer_id'] not in registry:
            raise ValueError('Unregistered reviewer')
        if r['reviewer_id'] in by_reviewer and by_reviewer[r['reviewer_id']] != r:
            raise ValueError('Conflicting repeated reviewer evidence')
        by_reviewer[r['reviewer_id']] = r
    rr = list(by_reviewer.values())
    if len({r['label'] for r in rr}) != 1 or rr[0]['label'] not in ('smoke_present','no_visible_smoke'):
        return 'uncertain'
    humans = [r for r in rr if registry[r['reviewer_id']]['kind']=='human' and r['confidence']=='high' and r.get('full_context_verified')]
    if len([r for r in humans if r.get('blind_independent_review')]) >= 2:
        return 'two_human_agreement_candidate'  # event/timing/interval checks still required
    if humans:
        return 'human_confirmed_training_candidate'
    return 'ai_preliminary'


def build_scaled_assessment(task8_root, root):
    """Rebuild derived decisions from immutable Task 8 inputs and packet reviews."""
    from pathlib import Path
    from collections import defaultdict
    import json
    import pandas as pd
    from .figlib_acquisition import read_json, save_json, file_hash
    from .label_adjudication import packet_cells, validate_review, adjudicate, onset_bracket, eligibility
    old, root = Path(task8_root), Path(root)
    names = ['temporal', 'negative']
    inputs = [old/'assessment/image_labels.parquet', old/'assessment/reviews.json',
              old/'assessment/negative_labels.parquet', root/'selection.json', root/'negative_catalog.parquet']
    inputs += [root/(name+'_observations.json') for name in names]
    inputs += [root/(name+'_plan.json') for name in names]
    inputs += [root/'review_packets'/name/'manifest.json' for name in names]
    binding = {'inputs':{str(p):file_hash(p) for p in inputs}, 'module_sha256':file_hash(__file__)}
    # Use root-independent names for reproducible local/Delta comparison.
    binding['inputs'] = {str(p).split('/v1/')[-1] if '/v1/' in str(p) else str(p):h for p,h in binding['inputs'].items()}
    out = root/'assessment';out.mkdir(exist_ok=True)
    if (out/'binding.json').exists() and read_json(out/'binding.json') != binding:
        raise ValueError('Changed assessment inputs; preserve output and create a new version')
    manifests = {n:read_json(root/'review_packets'/n/'manifest.json') for n in names}
    cells = packet_cells(manifests, root/'review_packets')
    registry = {'codex_task8':{'kind':'assistant'}, 'codex_task8b':{'kind':'assistant'}}
    catalog = pd.read_parquet(old/'assessment/image_labels.parquet')
    old_negative = pd.read_parquet(old/'assessment/negative_labels.parquet')
    key_rows = {r['image_key']:r for r in catalog.to_dict('records')}
    neg = pd.read_parquet(root/'negative_catalog.parquet')
    from .review_packets import image_key
    negative_rows = {image_key(r):r for r in neg.to_dict('records')}
    all_source_rows = {**key_rows, **negative_rows}
    reviews = read_json(old/'assessment/reviews.json')
    new_reviews = []
    for name in names:
        observed = read_json(root/(name+'_observations.json'))
        planned = {r['item_id'] for r in read_json(root/(name+'_plan.json'))['items']}
        if set(observed['observations']) != planned:
            raise ValueError('Incomplete actual review; do not silently mark unviewed cells reviewed')
        for item,observation in observed['observations'].items():
            c=cells[item];source=all_source_rows[c['image_key']]
            if source['member_sha256'] != c['member_sha256']:
                raise ValueError('Catalog/source receipt conflict')
            r={**observation,'item_id':item,'image_key':c['image_key'],'member_sha256':c['member_sha256'],
               'packet_sha256':c['packet_sha256'],'reviewer_id':observed['reviewer_id'],
               'review_resolution':c['displayed_size'],'native_resolution_reviewed':False}
            new_reviews.append(validate_review(r,cells,registry))
    bykey=defaultdict(list)
    for r in reviews+new_reviews:
        bykey[r['image_key']].append(r)
    decisions = {k:adjudicate(v,registry) for k,v in bykey.items()}
    # No repeated assistant reviews are treated as independent people.
    if any(v['independent_verified'] for v in decisions.values()):
        raise ValueError('Unexpected independent certification in assistant-only pass')
    direct={k:v for k,v in decisions.items() if k in key_rows}
    derived=propagate_exact(catalog.to_dict('records'),direct)
    result=[]
    for r in catalog.to_dict('records'):
        k=r['image_key'];d=direct.get(k,derived.get(k,{'label':'uncertain'}))
        if pd.isna(r.get('scientific_quarantine')):r['scientific_quarantine']=None
        if r['decode_status']!='passed':d={'label':'excluded'}
        r.update(label=d['label'],directly_reviewed=k in direct,review_observations=len(bykey.get(k,[])),
                 label_evidence_type='direct_visual' if k in direct else 'exact_pixel_duplicate' if k in derived else 'unreviewed',
                 independent_verified=False,final_benchmark_eligible=False)
        r.update(eligibility(r,d,publisher_questionable=r['publisher_questionable_hold']))
        r['final_benchmark_eligible']=False
        result.append(r)
    frame=pd.DataFrame(result)
    onsets=[]
    for sid,rr in frame.groupby('sequence_id',sort=True):
        reviewed=rr[rr.directly_reviewed].to_dict('records')
        b=onset_bracket(reviewed,timing_hold=bool(rr.timing_hold.any()))
        onsets.append({'sequence_id':sid,'leakage_group_id':rr.leakage_group_id.iloc[0],**b,
                       'independently_certified':False,'review_scale_provisional':True})
    newnegative=[]
    for r in neg.to_dict('records'):
        k=image_key(r);d=decisions.get(k,{'label':'uncertain'})
        r.update(image_key=k,label=d['label'],directly_reviewed=k in decisions,independent_verified=False,
                 fire_free_certified=False,certified_camera_hours=0)
        newnegative.append(r)
    n=pd.DataFrame(newnegative)
    def counts(df):
        return {'members':len(df),'directly_reviewed':int(df.directly_reviewed.sum()),
                'labels':{str(k):int(v) for k,v in df.label.value_counts().items()},
                'independently_verified':0}
    eligible=frame[frame.image_only_review_candidate]
    supported=frame[frame.label.eq('smoke_present') & frame.image_only_review_candidate]
    brackets=[r for r in onsets if r['status']=='interval_supported']
    summary={'figlib':counts(frame),'priority':counts(frame[frame.priority_sequence]),
             'new_temporal_observations':sum(r['item_id'].startswith('S') for r in new_reviews),
             'exact_duplicate_derivative_members':len(derived),
             'eligible_review_candidates':len(eligible),'eligible_distinct_pixels':int(eligible.rgb_pixel_sha256.nunique()),
             'eligible_smoke_members':len(supported),'eligible_smoke_leakage_groups':int(supported.leakage_group_id.nunique()),
             'eligible_camera_ids':int(eligible.camera_id.nunique()),'eligible_sites':int(eligible.site_id.nunique()),
             'eligible_years':sorted(eligible.sequence_id.str[:4].unique().tolist()),
             'configuration_candidates':{k:int(frame[k].sum()) for k in ['image_only_review_candidate','temporal_review_candidate','environmental_proxy_review_candidate','geospatial_proxy_review_candidate']},
             'provisional_onset_sequences':len(brackets),'provisional_onset_risk_groups':len({r['leakage_group_id'] for r in brackets}),
             'onset_widths_seconds':dict(sorted(Counter(r['interval_seconds'] for r in brackets).items())),
             'independent_physical_events_with_benchmark_annotations':0,
             'direct_publisher_physical_event_associations':1,
             'new_negative':counts(n),'old_negative':counts(old_negative),
             'certified_negative_camera_hours':0,'benchmark_labels':0,
             'final_multimodal_construction':False,'training_performed':False}
    save_json(out/'binding.json',binding)
    frame.to_parquet(out/'image_labels.parquet',index=False);n.to_parquet(out/'new_negative_labels.parquet',index=False)
    save_json(out/'direct_reviews.json',reviews+new_reviews);save_json(out/'duplicate_derivations.json',derived)
    save_json(out/'sequence_onsets.json',onsets);save_json(out/'summary.json',summary)
    print(json.dumps(summary,indent=2))
    return summary
