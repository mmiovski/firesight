#!/usr/bin/env python3
"""Fetch, build, or independently validate the approved human-review packages."""
import argparse
import json
from pathlib import Path
from firesight.data.offline_review import assignments, fetch, build, validate_package

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['fetch', 'build', 'validate'])
    parser.add_argument('--reviewer', choices=['A', 'B', 'both'], default='both')
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    root = repo / 'data/interim/scaled_label_adjudication/v1/human_review'
    cache = repo / '.cache/reviewer_packages/v1'
    downloads = repo.parent
    if args.action == 'fetch':
        a, _ = assignments(root, 'A')
        b, _ = assignments(root, 'B')
        if a != b:
            raise ValueError('Reviewers have different assignments; explicitly reconcile before sharing a cache')
        fetch(a, cache, repo / '.cache/d')
    else:
        results = []
        for reviewer in ('A', 'B') if args.reviewer == 'both' else [args.reviewer]:
            if args.action == 'build':
                results.append(build(root, cache, downloads, reviewer))
            else:
                results.append(validate_package(downloads / f'FireSight_Reviewer_{reviewer}'))
        print(json.dumps(results, indent=2))
