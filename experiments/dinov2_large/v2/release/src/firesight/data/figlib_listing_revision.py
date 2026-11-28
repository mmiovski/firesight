"""Evidence-bound, per-object recovery of malformed publisher JPEG hyperlinks.

This never changes the general parser or trusts image counts alone. A changed
publisher body/identity, ambiguous link, or nonmatching archive remains a hold.
"""
from copy import deepcopy
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote
import base64
import json
import re
import tarfile

import requests

from .figlib import inspect_sequence, parse_image
from .figlib_inventory import compact_inspection
from .figlib_acquisition import (
    RateLimit, catalog_lock, child, file_hash, now, read_json, save_json, validate_tgz,
)


class MetadataReconciliationRefused(ValueError):
    """A local metadata comparison refused correction; operational errors are separate."""


def require(condition, message):
    if not condition:
        raise ValueError('Listing reconciliation refused: ' + message)


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__();self.rows = [];self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            require(self.current is None, 'nested anchors')
            self.current = {'href': dict(attrs).get('href', ''), 'text': ''}

    def handle_data(self, value):
        if self.current is not None:
            self.current['text'] += value

    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None:
            self.rows.append(self.current);self.current = None


def compare_listing(record, frozen, current, archive, sequence_url, max_expanded_bytes):
    """Return evidence only after exact name/path/epoch/offset reconciliation."""
    require(frozen == current, 'publisher HTML changed; individual review required')
    require(sha256(frozen).hexdigest() == record['listing_html_sha256'], 'frozen listing hash mismatch')
    require(file_hash(archive) == record['checkpoint_sha256'], 'archive checkpoint hash mismatch')
    require(Path(archive).stat().st_size == record['checkpoint_bytes'] == record['identity']['bytes'],
            'incomplete archive')
    require(len(record['sequence_ids']) == 1, 'ambiguous sequence aliases')
    sid = record['sequence_ids'][0]
    old = compact_inspection(inspect_sequence(frozen.decode('utf-8'), sequence_url))
    require((old['jpeg_count'], old['annotated_filename_list_sha256'], old['capture_epoch_sequence_sha256']) ==
            (record['expected_jpegs'], record['expected_filename_sha256'], record['expected_epochs_sha256']),
            'original parsed evidence does not reproduce')
    parser = Anchors();parser.feed(current.decode('utf-8'))
    require(parser.current is None, 'unterminated anchor')
    anchors = []
    for row in parser.rows:
        href = unquote(row['href']);text = row['text'].strip()
        if text.lower().endswith(('.jpg', '.jpeg')) or re.search(r'\.jpe?g\+?$', href, re.I):
            parse_image(text)
            require(PurePosixPath(text).name == text and '/' not in href and '\\' not in href,
                    'nonlocal or ambiguous JPEG link')
            require(href in (text, text + '+'), 'unexplained href/text disagreement')
            anchors.append({**row, 'text': text, 'malformed': href != text})
    names = [row['text'] for row in anchors]
    require(bool(names) and len(names) == len(set(names)), 'empty or duplicate displayed filenames')
    require(any(row['malformed'] for row in anchors), 'no reviewed malformed-href explanation')
    normalized = ''.join(f'<a href="{name}">{name}</a>' for name in names)
    inspected = inspect_sequence(normalized, sequence_url);summary = compact_inspection(inspected)
    require(summary['jpeg_count'] > old['jpeg_count'], 'not an incomplete original inventory')
    require(summary['reference_epochs_s'] == old['reference_epochs_s'] and len(summary['reference_epochs_s']) == 1,
            'reference timestamp changed or ambiguous')
    corrected = {**record, 'expected_jpegs': summary['jpeg_count'],
                 'expected_filename_sha256': summary['annotated_filename_list_sha256'],
                 'expected_epochs_sha256': summary['capture_epoch_sequence_sha256']}
    integrity = validate_tgz(archive, corrected, max_expanded_bytes)
    parent = PurePosixPath('Data/HPWREN-FIgLib/HPWREN-FIgLib-Data') / sid
    frames = [];embedded = None
    with tarfile.open(archive, 'r:gz') as tar:
        members = [m for m in tar.getmembers() if m.isfile() and m.name.lower().endswith(('.jpg', '.jpeg'))]
        require(all(PurePosixPath(m.name).parent == parent for m in members), 'unexpected JPEG parent path')
        require(sorted(PurePosixPath(m.name).name for m in members) == sorted(names),
                'exact displayed-name/archive membership mismatch')
        try:
            html_member = tar.getmember(str(parent / 'index.html'))
        except KeyError:
            pass
        else:
            require(html_member.isfile() and html_member.size <= 2_000_000, 'invalid embedded listing')
            embedded = tar.extractfile(html_member).read()
            require(embedded == current, 'embedded publisher listing differs')
        by_name = {PurePosixPath(m.name).name: m for m in members}
        by_anchor = {r['text']: r for r in anchors}
        for image in inspected['images']:
            member = by_name[image['filename']];digest = sha256();size = 0
            with tar.extractfile(member) as stream:
                while chunk := stream.read(1_048_576):
                    digest.update(chunk);size += len(chunk)
            require(size == member.size, 'incomplete JPEG member')
            anchor = by_anchor[image['filename']]
            frames.append({**image, 'archive_member_path': member.name, 'archive_member_bytes': size,
                           'archive_member_sha256': digest.hexdigest(), 'publisher_href_raw': anchor['href'],
                           'publisher_displayed_filename': anchor['text'],
                           'publisher_href_malformed': anchor['malformed'],
                           'source_url_basis': 'reviewed display name matched exactly to archive member'})
    return {'explanation': 'Unchanged publisher HTML has JPEG hrefs with a trailing encoded plus after the extension; displayed names match archive members exactly. The original parser omitted malformed hrefs; no observed publisher archive identity change.',
            'original_expected_jpegs': record['expected_jpegs'], 'corrected_expected_jpegs': len(names),
            'malformed_href_count': sum(r['malformed'] for r in anchors),
            'corrected_expectations': {k: corrected[k] for k in (
                'expected_jpegs', 'expected_filename_sha256', 'expected_epochs_sha256', 'listing_html_sha256')},
            'corrected_inspection': summary, 'archive_integrity': integrity,
            'archive_sha256': file_hash(archive), 'embedded_listing_present': embedded is not None,
            'frames': frames, 'scientific_eligibility_changed': False, 'frame_labels_assigned': False,
            'bytewise_publisher_jpeg_comparison_performed': False}


