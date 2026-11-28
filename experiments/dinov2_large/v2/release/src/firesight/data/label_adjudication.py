"""Evidence-bound review decisions; publisher offsets never generate smoke labels."""
from collections import defaultdict
from .figlib_acquisition import file_hash

LABELS = {'smoke_present', 'no_visible_smoke', 'uncertain', 'excluded'}


def validate_review(review, cells, reviewers):
    """Reject unregistered reviewers, altered images and crop-only absence claims."""
    if review.get('reviewer_id') not in reviewers:
        raise ValueError('Unregistered reviewer')
    cell = cells.get(review.get('item_id'))
    if not cell or cell['image_key'] != review.get('image_key'):
        raise ValueError('Review does not identify its displayed image')
    if cell['member_sha256'] != review.get('member_sha256'):
        raise ValueError('Review image checksum conflict')
    if cell['packet_sha256'] != review.get('packet_sha256'):
        raise ValueError('Review packet checksum conflict')
    if review.get('label') not in LABELS or review.get('confidence') not in {'high','medium','low'}:
        raise ValueError('Invalid review vocabulary')
    if not str(review.get('rationale','')).strip():
        raise ValueError('Review rationale required')
    if review['label'] == 'no_visible_smoke' and (not cell['full_frame'] or not review.get('adequate_visibility')):
        raise ValueError('Absence requires adequate full-frame visibility')
    if review['label'] in {'smoke_present','no_visible_smoke'} and review['confidence'] == 'low':
        raise ValueError('Low-confidence observations must remain uncertain')
    return dict(review)


def packet_cells(manifests, root):
    """Verify sheet bytes, unique item IDs and their retained image bindings."""
    from pathlib import Path
    from .figlib_acquisition import read_json
    result = {}
    for name, manifest in manifests.items():
        owner = read_json(Path(root)/name/'owner.json')
        if owner != manifest['binding']:
            raise ValueError('Packet ownership conflict')
        plan_path = Path(root).parent/(name+'_plan.json')
        if file_hash(plan_path) != owner['plan_sha256']:
            raise ValueError('Changed packet plan')
        plan = read_json(plan_path)
        expected = {x['item_id']:x for x in plan['items']}
        if len(expected) != len(plan['items']):
            raise ValueError('Duplicate planned item')
        seen = set()
        for page in manifest['pages']:
            if (Path(page['filename']).name != page['filename'] or Path(page['page_id']).name != page['page_id']
                    or page['filename'] != page['page_id']+'.jpg' or page['binding'] != owner):
                raise ValueError('Unsafe or conflicting review page')
            receipt = read_json(Path(root)/name/(page['page_id']+'.json'))
            if receipt != page:
                raise ValueError('Review manifest/receipt conflict')
            path = Path(root)/name/page['filename']
            if file_hash(path) != page['sha256']:
                raise ValueError('Altered review packet')
            for cell in page['cells']:
                item = expected.get(cell['item_id'])
                if not item or item['image_key'] != cell['image_key'] or item.get('crop_xyxy') != cell.get('crop_xyxy'):
                    raise ValueError('Review cell differs from pinned plan')
                if cell['item_id'] in result:
                    raise ValueError('Duplicate review item ID')
                seen.add(cell['item_id'])
                result[cell['item_id']] = {**cell, 'packet_sha256':page['sha256']}
        if seen != set(expected):
            raise ValueError('Missing planned review cells')
    return result


