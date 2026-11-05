"""Small, deterministic feasibility checks; no labels, station joins, or splits."""

from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
import json
import math
import re
import statistics
from zoneinfo import ZoneInfo

from .figlib import utc_iso
from .figlib_inventory import normalize_name

PACIFIC = ZoneInfo('America/Los_Angeles')
CAMERA_RE = re.compile(r'^[A-Za-z0-9]+-(?:[nsew]|tcs\d+)-(?:mobo(?:-[cm])?|iqeye)$')


def pilot_urls(camera, date, quaver, epoch=None):
    """Public URLs derived from HPWREN's published frontend; Q uses Pacific time."""
    if not CAMERA_RE.fullmatch(camera) or not isinstance(quaver, int) or not 1 <= quaver <= 8:
        raise ValueError('Invalid camera or three-hour block')
    datetime.strptime(date, '%Y%m%d')
    base = 'https://cdn.hpwren.ucsd.edu/'
    if epoch is None:
        return (f'{base}hpwren-cameras/{camera}/{date[:4]}/{date}/{date}_{camera}_Q{quaver}.txt',
                f'{base}hpwren-cameras/{camera}/{date[:4]}/{date}/Q{quaver}.mp4')
    local = datetime.fromtimestamp(epoch, PACIFIC)
    if local.strftime('%Y%m%d') != date or local.hour // 3 + 1 != quaver:
        raise ValueError('Epoch does not belong to the Pacific date/block')
    return f'{base}MTA/{camera}/large/{date}/Q{quaver}/{epoch}.jpg'


