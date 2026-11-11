"""Persistent full-acquisition launcher; delegates every batch to the validated engine."""
import argparse
from contextlib import suppress
import json
import os
from pathlib import Path
import shlex
import subprocess
import threading
import time
import traceback
from uuid import uuid4

import yaml

from firesight.data.figlib_acquisition import catalog_lock, file_hash, now, read_json, save_json, IntegrityFailure
from firesight.data.figlib_globus import acquisition_progress, automate, DeltaSSH, command

REPO = Path(__file__).resolve().parents[1]
START = '<!-- FIRESIGHT_FULL_EXECUTION_START -->'
END = '<!-- FIRESIGHT_FULL_EXECUTION_END -->'


def snapshot(catalog, run_id, status, error=None):
    from firesight.data.figlib_source_exclusion import is_excluded
    progress = acquisition_progress(catalog)
    verified = [r for r in catalog['objects'].values() if r['status'] == 'completed'
                and acquisition_progress({'objects': {r['object_id']: r}})['verified_archives'] == 1]
    return {'utc': now(), 'pid': os.getpid(), 'run_id': run_id, 'status': status,
            'scope': progress, 'verified_bytes': sum(r['identity']['bytes'] for r in verified),
            'jpeg_inventory': sum(r['verification']['integrity'].get('jpeg_count', 0) for r in verified),
            'integrity_verified_archives': len(verified),
            'scientific_quarantine': [{'sequence_ids': r['sequence_ids'], 'status': r['status'],
                'reason': r['scientific_quarantine']} for r in catalog['objects'].values()
                if r.get('scientific_quarantine')],
            'unverified_holds': [{'sequence_ids': r['sequence_ids'], 'status': r['status'],
                'phase': r['phase'], 'last_errors': r.get('errors', [])[-2:]}
                for r in catalog['objects'].values() if r['status'] in ('failed', 'quarantined')
                and r['phase'] != 'empty_placeholder'],
            'source_metadata_revisions': [{'sequence_ids': r['sequence_ids'],
                'revision_id': revision['revision_id'],
                'original_expected_jpegs': revision['original_expectations']['expected_jpegs'],
                'corrected_expected_jpegs': revision['revalidation']['jpeg_count'],
                'evidence_delta': revision['evidence_delta']}
                for r in catalog['objects'].values() for revision in r.get('source_metadata_revisions', [])],
            'source_exclusions': [{'sequence_ids':r['sequence_ids'], **r['source_exclusion']}
                for r in catalog['objects'].values() if is_excluded(r,catalog)],
            'empty_placeholders': sum(r['phase'] == 'empty_placeholder' for r in catalog['objects'].values()),
            'batches': [{'batch_id': key, 'phase': b['phase'], 'archive_count': len(b['object_ids']),
                'expected_bytes': b.get('expected_bytes'), 'body_bytes_observed': b.get('body_bytes_observed'),
                'task_id': b.get('globus', {}).get('task_id'), 'globus_status': b.get('globus', {}).get('status'),
                'cleanup_complete': b.get('cleanup', {}).get('complete', False)}
                for key, b in catalog['batches'].items()], 'error': error}


