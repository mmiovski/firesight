"""Acquire configured representative JPEGs using the shared Task 2.6 budget."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import yaml

from firesight.data.figlib import inspect_sequence,validate_image
from firesight.data.incident_resolution import ResearchClient,json_save
from figlib_feasibility import REPO,locations


def acquire(config_path,decisions_path,offline=False):
    stage,raw=locations(yaml.safe_load(config_path.read_text()));out=stage/'incident_resolution_v1'
    decisions=yaml.safe_load(decisions_path.read_text());inventory=json.loads((stage/'feasibility/archive_inventory.json').read_text());byid={r['sequence_id']:r for r in inventory['sequences']}
    plan=[]
    for sid,targets in decisions['image_selection'].items():
        row=byid[sid];inspection=inspect_sequence((stage/'feasibility/discovery/sequences'/f'{sid}.html').read_text(),row['sequence_url']);frames=inspection['images']
        for target in targets:
            if not frames:continue
            frame=min(frames,key=lambda r:(abs(r['offset_from_visible_plume_s']-target),r['capture_epoch_s']))
            plan.append({'sequence_id':sid,'requested_offset_s':target,**frame})
        if 'Clubfire_starr' in sid:
            # Inspect both annotation variants for the same capture, not only zero-offset rows.
            for epoch in [1755964475, min((r['capture_epoch_s'] for r in frames),key=lambda t:abs(t-1755965075))]:
                plan.extend({'sequence_id':sid,'requested_offset_s':None,**r} for r in frames if r['capture_epoch_s']==epoch)
    unique={(r['sequence_id'],r['filename']):r for r in plan}
    def priority(r):
        sid=r['sequence_id']
        return (0 if any(x in sid for x in ['Jimfire','Clubfire','GardenFire','ResortFire','Border11','20160619','20190610']) else 1 if (out/'sources/labels'/f'{sid}.csv').exists() else 2,sid,r['capture_epoch_s'],r['filename'])
    plan=sorted(unique.values(),key=priority)
    json_save(out/'image_selection.json',{'schema_version':1,'planned_frames':len(plan),'images':plan})
    prior_path=out/'representative_images.json';prior=json.loads(prior_path.read_text()) if prior_path.exists() else {'images':[]};pinned={r['source_url']:r['validation']['sha256'] for r in prior['images']}
    client=ResearchClient(out/'transfer_ledger.json',offline=offline);images=[]
    try:
        for number,row in enumerate(plan,1):
            sid=row['sequence_id'];existing=[raw/'figlib'/sid/row['filename'],raw/'figlib_duplicate_probe'/sid/row['filename']]
            destination=raw/'incident_resolution_v1'/sid/row['filename']
            path=next((f for f in existing if f.exists()),destination)
            validation=client.fetch(row['source_url'],path,2_000_000,jpeg=True,expected_sha256=pinned.get(row['source_url']))
            images.append({**row,'path_relative_to_raw':str(path.relative_to(raw)),'validation':validation,
                           'reviewed_smoke_label':None,'label_status':'not_adjudicated','reused_prior_sample':path in existing})
            if number==len(plan):
                json_save(prior_path,{'schema_version':1,'selection_config_sha256':sha256(decisions_path.read_bytes()).hexdigest(),'images':images,'complete':True,'planned_frames':len(plan)})
            else:
                json_save(out/'image_acquisition_progress.json',{'completed_frames':number,'planned_frames':len(plan)})
            if number%10==0 or number==len(plan):print(f'{number}/{len(plan)} frames; cumulative task bytes {client.ledger["received_bytes"]}',flush=True)
        json_save(out/'image_acquisition_run.json',{'offline':offline,'http_requests_this_run':client.request_count,'body_bytes_this_run':client.transfer_bytes,'cumulative_task_body_bytes':client.ledger['received_bytes'],'reused_prior_frames':sum(r['reused_prior_sample'] for r in images),'decoded_frames':len(images)})
    finally:client.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',type=Path,default=REPO/'configs/data.yaml');parser.add_argument('--decisions',type=Path,default=REPO/'configs/incident_resolution.yaml');parser.add_argument('--offline',action='store_true');args=parser.parse_args();acquire(args.config,args.decisions,args.offline)
