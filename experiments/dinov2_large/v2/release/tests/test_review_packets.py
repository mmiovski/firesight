from pathlib import Path
import pandas as pd
import pytest
from PIL import Image
from firesight.data.review_packets import render_packets
from firesight.data.figlib_acquisition import file_hash,save_json,read_json
from firesight.data.label_adjudication import packet_cells,split_readiness

@pytest.fixture
def packet(tmp_path):
 image=tmp_path/'source.jpg';Image.new('RGB',(100,80),'red').save(image)
 c=tmp_path/'catalog.parquet';pd.DataFrame([dict(object_id='a',sequence_id='s',member_path='literal%%2B.jpg',member_sha256=file_hash(image),cache_path=str(image),capture_epoch_s=100,offset_from_visible_plume_s=0,width=100,height=80,decode_status='passed')]).to_parquet(c)
 p=tmp_path/'plan.json';save_json(p,{'catalog_sha256':file_hash(c),'items':[{'item_id':'i','image_key':'a:literal%%2B.jpg'}]})
 return c,p,tmp_path/'packets'

def test_render_and_restart(packet):
 c,p,out=packet;render_packets(c,p,out);sha=file_hash(out/'page-000.jpg');render_packets(c,p,out)
 assert file_hash(out/'page-000.jpg')==sha and read_json(out/'manifest.json')['automatic_labels'] is False
 assert read_json(out/'page-000.json')['cells'][0]['image_key']=='a:literal%%2B.jpg'
def test_changed_source_fails(packet):
 c,p,out=packet;row=pd.read_parquet(c).iloc[0];Path(row.cache_path).write_bytes(b'changed')
 with pytest.raises(AssertionError,match='Changed source'):render_packets(c,p,out)
def test_changed_plan_fails(packet):
 c,p,out=packet;render_packets(c,p,out);v=read_json(p);v['items'][0]['crop_xyxy']=[0,0,20,20];save_json(p,v)
 with pytest.raises(AssertionError,match='Changed review packet'):render_packets(c,p,out)
def test_changed_page_fails(packet):
 c,p,out=packet;render_packets(c,p,out);(out/'page-000.jpg').write_bytes(b'changed')
 with pytest.raises(AssertionError):render_packets(c,p,out)
def test_unowned_directory_fails(packet):
 c,p,out=packet;out.mkdir();(out/'other').write_text('preserve')
 with pytest.raises(AssertionError,match='Unowned'):render_packets(c,p,out)
def test_invalid_crop_fails(packet):
 c,p,out=packet;v=read_json(p);v['items'][0]['crop_xyxy']=[0,0,101,80];save_json(p,v)
 with pytest.raises(AssertionError,match='Invalid review crop'):render_packets(c,p,out)
def test_split_purges_shared_event_not_other_camera():
 rows=[dict(site_id='A',leakage_group_id='g1'),dict(site_id='B',leakage_group_id='g1'),dict(site_id='B',leakage_group_id='g2')]
 r=split_readiness(rows);assert r['site_holdout_costs'][0]['remaining_training_risk_groups_after_event_purge']==1
 assert not r['actual_splits_assigned']

def test_packet_receipt_cannot_be_forged_by_manifest_only(packet):
 c,p,out=packet
 # packet_cells expects named plan/packet layout.
 root=out.parent;name='example';target=out/name;root_plan=out.parent/(name+'_plan.json');root_plan.write_bytes(p.read_bytes())
 render_packets(c,root_plan,target);m=read_json(target/'manifest.json');m['pages'][0]['cells'][0]['image_key']='other'
 with pytest.raises(ValueError,match='manifest/receipt conflict'):packet_cells({name:m},out)