def update_report(path, value):
    text = Path(path).read_text()
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError('Report execution markers missing or ambiguous; preserve report')
    scope = value['scope']
    lines = [START, '', '## Authorized full acquisition — live execution', '',
        f"Updated {value['utc']}. **{value['status']}**. Run `{value['run_id']}`.", '',
        f"Verified **{scope['verified_archives']} / {scope['scope_archives']} archives**, "
        f"**{value['verified_bytes']:,} compressed bytes**, with **{value['jpeg_inventory']:,} JPEG members** "
        f"inventoried by archive inspection. Remaining: **{scope['remaining_archives']}**. "
        'Archive acquisition verifies SHA-256, gzip CRC/EOF, safe tar members and frozen membership digests; '
        'bulk JPEG decoding and scientific labeling remain deferred.', '',
        f"Scientific-quarantine records: {len(value['scientific_quarantine'])}; "
        f"unverified failure/hold records: {len(value['unverified_holds'])}; "
        f"excluded empty placeholders: {value['empty_placeholders']}; "
        f"explicit source exclusions: {scope.get('excluded_archives',0)} of {scope.get('original_scope_archives',scope['scope_archives'])} original nonempty archives.", '',
        '| Batch | Archives | Globus task | Status | Cleanup |', '| --- | ---: | --- | --- | --- |']
    for row in value['batches']:
        task = row['task_id'] or 'not submitted / historical manual transfer'
        lines.append(f"| {row['batch_id']} | {row['archive_count']} | {task} | "
                     f"{row['globus_status'] or row['phase']} | {row['cleanup_complete']} |")
    for excluded in value.get('source_exclusions', []):
        lines.append(f"- Excluded `{','.join(excluded['sequence_ids'])}`: {excluded['reason']}; evidence `{excluded['evidence_delta']}`. Not verified or scientifically eligible.")
    revisions = value.get('source_metadata_revisions', [])
    lines += ['', f'Source metadata corrections: {len(revisions)}. Each retains original evidence and an exact per-archive reconciliation.']
    for revision in revisions:
        lines.append(f"- `{revision['revision_id']}`: {revision['original_expected_jpegs']} → {revision['corrected_expected_jpegs']} JPEGs; evidence: `{revision['evidence_delta']}`.")
    lines += ['', 'The first pilot batch is retained. Only newly verified staging payloads and their owned '
              'hard links may be removed. No remote data deletion is performed.', '']
    if value.get('storage'):
        storage = value['storage']
        lines += [f"Final Delta archive storage: **{storage['logical_bytes']:,} logical bytes**, "
                  f"**{storage['allocated_bytes']:,} allocated bytes**, {storage['archive_count']} regular archive files. "
                  f"All expected paths and sizes reconciled with the independently verified ledger. "
                  f"Acquisition manifests/receipts/snapshots: {storage['manifest_allocated_bytes']:,} allocated bytes. "
                  'These measurements cover acquisition data and manifests, not the Python environment or unrelated files.', '']
    if value.get('error'):
        lines += ['Stopped safely: `' + str(value['error']).replace('`', "'").replace('\n', ' ') + '`.',
                  'Resolve the recorded blocker, then restart the same run with its existing budgets and state.', '']
    if value['status'] == 'COMPLETE':
        lines += ['The entire approved raw-acquisition scope is reconciled. Preserve the ResortFire scientific '
                  'quarantine; schedule image decoding/data-quality review in the appropriate later processing workflow. '
                  'Do not infer smoke labels or independent incident identities from acquisition completion. '
                  'Export and verify final artifacts outside Delta before separately authorized remote teardown.', '']
    lines += ['Logs and progress: `.cache/task4_full_launch/`; durable ledger/receipts: the configured Delta '
              'projects directory. No GPU jobs, negative footage, training or annotation were started.', '', END]
    before, tail = text.split(START, 1)
    _, after = tail.split(END, 1)
    temporary = Path(path).with_name(Path(path).name + '.' + uuid4().hex + '.execution.tmp')
    with temporary.open('x') as stream:
        stream.write(before + '\n'.join(lines) + after)
        stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


def storage_summary(config, expected_sha256):
    path = Path(config['delta_catalog'])
    if file_hash(path) != expected_sha256:
        raise ValueError('Final durable ledger differs from trusted Mac ledger')
    catalog = read_json(path)
    if not acquisition_progress(catalog)['inventory_complete']:
        raise ValueError('Full scope is not verified; cannot reconcile final storage')
    allowed = Path(config['delta_destination']).parent.resolve()
    seen = set();logical = allocated = count = 0
    for row in catalog['objects'].values():
        from firesight.data.figlib_source_exclusion import is_excluded
        if row['phase'] == 'empty_placeholder' or is_excluded(row,catalog):continue
        archive = Path(row['destination_path'])
        if archive.is_symlink() or not archive.resolve().is_relative_to(allowed) or not archive.is_file():
            raise ValueError('Unowned/missing final archive path')
        stat = archive.stat()
        if stat.st_size != row['identity']['bytes']:
            raise ValueError('Final archive size mismatch')
        count += 1;logical += stat.st_size
        identity = (stat.st_dev, stat.st_ino)
        if identity not in seen:allocated += stat.st_blocks * 512;seen.add(identity)
    manifest_root = Path(config['delta_receipts']).parent
    manifests = sum(p.stat().st_blocks * 512 for p in manifest_root.rglob('*') if p.is_file() and not p.is_symlink())
    return {'archive_count': count, 'logical_bytes': logical, 'allocated_bytes': allocated,
            'manifest_allocated_bytes': manifests, 'catalog_sha256': expected_sha256}


def recover_source_metadata(config, catalog, run_path):
    from firesight.data.figlib_listing_revision import reconcile_failed_listing, MetadataReconciliationRefused
    revision_config = {**config, 'inventory': str(REPO / config['inventory'])}
    try:
        return reconcile_failed_listing(revision_config, catalog, run_path)
    except MetadataReconciliationRefused as refusal:
        from firesight.data.figlib_source_exclusion import enabled, exclude_failed_source
        if not enabled(read_json(catalog)):
            raise
        return exclude_failed_source(revision_config, catalog, run_path,
            'Ordinary metadata reconciliation could not establish exact source membership/annotations: ' + str(refusal))