def adjudicate(reviews, reviewers):
    """Assistant screening is explicit; it cannot impersonate human certification."""
    by_reviewer = defaultdict(list)
    for r in reviews:
        by_reviewer[r['reviewer_id']].append(r)
    votes = []
    for identity, rows in by_reviewer.items():
        labels = {r['label'] for r in rows}
        # An ambiguous crop does not negate a clear full-context observation.
        decisive = labels - {'uncertain'}
        if len(decisive) > 1:
            return {'label':'uncertain','status':'conflicting_reviews','independent_verified':False}
        label = next(iter(decisive)) if decisive else 'uncertain'
        votes.append((identity,label,any(r['confidence']=='high' and r['label']==label for r in rows)))
    decisive = {v[1] for v in votes if v[1] != 'uncertain'}
    if len(decisive) != 1:
        return {'label':'uncertain','status':'unreviewed' if not reviews else 'uncertain_or_conflicting','independent_verified':False}
    label = next(iter(decisive))
    agreeing = [v for v in votes if v[1]==label and v[2]]
    # AI/assistant evidence cannot supply a second human vote, even when its
    # imported form self-reports an independent review.
    human_agreeing = [v for v in agreeing if reviewers[v[0]]['kind']=='human'
                      and reviewers[v[0]].get('independence_eligible', True)
                      and any(r.get('full_context_verified') is True and r.get('blind_independent_review') is True
                              for r in by_reviewer[v[0]])]
    independent = len(human_agreeing)>=2
    # A second assessor's uncertainty prevents declaring consensus.
    independent = independent and all(v[1]==label and v[2] for v in votes)
    return {'label':label,'status':'independently_verified' if independent else 'single_assessor_supported','independent_verified':independent}


def onset_bracket(rows, *, timing_hold=False):
    """Per-view visibility bracket, not ignition or a point-valued onset."""
    usable = sorted((r for r in rows if r['label'] in {'smoke_present','no_visible_smoke'}),key=lambda r:r['capture_epoch_s'])
    present = [r for r in usable if r['label']=='smoke_present']
    if timing_hold:
        return {'status':'timing_hold','delay_benchmark_eligible':False}
    if not present:
        return {'status':'no_supported_visible_smoke','delay_benchmark_eligible':False}
    first = present[0];absent = [r for r in usable if r['label']=='no_visible_smoke' and r['capture_epoch_s']<first['capture_epoch_s']]
    if not absent:
        return {'status':'left_censored','first_reviewed_present_epoch_s':first['capture_epoch_s'],'delay_benchmark_eligible':False}
    last = absent[-1];independent = bool(last.get('independent_verified') and first.get('independent_verified'))
    return {'status':'interval_supported','lower_exclusive_epoch_s':last['capture_epoch_s'],'upper_inclusive_epoch_s':first['capture_epoch_s'],
            'interval_seconds':first['capture_epoch_s']-last['capture_epoch_s'],'delay_benchmark_eligible':independent,
            'scope':'reviewed camera/view only; unreviewed intervening frames remain uncertain'}


def interval_hours(frames, *, certified=False, max_gap_s=90):
    """No extrapolation beyond observed endpoints or over an unsampled long gap."""
    if len(frames)<2:
        return 0.0
    ordered=sorted(frames,key=lambda r:r['capture_epoch_s'])
    total=0
    for a,b in zip(ordered,ordered[1:]):
        dt=b['capture_epoch_s']-a['capture_epoch_s']
        if 0<dt<=max_gap_s and all(r.get('label')=='no_visible_smoke' and r.get('adequate_visibility') and not r.get('timing_hold') for r in (a,b)):
            if not certified or all(r.get('independent_verified') and r.get('incident_evidence_complete') for r in (a,b)):
                total+=dt
    return total/3600


def eligibility(row, decision, *, publisher_questionable=False):
    """Separate provisional visual evidence from final experimental eligibility."""
    decoded=row.get('decode_status')=='passed'
    held=bool(row.get('scientific_quarantine')) or publisher_questionable
    visual=decoded and decision['label'] in {'smoke_present','no_visible_smoke'} and not held
    temporal=visual and not row.get('timing_hold',False)
    return {'image_only_review_candidate':visual,'temporal_review_candidate':temporal,
            'environmental_proxy_review_candidate':temporal and bool(row.get('current_grid_proxy_available')) and bool(row.get('temporal_weather24h_covered')),
            'geospatial_proxy_review_candidate':temporal and bool(row.get('current_grid_proxy_available')),
            'historical_geospatial_verified':visual and bool(row.get('historical_location_verified')),
            'final_benchmark_eligible':visual and bool(decision.get('independent_verified')) and bool(row.get('event_identity_verified',False)),
            'publisher_questionable_hold':publisher_questionable,'scientific_hold':held}