def store_evidence(payload):
    """Immutable, checksum-checked evidence only; no destination datasets touched."""
    root = Path(payload['root']);require(root.is_absolute(), 'relative evidence root')
    require(not root.is_symlink() and root.resolve() == root, 'symlink evidence root')
    files = payload['files']
    require(0 < len(files) <= 12 and sum(len(r['body']) for r in files) <= 48_000_000,
            'excessive evidence payload')
    require(len({r['name'] for r in files}) == len(files), 'duplicate evidence filenames')
    checked = []
    for row in files:
        require(re.fullmatch(r'[A-Za-z0-9_.-]+', row['name']) is not None, 'unsafe evidence filename')
        body = base64.b64decode(row['body'], validate=True)
        require(sha256(body).hexdigest() == row['sha256'], 'evidence transmission hash mismatch')
        path = child(root, row['name'])
        if path.exists():
            require(path.is_file() and file_hash(path) == row['sha256'], 'conflicting immutable evidence')
        checked.append((path, body))
    root.mkdir(parents=True, exist_ok=True)
    for path, body in checked:
        if not path.exists():
            with path.open('xb') as stream:
                stream.write(body);stream.flush()
                import os
                os.fsync(stream.fileno())
    return {'root': str(root), 'files': len(files), 'sha256_verified': True}


