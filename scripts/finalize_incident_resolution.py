"""Build versioned incident decisions, evidence, review priorities and accounting offline."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from itertools import combinations
import yaml
from PIL import Image,ImageChops,ImageStat

from firesight.data.incident_resolution import (json_save,parse_publisher_boxes,validate_boxes_against_dimensions,
    validate_decision,experimental_usability,cluster_guards)
from figlib_feasibility import REPO,locations


def build(config_path,decisions_path):
    stage,raw=locations(yaml.safe_load(config_path.read_text()));out=stage/'incident_resolution_v1'
    read=lambda name:json.loads((out/name).read_text())
    config=yaml.safe_load(decisions_path.read_text());prior=json.loads((stage/'resolution/event_eligibility.json').read_text())
    inventory=json.loads((stage/'feasibility/archive_inventory.json').read_text())
    byid={r['sequence_id']:r for r in inventory['sequences']}
    members={m['sequence_id']:(g,m) for g in prior['groups'] for m in g['members']}
    linkage=read('metadata_linkage.json');linkby={r['sequence_id']:r for r in linkage['sequences']}
    records={r['record_id']:r for r in read('public_incident_evidence.json')['records']}
    image_manifest=read('representative_images.json')
    if not image_manifest.get('complete'):raise ValueError('Representative acquisition is incomplete')
    images=image_manifest['images'];byseq=defaultdict(list)
    for image in images:byseq[image['sequence_id']].append(image)
    supporting=read('supporting_source_inventory.json');boxes=[];boxmap={}
    for source in supporting['labels']:
        path=out/source['source_file']
        if sha256(path.read_bytes()).hexdigest()!=source['source_sha256']:raise ValueError('Label snapshot changed')
        sid=source['sequence_id']
        # The inventory pins a list digest rather than storing every filename; use cached HTML.
        from firesight.data.figlib import inspect_sequence
        inspection=inspect_sequence((stage/'feasibility/discovery/sequences'/f'{sid}.html').read_text(),byid[sid]['sequence_url'])
        rows=parse_publisher_boxes(path.read_text(),sid,{r['filename'] for r in inspection['images']})
        dimensions={r['filename']:(r['validation']['width'],r['validation']['height']) for r in byseq[sid]}
        validate_boxes_against_dimensions(rows,dimensions)
        boxes.append({**source,'boxes':rows,'decoded_box_frames_checked':sum(b['filename'] in dimensions for b in rows)})
        boxmap[sid]=rows
    json_save(out/'publisher_box_evidence.json',{'schema_version':1,'sequences':boxes,'unlisted_frames_are_unknown_not_negative':True})
    defaults={'status':'unresolved_or_conflicting_evidence','candidate_event_key':None,'record_ids':[],
              'evidence_basis':['cached_sequence_metadata','statewide_public_record_candidate_search'],
              'notes':'Public temporal candidates are not a camera-to-incident assignment. Retain original metadata; review specific candidate records and imagery before eligibility decisions.',
              'related_sequence_ids':[],'incident_identity_verified':False,'association_confidence':'unresolved','automatic_frame_labels_permitted':False}
    results=[]
    for row in linkage['sequences']:
        sid=row['sequence_id'];decision=config['sequence_decisions'].get(sid,defaults)
        validate_decision(decision,records)
        if decision['status']=='probable_wildfire_candidate' and not byseq[sid]:raise ValueError('Curated candidate lacks representative inspection')
        camera=row['original_metadata']['camera_id']
        frames=byseq[sid]
        results.append({**row,'decision':decision,'publisher_box_count':len(boxmap.get(sid,[])),
                        'representative_images':[{'filename':r['filename'],'sha256':r['validation']['sha256'],'decode_ok':r['validation']['decode_ok']} for r in frames],
                        'frame_smoke_evidence':{'adjudicated_labels':0,'review_basis':'single_auditor_contact_sheet_screening' if frames else 'metadata_only',
                            'publisher_boxes_are_annotation_seeds_only':True,'all_post_reference_frames_positive':False},
                        'experimental_usability':experimental_usability(decision['status'],timing_hold=sid=='20160619_FIRE_lp-e-iqeye')})
    if {r['sequence_id'] for r in results} != set(linkby):raise ValueError('Missing uncertain sequence')
    json_save(out/'uncertain_sequence_results.json',{'schema_version':1,'sequences':results,'status_definitions':config['status_definitions']},compact=True)

    # Image-level evidence is narrower than sequence/event decisions.
    pairs=[]
    for a,b in combinations(images,2):
        kind=None
        if a['validation']['sha256']==b['validation']['sha256']:
            kind='verified_byte_identical_sampled_images'
        elif a['capture_epoch_s']==b['capture_epoch_s'] and a['sequence_id']!=b['sequence_id'] and '20190610_' in a['sequence_id'] and '20190610_' in b['sequence_id'] and 'bh-w-mobo-c' in a['sequence_id'] and 'bh-w-mobo-c' in b['sequence_id']:
            kind='same_camera_capture_visually_matching_reencoded_candidate'
        if kind is None:continue
        item={'kind':kind,'left_sequence_id':a['sequence_id'],'right_sequence_id':b['sequence_id'],
              'left_filename':a['filename'],'right_filename':b['filename'],'left_sha256':a['validation']['sha256'],'right_sha256':b['validation']['sha256'],
              'capture_epoch_s':a['capture_epoch_s'],'left_offset_s':a['offset_from_visible_plume_s'],'right_offset_s':b['offset_from_visible_plume_s']}
        if 'reencoded' in kind:
            with Image.open(raw/a['path_relative_to_raw']) as left,Image.open(raw/b['path_relative_to_raw']) as right:
                if left.size!=right.size:raise ValueError('Comparison size mismatch')
                item['mean_absolute_RGB_difference_0_255']=ImageStat.Stat(ImageChops.difference(left.convert('RGB'),right.convert('RGB'))).mean
            item['byte_identical']=False;item['scene_identity_basis']='same overlay and visually matching scene; metrics do not certify event identity'
        pairs.append(item)
    quarantine={'sequence_id':'20160619_FIRE_lp-e-iqeye','filename':'1466359453_+00000.jpg','reason':'overlay_minus_filename_time_-1350s; do not use as onset/label truth','source_values_replaced':False,'publisher_box_preserved':True}
    json_save(out/'image_findings.json',{'schema_version':1,'sampled_duplicate_or_reencoded_pairs':pairs,'frame_quarantines':[quarantine],
             'anomalies':config['anomaly_decisions'],'all_original_offsets_retained':True,'all_reviewed_smoke_labels_remain_null':True})

    # Start from all previous groups and links. Guard components deliberately over-group risk.
    groupmembers={g['event_group_id']:[m['sequence_id'] for m in g['members']] for g in prior['groups']}
    edges=[]
    def edge(a,b,reason,confidence='ambiguous_keep_guard'):
        if a==b:return
        if a not in members or b not in members:raise ValueError('Unknown guard endpoint')
        left,right=sorted([a,b]);edges.append({'left_sequence_id':left,'right_sequence_id':right,'reason':reason,'confidence':confidence,'is_verified_incident_merge':False})
    for g in prior['groups']:
        for a,b in combinations(groupmembers[g['event_group_id']],2):edge(a,b,'preserved_prior_group')
    for link in prior['candidate_links']:
        for a in groupmembers[link['left_event_group_id']]:
            for b in groupmembers[link['right_event_group_id']]:edge(a,b,'preserved_prior_candidate_link')
    # Keep Jim aliases together even though early clips are now timing-held.
    for a,b in combinations([s for s in members if '20220302-Jimfire' in s],2):edge(a,b,'jim_unresolved_early_late_identity')
    for row in results:
        for partner in row['decision']['related_sequence_ids']:edge(row['sequence_id'],partner,'curated_candidate_relationship')
    # Additional hypotheses from the all-record search: guard only, never promote eligibility.
    cohorts=[('20190716',('20190716_FIRE_bl-s-mobo-c','20190716_FIRE_mg-n-mobo-c','20190716_FIRE_so-w-mobo-c','20190716_Meadowfire_hp-n-mobo-c')),
             ('20190924',tuple(s for s in linkby if s.startswith('20190924'))),
             ('20191006',tuple(s for s in linkby if s.startswith('20191006')))]
    for _,cohort in cohorts:
        for a,b in combinations(cohort,2):edge(a,b,'possible_ongoing_or_competing_incident_do_not_split_before_review')
    unique={(e['left_sequence_id'],e['right_sequence_id'],e['reason']):e for e in edges};edges=sorted(unique.values(),key=lambda e:tuple(e.values()))
    components=cluster_guards(members,[(e['left_sequence_id'],e['right_sequence_id']) for e in edges]);guardby={sid:c['guard_id'] for c in components for sid in c['sequence_ids']}
    json_save(out/'split_guards.json',{'schema_version':1,'edges':edges,'components':components,'splits_created':False,
                'interpretation':'Conservative risk groups, not independent incident IDs; previous candidate links retained.'})

    revised=[];associations=defaultdict(list)
    for sid,(g,m) in sorted(members.items()):
        prior_active=g['eligibility']=='provisional_include' and sid not in g.get('excluded_sequence_ids',[])
        active=prior_active;role='preserved_'+g['eligibility'];key=g.get('independent_incident_id_provisional') if active else None
        if sid in linkby:
            decision=next(r['decision'] for r in results if r['sequence_id']==sid)
            active=decision['status'] in ('probable_wildfire_candidate','confirmed_wildfire_association');role=decision['status'];key=decision['candidate_event_key'] if active else None
        if sid.startswith(config['anomaly_decisions']['border11']['restore_candidate_prefix']):
            active=True;role='restored_provisional_wildfire_candidate';key='candidate-20200727-border11'
        if sid.startswith(config['anomaly_decisions']['jim']['sequence_hold_prefix']):
            active=False;role='sequence_timing_identity_hold';key=None
        if sid in config['anomaly_decisions']['garden_resort']['sequence_hold']:
            active=False;role='duplicate_misassigned_sequence_hold';key=None
        item={'sequence_id':sid,'original_group_id':g['event_group_id'],'prior_eligibility':g['eligibility'],'prior_effective_candidate_inclusion':prior_active,
              'listed_jpeg_count':m['listed_jpeg_count'],'current_recommendation':role,'candidate_review_pool':active,'provisional_event_key':key,'split_guard_id':guardby[sid],
              'incident_identity_verified':False,'frame_labels_automatically_assigned':False,'timing_hold':('Clubfire' in sid or 'Jimfire-0921' in sid or sid==quarantine['sequence_id']),
              'benchmark_usable':False,'original_member_metadata':m}
        revised.append(item)
        if active:associations[key].append(sid)
    json_save(out/'sequence_eligibility.json',{'schema_version':1,'sequences':revised,'original_decisions_overwritten':False})
    json_save(out/'candidate_event_associations.json',{'schema_version':1,'events':[{'provisional_event_key':k,'sequence_ids':v,
            'confidence':'provisional_review_scenario','independent_incident_verified':False,'may_overlap_other_events':True} for k,v in sorted(associations.items())],
            'curated_sequence_hypotheses':config['sequence_decisions'],'verified_captured_independent_incidents':0,
            'not_incident_ground_truth':'Operational records, publisher names and risk guards do not establish independent fire counts.'})

    # Explicit, ranked work for each uncertain sequence; promoted candidates still need adjudication.
    queue=[]
    cams=json.loads((stage/'resolution/camera_metadata.json').read_text())['cameras'];camby={c['camera_id']:c for c in cams}
    for row in results:
        sid=row['sequence_id'];relations=row['prior_relationships'];candidates=row['record_linkage']['nifc_temporal_candidates'];camera=row['original_metadata']['camera_id'];cam=camby.get(camera,{})
        nearby=[c for c in candidates if c['discovery_to_reference_s'] is not None and abs(c['discovery_to_reference_s'])<=1800]
        score=row['listed_jpeg_count']+100*bool(relations)+200*bool(row['publisher_box_count'])+100*bool(row['representative_images'])+50*(not cam.get('exact_current_catalog_match',False))+50*(len(nearby)>1)
        tasks=['Adjudicate smoke presence frame by frame; do not inherit post-reference positives.',
               'Check candidate incident identifiers and original reports; time coincidence is insufficient.',
               'Confirm historical camera/site/viewpoint before any location-dependent interpretation.']
        if relations:tasks.insert(0,'Resolve listed candidate views and guard relationships before claiming independent incidents.')
        if row['publisher_box_count']:tasks.insert(0,'Verify publisher boxes against full-resolution imagery and temporal progression; quarantine known bad frame.')
        if sid.startswith('20250101'):tasks.insert(0,'Check Lachman camera attribution and holdover continuity; keep January 7 Palisades in the same guard.')
        queue.append({'sequence_id':sid,'priority_score':score,'listed_jpeg_count':row['listed_jpeg_count'],'status':row['decision']['status'],
                      'camera_id':camera,'historical_mapping_verified':False,'current_catalog_match':cam.get('exact_current_catalog_match',False),
                      'candidate_records_near_reference':nearby,'curated_record_ids':row['decision']['record_ids'],'prior_related_sequence_ids':sorted({x['other_sequence_id'] for x in relations}),
                      'split_guard_id':guardby[sid],'review_tasks':tasks,'existing_review_notes':row['decision']['notes']})
    queue.sort(key=lambda r:(-r['priority_score'],r['sequence_id']))
    for rank,row in enumerate(queue,1):row['rank']=rank
    json_save(out/'manual_review_queue.json',{'schema_version':1,'uncertain_sequence_queue':queue,'anomaly_queue':config['anomaly_decisions'],
            'negative_review':config['negative_review'],'weather_status':config['weather_status']})
    camera_priority=[]
    for cam in cams:
        if cam['exact_current_catalog_match']:continue
        sids=cam['sequence_ids'];candidate=[r for r in revised if r['sequence_id'] in sids and r['candidate_review_pool']]
        camera_priority.append({'camera_id':cam['camera_id'],'sequence_ids':sids,'listed_jpeg_count':sum(members[s][1]['listed_jpeg_count'] for s in sids),
            'candidate_review_pool_jpegs':sum(r['listed_jpeg_count'] for r in candidate),'candidate_review_pool_sequences':len(candidate),
            'uncertain_sequences':sum(s in linkby for s in sids),'historical_coordinates_verified':False,
            'site_name_evidence':config['camera_mapping_evidence'] if cam['camera_id'].startswith('sp-') else [],
            'next_action':'Locate dated official site/camera inventory and installation/relocation history; do not backfill current coordinates.'})
    camera_priority.sort(key=lambda c:(-c['candidate_review_pool_jpegs'],-c['listed_jpeg_count'],c['camera_id']))
    json_save(out/'camera_history_priorities.json',{'schema_version':1,'missing_current_catalog_cameras':camera_priority,'verified_historical_camera_mappings':0,'site_correspondence_evidence':config['camera_mapping_evidence']})
    summary={'schema_version':1,'before':{'all_sequences':len(members),'all_listed_jpegs':sum(m['listed_jpeg_count'] for g,m in members.values()),
        'uncertain_sequences':237,'uncertain_listed_jpegs':sum(r['listed_jpeg_count'] for r in results),
        'named_category_sequences':sum(g['eligibility']=='provisional_include' for g,m in members.values()),
        'effective_candidate_sequences':sum(r['prior_effective_candidate_inclusion'] for r in revised),
        'effective_candidate_listed_jpegs':sum(r['listed_jpeg_count'] for r in revised if r['prior_effective_candidate_inclusion']),
        'provisional_independent_fire_scenario':prior['summary']['provisional_named_independent_incidents'],'prior_group_candidate_links':len(prior['candidate_links'])},
        'after':{'all_sequences':len(revised),'all_listed_jpegs':sum(r['listed_jpeg_count'] for r in revised),
            'initially_uncertain_status_counts':{status:sum(r['decision']['status']==status for r in results) for status in config['status_definitions']},
            'initially_uncertain_status_jpegs':dict(sorted(Counter({status:sum(r['listed_jpeg_count'] for r in results if r['decision']['status']==status) for status in config['status_definitions']}).items())),
            'effective_candidate_sequences':sum(r['candidate_review_pool'] for r in revised),
            'effective_candidate_listed_jpegs':sum(r['listed_jpeg_count'] for r in revised if r['candidate_review_pool']),
            'provisional_independent_fire_scenario':len(associations),'verified_captured_independent_fires':0,
            'initially_uncertain_remaining_identity_unverified':237,'all_initially_uncertain_benchmark_ready':0,
            'prior_group_candidate_links_retained':len(prior['candidate_links']),'sequence_guard_edges':len(edges),'guard_components':len(components),
            'nontrivial_guard_components':sum(len(c['sequence_ids'])>1 for c in components)},
        'representative_review':{'images':len(images),'sequences':sum(bool(v) for v in byseq.values()),'initially_uncertain_sequences':sum(bool(v) for k,v in byseq.items() if k in linkby),
            'new_images':sum(not r['reused_prior_sample'] for r in images),'reused_prior_images':sum(r['reused_prior_sample'] for r in images),
            'image_bytes_in_review_set':sum(r['validation']['file_bytes'] for r in images),'new_image_bytes':sum(r['validation']['file_bytes'] for r in images if not r['reused_prior_sample']),
            'all_decoded':all(r['validation']['decode_ok'] for r in images),'adjudicated_frame_smoke_labels':0,
            'byte_identical_sampled_pairs':sum('byte_identical' in r['kind'] for r in pairs),'reencoded_sampled_pairs':sum('reencoded' in r['kind'] for r in pairs)},
        'public_records':{'total':len(records),'nifc':sum(r['source'].startswith('NIFC') for r in records.values()),'frap':sum(not r['source'].startswith('NIFC') for r in records.values()),'publisher_box_sequences':len(boxes),'publisher_box_frames':sum(len(b['boxes']) for b in boxes)},
        'download_budget':{'limit_bytes':100_000_000,**{k:read('transfer_ledger.json')[k] for k in ['received_bytes','reserved_bytes']}},
        'count_caveat':'Listed JPEG filenames include duplicate captures and annotation variants, not independent observations. Event counts are explicit provisional scenarios, not certified estimates or bounds.',
        'input_sha256':{str(path.relative_to(REPO)):sha256(path.read_bytes()).hexdigest() for path in [config_path,decisions_path,out/'metadata_linkage.json',out/'public_query_inventory.json',out/'supporting_source_inventory.json',out/'representative_images.json']}}
    if summary['download_budget']['reserved_bytes']>100_000_000:raise ValueError('Budget exceeded')
    json_save(out/'resolution_summary.json',summary)
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=REPO/'configs/data.yaml')
    parser.add_argument('--decisions',type=Path,default=REPO/'configs/incident_resolution.yaml')
    args=parser.parse_args();build(args.config,args.decisions)
