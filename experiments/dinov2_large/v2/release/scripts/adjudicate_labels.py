#!/usr/bin/env python3
"""Reproduce Task 8 assessment from retained sources and actual observations."""
import argparse,json
from firesight.data.label_adjudication import build_assessment
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--preparation-root',default='data/interim/dataset_preparation/v1');p.add_argument('--adjudication-root',default='data/interim/label_adjudication/v1');a=p.parse_args()
 print(json.dumps(build_assessment(a.preparation_root,a.adjudication_root),indent=2))
