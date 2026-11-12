"""Assess prospective alignment and leakage guards without constructing model inputs."""
from datetime import datetime, timezone
from collections import defaultdict
import math


def last_completed_hour(epoch_s):
    if not isinstance(epoch_s,(int,float)) or not math.isfinite(epoch_s) or epoch_s<0:
        raise ValueError('Expected finite Unix epoch')
    return int(epoch_s)//3600*3600


def hourly_context(epoch_s, hours=24):
    if not isinstance(hours,int) or not 1<=hours<=168:raise ValueError('Context length must be 1..168 hours')
    end=last_completed_hour(epoch_s)
    return [end-3600*i for i in reversed(range(hours))]


def context_coverage(epoch_s, available_start_s, available_end_s, hours=24):
    if available_start_s>available_end_s:raise ValueError('Invalid weather extent')
    times=hourly_context(epoch_s,hours)
    missing=[t for t in times if t<available_start_s or t>available_end_s]
    return {'last_completed_hour_s':times[-1],'context_hours':hours,'missing_hour_endpoints':missing,
            'covered':not missing,'lookahead_seconds':max(times)-epoch_s,
            'policy':'past completed UTC hours; no nearest-time rounding or future interpolation'}


def current_coordinate_proxy(row):
    """Current matching is conditional coverage, never historical certification."""
    if not row or not row.get('current_exact_match'):return {'available':False,'historical_verified':False}
    keys=['latitude','longitude','era5_grid_latitude','era5_grid_longitude','site_id']
    if any(row.get(k) is None for k in keys):raise ValueError('Incomplete current coordinate mapping')
    lat,lon=row['latitude'],row['longitude'];glat,glon=row['era5_grid_latitude'],row['era5_grid_longitude']
    if not(-90<=lat<=90 and -180<=lon<=180):raise ValueError('Invalid coordinates')
    # Haversine is a displacement summary, not an ERA5 error bound or plume location.
    dlat=math.radians(glat-lat);dlon=math.radians(glon-lon)
    a=math.sin(dlat/2)**2+math.cos(math.radians(lat))*math.cos(math.radians(glat))*math.sin(dlon/2)**2
    km=6371.0088*2*math.asin(min(1,math.sqrt(a)))
    return {'available':True,**{k:row[k] for k in keys},'current_site_to_grid_km':km,
            'historical_verified':bool(row.get('historical_coordinates_verified',False)),
            'interpretation':'camera-site weather proxy; neither fire/plume weather nor verified historical coordinates'}


def leakage_components(sequence_ids, prior_components, duplicate_groups):
    """Augment existing guards; equality edges cannot split a prior component."""
    ids=sorted(set(sequence_ids));parent={s:s for s in ids}
    def find(x):
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    edges=[];seen_edges=set()
    for group in prior_components:
        members=[s for s in group['sequence_ids'] if s in parent]
        for s in members[1:]:union(members[0],s)
    for group in duplicate_groups:
        members=sorted({r['sequence_id'] for r in group['images'] if r['sequence_id'] in parent})
        basis=group.get('basis','shared_observation_risk')
        for s in members[1:]:
            union(members[0],s)
            key=(members[0],s,basis)
            if key not in seen_edges:
                edges.append({'left':members[0],'right':s,'evidence_basis':basis,
                              'reason':'conservative_observation_leakage_guard_not_incident_identity'})
                seen_edges.add(key)
    result=defaultdict(list)
    for sid in ids:result[find(sid)].append(sid)
    return {'components':[{'sequence_ids':members,'independent_fire_verified':False,'split_assigned':False} for _,members in sorted(result.items())],
            'new_evidence_edges':edges,'interpretation':'Conservative leakage groups, not a physical-event count; no splits assigned.'}


def nlcd_year(epoch_s):
    """UTC preceding-year coverage probe; final event-anchored selection is deferred."""
    return datetime.fromtimestamp(epoch_s,timezone.utc).year-1
