"""Run one bounded FIgLib archive probe using transferred, pinned metadata."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import yaml
from firesight.data.archive_probe import probe
from firesight.data.figlib import inspect_sequence
from figlib_feasibility import REPO,locations

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--seed-only',action='store_true',help='Checkpoint only the first MiB to test resuming in a later run')
    args=parser.parse_args();config=yaml.safe_load(args.config.read_text());stage,raw=locations(config)
    settings=config['archive_probe'];sid=settings['sequence_id']
    inventory=json.loads((stage/'feasibility/archive_inventory.json').read_text())
    row=next(r for r in inventory['sequences'] if r['sequence_id']==sid)
    html=stage/'feasibility/discovery/sequences'/f'{sid}.html'
    if sha256(html.read_bytes()).hexdigest()!=row['listing_html_sha256']:raise ValueError('Pinned sequence listing changed')
    frames=inspect_sequence(html.read_text(),row['sequence_url'])['images']
    result=probe(row['archives'][0],frames,raw/'figlib_archive_probe',stage/'delta_preparation',
                 seed_only=args.seed_only,max_transfer_bytes=settings['max_transfer_bytes'],seed_bytes=settings['seed_bytes'],
                 max_uncompressed_bytes=settings['max_uncompressed_bytes'],sample_offsets=settings['sample_offsets_s'])
    print(json.dumps(result,indent=2,sort_keys=True))
