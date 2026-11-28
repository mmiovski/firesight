"""Behavioral checks for bounded acquisition and conservative incident evidence."""
from copy import deepcopy
from datetime import datetime,timezone
from hashlib import sha256
import io
import json

import pytest
import requests
from firesight.data.feasibility import PACIFIC
from firesight.data.figlib import BudgetExceeded
from firesight.data.incident_resolution import (
    NIFC_LAYER,FRAP_LAYER,ResearchClient,arcgis_attributes,date_windows,epoch_ms,
    experimental_usability,frame_overlap,frap_record,nifc_record,parse_publisher_boxes,
    public_research_url,temporal_record_candidates,cluster_guards,validate_boxes_against_dimensions,
    validate_decision,validate_query_pages,load_public_records,
)


@pytest.mark.parametrize('url',[
    'http://www.hpwren.ucsd.edu/news/20180812/',
    'https://user:pass@www.hpwren.ucsd.edu/news/20180812/',
    'https://www.hpwren.ucsd.edu.evil.test/news/20180812/',
    NIFC_LAYER+'/query?token=secret',FRAP_LAYER+'/query?API_KEY=secret',
    'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/fire.tgz',
    'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/example/movie.mp4',
    'https://api.synopticdata.com/v2/stations/metadata',
])
def test_only_public_metadata_and_selected_old_jpegs_allowed(url):
    with pytest.raises(ValueError):public_research_url(url)


def test_public_query_and_encoded_positive_offset_allowed():
    assert public_research_url(NIFC_LAYER+'/query?f=json')==NIFC_LAYER+'/query?f=json'
    url='https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/20160619_FIRE_lp-e-iqeye/1466359453_+00000.jpg'
    assert '%2B00000' in public_research_url(url)


class Response:
    def __init__(self,body,length=None,status=200):
        self.raw=io.BytesIO(body);self.status_code=status
        self.headers={'Content-Length':str(len(body) if length is None else length)}
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def raise_for_status(self):
        if self.status_code>=400:raise requests.HTTPError(str(self.status_code))


def client(tmp_path,monkeypatch,responses,max_bytes=100):
    result=ResearchClient(tmp_path/'ledger.json',max_bytes=max_bytes)
    result.attempts=len(responses)
    iterator=iter(responses)
    monkeypatch.setattr(result.session,'get',lambda *a,**kw:next(iterator))
    monkeypatch.setattr('firesight.data.incident_resolution.time.sleep',lambda *_:None)
    return result


def test_task_budget_persists_and_verified_cache_needs_no_http(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch,[Response(b'123456')],max_bytes=10)
    destination=tmp_path/'body.json';c.fetch(NIFC_LAYER,destination,max_object_bytes=7);c.close()
    c=ResearchClient(tmp_path/'ledger.json',offline=True,max_bytes=10)
    expected=sha256(b'123456').hexdigest()
    assert c.fetch(NIFC_LAYER,destination,expected_sha256=expected)['file_bytes']==6
    assert c.request_count==0
    with pytest.raises(ValueError,match='changed'):c.fetch(NIFC_LAYER,destination,expected_sha256='bad')
    c.offline=False
    with pytest.raises(BudgetExceeded):c.fetch(NIFC_LAYER,tmp_path/'other',max_object_bytes=5)
    assert c.ledger['received_bytes']==6
    c.close()


def test_incomplete_retry_accounts_failed_body_and_removes_parts(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch,[Response(b'ab',length=5),Response(b'complete')])
    path=tmp_path/'complete.json';c.fetch(NIFC_LAYER,path,max_object_bytes=10)
    assert path.read_bytes()==b'complete'
    assert c.ledger['received_bytes']==c.ledger['reserved_bytes']==10
    assert len(c.ledger['requests'])==2
    assert not list(tmp_path.glob('*.part'));c.close()


def test_failed_body_never_becomes_a_cached_source(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch,[Response(b'not found',status=404)])
    with pytest.raises(requests.HTTPError):c.fetch(NIFC_LAYER,tmp_path/'bad',max_object_bytes=10)
    assert not (tmp_path/'bad').exists() and not list(tmp_path.glob('*.part'))
    assert c.ledger['received_bytes']==9;c.close()