def run(config, run_id, output, report):
    output = Path(output);output.mkdir(parents=True, exist_ok=True)
    catalog = REPO / config['catalog']
    run_path = catalog.parent / 'runs' / (run_id + '.json')
    io_lock = threading.Lock();stop = threading.Event()
    def emit(status, *, error=None, storage=None, report_update=False):
        with io_lock:
            value = snapshot(read_json(catalog), run_id, status, error)
            if storage:value['storage'] = storage
            save_json(output / 'progress.json', value)
            with (output / 'execution.jsonl').open('a') as stream:
                stream.write(json.dumps(value, sort_keys=True) + '\n');stream.flush();os.fsync(stream.fileno())
            if report_update:update_report(report, value)
            print(json.dumps({'utc':value['utc'],'status':status,'scope':value['scope']}), flush=True)
            return value
    def sampler():
        while not stop.wait(30):
            try:emit('RUNNING')
            except Exception:traceback.print_exc()
    with catalog_lock(output / 'worker.json'):
        thread = threading.Thread(target=sampler, daemon=True)
        try:
            emit('STARTING', report_update=True);thread.start()
            while True:
                from firesight.data.figlib_source_exclusion import enabled, SEMANTIC_FAILURES
                state = read_json(catalog)
                # Recover a crash after staging journals a failure but before its
                # exception handler runs; never retry operational/structural failures.
                recoverable = enabled(state) and any(
                    r['status'] == 'quarantined' and r['phase'] == 'staging_failure'
                    and r.get('errors', [])[-1:]
                    and r['errors'][-1]['type'] == 'IntegrityFailure'
                    and r['errors'][-1]['message'] in SEMANTIC_FAILURES
                    for r in state['objects'].values())
                if recoverable:
                    emit('RECONCILING_LISTING', report_update=True)
                    revision = recover_source_metadata(config, catalog, run_path)
                    print(json.dumps({'utc':now(), 'source_metadata_revision':revision}), flush=True)
                    continue
                try:
                    result = automate(config, catalog, Path(config['staging_root']), run_path,
                                      max_batches=525)
                except IntegrityFailure:
                    emit('RECONCILING_LISTING', report_update=True)
                    revision = recover_source_metadata(config, catalog, run_path)
                    print(json.dumps({'utc': now(), 'source_metadata_revision': revision}), flush=True)
                    emit('RUNNING', report_update=True)
                    continue
                emit('RUNNING', report_update=True)
                if result['complete']:
                    stop.set();thread.join()
                    if not acquisition_progress(read_json(catalog))['inventory_complete']:
                        raise ValueError('Batch cap reached with unverified scope remaining')
                    ssh = config['automation']['ssh']
                    DeltaSSH(ssh).call('capacity', {'expected_bytes':0,
                        'reserve_bytes':config['automation']['reserve_bytes'],
                        'data_quota_root':config['automation']['data_quota_root'],
                        'receipt_quota_root':config['automation']['receipt_quota_root'],
                        'destination_root':config['delta_destination']})
                    remote = shlex.join([ssh['python'], str(Path(ssh['script']).with_name('figlib_acquire_run.py')),
                        '--storage-summary', '--config', str(Path(ssh['script']).parents[1] / 'configs/acquisition.yaml'),
                        '--expected-sha256', file_hash(catalog)])
                    storage = command(['ssh','-S',ssh['socket'],'-o','BatchMode=yes','-o','ProxyCommand=false',
                                       ssh['host'],remote],timeout=55)
                    return emit('COMPLETE', storage=storage, report_update=True)
                time.sleep(10)
        except BaseException as error:
            stop.set()
            if thread.is_alive():thread.join(timeout=5)
            with suppress(Exception):emit('STOPPED',error=f'{type(error).__name__}: {error}',report_update=True)
            raise
        finally:stop.set()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=REPO/'configs/acquisition.yaml')
    parser.add_argument('--run-id',default='figlib-full-20261110')
    parser.add_argument('--output',type=Path,default=REPO/'.cache/task4_full_launch')
    parser.add_argument('--report',type=Path,default=REPO/'reports/data_audit/figlib_full_acquisition.md')
    parser.add_argument('--storage-summary',action='store_true')
    parser.add_argument('--expected-sha256')
    args=parser.parse_args();config=yaml.safe_load(args.config.read_text())
    if args.storage_summary:print(json.dumps(storage_summary(config,args.expected_sha256)));return
    import re
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',args.run_id):raise ValueError('Unsafe run ID')
    run(config,args.run_id,args.output,args.report)


if __name__=='__main__':main()
