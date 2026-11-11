"""Serial, bounded archive staging and independently verified transfers.

Acquisition state is separate from scientific eligibility.
"""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path, PurePosixPath
import gzip
import io
import json
import os
import re
import socket
import tarfile
import time
from urllib.parse import urlsplit
from uuid import uuid4

import requests
from PIL import Image

from .archive_probe import check_range, safe_members
from .figlib import BudgetExceeded, official_url, parse_image

CHUNK = 1024 * 1024


def now():
    return datetime.now(timezone.utc).isoformat()


def file_hash(path, limit=None):
    digest = sha256()
    with Path(path).open('rb') as stream:
        remaining = limit
        while remaining is None or remaining:
            chunk = stream.read(CHUNK if remaining is None else min(CHUNK, remaining))
            if not chunk:
                if remaining:
                    raise ValueError('File shorter than checkpoint')
                break
            digest.update(chunk)
            if remaining is not None:
                remaining -= len(chunk)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def save_json(path, value, exclusive=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(value, indent=2, sort_keys=True) + '\n'
    if exclusive:
        with path.open('x') as stream:
            stream.write(body)
        return
    temporary = path.with_name(path.name + '.' + uuid4().hex + '.tmp')
    with temporary.open('x') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


@contextmanager
def catalog_lock(path):
    """Fail closed on stale/concurrent locks; never guess another process is dead."""
    path = Path(path).with_suffix('.lock')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as stream:
        json.dump({'pid': os.getpid(), 'host': socket.gethostname(), 'started': now()}, stream)
    try:
        yield
    finally:
        path.unlink()  # Only the metadata lock acquired by this invocation.


def filename(value):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+\.tgz', value):
        raise ValueError('Unsafe archive filename')
    return value


def batch_id(value):
    if not re.fullmatch(r'batch-[0-9]{4,}', value):
        raise ValueError('Invalid batch ID')
    return value


def child(root, relative):
    root = Path(root)
    relative = PurePosixPath(relative)
    if relative.is_absolute() or '..' in relative.parts or '\\' in str(relative):
        raise ValueError('Unsafe relative destination')
    path = root.joinpath(*relative.parts)
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Destination escapes root or is a symlink')
    return path


def make_catalog(inventory, eligibility, sources):
    decisions = {r['sequence_id']: r for r in eligibility['sequences']}
    if len(decisions) != len(eligibility['sequences']):
        raise ValueError('Duplicate eligibility IDs')
    objects = {}
    for sequence in inventory['sequences']:
        sid = sequence['sequence_id']
        decision = decisions[sid]
        if len(sequence['archives']) != 1:
            raise ValueError('Expected exactly one frozen archive per sequence')
        source = sequence['archives'][0]
        url = official_url(source['url'])
        name = filename(Path(urlsplit(url).path).name)
        if not urlsplit(url).path.startswith('/HPWREN-FIgLib-Data/Tar/'):
            raise ValueError('Not a sequence archive')
        identity = {'url': url, 'bytes': source['compressed_bytes'], 'etag': source['etag']}
        if (source['head_status'] != 200 or not isinstance(identity['bytes'], int)
                or identity['bytes'] <= 0 or not identity['etag'] or identity['etag'].startswith('W/')):
            raise ValueError('Frozen source lacks usable identity')
        key = sha256(url.encode()).hexdigest()[:24]
        if key in objects:
            record = objects[key]
            if record['identity'] != identity:
                raise ValueError('Conflicting identities for the same source URL')
            record['sequence_ids'].append(sid)
            record['eligibility'][sid] = decision
            continue
        count = (sequence.get('inspection') or {}).get('jpeg_count')
        reason = ('empty_placeholder' if count == 0 else
                  'existing_alias_hold_not_whole_archive_identity_proof'
                  if decision['current_recommendation'] == 'duplicate_misassigned_sequence_hold' else None)
        objects[key] = {
            'object_id': key, 'filename': name, 'identity': identity,
            'source_last_modified': source.get('last_modified'), 'sequence_ids': [sid],
            'eligibility': {sid: decision}, 'status': 'quarantined' if reason == 'empty_placeholder' else 'pending',
            'phase': 'empty_placeholder' if reason == 'empty_placeholder' else 'not_staged',
            'scientific_quarantine': reason if reason and reason != 'empty_placeholder' else None,
            'errors': [],
            'expected_jpegs': count,
            'expected_filename_sha256': (sequence.get('inspection') or {}).get('annotated_filename_list_sha256'),
            'expected_epochs_sha256': (sequence.get('inspection') or {}).get('capture_epoch_sequence_sha256'),
            'listing_html_sha256': sequence.get('listing_html_sha256'),
            'checkpoint_bytes': 0, 'checkpoint_sha256': sha256(b'').hexdigest(),
        }
    if set(decisions) != {r['sequence_id'] for r in inventory['sequences']}:
        raise ValueError('Inventory and eligibility ID sets differ')
    return {'schema_version': 1, 'created_utc': now(), 'sources': sources,
            'objects': objects, 'batches': {}, 'labels_assigned': False}


def summary(catalog):
    records = list(catalog['objects'].values())
    return {'physical_source_urls': len(records),
            'preservation_scope_archives': sum(r['phase'] != 'empty_placeholder' for r in records),
            'scientific_quarantine_archives': sum(bool(r.get('scientific_quarantine')) for r in records),
            'sequence_candidates': sum(len(r['sequence_ids']) for r in records),
            'status_counts': dict(Counter(r['status'] for r in records)),
            'phase_counts': dict(Counter(r['phase'] for r in records)),
            'all_candidate_bytes': sum(r['identity']['bytes'] for r in records),
            'preservation_scope_bytes': sum(r['identity']['bytes'] for r in records if r['phase'] != 'empty_placeholder'),
            'batches': {key: value['phase'] for key, value in catalog['batches'].items()}}


def initialize(path, inventory_path, eligibility_path):
    sources = {'inventory_sha256': file_hash(inventory_path), 'eligibility_sha256': file_hash(eligibility_path)}
    proposed = make_catalog(read_json(inventory_path), read_json(eligibility_path), sources)
    with catalog_lock(path):
        if Path(path).exists():
            existing = read_json(path)
            if existing['sources'] != sources:
                raise ValueError('Frozen inputs changed; refusing to replace acquisition state')
            if migrate_policy(existing):
                save_json(path, existing)
            return existing
        proposed['verification_policy_version'] = 2
        save_json(path, proposed, exclusive=True)
    return proposed



def migrate_policy(catalog):
    """Preserve evidence/eligibility; revoke legacy cleanup authority exactly once."""
    if catalog.get('verification_policy_version', 1) >= 2:
        return False
    for record in catalog['objects'].values():
        if record['phase'] == 'existing_alias_hold_not_whole_archive_identity_proof':
            record['scientific_quarantine'] = record['phase']
            record.update(status='pending', phase='not_staged')
    for batch in catalog['batches'].values():
        batch['legacy_cleanup_eligible'] = batch.get('staging_cleanup_eligible', False)
        batch['staging_cleanup_eligible'] = False
    catalog['verification_policy_version'] = 2
    catalog.setdefault('policy_history', []).append({
        'utc': now(), 'policy': 2,
        'reason': 'Include unresolved raw evidence; receipts alone never authorize cleanup'})
    return True

def validate_tgz(path, record, max_expanded_bytes=1_000_000_000, decode_jpegs=False):
    """Bounded streaming CRC/tar/member checks, with no image extraction."""
    expanded = 0
    with gzip.open(path, 'rb') as stream:
        while True:
            chunk = stream.read(min(CHUNK, max_expanded_bytes + 1 - expanded))
            if not chunk:
                break
            expanded += len(chunk)
            if expanded > max_expanded_bytes:
                raise ValueError('Expanded archive exceeds configured limit')
    names = []
    with tarfile.open(path, 'r|gz') as archive:
        members = safe_members(archive, max_expanded_bytes)
        for member in members:
            if member.isfile() and member.name.lower().endswith(('.jpg', '.jpeg')):
                names.append(PurePosixPath(member.name).name)
    if 'raw_member_preservation' in record:
        from .figlib_bernardo_preservation import validate_preservation
        return validate_preservation(path, record, members, expanded, decode_jpegs=decode_jpegs)
    if len(names) != len(set(names)):
        raise ValueError('Duplicate JPEG basenames')
    if record['expected_jpegs'] is not None and len(names) != record['expected_jpegs']:
        raise ValueError('JPEG count differs from frozen listing')
    frames = []
    annotated = []
    for name in names:
        try:
            row = parse_image(name)
            annotated.append(row)
            frames.append(row)
        except ValueError:
            match = re.fullmatch(r'(\d{10})\.jpe?g', name, re.I)
            if not match:
                raise ValueError('Unexpected JPEG filename')
            frames.append({'filename': name, 'capture_epoch_s': int(match[1])})
    frames.sort(key=lambda r: (r['capture_epoch_s'], r['filename']))
    annotated.sort(key=lambda r: (r['capture_epoch_s'], r['filename']))
    names_hash = sha256('\n'.join(r['filename'] for r in annotated).encode()).hexdigest()
    epochs_hash = sha256('\n'.join(str(r['capture_epoch_s']) for r in frames).encode()).hexdigest()
    if record.get('expected_filename_sha256') and names_hash != record['expected_filename_sha256']:
        raise ValueError('JPEG filename digest differs from frozen listing')
    if record.get('expected_epochs_sha256') and epochs_hash != record['expected_epochs_sha256']:
        raise ValueError('Capture epoch digest differs from frozen listing')
    decoded = []
    if decode_jpegs:
        with tarfile.open(path, 'r|gz') as archive:
            for member in archive:
                if not member.isfile() or not member.name.lower().endswith(('.jpg', '.jpeg')):
                    continue
                if member.size > 20_000_000:
                    raise ValueError('JPEG exceeds bounded decoding size')
                with archive.extractfile(member) as source:
                    body = source.read(20_000_001)
                if len(body) != member.size:
                    raise ValueError('Incomplete JPEG member')
                try:
                    with Image.open(io.BytesIO(body)) as image:
                        if image.format != 'JPEG' or image.width * image.height > 50_000_000:
                            raise ValueError('Unsupported image type or excessive pixel count')
                        image.verify()
                    with Image.open(io.BytesIO(body)) as image:
                        image.load()
                        decoded.append({'filename': PurePosixPath(member.name).name,
                                        'width': image.width, 'height': image.height, 'mode': image.mode,
                                        'bytes': len(body), 'sha256': sha256(body).hexdigest()})
                except (OSError, ValueError, Image.DecompressionBombError) as error:
                    raise ValueError('JPEG decoding failed: ' + member.name + ': ' + str(error)) from error
        if len(decoded) != len(names):
            raise ValueError('Not all JPEGs were decoded')
    return {'gzip_crc_eof': True, 'safe_tar_members': True, 'member_count': len(members),
            'jpeg_count': len(names), 'expanded_tar_bytes': expanded,
            'annotated_filename_sha256': names_hash, 'capture_epochs_sha256': epochs_hash,
            'jpeg_decoding_performed': decode_jpegs, 'decoded_jpegs': decoded}


class SourceChanged(ValueError):
    pass


class IntegrityFailure(ValueError):
    pass


def checked_integrity(path, record, maximum):
    try:
        return validate_tgz(path, record, maximum)
    except (ValueError, OSError, EOFError, tarfile.TarError) as error:
        raise IntegrityFailure(str(error)) from error


class RateLimit:
    def __init__(self, interval):
        if interval < 1:
            raise ValueError('Requests must be at least one second apart')
        self.interval = interval
        self.last = None

    def wait(self):
        if self.last is not None:
            time.sleep(max(0, self.interval - (time.monotonic() - self.last)))
        self.last = time.monotonic()


def download(record, batch, catalog, catalog_path, staging, settings, session, rate):
    """Persistent conservative reservations bound retries, including abrupt kills."""
    destination = child(staging, batch['batch_id'] + '/' + record['filename'])
    partial = child(staging, '_partials/' + record['object_id'] + '.tgz.part')
    if destination.exists():
        if record.get('sha256') and file_hash(destination) == record['sha256']:
            return
        if partial.exists() and os.path.samefile(partial, destination):
            # Recover an interruption between exclusive promotion and catalog update.
            if destination.stat().st_size != record['identity']['bytes']:
                raise ValueError('Promoted file has incorrect length')
            integrity = checked_integrity(destination, record, settings['max_expanded_bytes'])
            record.update(sha256=file_hash(destination), integrity=integrity,
                          phase='staged_verified', status='pending')
            save_json(catalog_path, catalog)
            return
        raise ValueError('Unverified/conflicting staged file; refusing overwrite')
    partial.parent.mkdir(parents=True, exist_ok=True)
    identity = record['identity']
    length = partial.stat().st_size if partial.exists() else 0
    checkpoint = record['checkpoint_bytes']
    if length < checkpoint or length > identity['bytes']:
        raise ValueError('Partial length conflicts with checkpoint')
    if partial.exists() and file_hash(partial, checkpoint) != record['checkpoint_sha256']:
        raise ValueError('Partial checkpoint checksum mismatch; preserve for review')
    # A crash may leave a tail newer than the last checkpoint. Retain it, never truncate.
    # The pinned strong validator and final gzip/member checks govern promotion.
    if length > checkpoint:
        reservation = record.get('in_flight_range')
        if not reservation or reservation['start'] != checkpoint or length > reservation['end'] + 1:
            raise ValueError('Unowned partial tail; preserve it for review')
        record['recovered_tail_bytes'] = record.get('recovered_tail_bytes', 0) + length - checkpoint
        batch['body_bytes_observed'] += length - checkpoint
        record.pop('in_flight_range', None)
        record['checkpoint_bytes'] = length
        record['checkpoint_sha256'] = file_hash(partial)
        save_json(catalog_path, catalog)
    attempts = settings['attempts']
    for attempt in range(attempts):
        try:
            rate.wait()
            with session.head(identity['url'], timeout=(10, 45), allow_redirects=False) as head:
                head.raise_for_status()
                if (head.status_code != 200 or int(head.headers.get('Content-Length', -1)) != identity['bytes']
                        or head.headers.get('ETag') != identity['etag']):
                    raise SourceChanged('HEAD identity differs from frozen inventory')
                if head.headers.get('Accept-Ranges', '').lower() != 'bytes':
                    raise SourceChanged('Server does not advertise byte ranges')
            while length < identity['bytes']:
                end = min(length + settings['range_bytes'], identity['bytes']) - 1
                reserved = end - length + 1
                if batch['budget_bytes_committed'] + reserved > batch['transfer_budget_bytes']:
                    raise BudgetExceeded('Persistent batch transfer budget exhausted; do not reset it')
                batch['budget_bytes_committed'] += reserved
                record['in_flight_range'] = {'start': length, 'end': end}
                save_json(catalog_path, catalog)
                received = 0
                began = time.monotonic()
                entry = {'start': length, 'end': end, 'complete': False, 'started_utc': now()}
                try:
                    rate.wait()
                    with session.get(identity['url'], headers={'Range': f'bytes={length}-{end}',
                            'If-Range': identity['etag']}, stream=True, timeout=(10, 45), allow_redirects=False) as reply:
                        reply.raise_for_status()
                        check_range(reply, length, end, identity['bytes'], identity['etag'])
                        entry['http_status'] = reply.status_code
                        with partial.open('ab' if length else 'xb') as output:
                            while received < reserved:
                                chunk = reply.raw.read(min(CHUNK, reserved - received))
                                if not chunk:
                                    break
                                output.write(chunk)
                                received += len(chunk)
                            output.flush()
                            os.fsync(output.fileno())
                        if received != reserved:
                            raise OSError('Incomplete HTTP body')
                    entry['complete'] = True
                finally:
                    entry.update(bytes_observed=received, elapsed_s=time.monotonic() - began)
                    record.setdefault('requests', []).append(entry)
                    batch['body_bytes_observed'] += received
                    length = partial.stat().st_size if partial.exists() else 0
                    record['checkpoint_bytes'] = length
                    record['checkpoint_sha256'] = file_hash(partial) if partial.exists() else sha256(b'').hexdigest()
                    record.pop('in_flight_range', None)
                    save_json(catalog_path, catalog)
            validation = checked_integrity(partial, record, settings['max_expanded_bytes'])
            digest = file_hash(partial)
            destination.parent.mkdir(parents=True, exist_ok=True)
            # Exclusive hard-link promotion, retaining the partial name for crash recovery.
            # This task never automatically removes any staged file, including partials.
            os.link(partial, destination)
            record.update(sha256=digest, integrity=validation, phase='staged_verified', status='pending')
            save_json(catalog_path, catalog)
            return
        except (requests.RequestException, OSError) as error:
            record['errors'].append({'utc': now(), 'attempt': attempt + 1, 'type': type(error).__name__, 'message': str(error)})
            save_json(catalog_path, catalog)
            response = getattr(error, 'response', None)
            if response is not None and response.status_code < 500 and response.status_code != 429:
                raise
            if attempt + 1 == attempts:
                raise
            time.sleep(min(settings['backoff_s'] * 2 ** attempt, 30))


def manifest_for(catalog, batch):
    result = {'schema_version': 1, 'batch_id': batch['batch_id'], 'sources': catalog['sources'],
            'destination_layout': '<destination_root>/<batch_id>/<filename>',
            'files': [{k: catalog['objects'][key][k] for k in (
                'object_id', 'filename', 'identity', 'sha256', 'sequence_ids', 'eligibility',
                'expected_jpegs', 'expected_filename_sha256', 'expected_epochs_sha256',
                'listing_html_sha256', 'source_last_modified', 'integrity')}
                      for key in batch['object_ids']], 'labels_assigned': False}
    for row in result['files']:
        quarantine = catalog['objects'][row['object_id']].get('scientific_quarantine')
        if quarantine:
            row['scientific_quarantine'] = quarantine
        revisions = catalog['objects'][row['object_id']].get('source_metadata_revisions')
        if revisions:
            row['source_metadata_revisions'] = revisions
        preservation = catalog['objects'][row['object_id']].get('raw_member_preservation')
        if preservation is not None:
            row['raw_member_preservation'] = preservation
    return result


def stage_batch(catalog_path, staging, settings, sequence=None, bulk=False,
                batch_bytes=None, transfer_budget=None, max_archives=None, sequences=None, owner=None):
    with catalog_lock(catalog_path):
        catalog = read_json(catalog_path)
        if sequences is not None and (not sequences or len(set(sequences)) != len(sequences)):
            raise ValueError('Select unique sequence IDs')
        if bulk and not any(b['phase'] == 'destination_verified' for b in catalog['batches'].values()):
            raise ValueError('Complete the validation Globus cycle before bulk staging')
        if (settings['attempts'] < 1 or settings['range_bytes'] < 1
                or settings['backoff_s'] < 0 or settings['max_expanded_bytes'] < 1
                or settings['request_interval_s'] < 1):
            raise ValueError('Invalid bounded acquisition settings')
        limit = batch_bytes if batch_bytes is not None else (settings['batch_bytes'] if bulk else 200_000_000)
        budget = transfer_budget if transfer_budget is not None else (settings['transfer_budget_bytes'] if bulk else 200_000_000)
        count = max_archives if max_archives is not None else (settings['max_archives'] if bulk else 1)
        if min(limit, budget, count) <= 0 or (not bulk and (limit > 200_000_000 or budget > 200_000_000 or count != 1)):
            raise ValueError('Validation is limited to one archive and 200 MB')
        open_batches = [b for b in catalog['batches'].values() if b['phase'] not in ('destination_verified', 'excluded_only')]
        if open_batches:
            batch = open_batches[0]
            if batch.get('automation_owner') != owner:
                raise ValueError('Open batch belongs to another acquisition run')
            if not bulk and (len(batch['object_ids']) != 1 or batch['expected_bytes'] > 200_000_000
                             or batch['transfer_budget_bytes'] > 200_000_000):
                raise ValueError('Existing bulk batch requires the explicit --bulk option')
            if transfer_budget is not None:
                if transfer_budget < batch['transfer_budget_bytes']:
                    raise ValueError('A persistent budget may only be increased, never reset')
                batch['transfer_budget_bytes'] = transfer_budget
                save_json(catalog_path, catalog)
            if sequence and not any(sequence in catalog['objects'][key]['sequence_ids'] for key in batch['object_ids']):
                raise ValueError('Finish the open batch before selecting another sequence')
            if sequences is not None and set(sequences) != {sid for key in batch['object_ids'] for sid in catalog['objects'][key]['sequence_ids'] if sid in sequences}:
                raise ValueError('Open batch does not match selected sequences')
        else:
            candidates = [r for r in catalog['objects'].values() if r['status'] in ('pending', 'failed')
                          and (sequence is None or sequence in r['sequence_ids'])
                          and (sequences is None or set(sequences).intersection(r['sequence_ids']))]
            candidates.sort(key=lambda r: r['sequence_ids'][0])
            selected = []
            size = 0
            for record in candidates:
                if len(selected) < count and size + record['identity']['bytes'] <= limit:
                    selected.append(record['object_id'])
                    size += record['identity']['bytes']
            if not selected:
                raise ValueError('No pending archive fits selection/limit')
            if sequences is not None and set(sequences) != {sid for key in selected for sid in catalog['objects'][key]['sequence_ids'] if sid in sequences}:
                raise ValueError('Requested sequences do not all fit or are already acquired')
            identifier = f'batch-{len(catalog["batches"]) + 1:04d}'
            if (Path(staging) / identifier).exists():
                raise FileExistsError('Unowned batch directory exists; preserve it for review')
            batch = {'batch_id': identifier, 'object_ids': selected, 'expected_bytes': size,
                     'phase': 'staging', 'transfer_budget_bytes': budget,
                     'budget_bytes_committed': 0, 'body_bytes_observed': 0, 'created_utc': now()}
            if owner is not None:
                batch['automation_owner'] = owner
            catalog['batches'][identifier] = batch
            save_json(catalog_path, catalog)
        folder = Path(staging) / batch['batch_id']
        output = folder / 'transfer_manifest.json'
        if batch['phase'] == 'awaiting_globus':
            if file_hash(output) != batch['manifest_sha256']:
                raise ValueError('Transfer manifest changed')
            for key in batch['object_ids']:
                r = catalog['objects'][key]
                if file_hash(child(folder, r['filename'])) != r['sha256']:
                    raise ValueError('Staged file changed; refusing reuse')
            return batch
        with requests.Session() as session:
            session.headers.update({'Accept-Encoding': 'identity', 'User-Agent': 'FireSight/0.1 serial research acquisition'})
            rate = RateLimit(settings['request_interval_s'])
            for key in batch['object_ids']:
                record = catalog['objects'][key]
                if record['status'] == 'quarantined':
                    raise ValueError('Open batch contains a quarantined archive; manual review required')
                try:
                    download(record, batch, catalog, catalog_path, staging, settings, session, rate)
                except (ValueError, OSError, requests.RequestException) as error:
                    record['status'] = 'failed' if isinstance(error, (BudgetExceeded, OSError, requests.RequestException)) else 'quarantined'
                    record['phase'] = 'staging_failure'
                    record['errors'].append({'utc': now(), 'type': type(error).__name__, 'message': str(error)})
                    save_json(catalog_path, catalog)
                    raise
        manifest = manifest_for(catalog, batch)
        if output.exists():
            if read_json(output) != manifest:
                raise ValueError('Existing transfer manifest conflicts; refusing overwrite')
        else:
            save_json(output, manifest, exclusive=True)
        batch.update(phase='awaiting_globus', manifest_sha256=file_hash(output), manifest_path=str(output))
        save_json(catalog_path, catalog)
        return batch


def verify_object(record, path, max_expanded_bytes, decode_jpegs=False):
    result = {'object_id': record['object_id'], 'filename': record['filename'],
              'identity': record['identity'], 'destination_path': str(path), 'verified_utc': now()}
    try:
        if Path(path).is_symlink() or not Path(path).is_file():
            raise ValueError('Destination is missing, not a regular file, or is a symlink')
        before = Path(path).stat()
        size = before.st_size
        digest = file_hash(path)
        if size != record['identity']['bytes'] or digest != record['sha256']:
            raise ValueError('Destination size/SHA-256 mismatch')
        integrity = validate_tgz(path, record, max_expanded_bytes, decode_jpegs)
        after = Path(path).stat()
        if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
            raise ValueError('Destination changed during verification')
        result.update(status='completed', bytes=size, sha256=digest, integrity=integrity)
    except (ValueError, OSError, EOFError, tarfile.TarError) as error:
        result.update(status='failed', error={'type': type(error).__name__, 'message': str(error)})
    return result


def verify_transfer(manifest_path, expected_manifest_sha256, destination_root, receipt_directory,
                    max_expanded_bytes=1_000_000_000, decode_jpegs=False, request=None):
    if file_hash(manifest_path) != expected_manifest_sha256:
        raise ValueError('Transfer manifest hash differs from trusted Mac hash')
    manifest = read_json(manifest_path)
    identifier = batch_id(manifest['batch_id'])
    if manifest['schema_version'] != 1:
        raise ValueError('Unsupported manifest schema')
    records = manifest['files']
    if len({r['filename'] for r in records}) != len(records) or len({r['object_id'] for r in records}) != len(records):
        raise ValueError('Duplicate transfer entries')
    results = [verify_object(r, child(destination_root, identifier + '/' + filename(r['filename'])),
                             max_expanded_bytes, decode_jpegs) for r in records]
    receipt = {'schema_version': 1, 'kind': 'globus_batch', 'batch_id': identifier,
               'sources': manifest['sources'], 'manifest_sha256': expected_manifest_sha256,
               'manifest_bytes': Path(manifest_path).stat().st_size, 'manifest_path': str(manifest_path),
               'verified_utc': now(), 'files': results,
               'all_verified': bool(results) and all(r['status'] == 'completed' for r in results)}
    if request is not None:
        if (request['batch_id'] != identifier or request['manifest_sha256'] != expected_manifest_sha256
                or not re.fullmatch(r'[a-f0-9]{32}', request['nonce'])):
            raise ValueError('Invalid verification challenge')
        receipt['verification_request'] = json.loads(json.dumps(request))
    path = Path(receipt_directory) / (identifier + '-' + uuid4().hex + '.verification.json')
    save_json(path, receipt, exclusive=True)
    return path, receipt


def verify_existing(catalog_path, sequence, archive_path, expected_sha256, receipt_directory,
                    max_expanded_bytes=1_000_000_000):
    catalog = read_json(catalog_path)
    record = next(r for r in catalog['objects'].values() if sequence in r['sequence_ids'])
    if record['status'] == 'quarantined':
        raise ValueError('Cannot adopt a quarantined source')
    row = {**record, 'sha256': expected_sha256}
    result = verify_object(row, archive_path, max_expanded_bytes)
    receipt = {'schema_version': 1, 'kind': 'existing_archive', 'sources': catalog['sources'],
               'files': [result], 'all_verified': result['status'] == 'completed', 'verified_utc': now()}
    path = Path(receipt_directory) / ('existing-' + record['object_id'] + '-' + uuid4().hex + '.verification.json')
    save_json(path, receipt, exclusive=True)
    return path, receipt



def issue_verification_request(catalog, batch, purpose):
    """Persist this challenge BEFORE contacting the trusted SSH destination verifier."""
    request = {'batch_id': batch['batch_id'], 'manifest_sha256': batch['manifest_sha256'],
               'task_id': batch.get('globus', {}).get('task_id'), 'purpose': purpose,
               'generation': batch.get('verification_generation', 0) + 1,
               'nonce': uuid4().hex, 'issued_utc': now()}
    batch['verification_generation'] = request['generation']
    batch['verification_request'] = request
    batch['staging_cleanup_eligible'] = False
    return request


def apply_verification(catalog, receipt, digest):
    """Validate the whole receipt before updating any state. Caller owns the lock.

    Legacy receipts are ordered by the trusted verifier's timestamp; new automated
    receipts additionally require a current single-use, generation-bound challenge.
    Neither kind grants deletion permission.
    """
    if receipt['sources'] != catalog['sources'] or receipt['schema_version'] != 1:
        raise ValueError('Verification belongs to different frozen inputs')
    batch = None
    if receipt['kind'] == 'globus_batch':
        batch = catalog['batches'][receipt['batch_id']]
        if receipt['manifest_sha256'] != batch['manifest_sha256']:
            raise ValueError('Receipt does not match staged manifest')
        expected = set(batch['object_ids'])
        request = receipt.get('verification_request')
        if batch.get('verification_request') is not None and request != batch['verification_request']:
            raise ValueError('Stale verification challenge / receipt replay')
        if request is not None and request != batch.get('verification_request'):
            raise ValueError('Unissued verification challenge')
    elif receipt['kind'] == 'existing_archive':
        expected = {r['object_id'] for r in receipt['files']}
        if len(expected) != 1:
            raise ValueError('Expected one adopted archive')
    else:
        raise ValueError('Unsupported receipt kind')
    rows = receipt['files']
    if len(rows) != len(expected) or {r['object_id'] for r in rows} != expected:
        raise ValueError('Incomplete or duplicate receipt entries')
    stamp = datetime.fromisoformat(receipt['verified_utc'])
    if stamp.tzinfo is None:
        raise ValueError('Verification timestamp must include timezone')
    unchanged = True
    for row in rows:
        record = catalog['objects'][row['object_id']]
        if row['identity'] != record['identity'] or row['filename'] != record['filename']:
            raise ValueError('Receipt source identity mismatch')
        if row['status'] == 'completed':
            if row['bytes'] != record['identity']['bytes'] or (batch and row['sha256'] != record['sha256']):
                raise ValueError('Receipt checksum/length differs from staged source')
            if not row['integrity']['gzip_crc_eof'] or not row['integrity']['safe_tar_members']:
                raise ValueError('Receipt lacks integrity checks')
            if 'raw_member_preservation' in record:
                from .figlib_bernardo_preservation import receipt_matches_policy
                if not receipt_matches_policy(record, row['integrity']):
                    raise ValueError('Receipt lacks pinned raw-preservation verification')
        elif row['status'] != 'failed':
            raise ValueError('Unsupported verification status')
        watermark = record.get('receipt_watermark')
        old_stamp = (watermark or {}).get('verified_utc') or record.get('verification', {}).get('verified_utc')
        if watermark and watermark['sha256'] == digest:
            if record['status'] != row['status']:
                raise ValueError('Receipt replay conflicts with current acquisition state')
            continue
        unchanged = False
        if old_stamp and stamp <= datetime.fromisoformat(old_stamp):
            raise ValueError('Stale receipt / verification replay refused')
    if unchanged:
        return False  # Idempotent current receipt; never restores cleanup authorization.
    for row in rows:
        record = catalog['objects'][row['object_id']]
        if row['status'] == 'completed':
            record.update(status='completed', phase='destination_verified' if batch else 'existing_delta_verified',
                          sha256=row['sha256'], destination_path=row['destination_path'], verification=row)
        else:
            record.update(status='failed', phase='destination_verification_failed')
            record['errors'].append({'utc': now(), 'destination_verification': row.get('error')})
        record['receipt_watermark'] = {'sha256': digest, 'verified_utc': receipt['verified_utc']}
    if batch:
        complete = all(row['status'] == 'completed' for row in rows)
        if receipt['all_verified'] != complete:
            raise ValueError('Receipt aggregate status inconsistent')
        batch.update(phase='destination_verified' if complete else 'awaiting_globus',
                     staging_cleanup_eligible=False, verification_receipt_sha256=digest)
        batch.setdefault('verification_history', []).append({
            'sha256': digest, 'verified_utc': receipt['verified_utc'], 'all_verified': complete,
            'request': receipt.get('verification_request')})
    return True


def record_verification(catalog_path, receipt_path):
    with catalog_lock(catalog_path):
        catalog = read_json(catalog_path)
        if apply_verification(catalog, read_json(receipt_path), file_hash(receipt_path)):
            save_json(catalog_path, catalog)
        return summary(catalog)
