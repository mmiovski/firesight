"""Versioned human-primary annotation import. AI comparisons never certify labels."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import hashlib
import io
import json
import math
from pathlib import Path

from .label_adjudication import adjudicate, eligibility, onset_bracket, validate_review
from .offline_review import REVIEW_FIELDS, assignments, safe_relative, sha256
from .scaled_adjudication import exposure

POLICY = 'human-A-primary_AI-B-evidence-v1'
SEED = 'firesight-blind-consistency-20261113-v1'
PINNED_CSV = {'positive': '8c6851d67f7ecc0854b1ec4ef7f72d5e37f7685df6d42b0fc76907e8132e7cfc',
              'negative': 'ea0b46e788fae7f1804c8a7032c45d678dfd59171003b6aa5414a611f294d83b'}
REGISTRY = {
    'reviewer_A': {'kind': 'human', 'role': 'primary_single_human', 'identity_basis': 'project owner self-identifies as Reviewer A',
                   'independent_human_count': 1, 'independence_eligible': True},
    'reviewer_B': {'kind': 'assistant', 'role': 'AI_assisted_review_evidence',
                   'classification_basis': 'owner reports likely ChatGPT-generated; conservatively excluded from human verification',
                   'human_identity_verified': False, 'independence_eligible': False, 'include_in_human_IRR': False},
}


def no_duplicate_keys(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate JSON key: ' + key)
        out[key] = value
    return out


def load_json(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=no_duplicate_keys)


def immutable(path, data):
    path = Path(path)
    body = data if isinstance(data, bytes) else data.encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != body:
            raise ValueError('Changed versioned output; preserve and use a new version: ' + str(path))
    else:
        with path.open('xb') as f:
            f.write(body)


def save(path, value):
    immutable(path, json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n')


def csv_bytes(rows, columns):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def validate_progress(document, package, approved_items, reviewer):
    """Require exact complete membership, checksums and explicit typed attestations."""
    if document.get('schema') != 'firesight-offline-review-v1' or document.get('reviewer_id') != reviewer:
        raise ValueError('Wrong progress schema or reviewer')
    if document.get('package_id') != package['package_id'] or package['reviewer_id'] != reviewer:
        raise ValueError('Changed package binding')
    rows = document.get('reviews')
    expected = {x['row']['image_key']: x for x in approved_items}
    if not isinstance(rows, dict) or set(rows) != set(expected):
        raise ValueError('Missing or unexpected assigned review members')
    normalized = {}
    for key, entry in rows.items():
        if not isinstance(entry, dict) or set(entry) != {'member_sha256', 'review'}:
            raise ValueError('Malformed progress member')
        if entry['member_sha256'] != expected[key]['row']['member_sha256']:
            raise ValueError('Changed assigned image checksum')
        value = entry['review']
        if not isinstance(value, dict) or set(value) != REVIEW_FIELDS or any(not isinstance(v, str) for v in value.values()):
            raise ValueError('Incomplete or incorrectly typed review fields')
        if value['reviewer_id'] != reviewer:
            raise ValueError('Reviewer impersonation')
        if value['label'] not in {'smoke_present', 'no_visible_smoke', 'uncertain'} or value['confidence'] not in {'high', 'medium', 'low'}:
            raise ValueError('Invalid review vocabulary')
        if not value['rationale'].strip() or value['confidence'] == 'low' and value['label'] != 'uncertain':
            raise ValueError('Missing evidence or unsupported low-confidence decisive label')
        if any(value[k] not in {'true', 'false'} for k in ['full_context_verified', 'blind_independent_review']):
            raise ValueError('Missing explicit review attestations')
        dt = datetime.fromisoformat(value['reviewed_utc'].replace('Z', '+00:00'))
        if dt.tzinfo is None or dt.utcoffset().total_seconds() != 0:
            raise ValueError('Review timestamp must be explicit UTC')
        item = expected[key]
        cell = {'image_key': key, 'member_sha256': entry['member_sha256'],
                'packet_sha256': package['_manifest_sha256'], 'full_frame': True}
        review = {**value, 'image_key': key, 'member_sha256': entry['member_sha256'],
                  'item_id': key, 'packet_sha256': package['_manifest_sha256'],
                  'full_context_verified': value['full_context_verified'] == 'true',
                  'blind_independent_review': value['blind_independent_review'] == 'true',
                  'reported_blind_independent_review': value['blind_independent_review'] == 'true',
                  'adequate_visibility': value['label'] == 'no_visible_smoke' and value['full_context_verified'] == 'true',
                  'visibility_basis': 'reviewer label plus full-context attestation under original protocol; not independently verified',
                  'reviewer_kind': REGISTRY[reviewer]['kind'], 'kind': item['kind'], 'group': item['group'],
                  'full_resolution_access_provided': True, 'native_review_attestation': 'self-reported; not external observation',
                  'independent_verified': False}
        if reviewer == 'reviewer_B':
            review['blind_independent_review'] = False
            review['human_verification_excluded'] = True
        validate_review(review, {key: cell}, REGISTRY)
        normalized[key] = review
    return normalized


def disagreements(a, b):
    if set(a) != set(b):
        raise ValueError('Different review membership')
    return [{'image_key': key, 'member_sha256': a[key]['member_sha256'], 'kind': a[key]['kind'],
             'group': a[key]['group'], 'human_A_label': a[key]['label'], 'AI_B_label': b[key]['label'],
             'human_A_confidence': a[key]['confidence'], 'AI_B_confidence': b[key]['confidence'],
             'status': 'unresolved_targeted_blind_rereview', 'is_human_interrater_comparison': False}
            for key in sorted(a) if a[key]['label'] != b[key]['label']]


def consistency_sample(a, *, endpoint_keys=(), fraction=.15, seed=SEED):
    """Independent of B: stratify by collection, group, A label and confidence.

    All non-high/uncertain and onset endpoint observations are deliberately
    oversampled; this is a QC sample, not a simple random accuracy estimate.
    """
    if not 0 < fraction <= 1:
        raise ValueError('Invalid sample fraction')
    strata = defaultdict(list)
    for key, r in a.items():
        strata[(r['kind'], r['group'], r['label'], r['confidence'])].append(key)
    selected = defaultdict(set)
    for stratum, keys in sorted(strata.items()):
        risky = stratum[2] == 'uncertain' or stratum[3] != 'high'
        n = len(keys) if risky else min(len(keys), max(2, math.ceil(len(keys) * fraction)))
        ranked = sorted(keys, key=lambda key: hashlib.sha256((seed + '\n' + key).encode()).hexdigest())
        for key in ranked[:n]:
            selected[key].add('all_non_high_or_uncertain' if risky else 'stratified_hash_sample')
    for key in endpoint_keys:
        if key in a:
            selected[key].add('single_human_onset_endpoint')
    return [{'image_key': key, 'stratum': [a[key][c] for c in ['kind', 'group', 'label', 'confidence']],
             'selection_reasons': sorted(reasons)} for key, reasons in sorted(selected.items())]


def human_onsets(rows, reviews, disagreement_keys):
    result = []
    byseq = defaultdict(list)
    for row in rows:
        if row['image_key'] in reviews:
            byseq[row['sequence_id']].append(row)
    for sid, seq in sorted(byseq.items()):
        ordered = sorted(seq, key=lambda r: (r['capture_epoch_s'], r['image_key']))
        strict = [r for r in ordered if reviews[r['image_key']]['confidence'] == 'high' and reviews[r['image_key']]['full_context_verified']]
        b = onset_bracket(strict, timing_hold=any(r['timing_hold'] for r in ordered))
        endpoints = []
        if b['status'] == 'interval_supported':
            for field in ['lower_exclusive_epoch_s', 'upper_inclusive_epoch_s']:
                endpoints += [r['image_key'] for r in strict if r['capture_epoch_s'] == b[field]]
        decisive = [r for r in strict if r['label'] in {'smoke_present', 'no_visible_smoke'}]
        reversals = sum(x['label'] == 'smoke_present' and y['label'] == 'no_visible_smoke' for x, y in zip(decisive, decisive[1:]))
        result.append({'sequence_id': sid, 'leakage_group_id': ordered[0]['leakage_group_id'],
                       'physical_event_id': None if isinstance(ordered[0].get('physical_event_id'), float) and math.isnan(ordered[0]['physical_event_id']) else ordered[0].get('physical_event_id'), **b,
                       'endpoint_image_keys': sorted(set(endpoints)),
                       'endpoint_AI_disagreement': any(k in disagreement_keys for k in endpoints),
                       'smoke_to_absence_reversals': reversals,
                       'uncertain_frames': sum(reviews[r['image_key']]['label'] == 'uncertain' for r in ordered),
                       'medium_confidence_frames': sum(reviews[r['image_key']]['confidence'] == 'medium' for r in ordered),
                       'review_status': 'single_human_provisional_visibility_bracket',
                       'independently_certified': False, 'delay_benchmark_eligible': False,
                       'reference_timestamp_modified': False})
    return result


def build_import(repo, a_path, b_path, out, downloads):
    import pandas as pd
    from .alignment_assessment import context_coverage
    repo, out, downloads = map(Path, (repo, out, downloads))
    forms = repo / 'data/interim/scaled_label_adjudication/v1/human_review'
    prior = repo / 'data/interim/scaled_label_adjudication/v1/assessment/image_labels.parquet'
    dependencies = [prior, repo / 'data/interim/scaled_label_adjudication/v1/assessment/new_negative_labels.parquet',
                    repo / 'data/interim/label_adjudication/v1/assessment/negative_labels.parquet',
                    repo / 'data/interim/auxiliary_task6/v1/weather_jobs.json',
                    repo / 'data/interim/auxiliary_task6/v1/camera_coordinates_and_history.json',
                    repo / 'data/interim/auxiliary_task6/v1/geospatial_manifest.json',
                    repo / 'data/interim/dataset_preparation/v1/coverage_assessment.json']
    packages, all_reviews, inputs, approved = {}, {}, {}, {}
    for letter, source in [('A', Path(a_path)), ('B', Path(b_path))]:
        items, headers = assignments(forms, letter)
        package_path = downloads / f'FireSight_Reviewer_{letter}/assignment_manifest.json'
        package = load_json(package_path)
        hashes = {k: sha256(forms / f'reviewer_{letter}_{k}_blind.csv') for k in headers}
        if hashes != PINNED_CSV:
            raise ValueError('Original approved assignment CSVs changed')
        expected_id = hashlib.sha256(json.dumps({'reviewer': letter, 'csv_sha256': hashes}, sort_keys=True).encode()).hexdigest()
        if package['package_id'] != expected_id or package['original_csv_sha256'] != hashes:
            raise ValueError('Package identity not bound to approved original CSVs')
        if len(package['items']) != len(items) or any(x['row'] != y['row'] or x['path'] != y['path'] for x, y in zip(package['items'], items)):
            raise ValueError('Package manifest differs from original assignments')
        package['_manifest_sha256'] = sha256(package_path)
        packages[letter], approved[letter] = package, items
        all_reviews[letter] = validate_progress(load_json(source), package, items, f'reviewer_{letter}')
        inputs[f'reviewer_{letter}_JSON'] = {'sha256': sha256(source), 'bytes': source.stat().st_size, 'source_path': str(source)}
        inputs[f'reviewer_{letter}_manifest'] = {'sha256': sha256(package_path), 'bytes': package_path.stat().st_size}
        for k in headers:
            inputs[f'reviewer_{letter}_{k}_CSV'] = {'sha256': hashes[k]}
    if [x['row'] for x in approved['A']] != [x['row'] for x in approved['B']]:
        raise ValueError('Reviewer assignment mismatch')
    for p in dependencies:
        inputs[str(p.relative_to(repo))] = {'sha256': sha256(p), 'bytes': p.stat().st_size}
    binding = {'policy': POLICY, 'inputs': inputs, 'human_reviewers': ['reviewer_A'],
               'AI_assisted_reviewers': ['reviewer_B'], 'sampling_seed': SEED}
    save(out / 'binding.json', binding)
    for letter, source in [('A', Path(a_path)), ('B', Path(b_path))]:
        immutable(out / 'source_evidence' / f'reviewer_{letter}_original.json', source.read_bytes())
        manifest_path = downloads / f'FireSight_Reviewer_{letter}/assignment_manifest.json'
        immutable(out / 'source_evidence' / f'reviewer_{letter}_assignment_manifest.json', manifest_path.read_bytes())
        for kind in PINNED_CSV:
            f = forms / f'reviewer_{letter}_{kind}_blind.csv'
            immutable(out / 'source_evidence' / f.name, f.read_bytes())
    save(out / 'reviewers.json', REGISTRY)
    save(out / 'source_evidence/implementation.json', {'module_sha256': sha256(Path(__file__)), 'policy': POLICY})
    # Rehash every actual native JPEG once, not just the supplied JSON hash fields.
    image_checks = []
    for i, item in enumerate(packages['A']['items']):
        path = downloads / 'FireSight_Reviewer_A' / safe_relative(item['path'])
        actual = sha256(path)
        if actual != item['row']['member_sha256']:
            raise ValueError('Actual native image checksum mismatch: ' + item['row']['image_key'])
        image_checks.append({'image_key': item['row']['image_key'], 'member_sha256': actual,
                             'path': item['path'], 'bytes': path.stat().st_size})
    save(out / 'native_image_validation.json', {'checked': len(image_checks), 'all_match': True, 'images': image_checks})
    a, b = all_reviews['A'], all_reviews['B']
    save(out / 'reviews.json', list(a.values()) + list(b.values()))
    diffs = disagreements(a, b)
    save(out / 'restricted/disagreements.json', diffs)
    immutable(out / 'restricted/disagreements.csv', csv_bytes(diffs, list(diffs[0]) if diffs else ['image_key']))
    # Export expected CSV schema directly from unchanged metadata and raw JSON fields.
    for letter in ['A', 'B']:
        raw = load_json(a_path if letter == 'A' else b_path)['reviews']
        for kind, headers in packages[letter]['headers'].items():
            rr = [{**x['row'], **raw[x['row']['image_key']]['review']} for x in approved[letter] if x['kind'] == kind]
            immutable(out / ('human_labels' if letter == 'A' else 'AI_assisted_evidence') / f'reviewer_{letter}_{kind}_completed.csv', csv_bytes(rr, headers))
    diffkeys = {r['image_key'] for r in diffs}
    frame = pd.read_parquet(prior)
    figkeys = set(frame.image_key)
    if any(x['row']['image_key'] not in figkeys for x in approved['A'] if x['kind'] == 'positive'):
        raise ValueError('Human positive assignment absent from prepared catalog')
    rows = []
    for row in frame.to_dict('records'):
        row['scientific_quarantine'] = None if pd.isna(row.get('scientific_quarantine')) else row['scientific_quarantine']
        key = row['image_key']; review = a.get(key)
        if review and row['member_sha256'] != review['member_sha256']:
            raise ValueError('Prepared catalog/native assignment checksum conflict')
        row['prior_AI_label'] = row['label']
        decision = adjudicate([review], REGISTRY) if review else {'label': 'uncertain', 'status': 'human_unreviewed', 'independent_verified': False}
        if row['decode_status'] != 'passed':
            decision = {'label': 'excluded', 'status': 'technical_decode_failure', 'independent_verified': False}
        row.update(decision)
        row.update(primary_reviewer='reviewer_A' if review else None,
                   human_reviewed=bool(review), human_confidence=review['confidence'] if review else None,
                   directly_reviewed=bool(review), label_evidence_type='single_human_native_review' if review else 'human_unreviewed',
                   label_uncertainty_preserved=bool(review and review['label'] == 'uncertain'),
                   independent_verified=False, requires_targeted_rereview=key in diffkeys)
        flags = eligibility(row, decision, publisher_questionable=row['publisher_questionable_hold'])
        pool = bool(row['candidate_review_pool'])
        row.update(flags)
        high = bool(review and review['confidence'] == 'high' and review['full_context_verified'])
        for old, new in [('image_only_review_candidate', 'single_human_training_candidate'),
                         ('temporal_review_candidate', 'single_human_temporal_candidate'),
                         ('environmental_proxy_review_candidate', 'single_human_environmental_proxy_candidate'),
                         ('geospatial_proxy_review_candidate', 'single_human_geospatial_proxy_candidate')]:
            row[old] = bool(row[old] and review and pool)
            row[new] = bool(row[old] and high)
        row['conservative_initial_training_candidate'] = row['single_human_training_candidate'] and key not in diffkeys
        row['final_benchmark_eligible'] = False
        rows.append(row)
    onsets = human_onsets(rows, a, diffkeys)
    sample = consistency_sample(a, endpoint_keys=[k for r in onsets for k in r['endpoint_image_keys']])
    save(out / 'restricted/consistency_sample.json', {'policy': '15% of high-confidence within group/label strata, minimum two; all non-high/uncertain; all onset endpoints',
         'seed': SEED, 'selected_independently_of_B': True, 'items': sample,
         'sampling_interpretation': 'Stratified/enriched quality audit; use stratum-aware denominators, not naive overall error estimates'})
    save(out / 'sequence_onsets.json', onsets)
    frame = pd.DataFrame(rows)
    # Complete negative catalog includes unreviewed members; no interval is auto-certified.
    oldn = pd.read_parquet(dependencies[2]); newn = pd.read_parquet(dependencies[1]); neg = pd.concat([oldn, newn], ignore_index=True)
    meta = {x['row']['image_key']: x for x in approved['A'] if x['kind'] == 'negative'}
    native_meta = {x['row']['image_key']: x for x in packages['A']['items']}
    camera = {r['camera_id']: r for r in load_json(dependencies[4])['cameras']}
    weather = list(load_json(dependencies[3])['records'].values())
    geo = list(load_json(dependencies[5])['records'].values())
    negative = []
    for row in neg.to_dict('records'):
        key = row['image_key']; review = a.get(key)
        label = review['label'] if review else 'uncertain'
        row.update(prior_AI_label=row['label'], label=label, primary_reviewer='reviewer_A' if review else None,
                   human_reviewed=bool(review), directly_reviewed=bool(review), human_confidence=review['confidence'] if review else None,
                   status='single_human_review' if review else 'human_unreviewed',
                   label_evidence_type='single_human_native_review' if review else 'human_unreviewed',
                   adequate_visibility=bool(review and review['adequate_visibility']),
                   independent_verified=False, final_benchmark_eligible=False, fire_free_certified=False, certified_camera_hours=0.)
        if review:
            m = meta[key]['row']
            if row['member_sha256'] != review['member_sha256']:
                raise ValueError('Negative catalog checksum conflict')
            row['camera_id'] = m['camera_id']; row['interval_id'] = m['interval_id']
            row['rgb_pixel_sha256'] = native_meta[key]['decoded_rgb_sha256']
        cam = camera.get(row.get('camera_id'), {})
        loc = bool(cam.get('current_exact_match'))
        lat, lon = cam.get('era5_grid_latitude'), cam.get('era5_grid_longitude')
        matched = [w for w in weather if w['status'] == 'successful' and w['request']['location'] == {'latitude': lat, 'longitude': lon}]
        covered = False
        for w in matched:
            validation = w['validation']
            # Zero missing hours plus explicit full time range from retained validation.
            start, end = validation.get('time_min'), validation.get('time_max')
            if not start or not end:
                dates = w['request']['date'].split('/')
                start = dates[0]+'T00:00:00+00:00'; end = dates[1]+'T23:00:00+00:00'
            start_s = int(datetime.fromisoformat(start.replace('Z', '+00:00')).timestamp())
            end_s = int(datetime.fromisoformat(end.replace('Z', '+00:00')).timestamp())
            covered = covered or validation.get('missing_hours') == 0 and context_coverage(int(row['capture_epoch_s']), start_s, end_s)['covered']
        high = bool(review and review['confidence'] == 'high' and review['full_context_verified'] and label in {'smoke_present', 'no_visible_smoke'} and not row.get('timing_hold', False))
        row.update(single_human_training_candidate=high,
                   conservative_initial_training_candidate=high and key not in diffkeys,
                   single_human_environmental_proxy_candidate=high and loc and covered,
                   single_human_geospatial_proxy_candidate=high and loc and any(g.get('site_id') == cam.get('site_id') and g.get('kind') == 'terrain' for g in geo),
                   historical_geospatial_verified=False, weather_24h_manifest_coverage=covered,
                   source_kind='HPWREN_candidate_interval', scientific_status='single_human_image_label_only' if review else 'human_unreviewed')
        negative.append(row)
    negative_frame = pd.DataFrame(negative)
    intervals = []
    for group, rr in negative_frame[negative_frame.human_reviewed].groupby('interval_id', sort=True):
        intervals.append({'interval_id': group, 'camera_id': rr.camera_id.iloc[0], **exposure(rr.capture_epoch_s.tolist()),
                          'human_reviewed_frames': len(rr), 'reviewers': ['reviewer_A'],
                          'incident_and_visibility_certification_complete': False, 'fire_free_certified': False})
    save(out / 'negative_intervals.json', intervals)
    # Existing rows/guards remain intact in new derived files, never in source versions.
    for name, data in [('image_labels.parquet', frame), ('negative_labels.parquet', negative_frame)]:
        stream = io.BytesIO(); data.to_parquet(stream, index=False); immutable(out / name, stream.getvalue())
    def counts(df):
        reviewed = df[df.human_reviewed]
        return {'source_members': len(df), 'human_reviewed': len(reviewed),
                'labels': dict(Counter(reviewed.label)),
                'distinct_reviewed_pixel_arrays': int(reviewed.rgb_pixel_sha256.nunique()), 'high_confidence': int(reviewed.human_confidence.eq('high').sum()),
                'configuration_counts': {k: int(df[k].sum()) for k in df.columns if k.startswith('single_human_') or k == 'conservative_initial_training_candidate'}}
    eligible = frame[frame.single_human_training_candidate]
    conservative = frame[frame.conservative_initial_training_candidate]
    summary = {'policy': POLICY, 'input_records_A': len(a), 'input_records_B': len(b), 'all_native_hashes_verified': len(image_checks),
               'human_reviewers': 1, 'AI_assisted_reviewers': 1, 'human_interrater_agreement': {'status': 'not_estimable_one_human', 'kappa': None, 'denominator': 0},
               'figlib': counts(frame), 'candidate_negative': counts(negative_frame),
               'disagreements_human_vs_AI': len(diffs), 'disagreement_types': dict(Counter(r['human_A_label']+' -> '+r['AI_B_label'] for r in diffs)),
               'consistency_sample_frames': len(sample), 'consistency_sample_A_labels': dict(Counter(a[r['image_key']]['label'] for r in sample)),
               'followup_union_frames': len(diffkeys | {r['image_key'] for r in sample}),
               'overlap_disagreement_and_consistency': len(diffkeys & {r['image_key'] for r in sample}),
               'positive_sequence_count': int(frame[frame.human_reviewed].sequence_id.nunique()),
               'human_reviewed_leakage_groups': int(frame[frame.human_reviewed].leakage_group_id.nunique()),
               'smoke_bearing_groups_high_confidence': int(eligible[eligible.label.eq('smoke_present')].leakage_group_id.nunique()),
               'conservative_smoke_bearing_groups': int(conservative[conservative.label.eq('smoke_present')].leakage_group_id.nunique()),
               'positive_camera_ids': int(frame[frame.human_reviewed].camera_id.nunique()),
               'negative_camera_ids': int(negative_frame[negative_frame.human_reviewed].camera_id.nunique()),
               'priority_human_unreviewed_members': int((frame.priority_sequence & ~frame.human_reviewed & frame.decode_status.eq('passed')).sum()),
               'physical_event_ids_documented_in_panel': sorted(frame[frame.human_reviewed].physical_event_id.dropna().unique().tolist()),
               'single_human_onset_brackets': sum(x['status'] == 'interval_supported' for x in onsets),
               'onset_bracket_widths_s': dict(Counter(str(x.get('interval_seconds')) for x in onsets if x['status'] == 'interval_supported')),
               'onset_sequences_with_AI_endpoint_disagreement': sum(x['endpoint_AI_disagreement'] for x in onsets),
               'independently_eligible_benchmark_images': 0, 'independently_eligible_delay_events': 0,
               'negative_intervals_reviewed': len(intervals), 'negative_observed_adjacent_camera_hours': sum(x['adjacent_observed_hours'] for x in intervals),
               'certified_fire_free_camera_hours': 0, 'scientific_quarantines_unchanged': sorted(frame.scientific_quarantine.dropna().unique().tolist()),
               'final_multimodal_constructed': False, 'training_performed': False}
    save(out / 'summary.json', summary)
    save(out / 'event_groups.json', frame[['sequence_id', 'leakage_group_id', 'physical_event_id']].drop_duplicates().fillna('').to_dict('records'))
    return summary, approved['A'], sample, diffs