def test_declared_oversize_stops_before_body_transfer(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch,[Response(b'body',length=11)])
    with pytest.raises(BudgetExceeded):c.fetch(NIFC_LAYER,tmp_path/'bad',max_object_bytes=10)
    assert c.ledger['received_bytes']==0;c.close()


@pytest.mark.parametrize('payload',[{'error':{'code':400}},{'features':[],'exceededTransferLimit':True},{}, {'features':[{'attributes':{},'geometry':{}}]}])
def test_arcgis_http_200_is_not_sufficient_for_success(payload):
    with pytest.raises(ValueError):arcgis_attributes(payload)


def test_query_pagination_detects_missing_and_truncated_pages():
    def page(offset,count,more):return {'source':'NIFC','year':2025,'batch':0,'offset':offset,'records':count,'exceeded_transfer_limit':more}
    assert validate_query_pages([page(0,2,True),page(2,1,False)])
    for pages in [[page(0,2,True)],[page(0,2,True),page(3,1,False)],[page(0,2,False),page(2,1,False)]]:
        with pytest.raises(ValueError):validate_query_pages(pages)


def test_pinned_source_cannot_be_silently_replaced(tmp_path):
    source=tmp_path/'source.json';source.write_text('{"features":[]}')
    query={'source':'NIFC','offset':0,'records':0,'exceeded_transfer_limit':False,'source_file':source.name,'source_sha256':sha256(source.read_bytes()).hexdigest(),'url':NIFC_LAYER}
    (tmp_path/'public_query_inventory.json').write_text(json.dumps({'complete_pagination':True,'queries':[query]}))
    assert load_public_records(tmp_path)==[]
    source.write_text('{"features":[{}]}')
    with pytest.raises(ValueError,match='changed'):load_public_records(tmp_path)


def test_border11_utc_date_rollover_does_not_shift_source_epoch():
    epoch=datetime(2020,7,28,3,26,26,tzinfo=timezone.utc).timestamp()
    record=nifc_record({'OBJECTID':1,'IncidentName':'BORDER 11','FireDiscoveryDateTime':epoch*1000},'source','hash')
    assert record['discovery_date_pacific']=='20200727'
    assert record['discovery_utc']=='2020-07-28T03:26:26+00:00'
    assert not record['sequence_association_verified']
    assert epoch_ms(None) is None
    with pytest.raises(ValueError):epoch_ms(epoch)


def test_perimeter_calendar_date_is_not_shifted_into_previous_pacific_day():
    epoch=datetime(2019,6,10,tzinfo=timezone.utc).timestamp()
    row=frap_record({'OBJECTID':2,'ALARM_DATE':epoch*1000},'source','hash')
    assert row['alarm_date_utc_rendering']=='20190610'
    assert 'not_an_ignition_timestamp' in row['date_basis']


def test_ongoing_events_and_future_reports_retained_without_assignment():
    anchor=datetime(2025,1,1,0,12,tzinfo=PACIFIC).timestamp()
    records=[{'record_id':'old','name':'ongoing','discovery_epoch_s':anchor-6*86400,'incident_type':'WF'},
             {'record_id':'later','name':'reported later','discovery_epoch_s':anchor+81,'incident_type':'WF'},
             {'record_id':'outside','name':'old','discovery_epoch_s':anchor-8*86400,'incident_type':'WF'}]
    matches=temporal_record_candidates([anchor],'20250101',records)
    assert [r['record_id'] for r in matches]==['later','old']
    assert matches[0]['reported_after_reference']
    assert all('not_camera_assignment' in r['evidence_basis'] for r in matches)
    missing=temporal_record_candidates([],'20250101',records)
    assert all(r['discovery_to_reference_s'] is None and r['reported_after_reference'] is None for r in missing)