def parse_pilot_listing(text, camera, date, quaver):
    """Reject malformed/out-of-block filenames rather than invent capture times."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        match = re.fullmatch(r'(\d{10})\.jpg', line)
        if not match:
            raise ValueError(f'Invalid listing entry: {line[:80]}')
        epoch = int(match[1])
        rows.append({'camera_id': camera, 'capture_epoch_s': epoch,
                     'capture_timestamp_utc': utc_iso(epoch),
                     'capture_timestamp_pacific': datetime.fromtimestamp(epoch, PACIFIC).isoformat(),
                     'source_url': pilot_urls(camera, date, quaver, epoch),
                     'smoke_label': None, 'fire_free_verified': False})
    return rows


def continuity(epochs, expected_cadence_s=60, tolerance_s=5):
    """Report unique endpoint span, never extend exposure past observed endpoints."""
    original = list(epochs)
    ordered = sorted(set(original))
    deltas = [b - a for a, b in zip(ordered, ordered[1:])]
    gaps = [{'after_epoch_s': a, 'before_epoch_s': b, 'gap_s': b-a,
             'estimated_missing_frames': max(0, round((b-a)/expected_cadence_s)-1)}
            for a, b in zip(ordered, ordered[1:]) if b-a > expected_cadence_s+tolerance_s]
    return {'frame_count': len(original), 'unique_epoch_count': len(ordered),
            'listing_in_temporal_order': original == sorted(original),
            'duplicate_epochs': [e for e, n in Counter(original).items() if n > 1],
            'median_interval_s': statistics.median(deltas) if deltas else None,
            'interval_histogram_s': dict(sorted(Counter(deltas).items())),
            'gap_flags': gaps,
            'estimated_missing_frames': sum(g['estimated_missing_frames'] for g in gaps),
            'observed_endpoint_span_s': ordered[-1]-ordered[0] if ordered else 0,
            'continuous_adjacent_seconds': sum(d for d in deltas if d <= expected_cadence_s+tolerance_s),
            'cadence_is_assumed_from_documentation': True}


def classify_name(name):
    """A screening category, never externally verified by a filename."""
    normalized = normalize_name(name)
    if 'drill' in normalized:
        return 'drill'
    if 'backfireoperation' in normalized:
        return 'suppression_operation'
    if any(s in normalized for s in ('prescribed', 'vegmgt', 'vegmgmt')):
        return 'prescribed_or_vegetation_management'
    if any(s in normalized for s in ('structure', 'structfire', 'housefire')) or normalized == 'house':
        return 'structure_fire'
    if any(s in normalized for s in ('jeeponfire', 'cardboard', 'ussbonhomme', 'mulch')) or 'rv' in re.findall(r'[a-z0-9]+', (name or '').lower()):
        return 'other_non_wildland'
    from .figlib_inventory import category_from_name
    return 'wildfire_candidate' if category_from_name(name) == 'wildfire_candidate' else 'uncertain'


def refine_eligibility(previous, decisions):
    """Keep frozen groups and camera onset arrays; add explicit review decisions.

    Incident existence/type may be verified while the sequence-to-incident link
    remains inferred. A proposed alias changes scenario counts only.
    """
    overrides = decisions.get('group_reviews', {})
    known_ids = {g['event_group_id'] for g in previous['groups']}
    if set(overrides) - known_ids:
        raise ValueError('Review references an unknown prior group')
    records = decisions.get('incident_records', {})
    groups = []
    for old in previous['groups']:
        group = deepcopy(old)
        categories = sorted({classify_name(m['fire_name_token']) for m in group['members']})
        has_images = any(m['listed_jpeg_count'] for m in group['members'])
        status = ('provisional_include' if categories == ['wildfire_candidate'] else
                  'hold_uncertain' if 'uncertain' in categories else 'exclude_non_target')
        if not has_images:
            status = 'exclude_empty'
        group.update({'screened_incident_types': categories, 'eligibility': status,
                      'eligibility_confidence': 'filename_only', 'incident_record_ids': [],
                      'sequence_incident_assignment_verified': False,
                      'independent_incident_id_provisional': group['event_group_id'],
                      'excluded_sequence_ids': [], 'resolution_notes': []})
        review = deepcopy(overrides.get(group['event_group_id'], {}))
        allowed = {'eligibility', 'eligibility_confidence', 'incident_record_ids',
                   'independent_incident_id_provisional', 'excluded_sequence_ids', 'resolution_notes'}
        if set(review) - allowed:
            raise ValueError('Review may not overwrite frozen identifiers, members or onsets')
        if set(review.get('incident_record_ids', [])) - records.keys():
            raise ValueError('Unknown incident evidence reference')
        if set(review.get('excluded_sequence_ids', [])) - {m['sequence_id'] for m in group['members']}:
            raise ValueError('Excluded sequence is not in this group')
        group.update(review)
        if group['eligibility'] not in {'provisional_include', 'hold_uncertain', 'hold_record_conflict', 'exclude_non_target', 'exclude_empty'}:
            raise ValueError('Unknown eligibility status')
        # Verification of incident existence cannot promote camera correspondence.
        group['sequence_incident_assignment_verified'] = False
        groups.append(group)
    eligible = [g for g in groups if g['eligibility'] == 'provisional_include']
    ids = {g['independent_incident_id_provisional'] for g in eligible}
    checked = {r for g in groups for r in g['incident_record_ids'] if records[r].get('incident_existence_verified')}
    matched = {r for g in eligible for r in g['incident_record_ids'] if records[r].get('incident_existence_verified') and records[r].get('incident_type') == 'wildfire'}
    # Linked scenario counts use the existing review graph; no automatic incident merge.
    eligible_groups = {g['event_group_id'] for g in eligible}
    possible = {g['event_group_id'] for g in groups if g['eligibility'] in ('provisional_include', 'hold_uncertain', 'hold_record_conflict') and any(m['listed_jpeg_count'] for m in g['members'])}
    graph = {g['event_group_id']: set() for g in groups}
    for edge in previous['candidate_links']:
        a, b = edge['left_event_group_id'], edge['right_event_group_id']
        # Garden/Resort remain two known distinct incidents, despite copied imagery.
        if {a, b} == set(decisions.get('known_distinct_groups', [])):
            continue
        graph[a].add(b); graph[b].add(a)
    for a in groups:
        for b in groups:
            if a['event_group_id'] != b['event_group_id'] and a['independent_incident_id_provisional'] == b['independent_incident_id_provisional']:
                graph[a['event_group_id']].add(b['event_group_id'])
    def component_count(allowed):
        seen, count = set(), 0
        for root in sorted(allowed):
            if root in seen:
                continue
            count += 1
            stack = [root]
            while stack:
                node = stack.pop()
                if node in seen:
                    continue
                seen.add(node); stack.extend(graph[node].intersection(allowed) - seen)
        return count
    return {'schema_version': 1, 'policy': decisions['policy'], 'incident_records': records,
            'source_index_html_sha256': previous['source_index_html_sha256'],
            'groups': groups, 'candidate_links': deepcopy(previous['candidate_links']),
            'summary': {'preserved_prior_groups': len(groups),
                        'eligibility_counts': dict(Counter(g['eligibility'] for g in groups)),
                        'screened_type_counts': dict(Counter(c for g in groups for c in g['screened_incident_types'])),
                        'provisional_named_eligible_group_count': len(eligible),
                        'provisional_named_independent_incidents': len(ids),
                        'named_candidate_linked_scenario': component_count(eligible_groups),
                        'wildland_or_uncertain_unmerged_scenario': len(possible),
                        'wildland_or_uncertain_linked_scenario': component_count(possible),
                        'authoritative_incident_existence_records_checked': len(checked),
                        'wildfire_records_with_provisional_eligible_sequence_links': len(matched),
                        'verified_independent_captured_wildfires': 0,
                        'interpretation': 'Provisional scenarios, not bounds or verified independent fire counts. No splits.'}}


def camera_inventory(inventory, eligibility, catalog_js, pilot_cameras=()):
    """Exact IDs only. Preserve missing coordinates and raw metadata units."""
    sites = json.JSONDecoder().raw_decode(catalog_js.split('=', 1)[1].lstrip())[0]
    matches = defaultdict(list)
    for site_id, site in sites.items():
        for camera, info in site.get('cams', {}).items():
            matches[camera].append((site_id, site, info))
    eligible_by_cam = defaultdict(set)
    for g in eligibility['groups']:
        if g['eligibility'] == 'provisional_include':
            for m in g['members']:
                if m['sequence_id'] not in g['excluded_sequence_ids'] and m['camera_id']:
                    eligible_by_cam[m['camera_id']].add(g['independent_incident_id_provisional'])
    by_cam = defaultdict(list)
    for row in inventory['sequences']:
        if row['camera_id']:
            by_cam[row['camera_id']].append(row)
    result = []
    for camera in sorted(set(by_cam) | set(pilot_cameras)):
        candidates = matches.get(camera, [])
        site_id, site, info = candidates[0] if len(candidates) == 1 else (None, {}, {})
        lat, lon = site.get('lat'), site.get('long')
        valid = (isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and
                 math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180)
        issues = []
        if not candidates:
            issues.append('no_exact_current_camera_match')
        if len(candidates) > 1:
            issues.append('camera_id_occurs_at_multiple_catalog_sites')
        if not valid:
            issues.append('missing_or_invalid_site_coordinates')
        azimuth = info.get('azimuth')
        if azimuth is None or not isinstance(azimuth, (int, float)) or not 0 <= azimuth <= 360:
            issues.append('missing_or_invalid_azimuth')
        expected_imager = 'color' if camera.endswith('-c') else 'monochrome' if camera.endswith('-m') else None
        if expected_imager and info.get('imager') and info['imager'] != expected_imager:
            issues.append('image_type_suffix_differs_from_catalog')
        issues.append('historical_location_and_viewpoint_not_verified')
        rows = by_cam.get(camera, [])
        result.append({'camera_id': camera, 'exact_current_catalog_match': len(candidates) == 1,
                       'site_id': site_id, 'site_name': site.get('name'),
                       'latitude_raw': lat, 'longitude_raw': lon,
                       'latitude': lat if valid else None, 'longitude': lon if valid else None,
                       'coordinate_basis': 'current_catalog_site_location_not_fire_or_plume',
                       'coordinate_datum': 'not_explicit_in_catalog',
                       'site_elevation_raw': site.get('elev'), 'site_elevation_unit': 'm_frontend_conversion',
                       'camera_azimuth_raw_deg': azimuth, 'horizontal_view_raw_deg': info.get('horizontalView'),
                       'camera_height_agl_raw': info.get('agl'), 'agl_unit': 'not_explicit_in_catalog',
                       'calibration_roll_pitch_yaw_raw': {k: info.get(k) for k in ('roll','pitch','yaw')},
                       'active_flag': info.get('active'), 'imager': info.get('imager'),
                       'catalog_site_sensor_ids': sorted(site.get('sensors', {})),
                       'sequence_ids': [r['sequence_id'] for r in rows],
                       'observed_figlib_years': sorted({r['year'] for r in rows}),
                       'historical_continuous_availability_verified': False,
                       'historical_location_and_viewpoint_verified': False,
                       'relocation_history': None,
                       'eligible_provisional_incident_count': len(eligible_by_cam[camera]),
                       'pilot_selected': camera in pilot_cameras,
                       'review_priority': 'high' if camera in pilot_cameras or len(eligible_by_cam[camera]) >= 2 else 'normal',
                       'source_url': 'https://www.hpwren.ucsd.edu/cameras/sites.js',
                       'source_catalog_sha256': sha256(catalog_js.encode()).hexdigest(),
                       'issues': issues})
    return {'schema_version': 1, 'cameras': result,
            'unparsed_sequence_ids': [r['sequence_id'] for r in inventory['sequences'] if not r['camera_id']],
            'summary': {'camera_ids': len(result), 'exact_current_matches': sum(r['exact_current_catalog_match'] for r in result),
                        'valid_current_site_coordinates': sum(r['latitude'] is not None for r in result),
                        'multiple_provisional_incident_cameras': sum(r['eligible_provisional_incident_count'] >= 2 for r in result),
                        'high_priority_cameras': sum(r['review_priority'] == 'high' for r in result),
                        'verified_historical_camera_mappings': 0}}
