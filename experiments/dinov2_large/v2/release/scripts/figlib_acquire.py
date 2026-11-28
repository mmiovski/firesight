"""Plan, stage, verify, and run explicitly bounded Globus batches."""
import argparse
import json
from pathlib import Path
import yaml

from firesight.data.figlib_acquisition import (
    initialize, read_json, record_verification, stage_batch, summary,
    verify_existing, verify_transfer,
)

REPO = Path(__file__).resolve().parents[1]


def local_path(value):
    path = Path(value)
    return path if path.is_absolute() else REPO / path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=REPO / 'configs/acquisition.yaml')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('plan', help='Initialize or check the frozen-input catalog; no HTTP')
    commands.add_parser('status', help='Summarize persistent state; no HTTP')
    stage = commands.add_parser('stage', help='Stage/reuse one batch; validation defaults to one archive under 200 MB')
    stage.add_argument('--sequence')
    stage.add_argument('--bulk', action='store_true', help='Only after the validation cycle and user review')
    stage.add_argument('--batch-bytes', type=int)
    stage.add_argument('--transfer-budget', type=int)
    stage.add_argument('--max-archives', type=int)
    verify = commands.add_parser('verify', help='On Delta: check transferred archives and write a new durable receipt')
    verify.add_argument('--manifest', type=Path, required=True)
    verify.add_argument('--manifest-sha256', required=True, help='Trusted hash printed on the Mac')
    verify.add_argument('--destination-root', type=Path)
    verify.add_argument('--receipt-directory', type=Path)
    verify.add_argument('--decode-jpegs', action='store_true', help='Decode every JPEG, one bounded image at a time, without extraction')
    adopt = commands.add_parser('verify-existing', help='On Delta: reverify an existing archive to avoid another download')
    adopt.add_argument('--sequence', required=True)
    adopt.add_argument('--archive', type=Path, required=True)
    adopt.add_argument('--sha256', required=True)
    adopt.add_argument('--catalog', type=Path)
    adopt.add_argument('--receipt-directory', type=Path)
    record = commands.add_parser('record', help='On Mac: import a trusted Delta verification receipt; never delete staging')
    record.add_argument('--receipt', type=Path, required=True)
    auto = commands.add_parser('automate', help='One restartable monitor step; cleanup requires a live Delta verification')
    auto.add_argument('--run-id', required=True)
    auto.add_argument('--max-batches', type=int, required=True)
    auto.add_argument('--sequences', nargs='+')
    auto.add_argument('--batch-bytes', type=int)
    auto.add_argument('--transfer-budget', type=int)
    auto.add_argument('--max-archives', type=int)
    auto.add_argument('--wait', action='store_true', help='Monitor sequentially until this bounded run completes')
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text())
    catalog = local_path(config['catalog'])
    if args.command == 'plan':
        result = summary(initialize(catalog, local_path(config['inventory']), local_path(config['eligibility'])))
    elif args.command == 'status':
        result = summary(read_json(catalog))
    elif args.command == 'stage':
        result = stage_batch(catalog, local_path(config['staging_root']), config['acquisition'],
                             args.sequence, args.bulk, args.batch_bytes, args.transfer_budget, args.max_archives)
    elif args.command == 'automate':
        import re
        from firesight.data.figlib_globus import automate
        if not re.fullmatch(r'[a-zA-Z0-9_-]+', args.run_id):
            raise ValueError('Unsafe run ID')
        def step():
            return automate(config, catalog, local_path(config['staging_root']),
                          catalog.parent / 'runs' / (args.run_id + '.json'),
                          max_batches=args.max_batches, sequences=args.sequences,
                          batch_bytes=args.batch_bytes, transfer_budget=args.transfer_budget,
                          max_archives=args.max_archives)
        result = step()
        if args.wait:
            import sys, time
            while not result['complete']:
                print(json.dumps({'run_id': args.run_id, 'status': result['status']}), file=sys.stderr, flush=True)
                time.sleep(10)
                result = step()
    elif args.command == 'record':
        result = record_verification(catalog, args.receipt)
    else:
        receipt_directory = args.receipt_directory or Path(config['delta_receipts'])
        if args.command == 'verify':
            path, receipt = verify_transfer(args.manifest, args.manifest_sha256,
                args.destination_root or Path(config['delta_destination']), receipt_directory,
                config['acquisition']['max_expanded_bytes'], args.decode_jpegs)
        else:
            path, receipt = verify_existing(args.catalog or catalog, args.sequence, args.archive,
                args.sha256, receipt_directory, config['acquisition']['max_expanded_bytes'])
        result = {'receipt_path': str(path), 'all_verified': receipt['all_verified'], 'files': receipt['files']}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