def test_local_calendar_windows_handle_dst_and_merge_overlaps():
    windows=date_windows(['20261101','20261102'],before_days=0,after_days=0)
    assert len(windows)==1
    assert windows[0][1].timestamp()-windows[0][0].timestamp()==49*3600


CSV='MinX,MinY,MaxX,MaxY,Filename\n1,2,10,20,../HPWREN-FIgLib/20160619_FIRE_lp-e-iqeye/1466359453_+00000.jpg\n'

def test_publisher_boxes_retain_source_ambiguity_and_no_implicit_negatives():
    rows=parse_publisher_boxes(CSV,'20160619_FIRE_lp-e-iqeye',{'1466359453_+00000.jpg'})
    assert rows[0]['class_name_in_csv'] is None
    assert not rows[0]['negative_labels_implied_for_unlisted_frames']
    assert rows[0]['offset_from_visible_plume_s']==0
    assert validate_boxes_against_dimensions(rows,{'1466359453_+00000.jpg':(1600,1200)})
    with pytest.raises(ValueError):validate_boxes_against_dimensions(rows,{'1466359453_+00000.jpg':(5,10)})


@pytest.mark.parametrize('text,available',[(CSV.replace('1,2,10,20','10,2,1,20'),None),(CSV,set()),(CSV.replace('20160619_FIRE_lp-e-iqeye','other'),None),(CSV.replace('MinX','xmin'),None)])
def test_malformed_or_wrong_sequence_boxes_rejected(text,available):
    with pytest.raises(ValueError):parse_publisher_boxes(text,'20160619_FIRE_lp-e-iqeye',available)


def test_overlap_is_not_byte_or_event_identity_and_guards_do_not_create_splits():
    assert frame_overlap([{'capture_epoch_s':10},{'capture_epoch_s':11}],[{'capture_epoch_s':11}])==[11]
    a=cluster_guards(['c','a','b'],[('a','b'),('b','c')])
    b=cluster_guards(['b','c','a'],[('c','b'),('b','a')])
    assert a==b and a[0]['sequence_ids']==['a','b','c']
    assert not a[0]['is_verified_incident'] and not a[0]['split_assigned']
    with pytest.raises(ValueError):cluster_guards(['a'],[('a','other')])


def test_incident_status_never_creates_frame_labels_or_latency_truth():
    decision={'status':'probable_wildfire_candidate','record_ids':['known'],'evidence_basis':['publisher_bbox_annotations'],'automatic_frame_labels_permitted':False}
    frozen=deepcopy(decision)
    assert validate_decision(decision,{'known'}) and decision==frozen
    for status in ['probable_wildfire_candidate','confirmed_wildfire_association','confirmed_non_target_incident']:
        use=experimental_usability(status,timing_hold=True)
        assert not use['automatic_supervised_smoke_labels'] and not use['onset_latency_ground_truth']
        assert not use['independent_incident_benchmark']
    assert not experimental_usability('probable_wildfire_candidate',sequence_hold=True)['provisional_wildfire_candidate_pool']
    for override in [{'record_ids':['unknown']},{'automatic_frame_labels_permitted':True},{'evidence_basis':['temporal_record']},{'status':'confirmed_wildfire_association'}]:
        with pytest.raises(ValueError):validate_decision({**decision,**override},{'known'})


def test_socket_failure_keeps_conservative_budget_reservation(tmp_path,monkeypatch):
    from urllib3.exceptions import ProtocolError
    class BrokenBody:
        def read(self,*args):raise ProtocolError('connection lost during body read')
    response=Response(b'abc');response.raw=BrokenBody()
    c=client(tmp_path,monkeypatch,[response],max_bytes=10)
    with pytest.raises(ProtocolError):c.fetch(NIFC_LAYER,tmp_path/'bad',max_object_bytes=7)
    assert c.ledger['received_bytes']==0 and c.ledger['reserved_bytes']==7
    assert c.ledger['requests'][0]['unobserved_transport_bytes_reserved']==7
    with pytest.raises(BudgetExceeded):c.fetch(NIFC_LAYER,tmp_path/'other',max_object_bytes=5)
    assert not list(tmp_path.glob('*.part'));c.close()
