"""Small end-to-end reproduction with real packet/Parquet bindings."""
from pathlib import Path
import pandas as pd
import pytest
from PIL import Image
from firesight.data.figlib_acquisition import save_json,read_json,file_hash
from firesight.data.review_packets import render_packets
from firesight.data.label_adjudication import build_assessment


def setup(root):
 prep=root/'prep';r=root/'review';(prep/'extracted').mkdir(parents=True);(r/'source_evidence').mkdir(parents=True)
 image=root/'source.jpg';Image.new('RGB',(100,80),'white').save(image)
 rows=[]
 for i in range(2):
  rows.append(dict(object_id='object',sequence_id='seq',filename=f'{i}.jpg',member_path=f'seq/{i}.jpg',member_sha256=file_hash(image),rgb_pixel_sha256='rgb',cache_path=str(image),capture_epoch_s=i*60,reference_epoch_s=60,offset_from_visible_plume_s=i*60-60,camera_id='cam',decode_status='passed',source_archive_url='https://example.test/a.tgz',source_archive_sha256='archive',prior_scientific_eligibility_json='{}',scientific_quarantine=None,width=100,height=80))
 catalog=prep/'extracted/image_catalog.parquet';pd.DataFrame(rows).to_parquet(catalog,index=False)
 expected=[dict(sequence_id='seq',filename=f'{i}.jpg',site_id='site',timing_hold=False,candidate_review_pool=True,current_grid_proxy_available=True,temporal_weather24h_covered=True,historical_location_verified=False) for i in range(2)]
 pd.DataFrame(expected).to_parquet(prep/'expected_image_metadata.parquet',index=False)
 save_json(prep/'catalog_assessment.json',{'proposed_leakage_guards':{'components':[{'sequence_ids':['seq']}]}})
 save_json(r/'priority_sequence_ids.json',['seq']);save_json(r/'reviewers.json',{'codex':{'kind':'assistant'}});save_json(r/'event_adjudications.json',{'decisions':[]})
 (r/'source_evidence/figlib_smokeynet_mislabeled_fires.txt').write_text('')
 save_json(r/'source_evidence/annotation_sources.json',{'annotations':[]})
 pd.DataFrame([{**x,'object_id':'negative','sequence_id':'interval'} for x in rows]).to_parquet(r/'negative_catalog.parquet',index=False)
 for name in ['overview','detail','negative']:
  c=catalog if name!='negative' else r/'negative_catalog.parquet';items=[{'item_id':name,'image_key':'object:seq/0.jpg'}] if name=='overview' else []
  plan=r/(name+'_plan.json');save_json(plan,{'catalog_sha256':file_hash(c),'items':items});render_packets(c,plan,r/'review_packets'/name)
  obs={name:{'label':'smoke_present','confidence':'high','adequate_visibility':True,'rationale':'Visible ground-connected column'}} if items else {}
  save_json(r/(name+'_observations.json'),{'reviewer_id':'codex','observations':obs})
 return prep,r


def test_unreviewed_is_not_counted_as_reviewed_and_reproduces(tmp_path):
 prep,r=setup(tmp_path);a=build_assessment(prep,r);b=build_assessment(prep,r)
 assert a==b and a['figlib']['directly_reviewed']==1 and a['figlib']['labels']=={'smoke_present':1,'uncertain':1}
 assert a['figlib']['independently_verified']==0
 labels=pd.read_parquet(r/'assessment/image_labels.parquet');assert not labels.iloc[1].directly_reviewed
 assert not labels.final_benchmark_eligible.any()

def test_changed_inputs_require_new_version(tmp_path):
 prep,r=setup(tmp_path);build_assessment(prep,r);save_json(r/'priority_sequence_ids.json',[])
 with pytest.raises(ValueError,match='create a new version'):build_assessment(prep,r)

def test_different_catalog_rejected(tmp_path):
 prep,r=setup(tmp_path);p=prep/'extracted/image_catalog.parquet';rows=pd.read_parquet(p);rows.loc[0,'member_sha256']='changed';rows.to_parquet(p)
 with pytest.raises(ValueError,match='another image catalog'):build_assessment(prep,r)
