"""Deterministic Task 2.6 record linkage; initial output does not certify labels."""
import argparse
from collections import Counter
from datetime import datetime,timedelta,timezone
from hashlib import sha256
import json
from pathlib import Path
import yaml

from firesight.data.incident_resolution import load_public_records,temporal_record_candidates,json_save,frame_overlap
from firesight.data.figlib import inspect_sequence
from firesight.data.feasibility import PACIFIC
from figlib_feasibility import REPO,locations


def audit(config_path):
    stage,_=locations(yaml.safe_load(config_path.read_text()));out=stage/'incident_resolution_v1'
    inventory=json.loads((stage/'feasibility/archive_inventory.json').read_text())
    prior=json.loads((stage/'resolution/event_eligibility.json').read_text())
    records=load_public_records(out);nifc=[r for r in records if r['source'].startswith('NIFC')];frap=[r for r in records if not r['source'].startswith('NIFC')]
    inspections={row['sequence_id']:inspect_sequence((stage/'feasibility/discovery/sequences'/f"{row['sequence_id']}.html").read_text(),row['sequence_url']) for row in inventory['sequences']}
    bygroup={g['event_group_id']:g for g in prior['groups']};edges=prior['candidate_links'];rows=[]
    for group in prior['groups']:
        if group['eligibility']!='hold_uncertain':continue
        for member in group['members']:
            sid=member['sequence_id'];inspection=inspections[sid];byrow=next(r for r in inventory['sequences'] if r['sequence_id']==sid)
            candidates=temporal_record_candidates(member['reference_epochs_s'],member['date_token'],nifc)
            day=datetime.strptime(member['date_token'],'%Y%m%d')
            dates={(day+timedelta(days=offset)).strftime('%Y%m%d') for offset in range(-7,2)}
            perimeter_candidates=[r['record_id'] for r in frap if r['alarm_date_utc_rendering'] in dates]
            relationships=[]
            for edge in edges:
                if group['event_group_id'] not in (edge['left_event_group_id'],edge['right_event_group_id']):continue
                other_id=edge['right_event_group_id'] if edge['left_event_group_id']==group['event_group_id'] else edge['left_event_group_id'];other=bygroup[other_id]
                for other_member in other['members']:
                    same=member['camera_id']==other_member['camera_id']
                    relationships.append({'other_sequence_id':other_member['sequence_id'],'other_group_id':other_id,
                                          'other_prior_eligibility':other['eligibility'],'reason':edge['reason'],
                                          'minimum_reference_gap_s':edge['minimum_reference_gap_s'],
                                          'same_camera_id':same,'shared_capture_epochs':frame_overlap(inspection['images'],inspections[other_member['sequence_id']]['images']) if same else [],
                                          'identity_inferred_from_timing_alone':False,'keep_split_guard':True})
            rows.append({'sequence_id':sid,'prior_event_group_id':group['event_group_id'],
                         'original_metadata':member,'listed_jpeg_count':member['listed_jpeg_count'],
                         'annotated_filename_count':len(inspection['images']),
                         'source_temporal_quality':{key:byrow['inspection'].get(key) for key in ('reference_epochs_s','duplicate_capture_epochs','gaps_over_1_5x_median','interval_histogram_s','timestamp_only_jpeg_count')},
                         'source_html_sha256':sha256((stage/'feasibility/discovery/sequences'/f'{sid}.html').read_bytes()).hexdigest(),
                         'record_linkage':{'nifc_temporal_candidates':candidates,'frap_calendar_candidates':perimeter_candidates,
                                           'search_scope':'CA NIFC discovery -7d/+1d; CA FRAP alarm-date attributes -7d/+1d; all candidates retained, no camera-coordinate matching',
                                           'no_candidate_is_not_evidence_of_no_fire':True},
                         'prior_relationships':relationships,'initial_status':'unresolved_or_conflicting_evidence'})
    rows.sort(key=lambda r:r['sequence_id'])
    assert len(rows)==237
    evidence=[]
    for record in records:
        entry={k:v for k,v in record.items() if k not in ('raw_attributes','source_url')}
        entry['source_query_id']=record['source_snapshot_sha256']
        entry['source_object_id']=record['raw_attributes']['OBJECTID']
        evidence.append(entry)
    queries=json.loads((out/'public_query_inventory.json').read_text())['queries']
    json_save(out/'public_incident_evidence.json',{'schema_version':1,'records':evidence,'source_queries':{q['source_sha256']:q for q in queries},'source_query_inventory_sha256':sha256((out/'public_query_inventory.json').read_bytes()).hexdigest()},compact=True)
    json_save(out/'metadata_linkage.json',{'schema_version':1,'sequences':rows,'summary':{'sequences_checked':len(rows),'listed_jpegs':sum(r['listed_jpeg_count'] for r in rows),'public_incident_records':len(records),'with_nifc_temporal_candidates':sum(bool(r['record_linkage']['nifc_temporal_candidates']) for r in rows),'with_frap_calendar_candidates':sum(bool(r['record_linkage']['frap_calendar_candidates']) for r in rows),'with_prior_relationships':sum(bool(r['prior_relationships']) for r in rows)}},compact=True)
    print(json.dumps({'sequences':len(rows),'records':len(records)},indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',type=Path,default=REPO/'configs/data.yaml');args=parser.parse_args();audit(args.config)
