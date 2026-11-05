"""Collect bounded public incident attributes only, without perimeters/geometry."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from pathlib import Path
from urllib.parse import urlencode
import yaml

from firesight.data.incident_resolution import ResearchClient,NIFC_LAYER,FRAP_LAYER,date_windows,json_save
from figlib_feasibility import REPO,locations

FIELDS=['OBJECTID','IncidentName','UniqueFireIdentifier','IrwinID','IncidentTypeCategory','FireDiscoveryDateTime',
        'ContainmentDateTime','FireOutDateTime','IncidentSize','POOState','POOCounty','POOCity',
        'POOJurisdictionalAgency','POOJurisdictionalUnit','POOProtectingUnit','IsValid','IsQuarantined',
        'LocalIncidentIdentifier','IncidentShortDescription','CpxName','CpxID','IsCpxChild']


def collect(config_path,offline=False):
    stage,_=locations(yaml.safe_load(config_path.read_text()));out=stage/'incident_resolution_v1';sources=out/'sources'
    prior=json.loads((stage/'resolution/event_eligibility.json').read_text())
    dates={m['date_token'] for g in prior['groups'] if g['eligibility']=='hold_uncertain' for m in g['members']}
    dates.update(['20200727','20200728','20220302','20241108','20250823','20261015'])
    initial=sum(json.loads((out/name).read_text()).get('body_bytes',0) for name in ['initial_probe.json'])
    initial+=sum(r.get('body_bytes',0) for r in json.loads((out/'schema_probes.json').read_text()))
    client=ResearchClient(out/'transfer_ledger.json',initial_bytes=initial,offline=offline)
    try:
        schema_url=FRAP_LAYER+'?f=json';client.fetch(schema_url,sources/'frap_schema.json')
        schema=json.loads((sources/'frap_schema.json').read_text());print('FRAP schema',schema.get('name'),[f['name'] for f in schema.get('fields',[])],schema.get('error'),flush=True)
        records=[];queries=[]
        for year in sorted({int(d[:4]) for d in dates}):
            windows=date_windows([d for d in dates if int(d[:4])==year])
            clauses=[f"(FireDiscoveryDateTime >= TIMESTAMP '{a.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S}' AND FireDiscoveryDateTime < TIMESTAMP '{b.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S}')" for a,b in windows]
            # Long ArcGIS GET URLs can be rejected before the query reaches SQL.
            # Reuse completed prior pages; split only uncached multi-window searches.
            batches=[clauses] if (sources/f'nifc_{year}_0.json').exists() else [clauses[i:i+4] for i in range(0,len(clauses),4)]
            for batch,clauses_batch in enumerate(batches):
                where="POOState='US-CA' AND ("+' OR '.join(clauses_batch)+')'
                offset=0
                while True:
                    params={'where':where,'outFields':','.join(FIELDS),'returnGeometry':'false','f':'json','orderByFields':'OBJECTID','resultOffset':offset,'resultRecordCount':2000}
                    url=NIFC_LAYER+'/query?'+urlencode(params)
                    filename=f'nifc_{year}_{offset}.json' if len(batches)==1 else f'nifc_{year}_batch{batch}_{offset}.json'
                    path=sources/filename
                    client.fetch(url,path);payload=json.loads(path.read_text())
                    if 'error' in payload:raise ValueError(str(payload['error']))
                    page=payload.get('features',[]);records.extend(f['attributes'] for f in page)
                    queries.append({'source':'NIFC','year':year,'batch':batch,'offset':offset,'url':url,'source_file':str(path.relative_to(out)),'source_sha256':sha256(path.read_bytes()).hexdigest(),'records':len(page),'exceeded_transfer_limit':payload.get('exceededTransferLimit',False),'where':where})
                    print('NIFC',year,batch,offset,len(page),'more',payload.get('exceededTransferLimit',False),flush=True)
                    if not payload.get('exceededTransferLimit'):break
                    if not page:raise ValueError('Empty pagination page with exceeded limit')
                    offset+=len(page)
        # CA FRAP official catalog, no geometry. Select only attributes for the target years.
        fields={f['name'] for f in schema.get('fields',[])}
        wanted=[f for f in ['OBJECTID','YEAR_','FIRE_NAME','INC_NUM','UNIT_ID','ALARM_DATE','CONT_DATE','GIS_ACRES','IRWINID','C_METHOD','COMMENTS','FIRE_NUM','AGENCY','STATE'] if f in fields]
        if 'YEAR_' not in fields:raise ValueError('Unexpected FRAP year schema')
        offset=0;frap=[]
        while True:
            params={'where':"YEAR_ >= '2016' AND YEAR_ <= '2026'",'outFields':','.join(wanted),'returnGeometry':'false','f':'json','orderByFields':'OBJECTID','resultOffset':offset,'resultRecordCount':2000}
            url=FRAP_LAYER+'/query?'+urlencode(params);path=sources/f'frap_{offset}.json';client.fetch(url,path);payload=json.loads(path.read_text())
            if 'error' in payload:raise ValueError(str(payload['error']))
            page=payload.get('features',[]);frap.extend(f['attributes'] for f in page)
            queries.append({'source':'CALFIRE_FRAP','offset':offset,'url':url,'source_file':str(path.relative_to(out)),'source_sha256':sha256(path.read_bytes()).hexdigest(),'records':len(page),'exceeded_transfer_limit':payload.get('exceededTransferLimit',False)})
            print('FRAP',offset,len(page),'more',payload.get('exceededTransferLimit',False),flush=True)
            if not payload.get('exceededTransferLimit'):break
            if not page:raise ValueError('Empty FRAP page with exceeded limit')
            offset+=len(page)
        json_save(out/'public_query_inventory.json',{'queries':queries,'nifc_records':len(records),'frap_records':len(frap),'target_dates':sorted(dates),'geometry_requested':False,'complete_pagination':True})
        # Discover the small publisher label catalog, fetching only initially uncertain IDs.
        label_base='https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Miscellaneous/Labels/HPWREN-BB/CSV/'
        index=sources/'labels/index.html';client.fetch(label_base+'index.html',index,100_000)
        uncertain={m['sequence_id'] for g in prior['groups'] if g['eligibility']=='hold_uncertain' for m in g['members']}
        label_sources=[]
        for filename in sorted(set(re.findall(r'href=["\']?([^<>\s"\']+\.csv)',index.read_text()))):
            if filename[:-4] not in uncertain:continue
            if '/' in filename:raise ValueError('Unexpected publisher label path')
            path=sources/'labels'/filename;client.fetch(label_base+filename,path,100_000)
            label_sources.append({'sequence_id':filename[:-4],'source_url':label_base+filename,'source_file':str(path.relative_to(out)),'source_sha256':sha256(path.read_bytes()).hexdigest()})
        history=sources/'hpwren_santiago_2018.html';history_url='https://www.hpwren.ucsd.edu/news/20180812/'
        client.fetch(history_url,history,100_000)
        json_save(out/'supporting_source_inventory.json',{'labels':label_sources,'label_index_sha256':sha256(index.read_bytes()).hexdigest(),'camera_history':{'source_url':history_url,'source_file':str(history.relative_to(out)),'source_sha256':sha256(history.read_bytes()).hexdigest()}})
        json_save(out/'collection_run.json',{'offline':offline,'http_requests_this_run':client.request_count,'body_bytes_this_run':client.transfer_bytes,'cumulative_task_body_bytes':client.ledger['received_bytes']})
    finally:client.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',type=Path,default=REPO/'configs/data.yaml');parser.add_argument('--offline',action='store_true');args=parser.parse_args();collect(args.config,args.offline)
