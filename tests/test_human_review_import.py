import json
from copy import deepcopy
import math
from pathlib import Path
import pytest

from firesight.data.human_review_import import (
    REGISTRY, consistency_sample, disagreements, human_onsets, immutable,
    load_json, validate_progress,
)
from firesight.data.label_adjudication import adjudicate


def fixture(reviewer='reviewer_A'):
    item={'kind':'positive','group':'seq','row':{'image_key':'id:frame.jpg','member_sha256':'abc'}}
    p={'package_id':'bound-'+reviewer,'reviewer_id':reviewer,'_manifest_sha256':'manifest'}
    v={'reviewer_id':reviewer,'label':'smoke_present','confidence':'high','full_context_verified':'true',
       'blind_independent_review':'true','rationale':'visible plume','reviewed_utc':'2026-11-14T01:00:00.000Z'}
    d={'schema':'firesight-offline-review-v1','package_id':p['package_id'],'reviewer_id':reviewer,
       'reviews':{item['row']['image_key']:{'member_sha256':'abc','review':v}}}
    return d,p,[item]


def test_a_human_b_AI_despite_self_reported_blindness():
    da,pa,ia=fixture();db,pb,ib=fixture('reviewer_B')
    a=validate_progress(da,pa,ia,'reviewer_A')['id:frame.jpg']
    b=validate_progress(db,pb,ib,'reviewer_B')['id:frame.jpg']
    assert a['reviewer_kind']=='human' and b['reviewer_kind']=='assistant'
    assert b['reported_blind_independent_review'] and not b['blind_independent_review']
    assert not adjudicate([a,b],REGISTRY)['independent_verified']
    assert not adjudicate([a],REGISTRY)['independent_verified']
    assert da['reviews']['id:frame.jpg']['review']['blind_independent_review']=='true'
    assert db['reviews']['id:frame.jpg']['review']['blind_independent_review']=='true'


@pytest.mark.parametrize('change', ['missing','extra','hash','wrong_person','binding','confidence','notes','boolean','timezone','low_decisive'])
def test_import_rejects_unbound_or_incomplete_evidence(change):
    d,p,items=fixture();v=d['reviews']['id:frame.jpg']['review']
    if change=='missing':d['reviews'].clear()
    if change=='extra':d['reviews']['other']=deepcopy(d['reviews']['id:frame.jpg'])
    if change=='hash':d['reviews']['id:frame.jpg']['member_sha256']='changed'
    if change=='wrong_person':v['reviewer_id']='reviewer_B'
    if change=='binding':d['package_id']='other'
    if change=='confidence':v['confidence']='guessed'
    if change=='notes':v['rationale']=' '
    if change=='boolean':v['blind_independent_review']=True
    if change=='timezone':v['reviewed_utc']='2026-11-13T19:00:00'
    if change=='low_decisive':v['confidence']='low'
    with pytest.raises(ValueError):validate_progress(d,p,items,'reviewer_A')


def test_uncertainty_is_not_promoted():
    d,p,items=fixture();d['reviews']['id:frame.jpg']['review'].update(label='uncertain',confidence='low')
    r=validate_progress(d,p,items,'reviewer_A')['id:frame.jpg']
    assert r['label']=='uncertain' and not r['independent_verified']


def test_duplicate_json_keys_fail(tmp_path):
    p=tmp_path/'bad.json';p.write_text('{"reviews":{},"reviews":{}}')
    with pytest.raises(ValueError,match='Duplicate'):load_json(p)


def test_immutable_evidence_never_overwrites(tmp_path):
    p=tmp_path/'original.json';immutable(p,'one');immutable(p,'one')
    with pytest.raises(ValueError):immutable(p,'two')
    assert p.read_text()=='one'


def test_disagreements_not_human_IRR():
    d,p,i=fixture();a=validate_progress(d,p,i,'reviewer_A');b=deepcopy(a)
    b['id:frame.jpg']['label']='no_visible_smoke'
    diff=disagreements(a,b)
    assert len(diff)==1 and not diff[0]['is_human_interrater_comparison']
    assert a['id:frame.jpg']['label']=='smoke_present'


def test_stratified_sample_deterministic_and_uncertain_included():
    a={}
    for group in ['s1','s2']:
        for k in range(40):
            a[f'{group}-{k}']={'kind':'positive','group':group,'label':'smoke_present','confidence':'high'}
    a['uncertain']={'kind':'positive','group':'s1','label':'uncertain','confidence':'low'}
    a['medium']={'kind':'positive','group':'s2','label':'smoke_present','confidence':'medium'}
    a['negative']={'kind':'negative','group':'n1','label':'no_visible_smoke','confidence':'high'}
    one=consistency_sample(a,endpoint_keys=['s1-39'])
    assert one==consistency_sample(dict(reversed(list(a.items()))),endpoint_keys=['s1-39'])
    keys={x['image_key'] for x in one}
    assert {'uncertain','medium','negative','s1-39'}<=keys
    assert any(x['stratum'][1]=='s2' for x in one)
    assert len(keys)==len(one)
    with pytest.raises(ValueError):consistency_sample(a,fraction=0)


