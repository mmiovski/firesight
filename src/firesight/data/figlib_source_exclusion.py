"""Auditable exclusions of unchanged, structurally intact source metadata anomalies.

Never substitutes for verification. Corruption, ownership conflicts, identity
changes, network/authentication, quota and filesystem failures remain blockers.
Excluded payloads are retained locally for review; no automatic deletion here.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import base64
import gzip
import tarfile

import requests

from .archive_probe import safe_members
from .figlib_acquisition import (catalog_lock, child, file_hash, now, read_json,
                                save_json, validate_tgz, RateLimit)

POLICY = 'exclude-unresolved-source-metadata-v1'
SEMANTIC_FAILURES = frozenset({
    'JPEG count differs from frozen listing', 'Unexpected JPEG filename',
    'JPEG filename digest differs from frozen listing',
    'Capture epoch digest differs from frozen listing', 'Duplicate JPEG basenames',
})


def require(condition, message):
    if not condition:
        raise ValueError('Source exclusion refused: ' + message)


def enabled(catalog):
    return catalog.get('source_anomaly_policy', {}).get('policy_id') == POLICY


def is_excluded(record, catalog):
    """Fail closed on an unbound status flag, changed source, or eligibility edit."""
    proof = record.get('source_exclusion', {})
    return (enabled(catalog) and record.get('status') == 'excluded_source_anomaly'
            and record.get('phase') == 'excluded_source_anomaly'
            and proof.get('policy_id') == POLICY
            and proof.get('identity') == record.get('identity')
            and proof.get('original_eligibility') == record.get('eligibility')
            and proof.get('verified') is False
            and proof.get('scientifically_eligible') is False
            and proof.get('structural_integrity', {}).get('gzip_crc_eof') is True
            and proof.get('structural_integrity', {}).get('safe_tar_members') is True
            and proof.get('archive_sha256') == record.get('checkpoint_sha256')
            and any(x.get('exclusion_id') == proof.get('exclusion_id')
                    and x.get('exclusion_sha256') == proof.get('exclusion_sha256')
                    and x.get('object_id') == record.get('object_id')
                    for x in catalog.get('scope_revisions', [])))


def structural_evidence(path, record, maximum):
    """Verify CRC/EOF and safe membership separately from failing annotations."""
    require(path.stat().st_size == record['checkpoint_bytes'] == record['identity']['bytes'],
            'incomplete source checkpoint')
    require(file_hash(path) == record['checkpoint_sha256'], 'checkpoint hash changed')
    expanded = 0
    with gzip.open(path, 'rb') as stream:
        while chunk := stream.read(min(1048576, maximum + 1 - expanded)):
            expanded += len(chunk)
            require(expanded <= maximum, 'expanded size limit')
    with tarfile.open(path, 'r:gz') as archive:
        members = safe_members(archive, maximum)
        rows = []
        for member in members:
            digest = sha256();size = 0
            if member.isfile():
                with archive.extractfile(member) as stream:
                    while chunk := stream.read(1048576):
                        digest.update(chunk);size += len(chunk)
                require(size == member.size, 'incomplete archive member')
            rows.append({'literal_path': member.name, 'type': 'file' if member.isfile() else 'directory',
                         'bytes': member.size, 'sha256': digest.hexdigest() if member.isfile() else None})
    require(len({r['literal_path'] for r in rows}) == len(rows), 'duplicate raw paths')
    return {'gzip_crc_eof': True, 'safe_tar_members': True, 'expanded_bytes': expanded,
            'member_count': len(rows), 'jpeg_count': sum(r['type'] == 'file' and
                r['literal_path'].lower().endswith(('.jpg', '.jpeg')) for r in rows)}, rows


def fetch_source(url, method):
    with requests.Session() as session:
        session.headers.update({'Accept-Encoding': 'identity', 'User-Agent': 'FireSight/0.1 source anomaly evidence'})
        with session.request(method, url, timeout=(10,45), stream=True, allow_redirects=False) as reply:
            reply.raise_for_status()
            require(reply.status_code == 200, 'unexpected source response')
            body = reply.raw.read(2000001) if method == 'GET' else b''
            require(len(body) <= 2000000, 'oversized listing')
            return body, {'url': url, 'status_code': reply.status_code, 'retrieved_utc': now(),
                          'headers': {k.lower(): v for k,v in reply.headers.items()},
                          'bytes': len(body), 'sha256': sha256(body).hexdigest()}


def exclude_failed_source(config, catalog_path, run_path, reason, *, fetch=None, delta=None):
    """Record one semantic exclusion, preserve original batch/budget history, publish.

    Caller tries ordinary reconciliation first. The same strict source/structural
    checks are repeated here; its refusal alone is never sufficient to exclude.
    No source payload is downloaded or removed. Immutable evidence precedes state.
    """
    from .figlib_globus import DeltaSSH, acquisition_progress
    catalog_path = Path(catalog_path);run_path = Path(run_path)
    with catalog_lock(run_path), catalog_lock(catalog_path):
        catalog = read_json(catalog_path);run = read_json(run_path)
        require(enabled(catalog), 'policy not explicitly activated')
        failed = [r for r in catalog['objects'].values() if r['status'] == 'quarantined'
                  and r['phase'] == 'staging_failure']
        require(len(failed) == 1, 'ambiguous failed archive')
        record = failed[0];key = record['object_id']
        error = record.get('errors', [])[-1:]
        require(error and error[0]['type'] == 'IntegrityFailure'
                and error[0]['message'] in SEMANTIC_FAILURES, 'not a metadata-only failure')
        require('raw_member_preservation' not in record, 'pinned preservation policy failed')
        require(not record.get('verification') and not record.get('destination_path'), 'destination evidence already exists')
        batch, = [b for b in catalog['batches'].values() if key in b['object_ids']]
        require(batch['phase'] == 'staging' and not batch.get('globus') and not batch.get('manifest_sha256')
                and batch.get('automation_owner') == str(run_path.resolve()) and run.get('staging_started'),
                'not an owned unsubmitted staging batch')
        inventory_path = Path(config['inventory'])
        require(file_hash(inventory_path) == catalog['sources']['inventory_sha256'], 'inventory changed')
        inventory = read_json(inventory_path)
        require(len(record['sequence_ids']) == 1, 'ambiguous sequence aliases')
        sid = record['sequence_ids'][0]
        source, = [r for r in inventory['sequences'] if r['sequence_id'] == sid]
        original_source, = source['archives']
        require(record['identity'] == {'url': original_source['url'], 'bytes': original_source['compressed_bytes'],
                                      'etag': original_source['etag']}
                and record['source_last_modified'] == original_source.get('last_modified'), 'original source identity changed')
        frozen = child(inventory_path.parent / 'discovery/sequences', sid + '.html')
        require(file_hash(frozen) == record['listing_html_sha256'] == source['listing_html_sha256'], 'frozen listing changed')
        rate = RateLimit(config['acquisition']['request_interval_s']);fetch = fetch or fetch_source
        rate.wait();body, response = fetch(source['sequence_url'], 'GET')
        require(response['url'] == source['sequence_url'] and response['status_code'] == 200
                and body == frozen.read_bytes(), 'publisher listing changed')
        rate.wait();_, head = fetch(record['identity']['url'], 'HEAD');headers = head['headers']
        require(head['url'] == record['identity']['url'] and head['status_code'] == 200
                and headers.get('content-length') == str(record['identity']['bytes'])
                and headers.get('etag') == record['identity']['etag']
                and headers.get('last-modified') == record['source_last_modified'], 'publisher identity changed')
        partial = child(config['staging_root'], '_partials/' + key + '.tgz.part')
        structure, members = structural_evidence(partial, record, config['acquisition']['max_expanded_bytes'])
        try:
            validate_tgz(partial, record, config['acquisition']['max_expanded_bytes'])
        except ValueError as error:
            require(str(error) in SEMANTIC_FAILURES, 'non-metadata validation failure')
            failure = str(error)
        else:
            raise ValueError('Source exclusion refused: archive now passes; reconcile instead')
        parent = catalog_path.parent / 'source_exclusions' / sid
        version = 1
        while (parent / f'v{version}').exists():version += 1
        root = parent / f'v{version}';root.mkdir(parents=True, exist_ok=False)
        identifier = sid + f'/v{version}'
        proof = {'schema_version': 1, 'exclusion_id': identifier, 'policy_id': POLICY,
                 'created_utc': now(), 'object_id': key, 'sequence_ids': record['sequence_ids'],
                 'identity': deepcopy(record['identity']), 'archive_sha256': record['checkpoint_sha256'],
                 'original_eligibility': deepcopy(record['eligibility']), 'reason': reason,
                 'validation_failure': failure, 'structural_integrity': structure,
                 'original_expected_jpegs': record['expected_jpegs'],
                 'source_listing_sha256': file_hash(frozen), 'verified': False,
                 'scientifically_eligible': False, 'annotations_reinterpreted': False,
                 'previous_evidence': str(catalog_path.parent / 'source_revisions' / sid),
                 'publisher_response': response, 'archive_head': head,
                 'retained_local_payload': str(partial)}
        save_json(root/'exclusion.json', proof, exclusive=True)
        save_json(root/'original_record.json', record, exclusive=True)
        save_json(root/'original_batch.json', batch, exclusive=True)
        save_json(root/'literal_members.json', {'members': members, 'labels_assigned': False}, exclusive=True)
        with (root/'publisher_listing.html').open('xb') as stream:stream.write(body)
        remote = str(Path(config['delta_receipts']).parent / 'source_exclusions' / sid / f'v{version}')
        files = [{'name':p.name, 'sha256':file_hash(p), 'body':base64.b64encode(p.read_bytes()).decode()}
                 for p in sorted(root.iterdir())]
        delta = delta or DeltaSSH(config['automation']['ssh'])
        ack = delta.call('revision-evidence', {'root': remote, 'files': files})
        require(ack == {'root': remote, 'files': len(files), 'sha256_verified': True}, 'evidence not acknowledged')
        proof.update(exclusion_sha256=file_hash(root/'exclusion.json'), evidence_local=str(root), evidence_delta=remote)
        record.update(status='excluded_source_anomaly', phase='excluded_source_anomaly', source_exclusion=proof)
        revision = {'revision_id': len(catalog.get('scope_revisions', [])) + 1, 'utc': now(),
                    'policy_id': POLICY, 'object_id': key, 'exclusion_id': identifier,
                    'exclusion_sha256': proof['exclusion_sha256'], 'reason': reason,
                    'previous_object_ids': list(batch['object_ids']), 'previous_expected_bytes': batch['expected_bytes']}
        catalog.setdefault('scope_revisions', []).append(revision)
        batch.setdefault('excluded_object_ids', []).append(key)
        batch['object_ids'].remove(key)
        batch['expected_bytes'] -= record['identity']['bytes']
        if not batch['object_ids']:
            batch['phase'] = 'excluded_only'
        save_json(catalog_path, catalog)
        publication = delta.call('ledger', {'path': config['delta_catalog'], 'catalog': catalog,
            'new_sha256': file_hash(catalog_path), 'expected_sha256': run.get('delta_catalog_sha256')})
        run.update(delta_catalog_sha256=publication['sha256'], publication=publication,
                   scope_progress=acquisition_progress(catalog), status='RESUME_READY',
                   published_scope_revision_count=len(catalog['scope_revisions']))
        if run.get('hold_reason'):
            run.setdefault('review_hold_history', []).append({'reason':run.pop('hold_reason'),
                'resolved_utc':now(), 'policy': POLICY})
        save_json(run_path, run)
        return {'exclusion_id':identifier, 'object_id':key, 'evidence_delta':remote,
                'scope':run['scope_progress'], 'reason':reason}
