"""Acquire only the pinned, bounded archived pilot; --offline verifies every file."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import yaml

from firesight.data.feasibility import PACIFIC, continuity, parse_pilot_listing, pilot_urls
from firesight.data.hpwren_pilot import PilotClient
from figlib_feasibility import REPO, locations, save


def run(config_path, decisions_path, offline=False):
    stage, raw = locations(yaml.safe_load(config_path.read_text()))
    prior = stage / 'feasibility/research'
    output = stage / 'resolution'
    decisions = yaml.safe_load(decisions_path.read_text())
    config = decisions['pilot']
    review = decisions.get('pilot_review', {})
    if config['request_interval_s'] < 1:
        raise ValueError('At least one second between requests is required')
    client = PilotClient(output / 'pilot_transfer_ledger.json', max_bytes=config['max_additional_bytes']-config.get('budget_already_used_by_task_probes_bytes', 0),
                         interval_s=config['request_interval_s'], attempts=config['attempts'], offline=offline)
    manifest_path = output / 'negative_pilot_manifest.json'
    old = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    pinned = {row['source_url']: row['validation']['sha256'] for row in old.get('images', [])}
    images, intervals = [], []
    try:
        for camera in config['cameras']:
            for selection in config['intervals']:
                date, quaver = config['date'], selection['quaver']
                url, mp4_url = pilot_urls(camera, date, quaver)
                cache = output / 'listings' / f'{date}_{camera}_Q{quaver}.txt'
                # Reuse successful public listings, without modifying prior artifacts.
                if not cache.exists():
                    sources = [prior / cache.name]
                    if camera == 'om-e-mobo-c':
                        sources.append(output / 'research' / f'om_Q{quaver}.txt')
                    for source in sources:
                        if source.exists() and source.read_text().strip().endswith('.jpg'):
                            cache.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copyfile(source, cache)
                            break
                cached_info, _ = client.fetch(url, cache, max_object_bytes=100_000)
                rows = parse_pilot_listing(cache.read_text(), camera, date, quaver)
                start = selection['start_minute']
                selected = [row for row in rows if start <= datetime.fromtimestamp(row['capture_epoch_s'], PACIFIC).hour*60 + datetime.fromtimestamp(row['capture_epoch_s'], PACIFIC).minute < start+selection['duration_minutes']]
                interval_id = f'{date}_{camera}_Q{quaver}_{start}'
                downloaded = []
                for row in selected:
                    path = raw / 'hpwren_pilot' / camera / date / f"{row['capture_epoch_s']}.jpg"
                    validation, _ = client.fetch(row['source_url'], path, config['max_object_bytes'], pinned.get(row['source_url']), jpeg=True)
                    # Naive EXIF comparison is diagnostic; it does not certify timezone/clock accuracy.
                    exif = validation.get('exif_datetime_original')
                    exif_delta = None
                    if exif:
                        try:
                            exif_delta = (datetime.strptime(exif, '%Y:%m:%d %H:%M:%S') - datetime.fromtimestamp(row['capture_epoch_s'], PACIFIC).astimezone(timezone.utc).replace(tzinfo=None)).total_seconds()
                        except ValueError:
                            pass
                    item = {**row, 'interval_id': interval_id, 'path_relative_to_raw': str(path.relative_to(raw)),
                            'validation': validation, 'exif_minus_filename_assuming_utc_s': exif_delta,
                            'label_status': 'visually_plausible_negative_candidate_not_independently_verified' if review else 'unreviewed_candidate_not_verified_negative',
                            'visual_review_conditions': review.get('interval_conditions', {}).get(interval_id, []),
                            'independent_fire_free_verification': {'verified': False, 'evidence': [review['regional_incident_evidence']] if review.get('regional_incident_evidence') else [], 'reason': 'No complete camera-field-of-view incident/smoke history established'}}
                    images.append(item); downloaded.append(row['capture_epoch_s'])
                intervals.append({'interval_id': interval_id, 'camera_id': camera, 'date_pacific': date,
                                  'quaver_pacific': quaver, 'requested_start_minute_pacific': start,
                                  'requested_duration_minutes': selection['duration_minutes'], 'listing_url': url,
                                  'listing_sha256': cached_info['sha256'], 'listed_block_continuity': continuity(r['capture_epoch_s'] for r in rows),
                                  'downloaded_continuity': continuity(downloaded), 'downloaded_image_count': len(downloaded),
                                  'mp4_head': client.head(mp4_url, output / 'video_headers' / f'{date}_{camera}_Q{quaver}_public_layout.json'),
                                  'fire_free_verified': False, 'negative_eligibility': 'hold_until_field_of_view_smoke_absence_review',
                                  'visual_review_conditions': review.get('interval_conditions', {}).get(interval_id, [])})
                print(f'{interval_id}: {len(downloaded)} decoded images', flush=True)
        hashes = Counter(row['validation']['sha256'] for row in images)
        pixels = Counter(row['validation']['rgb_pixel_sha256'] for row in images)
        manifest = {'schema_version': 1, 'selection_config_sha256': sha256(decisions_path.read_bytes()).hexdigest(),
                    'timestamp_basis': 'Filename Unix epoch UTC, directory date/Q Pacific civil time; not independent clock calibration',
                    'images': images, 'intervals': intervals, 'visual_review': review,
                    'summary': {'image_count': len(images), 'camera_count': len({r['camera_id'] for r in images}),
                                'interval_count': len(intervals), 'stored_jpeg_bytes': sum(r['validation']['file_bytes'] for r in images),
                                'additional_task_download_body_bytes': client.ledger['actual_body_bytes']+config.get('budget_already_used_by_task_probes_bytes', 0),
                                'observed_adjacent_camera_hours': sum(r['downloaded_continuity']['continuous_adjacent_seconds'] for r in intervals)/3600,
                                'verified_fire_free_camera_hours': 0,
                                'duplicate_file_hash_groups': [h for h,n in hashes.items() if n>1],
                                'duplicate_decoded_pixel_hash_groups': [h for h,n in pixels.items() if n>1]}}
        save(manifest_path, manifest)
        save(output / 'pilot_run.json', {'offline': offline, 'http_requests_this_run': client.request_count,
                                        'transferred_body_bytes_this_run': client.transfer_bytes,
                                        'cumulative_pilot_body_bytes': client.ledger['actual_body_bytes'], 'failures': client.failures})
        print(json.dumps(manifest['summary'], indent=2))
    finally:
        client.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=REPO / 'configs/data.yaml')
    parser.add_argument('--decisions', type=Path, default=REPO / 'configs/feasibility.yaml')
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    run(args.config, args.decisions, args.offline)
