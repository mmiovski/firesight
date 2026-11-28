"""Lightweight destination guards/verification, called through an existing SSH master."""
import argparse
import json
import shutil
import subprocess
import sys
from firesight.data.figlib_globus import delta_preflight, delta_verify, now, quota_headroom, publish_catalog, file_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog='Read one operation payload as JSON from standard input')
    parser.add_argument('operation', choices=['preflight', 'verify', 'revision-evidence', 'ledger', 'capacity'])
    mode = parser.parse_args().operation
    payload = json.load(sys.stdin)
    if mode == 'preflight':
        result = delta_preflight(payload)
    elif mode == 'verify':
        result = delta_verify(payload)
    elif mode == 'revision-evidence':
        from firesight.data.figlib_listing_revision import store_evidence
        result = store_evidence(payload)
    elif mode == 'ledger':
        result = publish_catalog(payload)
    elif mode == 'capacity':
        quota = subprocess.run(['quota'], text=True, capture_output=True, timeout=15, check=True).stdout
        free = shutil.disk_usage(payload['destination_root']).free
        if free < payload['expected_bytes'] + payload['reserve_bytes']:
            raise ValueError('Insufficient filesystem free space')
        result = {'checked_utc': now(), 'filesystem_free_bytes': free,
                  'quotas': [quota_headroom(quota, payload['data_quota_root'], payload['expected_bytes'], 100, payload['reserve_bytes']),
                             quota_headroom(quota, payload['receipt_quota_root'], 1_000_000, 10, payload['reserve_bytes'])]}
        if payload.get('catalog_path'):
            result['catalog_sha256'] = file_hash(payload['catalog_path'])
    else:
        raise ValueError('Unknown guard operation')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
