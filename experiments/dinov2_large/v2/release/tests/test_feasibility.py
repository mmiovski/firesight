from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import io
import json

import pytest

from firesight.data.feasibility import (
    PACIFIC, camera_inventory, classify_name, continuity, parse_pilot_listing,
    pilot_urls, refine_eligibility,
)
from firesight.data.figlib import BudgetExceeded
from firesight.data.hpwren_pilot import PilotClient, public_archive_url


@pytest.mark.parametrize('name,expected', [
    ('FIRE', 'uncertain'), ('Wildland-Drills','drill'),
    ('PrescribedFire','prescribed_or_vegetation_management'),
    ('VEGMGMT','prescribed_or_vegetation_management'),
    ('AppleFire-backfire-operation','suppression_operation'),
    ('EggStructureFire','structure_fire'), ('HOUSE','structure_fire'),
    ('Fallbrook_RV','other_non_wildland'), ('USSBonhommeRichard','other_non_wildland'),
    ('Border11Fire','wildfire_candidate'), ('SaddlebackFire','wildfire_candidate'),
])
def test_screening_keeps_incident_types_separate(name, expected):
    assert classify_name(name) == expected


def test_listing_timezone_and_half_open_selection_metadata():
    epoch = int(datetime(2026,10,15,10,25,36,tzinfo=PACIFIC).timestamp())
    rows = parse_pilot_listing(f'{epoch}.jpg\n', 'lp-s-mobo-c', '20261015', 4)
    assert rows[0]['capture_timestamp_utc'] == '2026-10-15T17:25:36+00:00'
    assert rows[0]['capture_timestamp_pacific'].endswith('-07:00')
    assert rows[0]['smoke_label'] is None and not rows[0]['fire_free_verified']
    assert f'/Q4/{epoch}.jpg' in rows[0]['source_url']


@pytest.mark.parametrize('line', ['../1234567890.jpg','<Error>AccessDenied</Error>','1792085436.jpg?token=secret'])
def test_malformed_listing_rejected(line):
    with pytest.raises(ValueError):
        parse_pilot_listing(line, 'lp-s-mobo-c', '20261015', 4)


def test_pacific_day_and_quaver_checked_including_dst():
    # The repeated Pacific 01:30 on fall-back day has two distinct UTC epochs.
    a = datetime(2026,11,1,1,30,tzinfo=PACIFIC,fold=0)
    b = datetime(2026,11,1,1,30,tzinfo=PACIFIC,fold=1)
    assert int(b.timestamp()-a.timestamp()) == 3600
    assert pilot_urls('hp-n-mobo-c','20261101',1,int(a.timestamp())) != pilot_urls('hp-n-mobo-c','20261101',1,int(b.timestamp()))
    with pytest.raises(ValueError):
        pilot_urls('hp-n-mobo-c','20261101',4,int(a.timestamp()))
    with pytest.raises(ValueError):
        pilot_urls('../../live','20261101',1)


def test_continuity_duplicates_gaps_and_actual_exposure():
    result = continuity([120,0,60,60,240])
    assert result['duplicate_epochs'] == [60]
    assert not result['listing_in_temporal_order']
    assert result['estimated_missing_frames'] == 1
    assert result['observed_endpoint_span_s'] == 240
    assert result['continuous_adjacent_seconds'] == 120
    assert continuity([])['observed_endpoint_span_s'] == 0
    assert continuity([0])['continuous_adjacent_seconds'] == 0


def previous():
    def group(key, name, epoch):
        return {'event_group_id':key,'members':[{'sequence_id':key+'-seq','camera_id':'lp-s-mobo-c',
                'fire_name_token':name,'reference_epochs_s':[epoch], 'listed_jpeg_count':81}]}
    return {'source_index_html_sha256':'test','groups':[group('a','JimFire-0921',10),group('b','JimFire-1101',20),group('c','FIRE',30),group('d','StructureFire',40)],
            'candidate_links':[{'left_event_group_id':'a','right_event_group_id':'b'}]}


