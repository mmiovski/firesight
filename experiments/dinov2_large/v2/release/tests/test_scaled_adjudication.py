import pytest
from firesight.data.scaled_adjudication import temporal_plan,propagate_exact,exposure,review_workload

def row(key,**kw):
 r=dict(image_key=key,sequence_id='s',leakage_group_id='g',priority_sequence=True,decode_status='passed',capture_epoch_s=100,offset_from_visible_plume_s=0,rgb_pixel_sha256=key,label='uncertain',scientific_hold=False);r.update(kw);return r

def test_plan_covers_components_chooses_unheld_visible_view_and_never_labels():
 rr=[row('a',sequence_id='held',scientific_hold=True,label='smoke_present'),row('b',sequence_id='visible',label='smoke_present'),row('c',sequence_id='other'),row('d',leakage_group_id='h')]
 items,seqs=temporal_plan(rr)
 assert len(items)==2 and {s['leakage_group_id'] for s in seqs}=={'g','h'}
 assert seqs[0]['sequence_id']=='visible' and all('label' not in i for i in items)

def test_plan_suppresses_repeated_pixels_not_unrelated_frames():
 rr=[row('a',offset_from_visible_plume_s=-600),row('b',offset_from_visible_plume_s=120,rgb_pixel_sha256='a'),row('c',offset_from_visible_plume_s=900)]
 assert len(temporal_plan(rr)[0])==2

def test_exact_propagation_is_derivative_and_never_benchmark():
 rows=[row('a'),row('b',rgb_pixel_sha256='a'),row('c',rgb_pixel_sha256='a',leakage_group_id='other'),row('d',rgb_pixel_sha256='different')]
 out=propagate_exact(rows,{'a':{'label':'smoke_present'}})
 assert list(out)==['b'] and not out['b']['independent_verified'] and not out['b']['directly_reviewed']
 assert not out['b']['benchmark_eligible'] and out['b']['source_image_keys']==['a']

def test_conflict_refuses_duplicate_transfer():
 rr=[row('a'),row('b',rgb_pixel_sha256='a'),row('c',rgb_pixel_sha256='a')]
 assert not propagate_exact(rr,{'a':{'label':'smoke_present'},'b':{'label':'no_visible_smoke'}})

def test_unknown_and_undecoded_sources_fail():
 with pytest.raises(ValueError):propagate_exact([row('a')],{'b':{'label':'smoke_present'}})
 with pytest.raises(ValueError):propagate_exact([row('a',decode_status='failed')],{'a':{'label':'smoke_present'}})

def test_exposure_never_certifies_or_bridges_gaps():
 out=exposure([0,60,60,120,600])
 assert out['adjacent_observed_hours']==120/3600 and out['endpoint_hours']==600/3600
 assert out['gap_count']==1 and out['unique_epochs']==4 and out['certified_fire_free_hours']==0

def test_human_workload_is_only_an_estimate():
 out=review_workload([{'frame_count':720}])
 assert out['estimated_total_person_hours']==1.6 and out['certified_camera_hours']==0
 with pytest.raises(ValueError):review_workload([],reviewers=0)

from firesight.data.scaled_adjudication import verification_tier

def test_ai_repetition_never_becomes_human_certification():
 registry={'ai':{'kind':'assistant'},'h1':{'kind':'human'},'h2':{'kind':'human'}}
 a={'reviewer_id':'ai','label':'smoke_present','confidence':'high','full_context_verified':True,'blind_independent_review':True}
 assert verification_tier([a,a],registry)=='ai_preliminary'
 h={**a,'reviewer_id':'h1'}
 assert verification_tier([a,h],registry)=='human_confirmed_training_candidate'
 assert verification_tier([h,{**h,'reviewer_id':'h2'}],registry)=='two_human_agreement_candidate'
 assert verification_tier([h,{**h,'reviewer_id':'h2','label':'no_visible_smoke'}],registry)=='uncertain'
 with pytest.raises(ValueError):verification_tier([{**a,'reviewer_id':'unknown'}],registry)

def test_unblinded_or_low_confidence_humans_do_not_pass_benchmark_gate():
 registry={'h1':{'kind':'human'},'h2':{'kind':'human'}}
 h={'reviewer_id':'h1','label':'no_visible_smoke','confidence':'high','full_context_verified':True,'blind_independent_review':False}
 assert verification_tier([h,{**h,'reviewer_id':'h2'}],registry)=='human_confirmed_training_candidate'
 assert verification_tier([{**h,'full_context_verified':False}],registry)=='ai_preliminary'

def test_completed_human_forms_cannot_be_overwritten(tmp_path):
 import importlib.util
 from pathlib import Path
 script=Path(__file__).parents[1]/'scripts/scaled_review_materials.py'
 spec=importlib.util.spec_from_file_location('scaled_materials',script);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 target=tmp_path/'human.csv';m.write_template(target,'blank\n');m.write_template(target,'blank\n')
 target.write_text('actual human review\n')
 with pytest.raises(ValueError,match='preserve human work'):m.write_template(target,'blank\n')
 assert target.read_text()=='actual human review\n'
