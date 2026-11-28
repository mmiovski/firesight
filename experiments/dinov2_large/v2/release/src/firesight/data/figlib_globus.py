"""Bounded, restartable Globus CLI batches. Credentials stay with the official CLI.

Only cleanup performs unlink operations, and only on a recorded batch's two
owned staging names after a live challenge-bound SSH verification under lock.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import shlex
import shutil
import subprocess
import time

from .figlib_acquisition import (
    apply_verification, batch_id, catalog_lock, child, file_hash, filename,
    issue_verification_request, now, read_json, save_json, stage_batch,
    verify_transfer,
)


class AuthenticationRequired(RuntimeError):
    pass


def command(argv, *, stdin=None, env=None, timeout=45):
    try:
        result = subprocess.run(argv, input=stdin, text=True, capture_output=True,
                                env=env, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError('Command interrupted/timed out; preserve state and resume') from error
    if result.returncode:
        if result.returncode in (124, 137, 143):
            raise RuntimeError('Remote command timed out or was interrupted; preserve state and resume')
        if result.returncode == 4 or any(s in (result.stderr + result.stdout).lower() for s in (
                'globus login', 'consent', 'authentication', 'not logged in')):
            raise AuthenticationRequired(result.stderr.strip() or result.stdout.strip())
        raise RuntimeError(result.stderr.strip() or f'Command failed: {result.returncode}')
    return json.loads(result.stdout)


class GlobusCLI:
    def __init__(self, executable, profile):
        self.executable = str(executable)
        self.env = {**os.environ, 'GLOBUS_PROFILE': profile, 'GLOBUS_CLI_INTERACTIVE': '0'}

    def call(self, *args, stdin=None):
        return command([self.executable, *args, '--format', 'json'], stdin=stdin, env=self.env)

    def check(self, source, destination, staging, delta):
        collections = []
        for identifier, name in ((source, 'FireSight-Mac'), (destination, 'NCSA Delta')):
            # Transfer search returns both GCP and GCSv5 collection definitions,
            # without requesting GCS management privileges. endpoint show rejects GCSv5.
            rows = self.call('endpoint', 'search', name, '--limit', '100')['DATA']
            row = next((r for r in rows if r['id'] == identifier), None)
            if row is None:
                raise ValueError('Configured collection UUID not found in current search')
            if row['id'] != identifier or row['display_name'] != name or row.get('non_functional'):
                raise ValueError('Collection UUID/name mismatch or unavailable collection')
            if name == 'FireSight-Mac' and (not row.get('gcp_connected') or row.get('gcp_paused')):
                raise RuntimeError('Globus Connect Personal must be connected and unpaused')
            collections.append({k: row.get(k) for k in (
                'id', 'display_name', 'entity_type', 'owner_string', 'organization',
                'gcp_connected', 'gcp_paused')})
        # Access checks expose collection consent failures before any new downloads.
        self.call('ls', source + ':' + str(staging))
        self.call('ls', destination + ':' + str(delta))
        return {'checked_utc': now(), 'collections': collections}

    def submission_id(self):
        return self.call('task', 'generate-submission-id')['value']

    def transfer_arguments(self, definition):
        pairs = '\n'.join(shlex.join(['--no-recursive', name, name]) for name in definition['names']) + '\n'
        args = ('transfer', definition['source'], definition['destination'],
                '--batch', '-', '--verify-checksum', '--sync-level', 'checksum',
                '--fail-on-quota-errors', '--submission-id', definition['submission_id'],
                '--label', definition['label'], '--notify', 'off')
        return args, pairs

    def prepare(self, definition):
        args, pairs = self.transfer_arguments(definition)
        request = self.call(*args, '--dry-run', stdin=pairs)
        source, source_path = definition['source'].split(':', 1)
        destination, destination_path = definition['destination'].split(':', 1)
        if (request.get('verify_checksum') is not True or request.get('sync_level') != 3
                or request.get('delete_destination_extra') is not False
                or request.get('fail_on_quota_errors') is not True
                or request.get('skip_source_errors') is not False
                or request.get('submission_id') != definition['submission_id']
                or request.get('source_endpoint') != source or request.get('destination_endpoint') != destination):
            raise ValueError('Unsafe or inconsistent official CLI dry-run request')
        expected = [(str(Path(source_path) / name), str(Path(destination_path) / name)) for name in definition['names']]
        actual = [(r['source_path'], r['destination_path']) for r in request['DATA']]
        if actual != expected or any(r.get('recursive') is not False for r in request['DATA']):
            raise ValueError('Unexpected files or recursive paths in CLI dry run')
        return request

    def submit(self, definition):
        if self.prepare(definition) != definition['prepared_request']:
            raise ValueError('CLI request changed since its persistent submission reservation')
        args, pairs = self.transfer_arguments(definition)
        return self.call(*args, stdin=pairs)['task_id']

    def status(self, task_id):
        return self.call('task', 'show', task_id)


class DeltaSSH:
    """Reuse an existing master only; never fall back to a new authenticated SSH."""
    def __init__(self, settings):
        self.settings = settings

    def call(self, mode, payload):
        cfg = self.settings
        verification_timeout = cfg.get('verification_timeout_s', 900)
        if (not isinstance(verification_timeout, int) or isinstance(verification_timeout, bool)
                or not 1 <= verification_timeout <= 900):
            raise ValueError('Verification timeout must be an integer from 1 to 900 seconds')
        # Check first: BatchMode alone could otherwise make a fresh key-auth connection.
        check = subprocess.run(['ssh', '-S', cfg['socket'], '-o', 'BatchMode=yes',
                                '-O', 'check', cfg['host']], capture_output=True, text=True, timeout=10)
        if check.returncode:
            raise RuntimeError('Existing SSH master unavailable; stop without reauthentication')
        args = [cfg['python'], cfg['script'], mode]
        client_timeout = 55
        if mode == 'verify':
            # GNU timeout bounds remote work even if the local SSH client disappears.
            # The outer deadline allows TERM/KILL and transport to finish first.
            args = ['timeout', '--signal=TERM', '--kill-after=5s',
                    str(verification_timeout) + 's', *args]
            client_timeout = verification_timeout + 30
        remote = shlex.join(args)
        return command(['ssh', '-S', cfg['socket'], '-o', 'BatchMode=yes',
                        '-o', 'ProxyCommand=false', cfg['host'], remote], stdin=json.dumps(payload), timeout=client_timeout)

    def preflight(self, payload):
        return self.call('preflight', payload)

    def verify(self, payload, request):
        return self.call('verify', {**payload, 'request': request})


def quantity(value):
    match = re.fullmatch(r'(\d+(?:\.\d+)?)([KMGTPE]?)(?:i?B)?', value.strip(), re.I)
    if not match:
        raise ValueError('Unrecognized quota quantity: ' + value)
    return float(match[1]) * 1024 ** ('KMGTPE'.index(match[2].upper()) + 1 if match[2] else 0)


def quota_headroom(text, root, required_bytes, required_files, reserve_bytes):
    """Fail closed on missing/unknown allocation quota; use the lower soft/hard cap."""
    rows = [line.split('|')[1:-1] for line in text.splitlines() if line.strip().startswith('|')]
    match = next(([c.strip() for c in row] for row in rows if row[0].strip() == root), None)
    if match is None or len(match) != 7:
        raise ValueError('Shared allocation quota unavailable: ' + root)
    used, soft, hard, files, soft_files, hard_files = map(quantity, match[1:])
    if min(soft, hard) - used < required_bytes + reserve_bytes:
        raise ValueError('Insufficient shared allocation byte quota')
    if min(soft_files, hard_files) - files < required_files + 100:
        raise ValueError('Insufficient shared allocation file quota')
    return {'root': root, 'used_bytes_reported': used, 'limit_bytes': min(soft, hard),
            'free_bytes_reported': min(soft, hard) - used, 'used_files_reported': files,
            'free_files_reported': min(soft_files, hard_files) - files}


def delta_preflight(payload):
    root = Path(payload['destination_root'])
    receipts = Path(payload['receipt_directory'])
    identifier = batch_id(payload['batch_id'])
    required = payload['expected_bytes']
    quota = subprocess.run(['quota'], text=True, capture_output=True, timeout=15, check=True).stdout
    quotas = [quota_headroom(quota, path, size, count, payload['reserve_bytes'])
              for path, size, count in ((payload['data_quota_root'], required, len(payload['files']) + 2),
                                        (payload['receipt_quota_root'], 1_000_000, 10))]
    free = shutil.disk_usage(root).free
    if free < required + payload['reserve_bytes']:
        raise ValueError('Insufficient Delta filesystem capacity')
    folder = child(root, identifier)
    owner = {'batch_id': identifier, 'manifest_sha256': payload['manifest_sha256'],
             'run_id': payload['run_id']}
    marker = child(folder, '.firesight-transfer-owner.json')
    if folder.exists():
        if not marker.is_file() or read_json(marker) != owner:
            raise FileExistsError('Destination folder is not reserved by this run; preserve for review')
    else:
        folder.mkdir()  # No exist_ok: fail on competing creation, never overwrite.
        save_json(marker, owner, exclusive=True)
    expected = {r['filename']: r for r in payload['files']}
    for path in folder.iterdir():
        if path.name == marker.name:
            continue
        row = expected.get(path.name)
        if row is None or path.is_symlink() or not path.is_file():
            raise ValueError('Unexpected/conflicting destination entry')
        if path.stat().st_size != row['bytes'] or file_hash(path) != row['sha256']:
            raise ValueError('Conflicting destination file; refusing overwrite')
    return {'checked_utc': now(), 'quotas': quotas, 'filesystem_free_bytes': free,
            'reservation_path': str(marker), 'reservation': owner}


def delta_verify(payload):
    """Acquisition integrity only; corpus JPEG decoding belongs in later processing."""
    path, receipt = verify_transfer(
        child(payload['destination_root'], payload['batch_id'] + '/transfer_manifest.json'),
        payload['manifest_sha256'], payload['destination_root'], payload['receipt_directory'],
        payload['max_expanded_bytes'], decode_jpegs=False, request=payload['request'])
    return {'receipt_path': str(path), 'receipt': receipt}



def publish_catalog(payload):
    """Compare-and-swap the small durable ledger; retain immutable before/after copies."""
    path = Path(payload['path'])
    proposed = payload['catalog']
    with catalog_lock(path):
        current_digest = file_hash(path) if path.exists() else None
        if current_digest not in (payload['expected_sha256'], payload['new_sha256']):
            raise ValueError('Durable Delta ledger changed; refusing overwrite')
        if path.exists() and read_json(path)['sources'] != proposed['sources']:
            raise ValueError('Durable ledger frozen inputs mismatch')
        if current_digest:
            before = path.with_name('catalog-' + current_digest + '.json')
            if not before.exists():
                save_json(before, read_json(path), exclusive=True)
        encoded = (json.dumps(proposed, indent=2, sort_keys=True) + '\n').encode()
        from hashlib import sha256
        if sha256(encoded).hexdigest() != payload['new_sha256']:
            raise ValueError('Ledger transmission checksum mismatch')
        snapshot = path.with_name('catalog-' + payload['new_sha256'] + '.json')
        if snapshot.exists():
            if file_hash(snapshot) != payload['new_sha256']:
                raise ValueError('Conflicting immutable ledger snapshot')
        else:
            save_json(snapshot, proposed, exclusive=True)
        if current_digest != payload['new_sha256']:
            save_json(path, proposed)
        return {'catalog_path': str(path), 'sha256': file_hash(path), 'snapshot_path': str(snapshot)}

def transfer_payload(catalog, batch, config, run_id):
    manifest = Path(batch['manifest_path'])
    return {'batch_id': batch['batch_id'], 'run_id': run_id,
            'manifest_sha256': batch['manifest_sha256'], 'destination_root': config['delta_destination'],
            'receipt_directory': config['delta_receipts'],
            'max_expanded_bytes': config['acquisition']['max_expanded_bytes'],
            'reserve_bytes': config['automation']['reserve_bytes'],
            'data_quota_root': config['automation']['data_quota_root'],
            'receipt_quota_root': config['automation']['receipt_quota_root'],
            'expected_bytes': batch['expected_bytes'] + manifest.stat().st_size,
            'files': [{'filename': catalog['objects'][key]['filename'],
                       'bytes': catalog['objects'][key]['identity']['bytes'],
                       'sha256': catalog['objects'][key]['sha256']} for key in batch['object_ids']] +
                     [{'filename': manifest.name, 'bytes': manifest.stat().st_size,
                       'sha256': batch['manifest_sha256']}]}


def cleanup_verified(catalog_path, staging, identifier, verifier, payload, receipt_dir):
    """Live verification and guarded unlink under one ledger lock; restart needs a NEW check.

    Persist intent before every unlink, allowing recovery of the unlink/save crash
    window. Never recreate absent files, delete foreign hard links, or clean a legacy
    batch which has no successful automated task and recorded owned paths.
    """
    with catalog_lock(catalog_path):
        catalog = read_json(catalog_path)
        batch = catalog['batches'][identifier]
        if batch.get('cleanup', {}).get('complete'):
            return batch['cleanup']
        transfer = batch.get('globus', {})
        if transfer.get('status') != 'SUCCEEDED' or not transfer.get('task_id'):
            raise ValueError('Cleanup requires this batch\'s successful automated transfer')
        if payload['manifest_sha256'] != batch['manifest_sha256']:
            raise ValueError('Cleanup manifest conflict')
        request = issue_verification_request(catalog, batch, 'cleanup')
        save_json(catalog_path, catalog)
        result = verifier(payload, request)  # Trusted, current SSH response, never a cached receipt.
        received = time.monotonic()
        receipt = result['receipt']
        if receipt.get('verification_request') != request:
            raise ValueError('Stale cleanup verification request')
        receipt_path = Path(receipt_dir) / (identifier + '-' + request['nonce'] + '.json')
        save_json(receipt_path, receipt, exclusive=True)
        apply_verification(catalog, receipt, file_hash(receipt_path))
        save_json(catalog_path, catalog)  # Failures revoke completion even when cleanup refuses.
        if not receipt['all_verified'] or batch['phase'] != 'destination_verified':
            raise ValueError('Current destination integrity failed; staging retained')
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(receipt['verified_utc'])).total_seconds()
        if not -30 <= age <= 120 or time.monotonic() - received > 120:
            raise ValueError('Destination verification is no longer fresh')
        plan = batch.get('cleanup')
        if plan is None:
            entries = []
            unique = {}
            for key in batch['object_ids']:
                row = catalog['objects'][key]
                names = [identifier + '/' + filename(row['filename']), '_partials/' + key + '.tgz.part']
                paths = [child(staging, name) for name in names]
                if not all(p.is_file() for p in paths) or not os.path.samefile(*paths):
                    raise ValueError('Expected owned staging hard links are missing or inconsistent')
                stat = paths[0].stat()
                if stat.st_nlink != 2:
                    raise ValueError('Unexpected hard links prevent accountable cleanup')
                unique[(stat.st_dev, stat.st_ino)] = stat.st_blocks * 512
                for name, path in zip(names, paths):
                    entries.append({'relative': name, 'sha256': row['sha256'],
                                    'bytes': row['identity']['bytes'], 'inode': stat.st_ino,
                                    'device': stat.st_dev, 'state': 'pending'})
            plan = {'entries': entries, 'complete': False, 'started_utc': now(),
                    'owned_allocated_bytes_before': sum(unique.values()),
                    'filesystem_free_before': shutil.disk_usage(staging).free}
            batch['cleanup'] = plan
            save_json(catalog_path, catalog)
        # Precheck ALL remaining names before deleting any; recheck each at unlink too.
        remaining_links = {}
        for entry in plan['entries']:
            if child(staging, entry['relative']).exists():
                identity = (entry['device'], entry['inode'])
                remaining_links[identity] = remaining_links.get(identity, 0) + 1
        for entry in plan['entries']:
            path = child(staging, entry['relative'])
            if not path.exists():
                if entry['state'] not in ('unlinking', 'done'):
                    raise ValueError('Unexplained missing staging file')
                continue
            stat = path.stat()
            if stat.st_nlink != remaining_links[(entry['device'], entry['inode'])]:
                raise ValueError('Unexpected staging hard link; preserve for review')
            if entry['state'] == 'done' or (stat.st_ino, stat.st_dev, stat.st_size) != (
                    entry['inode'], entry['device'], entry['bytes']) or file_hash(path) != entry['sha256']:
                raise ValueError('Staging changed since cleanup plan; preserve for review')
        for entry in plan['entries']:
            path = child(staging, entry['relative'])
            if path.exists():
                if time.monotonic() - received > 120:
                    raise ValueError('Cleanup verification expired; resume with a fresh check')
                stat = path.stat()
                if (stat.st_ino, stat.st_dev, stat.st_size) != (entry['inode'], entry['device'], entry['bytes']):
                    raise ValueError('Staging changed during cleanup')
                entry['state'] = 'unlinking'
                save_json(catalog_path, catalog)
                path.unlink()
            entry['state'] = 'done'
            save_json(catalog_path, catalog)
        plan.update(complete=True, finished_utc=now(), verification_request=request,
                    receipt_sha256=file_hash(receipt_path), remote_receipt_path=result['receipt_path'],
                    owned_allocated_bytes_after=0, filesystem_free_after=shutil.disk_usage(staging).free)
        plan['owned_allocated_bytes_released'] = plan['owned_allocated_bytes_before']
        plan['filesystem_free_delta'] = plan['filesystem_free_after'] - plan['filesystem_free_before']
        batch['staging_cleanup_eligible'] = False  # Single-use live check consumed; never reusable authority.
        save_json(catalog_path, catalog)
        return plan



def acquisition_progress(catalog):
    """Separate active verification from explicit, evidence-bound source exclusions."""
    from .figlib_source_exclusion import is_excluded
    original = [r for r in catalog['objects'].values()
                if not (r['phase'] == 'empty_placeholder' and r.get('expected_jpegs') == 0)]
    excluded = [r for r in original if is_excluded(r, catalog)]
    scope = [r for r in original if not is_excluded(r, catalog)]
    verified = 0
    for row in scope:
        proof = row.get('verification', {})
        integrity = proof.get('integrity', {})
        digest = row.get('sha256', '')
        if 'raw_member_preservation' in row:
            from .figlib_bernardo_preservation import receipt_matches_policy
            if not receipt_matches_policy(row, integrity):
                continue
        if (row['status'] == 'completed'
                and row['phase'] in ('destination_verified', 'existing_delta_verified')
                and proof.get('status') == 'completed'
                and proof.get('identity') == row['identity']
                and proof.get('filename') == row['filename']
                and proof.get('bytes') == row['identity']['bytes']
                and isinstance(digest, str) and re.fullmatch(r'[a-f0-9]{64}', digest)
                and proof.get('sha256') == digest
                and integrity.get('gzip_crc_eof') is True
                and integrity.get('safe_tar_members') is True):
            verified += 1
    return {'original_scope_archives': len(original), 'excluded_archives': len(excluded),
            'scope_archives': len(scope), 'verified_archives': verified,
            'remaining_archives': len(scope) - verified, 'inventory_complete': verified == len(scope)}


def automate(config, catalog_path, staging, run_path, *, max_batches=1, sequences=None,
             batch_bytes=None, transfer_budget=None, max_archives=None, cli=None, delta=None):
    """One bounded monitor step; finish at verified inventory exhaustion or the batch limit.

    A run file pins its selection and limits. It never starts another batch after
    that run has completed, and does not adopt/clean old manual batches.
    """
    if sequences is not None and max_batches != 1:
        raise ValueError('Explicit sequence selection requires a single-batch run')
    if max_batches < 1:
        raise ValueError('A positive explicit batch limit is required')
    settings = config['automation']
    cli = cli or GlobusCLI(settings['cli'], settings['profile'])
    delta = delta or DeltaSSH(settings['ssh'])
    specification = {'max_batches': max_batches, 'sequences': sequences,
                     'batch_bytes': batch_bytes, 'transfer_budget': transfer_budget,
                     'max_archives': max_archives,
                     'configuration': {'catalog_path': str(Path(catalog_path).resolve()),
                         'staging_root': str(Path(staging).resolve()),
                         'destination': config['delta_destination'], 'receipts': config['delta_receipts'],
                         'delta_catalog': config.get('delta_catalog'),
                         'automation': settings, 'acquisition': config['acquisition']}}
    with catalog_lock(run_path):
        if Path(run_path).exists():
            run = read_json(run_path)
            if run['specification'] != specification:
                raise ValueError('Run limits/selection changed; preserve persistent state')
        else:
            run = {'run_id': Path(run_path).stem, 'specification': specification, 'batches': [], 'complete': False}
            save_json(run_path, run, exclusive=True)
        if run['complete']:
            return run

        def finish(catalog):
            progress = acquisition_progress(catalog)
            done = sum(
                catalog['batches'][key].get('cleanup', {}).get('complete', False)
                and catalog['batches'][key]['phase'] == 'destination_verified'
                and acquisition_progress({'objects': {k: catalog['objects'][k]
                    for k in catalog['batches'][key]['object_ids']}})['inventory_complete']
                for key in run['batches'])
            if (done or progress['excluded_archives']) and config.get('delta_catalog'):
                with catalog_lock(catalog_path):
                    publication = delta.call('ledger', {'path': config['delta_catalog'],
                        'catalog': read_json(catalog_path), 'new_sha256': file_hash(catalog_path),
                        'expected_sha256': run.get('delta_catalog_sha256')})
                run['delta_catalog_sha256'] = publication['sha256']
                run['publication'] = publication
            complete = progress['inventory_complete'] or done >= max_batches
            run.update(complete=complete, scope_progress=progress,
                       completion_reason=('inventory_verified' if progress['inventory_complete'] else
                                          'batch_limit' if done >= max_batches else None),
                       status='COMPLETE' if complete else 'NEXT_BATCH_READY')
            save_json(run_path, run)
            return run

        catalog = read_json(catalog_path)
        # Recover an interruption after local exclusion commit / durable publication,
        # before touching staging. CAS accepts only the prior ledger or this exact state.
        if len(catalog.get('scope_revisions', [])) > run.get('published_scope_revision_count', 0):
            with catalog_lock(catalog_path):
                publication = delta.call('ledger', {'path':config['delta_catalog'], 'catalog':catalog,
                    'new_sha256':file_hash(catalog_path), 'expected_sha256':run.get('delta_catalog_sha256')})
            run.update(delta_catalog_sha256=publication['sha256'], publication=publication,
                       published_scope_revision_count=len(catalog['scope_revisions']))
            save_json(run_path, run)
        active = next((catalog['batches'][key] for key in run['batches']
                       if not catalog['batches'][key].get('cleanup', {}).get('complete')
                       and catalog['batches'][key]['phase'] != 'excluded_only'), None)
        if (active is None and not any(b['phase'] not in ('destination_verified', 'excluded_only')
                                      for b in catalog['batches'].values())
                and acquisition_progress(catalog)['inventory_complete']):
            # Exhaustion is a success only with current verification evidence for EVERY
            # in-scope object. Never infer it from an empty pending-candidate list.
            return finish(catalog)
        access = cli.check(settings['source_uuid'], settings['destination_uuid'], staging, config['delta_destination'])
        if 'initial_access' not in run:
            run['initial_access'] = access
            save_json(run_path, run)
        if active is None and len(run['batches']) < max_batches:
            # Record run ownership before staging: a crash cannot orphan a new batch.
            if not run.get('staging_started'):
                run['existing_batches'] = list(catalog['batches'])
                run['staging_started'] = True
                save_json(run_path, run)
            limit = batch_bytes if batch_bytes is not None else config['acquisition']['batch_bytes']
            if shutil.disk_usage(staging).free < limit + settings['reserve_bytes']:
                raise ValueError('Insufficient Mac free space for batch plus reserve')
            # Shared quota check before HTTP as well as before submission.
            capacity = delta.call('capacity', {'expected_bytes': limit, 'reserve_bytes': settings['reserve_bytes'],
                                   'data_quota_root': settings['data_quota_root'],
                                   'receipt_quota_root': settings['receipt_quota_root'],
                                   'destination_root': config['delta_destination'],
                                   'catalog_path': config.get('delta_catalog')})
            if 'delta_catalog_sha256' not in run:
                run['delta_catalog_sha256'] = capacity.get('catalog_sha256')
                run['initial_capacity'] = capacity
                save_json(run_path, run)
            open_ids = [key for key in catalog['batches'] if catalog['batches'][key]['phase'] not in ('destination_verified', 'excluded_only')]
            if any(key in run['existing_batches'] for key in open_ids):
                raise ValueError('Finish existing batch separately; this run cannot adopt it')
            active = stage_batch(catalog_path, staging, config['acquisition'], bulk=True,
                                 sequences=sequences, batch_bytes=batch_bytes, transfer_budget=transfer_budget,
                                 max_archives=max_archives, owner=str(Path(run_path).resolve()))
            if active['batch_id'] in run['existing_batches']:
                raise ValueError('Refusing to repeat a previous batch')
            run['batches'].append(active['batch_id'])
            run['staging_started'] = False
            save_json(run_path, run)
        if active:
            identifier = active['batch_id']
            catalog = read_json(catalog_path)
            active = catalog['batches'][identifier]
            payload = transfer_payload(catalog, active, config, run['run_id'])
            with catalog_lock(catalog_path):
                catalog = read_json(catalog_path);batch = catalog['batches'][identifier]
                transfer = batch.setdefault('globus', {})
                if not transfer.get('definition'):
                    # No submit yet; preflight is repeatable for our exclusive reservation.
                    transfer['preflight'] = delta.preflight(payload)
                    submission = cli.submission_id()
                    transfer['definition'] = {
                        'submission_id': submission,
                        'source': settings['source_uuid'] + ':' + str(Path(staging) / identifier) + '/',
                        'destination': settings['destination_uuid'] + ':' + config['delta_destination'] + '/' + identifier + '/',
                        'names': [row['filename'] for row in payload['files']], 'label': 'FireSight ' + identifier}
                    transfer['status'] = 'SUBMITTING'
                    save_json(catalog_path, catalog)  # BEFORE submitting; reuse exactly this ID/body after interruption.
                if 'prepared_request' not in transfer['definition']:
                    transfer['definition']['prepared_request'] = cli.prepare(transfer['definition'])
                    save_json(catalog_path, catalog)
                if not transfer.get('task_id'):
                    transfer['task_id'] = cli.submit(transfer['definition'])
                    save_json(catalog_path, catalog)
                status = cli.status(transfer['task_id'])
                if (status.get('source_endpoint_id') != settings['source_uuid']
                        or status.get('destination_endpoint_id') != settings['destination_uuid']):
                    raise ValueError('Globus task collection mismatch')
                transfer['status'] = status['status'];transfer['last_task'] = status
                save_json(catalog_path, catalog)
                if status['status'] == 'FAILED':
                    raise RuntimeError('Globus task failed; retain staging and inspect task events')
                if status['status'] != 'SUCCEEDED':
                    run['status'] = status['status'];save_json(run_path, run)
                    return run
            cleanup_verified(catalog_path, staging, identifier, delta.verify, payload, Path(run_path).parent / 'receipts')
        return finish(read_json(catalog_path))