def test_refinement_preserves_prior_and_does_not_promote_incident_existence():
    old = previous(); frozen = deepcopy(old)
    decisions = {'policy':{},'incident_records':{'jim':{'incident_existence_verified':True,'incident_type':'wildfire'}},
                 'group_reviews':{'a':{'independent_incident_id_provisional':'jim','incident_record_ids':['jim']},
                                  'b':{'independent_incident_id_provisional':'jim','incident_record_ids':['jim']}}}
    result = refine_eligibility(old,decisions)
    assert old == frozen
    assert [g['members'] for g in result['groups']] == [g['members'] for g in old['groups']]
    assert result['summary']['provisional_named_independent_incidents'] == 1
    assert result['summary']['verified_independent_captured_wildfires'] == 0
    assert not any(g['sequence_incident_assignment_verified'] for g in result['groups'])
    assert result['groups'][2]['eligibility'] == 'hold_uncertain'
    assert result['groups'][3]['eligibility'] == 'exclude_non_target'


def test_refinement_rejects_stale_or_unattributed_decisions():
    for reviews in [{'missing':{}},{'a':{'incident_record_ids':['missing']}},{'a':{'excluded_sequence_ids':['other']}}]:
        with pytest.raises(ValueError):
            refine_eligibility(previous(), {'policy':{},'group_reviews':reviews})


def test_known_distinct_events_do_not_merge_in_linked_scenario():
    old = previous()
    result = refine_eligibility(old, {'policy':{},'known_distinct_groups':['a','b']})
    assert result['summary']['named_candidate_linked_scenario'] == 2


def test_camera_mapping_never_falls_back_to_site_or_similar_ids():
    inv = {'sequences':[{'camera_id':'lp-s-mobo-c','sequence_id':'old','year':2016},
                        {'camera_id':'lp-s-iqeye','sequence_id':'older','year':2015}]}
    catalog = 'var sites = '+json.dumps({'lp':{'lat':32.7,'long':-116.7,'elev':1132,'cams':{'lp-s-mobo-c':{'azimuth':180}}}})+';'
    out = camera_inventory(inv, {'groups':[]}, catalog)
    old, recent = out['cameras']
    assert old['camera_id'] == 'lp-s-iqeye' and old['latitude'] is None
    assert recent['latitude'] == 32.7
    assert not recent['historical_continuous_availability_verified']
    assert out['summary']['verified_historical_camera_mappings'] == 0


@pytest.mark.parametrize('lat,lon', [(float('nan'),10),(91,0),(0,-181),('32',-116),(None,None)])
def test_camera_coordinates_invalid_stay_missing(lat,lon):
    inv = {'sequences':[{'camera_id':'lp-s-mobo-c','sequence_id':'x','year':2016}]}
    catalog = 'var sites = '+json.dumps({'lp':{'lat':lat,'long':lon,'cams':{'lp-s-mobo-c':{}}}})
    result = camera_inventory(inv,{'groups':[]},catalog)['cameras'][0]
    assert result['latitude'] is None and 'missing_or_invalid_site_coordinates' in result['issues']


@pytest.mark.parametrize('url', [
    'https://api.synopticdata.com/v2/stations/metadata?token=x',
    'https://cdn.hpwren.ucsd.edu/latest.jpg',
    'https://cdn.hpwren.ucsd.edu/MTA/lp-s-mobo-c/large/20261015/Q4/1792085436.jpg?x=y',
    'https://cdn.hpwren.ucsd.edu/hpwren-cameras/lp-s-mobo-c/2026/20261015/20261015_hp-n-mobo-c_Q4.txt',
])
def test_public_pilot_rejects_unapproved_urls(url):
    with pytest.raises(ValueError): public_archive_url(url)


def test_recent_data_guard_applies_to_listings_and_images():
    image = pilot_urls('lp-s-mobo-c','20261015',4,1792085436)
    with pytest.raises(ValueError): public_archive_url(image, now=1792085436+100)
    listing = pilot_urls('lp-s-mobo-c','20261015',4)[0]
    with pytest.raises(ValueError): public_archive_url(listing, now=1792085436+86400)
    assert public_archive_url(image, now=1792085436+86401) == image


class Response:
    status_code = 200
    def __init__(self, body, length=None):
        self.raw = io.BytesIO(body)
        self.headers = {'Content-Length':str(len(body) if length is None else length)}
    def __enter__(self): return self
    def __exit__(self,*args): pass


