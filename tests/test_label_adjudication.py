import pytest
from firesight.data.label_adjudication import validate_review,adjudicate,onset_bracket,interval_hours,eligibility

REG={'assistant':{'kind':'assistant'},'human':{'kind':'human'}}
CELL={'x':{'image_key':'a:b','member_sha256':'hash','packet_sha256':'page','full_frame':True}}
def review(**kw):
 return dict(item_id='x',image_key='a:b',member_sha256='hash',packet_sha256='page',reviewer_id='assistant',label='smoke_present',confidence='high',rationale='Visible plume',adequate_visibility=True,**kw)

def test_review_valid():assert validate_review(review(),CELL,REG)['label']=='smoke_present'
@pytest.mark.parametrize('field,value',[('image_key','other'),('member_sha256','other'),('packet_sha256','other'),('reviewer_id','unknown'),('label','offset_positive'),('confidence','guess'),('rationale','')])
def test_bad_binding(field,value):
 r=review();r[field]=value
 with pytest.raises(ValueError):validate_review(r,CELL,REG)
def test_crop_absence_rejected():
 r=review();r['label']='no_visible_smoke'
 with pytest.raises(ValueError):validate_review(r,{'x':{**CELL['x'],'full_frame':False}},REG)
def test_poor_visibility_rejected():
 r=review();r.update(label='no_visible_smoke',adequate_visibility=False)
 with pytest.raises(ValueError):validate_review(r,CELL,REG)
def test_low_confidence_requires_uncertain():
 r=review();r['confidence']='low'
 with pytest.raises(ValueError):validate_review(r,CELL,REG)
def test_assistant_not_independent():assert not adjudicate([review(),review()],REG)['independent_verified']
def test_assistant_plus_one_human_is_not_independent():
 r=review();r.update(reviewer_id='human',full_context_verified=True,blind_independent_review=True)
 assert not adjudicate([review(),r],REG)['independent_verified']
def test_two_blinded_humans_can_supply_agreement_candidate():
 registry={**REG,'human2':{'kind':'human'}}
 first=review();first.update(reviewer_id='human',full_context_verified=True,blind_independent_review=True)
 second={**first,'reviewer_id':'human2'}
 assert adjudicate([first,second],registry)['independent_verified']
def test_conflict_is_uncertain():
 r=review();r.update(reviewer_id='human',label='no_visible_smoke')
 assert adjudicate([review(),r],REG)['label']=='uncertain'
def test_uncertain_second_not_consensus():
 r=review();r.update(reviewer_id='human',label='uncertain')
 assert not adjudicate([review(),r],REG)['independent_verified']
def test_no_reviews_not_offset_labels():assert adjudicate([],REG)['label']=='uncertain'
def test_bracket_no_point_onset():
 rows=[{'label':'no_visible_smoke','capture_epoch_s':100},{'label':'uncertain','capture_epoch_s':160},{'label':'smoke_present','capture_epoch_s':220}]
 r=onset_bracket(rows);assert r['interval_seconds']==120 and not r['delay_benchmark_eligible']
def test_left_censored():assert onset_bracket([{'label':'smoke_present','capture_epoch_s':100}])['status']=='left_censored'
def test_timing_hold_no_delay():assert onset_bracket([],timing_hold=True)['status']=='timing_hold'
def test_hours_coverage_and_gaps():
 rows=[{'label':'no_visible_smoke','capture_epoch_s':x,'adequate_visibility':True} for x in [0,60,120,500]]
 assert interval_hours(rows)==pytest.approx(120/3600)
 assert interval_hours(rows,certified=True)==0
 rows[1]['timing_hold']=True;assert interval_hours(rows)==0
def test_quarantine_preserved():
 r={'decode_status':'passed','scientific_quarantine':'held'}
 assert not eligibility(r,adjudicate([review()],REG))['image_only_review_candidate']
def test_missing_location_not_visual_exclusion():
 r={'decode_status':'passed','scientific_quarantine':None}
 d=eligibility(r,adjudicate([review()],REG));assert d['image_only_review_candidate'] and not d['environmental_proxy_review_candidate'] and not d['final_benchmark_eligible']
def test_questionable_not_automatically_relabelled():
 d=eligibility({'decode_status':'passed'},adjudicate([review()],REG),publisher_questionable=True)
 assert d['publisher_questionable_hold'] and not d['image_only_review_candidate']
