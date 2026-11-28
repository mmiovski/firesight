"""End-to-end review integrity and eligibility regression checks."""
import pandas as pd
import pytest
from PIL import Image
from firesight.data.figlib_acquisition import save_json,read_json,file_hash
from firesight.data.review_packets import render_packets
from firesight.data.scaled_adjudication import build_scaled_assessment


def setup(tmp_path):
 old=tmp_path/'old';root=tmp_path/'scaled';(old/'assessment').mkdir(parents=True);root.mkdir()
 image=tmp_path/'frame.jpg';Image.new('RGB',(100,80),'white').save(image)
 rows=[]
 for i in range(2):
  rows.append(dict(object_id='o',sequence_id='20190101_event',member_path=f's/{i}.jpg',filename=f'{i}.jpg',image_key=f'o:s/{i}.jpg',member_sha256=file_hash(image),rgb_pixel_sha256='same',cache_path=str(image),width=100,height=80,capture_epoch_s=100+i*60,reference_epoch_s=120,offset_from_visible_plume_s=-20+i*60,camera_id='cam',site_id='site',decode_status='passed',label='uncertain',directly_reviewed=False,priority_sequence=True,leakage_group_id='g',scientific_quarantine=float('nan'),timing_hold=False,publisher_questionable_hold=False,current_grid_proxy_available=True,temporal_weather24h_covered=True))
 p=old/'assessment/image_labels.parquet';pd.DataFrame(rows).to_parquet(p,index=False)
 save_json(old/'assessment/reviews.json',[])
 pd.DataFrame([{'label':'uncertain','directly_reviewed':False}]).to_parquet(old/'assessment/negative_labels.parquet',index=False)
 neg={**rows[0],'object_id':'neg','image_key':'neg:s/0.jpg','interval_id':'interval'}
 np=root/'negative_catalog.parquet';pd.DataFrame([neg]).to_parquet(np,index=False);save_json(root/'selection.json',{'groups':1})
 for name,catalog,key,label in [('temporal',p,'o:s/0.jpg','smoke_present'),('negative',np,'neg:s/0.jpg','no_visible_smoke')]:
  item=name;plan=root/(name+'_plan.json');save_json(plan,{'catalog_sha256':file_hash(catalog),'items':[{'item_id':item,'image_key':key}]})
  render_packets(catalog,plan,root/'review_packets'/name)
  save_json(root/(name+'_observations.json'),{'reviewer_id':'codex_task8b','observations':{item:{'label':label,'confidence':'high','adequate_visibility':True,'rationale':'Synthetic fixture assessment'}}})
 return old,root


def test_null_quarantine_duplicate_derivation_and_reproduction(tmp_path):
 old,root=setup(tmp_path);a=build_scaled_assessment(old,root);b=build_scaled_assessment(old,root)
 assert a==b and a['figlib']['directly_reviewed']==1
 assert a['eligible_review_candidates']==2 and a['eligible_distinct_pixels']==1
 assert a['exact_duplicate_derivative_members']==1 and a['benchmark_labels']==0
 assert not pd.read_parquet(root/'assessment/image_labels.parquet').independent_verified.any()


def test_missing_observations_are_not_silently_counted(tmp_path):
 old,root=setup(tmp_path);save_json(root/'temporal_observations.json',{'reviewer_id':'codex_task8b','observations':{}})
 with pytest.raises(ValueError,match='Incomplete actual review'):build_scaled_assessment(old,root)


def test_changed_packet_refuses_assessment(tmp_path):
 old,root=setup(tmp_path);p=root/'review_packets/temporal/page-000.jpg';p.write_bytes(b'changed')
 with pytest.raises(ValueError,match='Altered review packet'):build_scaled_assessment(old,root)


def test_input_revision_requires_new_output_version(tmp_path):
 old,root=setup(tmp_path);build_scaled_assessment(old,root);save_json(root/'selection.json',{'groups':2})
 with pytest.raises(ValueError,match='Changed assessment inputs'):build_scaled_assessment(old,root)


def test_source_hold_and_original_records_stay_unchanged(tmp_path):
 old,root=setup(tmp_path);p=old/'assessment/image_labels.parquet';df=pd.read_parquet(p);df['scientific_quarantine']='preserved_scientific_hold';df.to_parquet(p,index=False)
 # Re-render with a new pinned input version, preserving original packet artifacts.
 import shutil
 shutil.rmtree(root/'review_packets/temporal')
 plan=read_json(root/'temporal_plan.json');plan['catalog_sha256']=file_hash(p);save_json(root/'temporal_plan.json',plan);render_packets(p,root/'temporal_plan.json',root/'review_packets/temporal')
 original=file_hash(p);out=build_scaled_assessment(old,root)
 assert out['eligible_review_candidates']==0 and file_hash(p)==original