def test_pilot_total_budget_persists_across_runs_and_no_partial_left(tmp_path,monkeypatch):
    ledger = tmp_path/'ledger.json'; target = tmp_path/'image.txt'
    client = PilotClient(ledger,max_bytes=10,attempts=1)
    url = pilot_urls('lp-s-mobo-c','20261015',4)[0]
    monkeypatch.setattr(client,'_request',lambda *args:Response(b'123456'))
    result,status = client.fetch(url,target,7)
    assert result['file_bytes'] == 6 and status == 'downloaded'
    second = PilotClient(ledger,max_bytes=10,attempts=1)
    with pytest.raises(BudgetExceeded): second.fetch(url,tmp_path/'other',5)
    assert second.ledger['actual_body_bytes'] == 6
    assert not list(tmp_path.glob('*.part'))
    client.close();second.close()


def test_incomplete_body_charged_and_cleaned(tmp_path,monkeypatch):
    client = PilotClient(tmp_path/'ledger.json',max_bytes=100,attempts=1)
    monkeypatch.setattr(client,'_request',lambda *args:Response(b'ab',length=5))
    with pytest.raises(OSError): client.fetch(pilot_urls('lp-s-mobo-c','20261015',4)[0],tmp_path/'bad',10)
    assert client.ledger['actual_body_bytes'] == client.ledger['reserved_body_bytes'] == 2
    assert not (tmp_path/'bad').exists() and not (tmp_path/'bad.part').exists()
    client.close()


def test_oversized_declared_response_reads_no_body(tmp_path,monkeypatch):
    client = PilotClient(tmp_path/'ledger.json',max_bytes=100,attempts=1)
    monkeypatch.setattr(client,'_request',lambda *args:Response(b'12345',length=99))
    with pytest.raises(BudgetExceeded): client.fetch(pilot_urls('lp-s-mobo-c','20261015',4)[0],tmp_path/'bad',10)
    assert client.ledger['actual_body_bytes'] == 0
    assert not list(tmp_path.glob('*.part'))
    client.close()


def test_offline_hash_verification_and_no_http(tmp_path):
    file = tmp_path/'cached.txt'; file.write_bytes(b'pinned')
    client = PilotClient(tmp_path/'ledger.json',offline=True)
    url = pilot_urls('lp-s-mobo-c','20261015',4)[0]
    assert client.fetch(url,file,expected_sha256=sha256(b'pinned').hexdigest())[1] == 'reused_verified'
    with pytest.raises(ValueError): client.fetch(url,file,expected_sha256='wrong')
    with pytest.raises(FileNotFoundError): client.fetch(url,tmp_path/'missing')
    assert client.request_count == 0
    client.close()


def test_video_layout_matches_published_frontend_year_date_directories():
    listing, video = pilot_urls('lp-s-mobo-c','20261015',4)
    assert video == 'https://cdn.hpwren.ucsd.edu/hpwren-cameras/lp-s-mobo-c/2026/20261015/Q4.mp4'
    assert public_archive_url(video) == video
    with pytest.raises(ValueError):
        public_archive_url('https://cdn.hpwren.ucsd.edu/hpwren-cameras/lp-s-mobo-c/20261015Q4.mp4')


def test_decisions_cannot_replace_frozen_members_or_invent_status():
    for review in [{'members':[]}, {'eligibility':'verified'}]:
        with pytest.raises(ValueError): refine_eligibility(previous(),{'policy':{},'group_reviews':{'a':review}})


def test_duplicate_catalog_identifier_is_not_arbitrarily_mapped():
    inv = {'sequences':[{'camera_id':'lp-s-mobo-c','sequence_id':'x','year':2016}]}
    sites = {key:{'lat':32,'long':-116,'cams':{'lp-s-mobo-c':{}}} for key in ['one','two']}
    result = camera_inventory(inv,{'groups':[]},'var sites = '+json.dumps(sites))['cameras'][0]
    assert result['latitude'] is None and not result['exact_current_catalog_match']
    assert 'camera_id_occurs_at_multiple_catalog_sites' in result['issues']


def test_corrupt_jpeg_never_published_and_body_charged(tmp_path,monkeypatch):
    client = PilotClient(tmp_path/'ledger.json',max_bytes=100,attempts=1)
    monkeypatch.setattr(client,'_request',lambda *args:Response(b'not a jpeg'))
    with pytest.raises(OSError): client.fetch(pilot_urls('lp-s-mobo-c','20261015',4,1792085436),tmp_path/'bad.jpg',20,jpeg=True)
    assert client.ledger['actual_body_bytes'] == 10
    assert not (tmp_path/'bad.jpg').exists() and not (tmp_path/'bad.jpg.part').exists()
    client.close()
