"""Prepare blank human queues; these files do not confer certification."""
import argparse
from pathlib import Path
import json
import pandas as pd
from firesight.data.figlib_acquisition import read_json,save_json,file_hash
from firesight.data.scaled_adjudication import review_workload


def write_template(path, text):
 path=Path(path);body=text.encode()
 if path.exists():
  if path.read_bytes()!=body:raise ValueError('Existing review material differs; preserve human work and use a new version')
 else:
  with path.open('xb') as f:f.write(body)


def build(root,task8,preparation):
 root,task8,preparation=map(Path,(root,task8,preparation));out=root/'human_review';out.mkdir(exist_ok=True)
 p=pd.read_parquet(root/'assessment/image_labels.parquet');native=pd.read_parquet(preparation/'extracted/image_catalog.parquet',columns=['object_id','member_path','cache_path']);native['image_key']=native.object_id+':'+native.member_path
 p=p.merge(native[['image_key','cache_path']],on='image_key',validate='one_to_one')
 # One exact-content representative for confirmation; keep every member/guard in the underlying catalog.
 candidates=p[p.image_only_review_candidate].sort_values('image_key').drop_duplicates(['leakage_group_id','rgb_pixel_sha256'])
 columns=['image_key','member_sha256','rgb_pixel_sha256','sequence_id','leakage_group_id','camera_id','capture_epoch_s','cache_path']
 blank=['reviewer_id','label','confidence','full_context_verified','blind_independent_review','rationale','reviewed_utc']
 q=candidates[columns].copy()
 for col in blank:q[col]=''
 write_template(out/'training_confirmation_blank.csv',q.to_csv(index=False))
 # Select a small initial evaluation panel, not final dataset folds: twelve distinct guards, chronological.
 onsets=[r for r in read_json(root/'assessment/sequence_onsets.json') if r['status']=='interval_supported']
 selected=[];groups=set()
 for r in sorted(onsets,key=lambda r:r['sequence_id']):
  rr=p[p.sequence_id.eq(r['sequence_id'])]
  if r['leakage_group_id'] in groups or rr.scientific_hold.any():continue
  groups.add(r['leakage_group_id']);selected.append(r)
  if len(selected)==12:break
 b=p[p.sequence_id.isin([r['sequence_id'] for r in selected]) & p.decode_status.eq('passed')][columns].sort_values(['sequence_id','capture_epoch_s']).copy()
 for col in blank:b[col]=''
 for who in ['reviewer_A','reviewer_B']:write_template(out/(who+'_positive_blind.csv'),b.to_csv(index=False))
 new=pd.read_parquet(root/'negative_catalog.parquet');old=pd.read_parquet(task8/'negative_catalog.parquet')
 # Prioritize six original daylight intervals and the new candidate sequences; retain uncertain strata separately.
 old['camera_id']=old.object_id.str.split('_').str[0];old['interval_id']=old.sequence_id
 old=old[old.camera_id.isin(['bl-n-mobo-c','bm-s-mobo-c','hp-n-mobo-c','lp-s-mobo-c','pi-s-mobo-c','sm-s-mobo-c']) & old.capture_epoch_s.lt(1790000000)].copy()
 old['image_key']=old.object_id+':'+old.member_path
 new['image_key']=new.object_id+':'+new.member_path
 n=pd.concat([old,new],ignore_index=True);n['delta_native_path']=n.cache_path.map(lambda s:s if str(s).startswith('/work/') else '/work/hdd/bidb/mmiovski/firesight/raw/'+str(s).split('/data/raw/')[-1])
 # Explicit paths derived from retained local paths rather than guessing timing or location.
 for i,r in n.iterrows():
  if str(r['cache_path']).startswith('/Users/'):
   marker='/data/raw/';n.at[i,'delta_native_path']='/work/hdd/bidb/mmiovski/firesight/raw/'+r['cache_path'].split(marker,1)[1]
 ncols=['image_key','member_sha256','interval_id','camera_id','capture_epoch_s','cache_path','delta_native_path']
 nq=n[ncols].copy()
 for col in blank:nq[col]=''
 for who in ['reviewer_A','reviewer_B']:write_template(out/(who+'_negative_blind.csv'),nq.to_csv(index=False))
 save_json(out/'positive_panel.json',{'selection':'First twelve chronological unheld provisional-onset leakage groups; proposed review panel only, not final test split','sequences':selected,'source_labels_hidden_from_blind_csv':True,'physical_event_identity_review_required':True})
 summary={'training_unique_content_confirmation_rows':len(q),'positive_panel_frames_per_reviewer':len(b),'positive_panel_leakage_groups':len(groups),'negative_frames_per_reviewer':len(nq),'negative_intervals':int(n.interval_id.nunique()),'proposed_positive_review_effort':review_workload([{'frame_count':len(b)}],seconds_per_frame=5),'proposed_negative_review_effort':review_workload([{'frame_count':len(nq)}],seconds_per_frame=5),'certification_performed':False,'source_assessment_sha256':file_hash(root/'assessment/summary.json')}
 save_json(out/'workload.json',summary);print(json.dumps(summary,indent=2))
 write_template(out/'README.md','''# Independent review materials

These are blank review templates, not completed human evidence. Never copy the AI labels into the blind benchmark forms.

1. Training: a human confirms or corrects each exact-content representative in `training_confirmation_blank.csv` using the original full-frame file, zooming as needed. Record identity, confidence, rationale, time and uncertainty. Review ambiguous frames separately. Verify incident/event assignment; do not infer it from the directory name.
2. Proposed held-out panel: reviewer A and reviewer B work independently on their separate positive and negative CSVs without seeing AI labels or each other\'s decisions. The positive panel includes every decoded frame in twelve proposed leakage groups/views, enabling temporal onset review rather than just the selected anchors. The negative forms contain every frame of the six original daylight follow-up candidates plus all new intervals, including uncertain visibility conditions. The original candidate exposure remains uncertified.
3. Use `smoke_present`, `no_visible_smoke` or `uncertain`; distinguish flame from smoke and missing visibility from absence. Retain source path/hash, do not edit originals or image credits. Record image ambiguity, obscuration, viewpoint changes and clock conflicts. A frame label does not certify its interval.
4. An adjudicator resolves disagreements at native scale with temporal context. Establish incident identity, camera timing, reference onset brackets and interval visibility masks before benchmark eligibility. Event discovery times are not first-visible smoke. Two matching human decisions alone do not establish continuous fire-free exposure.
5. For a minute-sampled benchmark, explicitly scope false-alarm episodes to sampled visible frames and gap/visibility masks. Do not certify subminute continuous absence or interpolate through gaps. Keep intervals/days and all leakage-linked events together when creating future splits.

FIgLib full-resolution cache paths refer to Delta; no full image corpus was copied onto the Mac. Negative originals exist on the Mac and Delta. The temporal and negative contact sheets in `../review_packets/` are navigation aids, not substitutes for native-scale benchmark review. Historical camera coordinates and Woodson timing remain unresolved. Import only honest human identity registration and checksum-bound evidence into a new version; no certification is performed by editing these files alone.

Data courtesy of HPWREN, University of California San Diego (https://www.hpwren.ucsd.edu/). Archived data CC BY-NC 4.0. Preserve attribution and image imprints; cite Dewangan et al. (2022), Remote Sensing 14(4),1007 for FIgLib. HPWREN data are not intended to be used as a decision-making tool, or as a replacement for such tools.
''')
 return summary

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',default='data/interim/scaled_label_adjudication/v1');parser.add_argument('--task8',default='data/interim/label_adjudication/v1');parser.add_argument('--preparation',default='data/interim/dataset_preparation/v1');args=parser.parse_args();build(args.root,args.task8,args.preparation)