def test_onsets_preserve_uncertainty_null_events_and_timing_holds():
    rows=[{'image_key':str(i),'sequence_id':'s','leakage_group_id':'risk','physical_event_id':math.nan,
           'capture_epoch_s':i*60,'timing_hold':False,'label':label}
          for i,label in enumerate(['no_visible_smoke','uncertain','smoke_present','no_visible_smoke'])]
    reviews={r['image_key']:{'confidence':'low' if r['label']=='uncertain' else 'high',
                            'full_context_verified':True,'label':r['label']} for r in rows}
    result=human_onsets(rows,reviews,{'2'})[0]
    assert result['interval_seconds']==120 and result['physical_event_id'] is None
    assert result['endpoint_AI_disagreement'] and not result['delay_benchmark_eligible']
    assert result['smoke_to_absence_reversals']==1 and result['uncertain_frames']==1
    rows[0]['timing_hold']=True
    assert human_onsets(rows,reviews,set())[0]['status']=='timing_hold'


def test_blinded_followup_assets_support_context_and_variable_counts():
    from firesight.data.offline_review import ASSETS
    app=(ASSETS/'app.js').read_text();html=(ASSETS/'index.html').read_text()
    assert 'p.items.length.toLocaleString()' in app
    assert 'fullContext' in html and 'current.context_path' in app


def test_explicitly_ineligible_person_cannot_supply_second_vote():
    d,p,i=fixture();first=validate_progress(d,p,i,'reviewer_A')['id:frame.jpg']
    second={**first,'reviewer_id':'repeat_identity'}
    registry={**REGISTRY,'repeat_identity':{'kind':'human','independence_eligible':False}}
    assert not adjudicate([first,second],registry)['independent_verified']


def test_followup_package_hides_decisions_and_keeps_context(tmp_path):
    from PIL import Image
    from firesight.data.blinded_followup import build_followup
    from firesight.data.human_review_import import save
    from firesight.data.offline_review import sha256, REVIEW_FIELDS
    source=tmp_path/'source';source.mkdir();items=[]
    for n in range(3):
        relative=f'images/positive/sequence/{n}_literal%%2B.jpg'
        image=source/relative;image.parent.mkdir(parents=True,exist_ok=True)
        Image.new('RGB',(32,24),(20+n,40,60)).save(image)
        row={'image_key':f'key-{n}','member_sha256':sha256(image),'sequence_id':'sequence',
             'capture_epoch_s':str(1000+n*60),'camera_id':'cam',**{k:'' for k in REVIEW_FIELDS}}
        items.append({'kind':'positive','group':'sequence','path':relative,'row':row,'width':32,'height':24,'bytes':image.stat().st_size})
    package={'items':items,'headers':{'positive':list(items[0]['row']),'negative':list(items[0]['row'])}}
    save(source/'assignment_manifest.json',package)
    root=tmp_path/'analysis'
    save(root/'restricted/disagreements.json',[{'image_key':'key-0','human_A_label':'smoke_present','AI_B_label':'no_visible_smoke'}])
    save(root/'restricted/consistency_sample.json',{'items':[{'image_key':'key-1','stratum':['hidden']}]})
    receipt=build_followup(root,source,tmp_path/'blind')
    assert receipt['assigned_frames']==2 and receipt['context_native_frames']==3
    output=load_json(tmp_path/'blind/assignment_manifest.json')
    assert len(output['items'])==2 and all(not x['row']['label'] for x in output['items'])
    assert output['reviewer_id']=='reviewer_A' and receipt['independent_human_count_added']==0
    assert (tmp_path/'blind'/items[2]['path']).read_bytes()==(source/items[2]['path']).read_bytes()
    assert '%%2B' in output['items'][0]['path']
    assert '%25%252B' in (tmp_path/'blind/context/group-01.html').read_text()
    for file in (tmp_path/'blind').rglob('*'):
        if file.suffix in {'.json','.js','.txt','.html','.csv'}:
            text=file.read_text()
            assert 'human_A_label' not in text and 'AI_B_label' not in text and 'stratum' not in text
    with pytest.raises(FileExistsError):build_followup(root,source,tmp_path/'blind')
