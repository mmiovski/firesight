#!/usr/bin/env python3
"""Summarize decoded evidence and propose leakage guards; never assign labels/splits."""
import argparse
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import pandas as pd
from firesight.data.alignment_assessment import leakage_components
from firesight.data.figlib_acquisition import read_json,save_json,file_hash


def assess(metadata_root, split_guards, output):
    root=Path(metadata_root);summary=read_json(root/'extraction_summary.json')
    if summary['status']!='COMPLETE':raise ValueError('Extraction is incomplete')
    frame=pd.read_parquet(root/'image_catalog.parquet');duplicates=read_json(root/'duplicates.json');prior=read_json(split_guards)
    if len(frame)!=summary['raw_jpeg_members'] or frame['sequence_id'].nunique()!=summary['acquired_archives']:
        raise ValueError('Catalog completeness mismatch')
    if frame.duplicated(['object_id','member_path']).any():raise ValueError('Repeated literal member key')
    if not frame['smoke_label'].isna().all() or frame['benchmark_eligible'].any():raise ValueError('Unexpected promoted labels')
    groups=[{**group,'basis':kind} for kind in ['member_sha256','rgb_pixel_sha256','camera_epoch'] for group in duplicates[kind]['duplicate_groups']]
    guards=leakage_components(frame['sequence_id'].unique(),prior['components'],groups)
    pair_counts=defaultdict(Counter)
    for kind in ['member_sha256','rgb_pixel_sha256','camera_epoch']:
        for group in duplicates[kind]['duplicate_groups']:
            for a,b in combinations(sorted({r['sequence_id'] for r in group['images']}),2):pair_counts[(a,b)][kind]+=1
    conflicts=[]
    for group in duplicates['camera_epoch']['duplicate_groups']:
        if len({r['rgb_pixel_sha256'] for r in group['images'] if r.get('rgb_pixel_sha256') is not None})>1:
            conflicts.append(group)
    sequences=summary['sequence_continuity'];gaps={k:v['gaps_over_1_5x_median'] for k,v in sequences.items() if v['gaps_over_1_5x_median']}
    dimensions=Counter(f'{int(r.width)}x{int(r.height)}' for r in frame.itertuples() if r.decode_status=='passed')
    annotations=Counter(frame['annotation_status']);quarantines=Counter(frame['scientific_quarantine'].dropna())
    exif={k:int(frame[k].notna().sum()) for k in ['exif_datetime','exif_datetime_original','exif_offset_time_original']}
    report={'schema_version':1,'input_sha256':{str(p):file_hash(p) for p in [root/'extraction_summary.json',root/'image_catalog.parquet',root/'duplicates.json',Path(split_guards)]},
        'summary':{'jpeg_members':len(frame),'sequences':int(frame['sequence_id'].nunique()),'camera_ids':int(frame['camera_id'].nunique()),'missing_camera_members':int(frame['camera_id'].isna().sum()),'decode_failures':int((frame['decode_status']!='passed').sum()),
        'distinct_encoded_images':summary['distinct_encoded_images'],'distinct_decoded_rgb_arrays':summary['distinct_decoded_rgb_arrays'],'camera_epoch_keys':summary['camera_epoch_keys'],
        'duplicate_member_excess':len(frame)-summary['distinct_encoded_images'],'duplicate_pixel_excess':int(frame['decode_status'].eq('passed').sum())-summary['distinct_decoded_rgb_arrays'],
        'camera_epoch_groups_with_multiple_rgb_hashes':len(conflicts),'leakage_guard_components':len(guards['components']),'previous_guard_components':len(prior['components']),
        'multi_sequence_guard_components':sum(len(r['sequence_ids'])>1 for r in guards['components']),'sequences_with_gap_flags':len(gaps),'gap_flags':sum(len(v) for v in gaps.values()),
        'sequences_with_multiple_reference_epochs':sum(len(v['reference_epochs_s'])>1 for v in sequences.values()),'sequences_with_duplicate_epochs':sum(v['duplicate_epoch_members']>0 for v in sequences.values()),
        'sequences_without_reference_annotation':sum(not v['reference_epochs_s'] for v in sequences.values()),'grayscale_pixel_members':int(frame['pixels_are_grayscale'].fillna(False).sum()),'dimensions':dict(dimensions),'annotation_status_counts':dict(annotations),'scientific_quarantine_members':dict(quarantines),'exif_fields_present':exif,
        'first_filename_timestamp_utc':pd.Timestamp(int(frame['capture_epoch_s'].min()),unit='s',tz='UTC').isoformat(),'last_filename_timestamp_utc':pd.Timestamp(int(frame['capture_epoch_s'].max()),unit='s',tz='UTC').isoformat(),
        'independent_captures_certified':False,'independent_fires_certified':0,'frame_labels_adjudicated':0,'splits_assigned':False},
        'cross_sequence_observation_evidence':[{'sequence_ids':list(k),**dict(v)} for k,v in sorted(pair_counts.items())],
        'camera_epoch_conflicts':conflicts,'sequence_gap_flags':gaps,'proposed_leakage_guards':guards,
        'limitations':['Duplicate equality proves shared observations, not whole-archive identity or incident identity. Distinct encodings/pixels are not necessarily independent captures.','Filename epochs and publisher reference annotations are preserved; full-corpus burned-in-clock OCR is not performed.','Gap flags use cadence relative to each sequence median and are not claims of continuous video or confirmed missing source files.']}
    save_json(output,report)
    print(report['summary'])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--metadata-root',required=True);p.add_argument('--split-guards',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();assess(a.metadata_root,a.split_guards,a.output)