def reconcile_failed_listing(config, catalog_path, run_path, *, fetch=None, delta=None):
    """Investigate ONE failed archive, retain evidence, then change only its record.

    Existing production validation remains mandatory after recovery. HTTP archive
    bodies and budgets are not touched here; only HTML and HEAD are requested.
    """
    from .figlib_globus import DeltaSSH
    catalog_path = Path(catalog_path);run_path = Path(run_path)
    # The launcher supplies absolute input paths; paths in the run config stay pinned.
    inventory_path = Path(config['inventory'])
    frozen_root = inventory_path.parent / 'discovery' / 'sequences'
    with catalog_lock(run_path), catalog_lock(catalog_path):
        catalog = read_json(catalog_path);run = read_json(run_path)
        require(file_hash(inventory_path) == catalog['sources']['inventory_sha256'], 'frozen inventory changed')
        failed = [r for r in catalog['objects'].values() if r['status'] == 'quarantined'
                  and r['phase'] == 'staging_failure']
        require(len(failed) == 1, 'expected exactly one unresolved archive')
        record = failed[0];key = record['object_id']
        if not (record.get('errors', [])[-1:] and record['errors'][-1]['type'] == 'IntegrityFailure'
                and record['errors'][-1]['message'] == 'JPEG count differs from frozen listing'):
            raise MetadataReconciliationRefused('failure is not the specific listing-count discrepancy')
        require(not record.get('source_metadata_revisions'), 'already revised archive failed again')
        batches = [b for b in catalog['batches'].values() if key in b['object_ids']]
        require(len(batches) == 1, 'ambiguous batch ownership')
        batch = batches[0]
        require(batch['phase'] == 'staging' and not batch.get('globus') and not batch.get('manifest_sha256')
                and batch.get('automation_owner') == str(run_path.resolve()) and run.get('staging_started'),
                'batch already submitted or ownership/phase mismatch')
        sid = record['sequence_ids'][0]
        require(re.fullmatch(r'[A-Za-z0-9_.-]+', sid) is not None, 'unsafe sequence ID')
        inventory = read_json(inventory_path)
        source = next(r for r in inventory['sequences'] if r['sequence_id'] == sid)
        frozen_path = frozen_root / (sid + '.html');frozen = frozen_path.read_bytes()
        require(file_hash(frozen_path) == record['listing_html_sha256'] == source['listing_html_sha256'],
                'frozen HTML provenance mismatch')
        if fetch is None:
            def fetch(url, method):
                with requests.Session() as session:
                    session.headers.update({'Accept-Encoding': 'identity', 'User-Agent': 'FireSight/0.1 listing reconciliation'})
                    with session.request(method, url, timeout=(10, 45), stream=True, allow_redirects=False) as reply:
                        reply.raise_for_status()
                        require(reply.status_code == 200, 'unexpected publisher response')
                        body = reply.raw.read(2_000_001) if method == 'GET' else b''
                        require(len(body) <= 2_000_000, 'oversized publisher listing')
                        return body, {'url': url, 'method': method, 'status_code': reply.status_code,
                                      'retrieved_utc': now(), 'headers': {k.lower(): v for k, v in reply.headers.items()},
                                      'sha256': sha256(body).hexdigest(), 'bytes': len(body)}
        rate = RateLimit(config['acquisition']['request_interval_s'])
        rate.wait();current, response = fetch(source['sequence_url'], 'GET')
        rate.wait();_, head = fetch(record['identity']['url'], 'HEAD')
        headers = head['headers']
        require(head['status_code'] == 200 and head['url'] == record['identity']['url']
                and headers.get('etag') == record['identity']['etag']
                and headers.get('content-length') == str(record['identity']['bytes'])
                and headers.get('last-modified') == record['source_last_modified'], 'publisher archive identity changed')
        partial = child(config['staging_root'], '_partials/' + key + '.tgz.part')
        try:
            evidence = compare_listing(record, frozen, current, partial, source['sequence_url'],
                                       config['acquisition']['max_expanded_bytes'])
        except ValueError as error:
            raise MetadataReconciliationRefused(str(error)) from error
        parent = catalog_path.parent / 'source_revisions' / sid
        version = 1
        while (parent / f'v{version}').exists():version += 1
        root = parent / f'v{version}';root.mkdir(parents=True, exist_ok=False)
        revision_id = f'{sid}/v{version}'
        frames = evidence.pop('frames')
        evidence.update(schema_version=1, revision_id=revision_id, created_utc=now(),
                        original_record=deepcopy(record), original_inventory_sequence=source,
                        current_listing_response=response, current_archive_head=head)
        for name, body in (('frozen_listing_original.html', frozen), ('publisher_listing.html', current)):
            with (root / name).open('xb') as stream:stream.write(body)
        save_json(root / 'original_catalog.json', catalog, exclusive=True)
        save_json(root / 'original_run.json', run, exclusive=True)
        save_json(root / 'frame_inventory.json', {'sequence_id': sid, 'frames': frames, 'labels_assigned': False}, exclusive=True)
        save_json(root / 'reconciliation.json', evidence, exclusive=True)
        files = [{'name': p.name, 'sha256': file_hash(p), 'body': base64.b64encode(p.read_bytes()).decode()}
                 for p in sorted(root.iterdir())]
        remote_root = str(Path(config['delta_receipts']).parent / 'source_revisions' / sid / f'v{version}')
        delta = delta or DeltaSSH(config['automation']['ssh'])
        result = delta.call('revision-evidence', {'root': remote_root, 'files': files})
        require(result == {'root': remote_root, 'files': len(files), 'sha256_verified': True},
                'destination evidence acknowledgement mismatch')
        original = deepcopy(record)
        record.update(evidence['corrected_expectations'])
        record.setdefault('source_metadata_revisions', []).append({
            'revision_id': revision_id, 'applied_utc': now(), 'reason': evidence['explanation'],
            'evidence_local': str(root), 'evidence_delta': remote_root,
            'reconciliation_sha256': file_hash(root / 'reconciliation.json'),
            'frame_inventory_sha256': file_hash(root / 'frame_inventory.json'),
            'original_expectations': {k: original[k] for k in evidence['corrected_expectations']},
            'archive_sha256': evidence['archive_sha256'], 'revalidation': evidence['archive_integrity'],
            'scientific_eligibility_changed': False, 'original_failure_retained': True})
        record.update(status='pending', phase='listing_reconciled')
        save_json(catalog_path, catalog)
        return {'revision_id': revision_id, 'original_expected_jpegs': original['expected_jpegs'],
                'corrected_expected_jpegs': record['expected_jpegs'], 'evidence_delta': remote_root}