def build_assessment(preparation_root, adjudication_root):
    """Rebuild derived labels and leakage groups from retained, versioned evidence.

    Requires prior human/assistant observations; never infers visibility from an
    offset, a box, an incident name, or the presence of a downloaded JPEG.
    """
    from pathlib import Path
    import hashlib,json
    import pandas as pd
    from .figlib_acquisition import read_json,save_json
    from .review_packets import image_key
    prep=Path(preparation_root);root=Path(adjudication_root)
    registry=read_json(root/'reviewers.json')
    manifests={name:read_json(root/'review_packets'/name/'manifest.json') for name in ['overview','detail','negative']}
    cells=packet_cells(manifests,root/'review_packets');observations=[]
    for name in manifests:
        source=read_json(root/(name+'_observations.json'))
        for item_id,value in source['observations'].items():
            c=cells[item_id]
            r={**value,'item_id':item_id,'image_key':c['image_key'],'member_sha256':c['member_sha256'],'packet_sha256':c['packet_sha256'],'reviewer_id':source['reviewer_id']}
            observations.append(validate_review(r,cells,registry))
    grouped=defaultdict(list)
    for r in observations:grouped[r['image_key']].append(r)
    catalog_path=prep/'extracted/image_catalog.parquet'
    if any(manifests[n]['binding']['catalog_sha256']!=file_hash(catalog_path) for n in ['overview','detail']):
        raise ValueError('Review packets belong to another image catalog')
    if manifests['negative']['binding']['catalog_sha256']!=file_hash(root/'negative_catalog.parquet'):
        raise ValueError('Negative packet catalog mismatch')
    catalog=pd.read_parquet(catalog_path)
    expected=pd.read_parquet(prep/'expected_image_metadata.parquet')
    meta={(r['sequence_id'],r['filename']):r for r in expected.to_dict('records')}
    if len(meta)!=len(expected):raise ValueError('Nonunique expected image identity')
    questionable=set((root/'source_evidence/figlib_smokeynet_mislabeled_fires.txt').read_text().splitlines())
    priority=set(read_json(root/'priority_sequence_ids.json'))
    groups=read_json(prep/'catalog_assessment.json')['proposed_leakage_guards']['components']
    assignments=[];sidgroup={}
    for group in groups:
        ids=sorted(group['sequence_ids']);identifier='risk-'+hashlib.sha256('\n'.join(ids).encode()).hexdigest()[:16]
        for sid in ids:
            if sid in sidgroup:raise ValueError('Duplicate leakage group membership')
            sidgroup[sid]=identifier;assignments.append({'sequence_id':sid,'leakage_group_id':identifier,'physical_event_id':None,'split':None,'basis':'Task7 retained guards plus exact-duplicate/camera-epoch evidence; not a certified fire count'})
    event=read_json(root/'event_adjudications.json');associations={}
    for entry in event['decisions']:
        if entry.get('camera_association_status')=='publisher_direct_association':
            for sid in entry['sequence_ids']:associations[sid]=entry['physical_event_id']
    rows=[]
    for r in catalog.to_dict('records'):
        key=image_key(r);m=meta[(r['sequence_id'],r['filename'])]
        current={**r,**{k:v for k,v in m.items() if k not in ['decode_status','smoke_label','scientific_quarantine']}}
        current['scientific_quarantine']=None if pd.isna(r['scientific_quarantine']) else r['scientific_quarantine']
        current['event_identity_verified']=r['sequence_id'] in associations
        d=adjudicate(grouped.get(key,[]),registry)
        if r['decode_status']!='passed':d={'label':'excluded','status':'technical_decode_failure','independent_verified':False}
        if key in grouped and any(x['member_sha256']!=r['member_sha256'] for x in grouped[key]):raise ValueError('Catalog/review member conflict')
        row={k:r[k] for k in ['object_id','sequence_id','filename','member_path','member_sha256','rgb_pixel_sha256','capture_epoch_s','reference_epoch_s','offset_from_visible_plume_s','camera_id','decode_status','source_archive_url','source_archive_sha256','prior_scientific_eligibility_json']}
        row.update(image_key=key,**d,review_observations=len(grouped.get(key,[])),directly_reviewed=key in grouped,
                   priority_sequence=r['sequence_id'] in priority,leakage_group_id=sidgroup[r['sequence_id']],
                   physical_event_id=associations.get(r['sequence_id']),scientific_quarantine=current['scientific_quarantine'],
                   timing_hold=bool(m['timing_hold']),site_id=m['site_id'],candidate_review_pool=bool(m['candidate_review_pool']),
                   current_grid_proxy_available=bool(m['current_grid_proxy_available']),temporal_weather24h_covered=bool(m['temporal_weather24h_covered']),
                   publisher_box_annotation=False)
        row.update(eligibility(current,d,publisher_questionable=r['sequence_id'] in questionable))
        if not m['candidate_review_pool']:
            for k in ['image_only_review_candidate','temporal_review_candidate','environmental_proxy_review_candidate','geospatial_proxy_review_candidate','final_benchmark_eligible']:row[k]=False
        rows.append(row)
    # Bind publisher boxes individually; unboxed frames receive no negative label.
    annotations=read_json(root/'source_evidence/annotation_sources.json')['annotations'];boxkeys=set()
    for a in annotations:
        path=Path(a['path'])
        if not path.is_absolute():path=Path.cwd()/path
        if file_hash(path)!=a['sha256']:raise ValueError('Changed publisher annotations')
        for f in pd.read_csv(path)['Filename']:boxkeys.add((a['sequence_id'],Path(f).name))
    for r in rows:r['publisher_box_annotation']=(r['sequence_id'],r['filename']) in boxkeys
    data=pd.DataFrame(rows)
    onsets=[]
    for sid,seq in data.groupby('sequence_id',sort=True):
        refs=seq.reference_epoch_s.dropna().unique()
        held=seq.timing_hold.any() or seq.scientific_hold.any() or len(refs)!=1
        bracket=onset_bracket(seq.to_dict('records'),timing_hold=bool(held))
        onsets.append({'sequence_id':sid,'leakage_group_id':sidgroup[sid],'publisher_reference_epochs_s':sorted(int(x) for x in refs),'reviewed_frames':int(seq.directly_reviewed.sum()),**bracket})
    negative=pd.read_parquet(root/'negative_catalog.parquet');neg=[]
    positive_keys=set(data.image_key)
    if len(positive_keys)!=len(data) or any(image_key(x) in positive_keys for x in negative.to_dict('records')):
        raise ValueError('Duplicate or overlapping image identities')
    for r in negative.to_dict('records'):
        key=image_key(r);reviews=grouped.get(key,[]);d=adjudicate(reviews,registry)
        neg.append({'image_key':key,'interval_id':r['sequence_id'],'capture_epoch_s':r['capture_epoch_s'],'member_sha256':r['member_sha256'],**d,
                    'directly_reviewed':bool(reviews),'adequate_visibility':any(x['adequate_visibility'] for x in reviews),
                    'timing_hold':r['sequence_id'].startswith('wc-'),'incident_evidence_complete':False,'fire_free_certified':False})
    negative_data=pd.DataFrame(neg)
    # Sparse follow-ups cannot create camera-hours across their 14-minute gaps.
    negative_intervals=[]
    for sid,seq in negative_data.groupby('interval_id',sort=True):
        negative_intervals.append({'interval_id':sid,'frames':len(seq),'direct_followups':int(seq.directly_reviewed.sum()),
            'sampled_endpoint_hours':(int(seq.capture_epoch_s.max())-int(seq.capture_epoch_s.min()))/3600,
            'new_supported_adjacent_hours':interval_hours(seq.to_dict('records')),
            'certified_fire_free_hours':interval_hours(seq.to_dict('records'),certified=True),
            'status':'timing_hold' if sid.startswith('wc-') else ('visibility_hold' if '_20261105_' in sid or sid.startswith('om-e') else 'independent_full_resolution_review_required')})
    for a in assignments:a['physical_event_id']=associations.get(a['sequence_id'])
    def counts(frame):
        return {'members':len(frame),'directly_reviewed':int(frame.directly_reviewed.sum()),'labels':frame.label.value_counts().to_dict(),
                'independently_verified':int(frame.independent_verified.sum()),'encoded_image_contents_with_supported_smoke':int(frame[frame.label.eq('smoke_present')].member_sha256.nunique())}
    summary={'schema_version':1,'figlib':counts(data),'priority':counts(data[data.priority_sequence]),'negative':counts(negative_data),
        'publisher_box_members':int(data.publisher_box_annotation.sum()),'publisher_questionable_sequences':int(data[data.publisher_questionable_hold].sequence_id.nunique()),
        'publisher_questionable_members':int(data.publisher_questionable_hold.sum()),
        'leakage_groups':len(groups),'priority_leakage_groups':int(data[data.priority_sequence].leakage_group_id.nunique()),
        'review_supported_positive_leakage_groups':int(data[data.label.eq('smoke_present')].leakage_group_id.nunique()),
        'direct_publisher_associated_physical_events':len(set(associations.values())),
        'eligibility':{k:int(data[k].sum()) for k in ['image_only_review_candidate','temporal_review_candidate','environmental_proxy_review_candidate','geospatial_proxy_review_candidate','historical_geospatial_verified','final_benchmark_eligible']},
        'onset_status_counts':dict(__import__('collections').Counter(x['status'] for x in onsets)),
        'delay_benchmark_eligible_sequences':sum(x['delay_benchmark_eligible'] for x in onsets),
        'certified_negative_camera_hours':sum(x['certified_fire_free_hours'] for x in negative_intervals),
        'all_frames_reviewed':False,'final_splits_constructed':False,'duplicate_label_propagation':False}
    out=root/'assessment';out.mkdir(exist_ok=True)
    paths=[prep/'extracted/image_catalog.parquet',prep/'expected_image_metadata.parquet',prep/'catalog_assessment.json',root/'reviewers.json',root/'priority_sequence_ids.json',root/'event_adjudications.json',root/'source_evidence/annotation_sources.json',root/'source_evidence/figlib_smokeynet_mislabeled_fires.txt',root/'negative_catalog.parquet']
    paths += [root/(n+'_observations.json') for n in manifests]+[root/'review_packets'/n/'manifest.json' for n in manifests]
    binding={'inputs':{str(p):file_hash(p) for p in paths},'module_sha256':file_hash(__file__),'automatic_offset_labels':False}
    owner=out/'binding.json'
    if owner.exists() and read_json(owner)!=binding:raise ValueError('Changed assessment input; create a new version')
    save_json(owner,binding)
    save_json(out/'split_readiness.json',split_readiness(data[data.priority_sequence].to_dict('records')))
    # Regeneration of the same bound version is allowed; different inputs refused.
    data.to_parquet(out/'image_labels.parquet',index=False);negative_data.to_parquet(out/'negative_labels.parquet',index=False)
    save_json(out/'reviews.json',observations);save_json(out/'sequence_onsets.json',onsets);save_json(out/'event_groups.json',assignments)
    save_json(out/'negative_intervals.json',negative_intervals);save_json(out/'summary.json',summary)
    save_json(out/'outputs.json',{p.name:file_hash(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='outputs.json'})
    return summary


def split_readiness(rows):
    """Describe event/site purge costs without assigning train/validation/test."""
    by_site=defaultdict(set);by_group=defaultdict(set)
    for row in rows:
        site=row.get('site_id');group=row['leakage_group_id']
        if site:by_site[site].add(group);by_group[group].add(site)
    all_groups={r['leakage_group_id'] for r in rows}
    table=[]
    for site,groups in sorted(by_site.items()):
        shared={g for g in groups if len(by_group[g])>1}
        table.append({'site_id':site,'held_out_risk_groups':len(groups),'groups_also_seen_at_other_sites':len(shared),
                      'remaining_training_risk_groups_after_event_purge':len(all_groups-groups)})
    return {'risk_groups':len(all_groups),'sites_with_current_proxy':len(by_site),'site_holdout_costs':table,
            'actual_splits_assigned':False,'physical_event_count_established':False}
