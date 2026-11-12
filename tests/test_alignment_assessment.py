from datetime import datetime,timezone
import pytest
from firesight.data.alignment_assessment import last_completed_hour,hourly_context,context_coverage,current_coordinate_proxy,leakage_components,nlcd_year


def epoch(value):return int(datetime.fromisoformat(value).timestamp())


def test_no_future_weather_at_end_of_hour():
    t=epoch('2026-08-15T17:59:59+00:00');assert last_completed_hour(t)==epoch('2026-08-15T17:00:00+00:00')
    times=hourly_context(t);assert len(times)==24 and max(times)<=t and times[-1]-times[0]==23*3600


def test_accumulation_endpoint_at_exact_hour():
    t=epoch('2026-08-15T18:00:00+00:00');assert last_completed_hour(t)==t


def test_dst_repeated_wall_time_remains_distinct():
    a=epoch('2026-11-01T01:30:00-07:00');b=epoch('2026-11-01T01:30:00-08:00')
    assert last_completed_hour(b)-last_completed_hour(a)==3600


def test_missing_late_weather_not_silently_asof_filled():
    t=epoch('2026-11-05T08:30:00+00:00');end=epoch('2026-11-04T23:00:00+00:00')
    x=context_coverage(t,epoch('2016-01-01T00:00:00+00:00'),end)
    assert not x['covered'] and len(x['missing_hour_endpoints'])==9


def test_context_beginning_missing_is_explicit():
    x=context_coverage(3600,0,7200,hours=3);assert not x['covered'] and x['missing_hour_endpoints']==[-3600]


@pytest.mark.parametrize('t',[float('nan'),float('inf'),-1,None])
def test_invalid_epoch(t):
    with pytest.raises(ValueError):last_completed_hour(t)


def test_current_coordinate_not_promoted_to_historical_truth():
    row={'current_exact_match':True,'latitude':33.37862,'longitude':-116.6223,'era5_grid_latitude':33.4,'era5_grid_longitude':-116.6,'site_id':'sojr','historical_coordinates_verified':False}
    x=current_coordinate_proxy(row);assert x['available'] and not x['historical_verified'] and 0<x['current_site_to_grid_km']<10
    assert not current_coordinate_proxy(None)['available']


def test_prior_guards_and_duplicate_edges_are_transitive():
    c=leakage_components(['a','b','c','d'],[{'sequence_ids':['a','b']}],[{'images':[{'sequence_id':'b'},{'sequence_id':'c'}]}])
    assert [r['sequence_ids'] for r in c['components']]==[['a','b','c'],['d']]
    assert all(not r['split_assigned'] and not r['independent_fire_verified'] for r in c['components'])


def test_same_year_land_cover_not_selected():
    assert nlcd_year(epoch('2026-01-01T00:00:00+00:00'))==2025


def test_camera_epoch_risk_is_not_presented_as_exact_content_proof():
    group={'basis':'camera_epoch','images':[{'sequence_id':'a'},{'sequence_id':'b'}]}
    result=leakage_components(['a','b'],[],[group,group])
    assert len(result['new_evidence_edges'])==1
    edge=result['new_evidence_edges'][0]
    assert edge['evidence_basis']=='camera_epoch' and 'not_incident_identity' in edge['reason']
    assert 'exact' not in edge['reason']
