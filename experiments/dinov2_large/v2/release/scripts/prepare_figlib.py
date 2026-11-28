#!/usr/bin/env python3
"""Extract acquired FIgLib evidence on an allocated Delta compute node."""
import argparse
from firesight.data.dataset_preparation import run_extraction

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--catalog',required=True);p.add_argument('--cache-root',required=True)
    p.add_argument('--metadata-root',required=True);p.add_argument('--workers',type=int,default=8);p.add_argument('--limit',type=int)
    a=p.parse_args();run_extraction(a.catalog,a.cache_root,a.metadata_root,workers=a.workers,limit=a.limit)
