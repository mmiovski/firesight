"""A mixed, label-blind follow-up package with unchanged full-frame context."""
from __future__ import annotations
import hashlib
import html
import json
from pathlib import Path
import shutil
import zipfile
from .human_review_import import load_json, immutable, csv_bytes, save
from .offline_review import ASSETS, sha256, safe_relative


def build_followup(analysis_root, original_package, destination):
    root, source, dest = map(Path, (analysis_root, original_package, destination))
    prior = load_json(source / 'assignment_manifest.json')
    diffs = load_json(root / 'restricted/disagreements.json')
    sample = load_json(root / 'restricted/consistency_sample.json')['items']
    wanted = {x['image_key'] for x in diffs + sample}
    # Membership reasons and previous labels stay in the owner's restricted analysis.
    items = [x for x in prior['items'] if x['row']['image_key'] in wanted]
    if len(items) != len(wanted):
        raise ValueError('Unassigned follow-up image')
    zip_path = dest.with_suffix('.zip')
    if dest.exists() or zip_path.exists():
        raise FileExistsError('Existing follow-up package must be preserved')
    dest.mkdir()
    reviewer = 'reviewer_A'
    rows_by_kind = {kind: [x['row'] for x in items if x['kind'] == kind] for kind in ['positive', 'negative']}
    original_csvs = {kind: csv_bytes(rows, prior['headers'][kind]) for kind, rows in rows_by_kind.items()}
    hashes = {kind: hashlib.sha256(body).hexdigest() for kind, body in original_csvs.items()}
    package = {'schema': 'firesight-offline-package-v1', 'reviewer_id': reviewer,
               'reviewer_identity_status': 'Reviewer A repeated blinded QC; same person, not a second independent human',
               'package_id': hashlib.sha256(json.dumps({'reviewer': 'A', 'csv_sha256': hashes}, sort_keys=True).encode()).hexdigest(),
               'headers': prior['headers'], 'original_csv_sha256': hashes, 'items': []}
    groups = sorted({x['group'] for x in prior['items']})
    context_paths = {group: f'context/group-{i:02d}.html' for i, group in enumerate(groups, 1)}
    checks = []
    for item in prior['items']:
        relative = safe_relative(item['path'])
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
        if sha256(target) != item['row']['member_sha256']:
            raise ValueError('Changed follow-up context image')
        checks.append({'path': relative, 'member_sha256': item['row']['member_sha256'], 'bytes': target.stat().st_size})
    for x in items:
        package['items'].append({**x, 'context_path': context_paths[x['group']]})
    for kind, body in original_csvs.items():
        immutable(dest / 'original_labels' / f'{reviewer}_{kind}_blind.csv', body)
    for name in ['index.html', 'styles.css', 'core.js', 'app.js']:
        shutil.copyfile(ASSETS / name, dest / name)
    save(dest / 'assignment_manifest.json', package)
    immutable(dest / 'data.js', 'window.FIRESIGHT_PACKAGE = ' + json.dumps(package, ensure_ascii=True) + ';\n')
    for group, relative in context_paths.items():
        body = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Unlabelled temporal context</title>',
                '<style>body{font:16px system-ui;margin:24px;background:#f3f5f2}article{display:inline-block;vertical-align:top;width:320px;margin:8px}img{width:320px}p{overflow-wrap:anywhere;font-size:13px}</style>',
                '<h1>Unlabelled sequence / interval context</h1>',
                '<p>Context only. No previous decisions are shown. Click an image for its original full resolution. Label only assigned frames in the review interface.</p>',
                '<p>' + html.escape(group) + '</p>']
        for item in prior['items']:
            if item['group'] != group:
                continue
            from urllib.parse import quote
            url = '../' + '/'.join(quote(c, safe='') for c in item['path'].split('/'))
            name = html.escape(item['path'].split('/')[-1])
            body.append(f'<article><a href="{url}" target="_blank"><img src="{url}" loading="lazy" alt="Native frame {name}"></a><p>{name}<br>UTC epoch: {item["row"]["capture_epoch_s"]}</p></article>')
        immutable(dest / relative, '\n'.join(body) + '</html>\n')
    text = f'''FIRESIGHT — BLINDED FOLLOW-UP REVIEW

Unzip the entire folder and open index.html in Chrome. No Python, server, Delta
or internet is required. This package assigns {len(items)} frames for a mixed
quality-control review and includes all 1,668 original frames as unlabelled context.
Only assigned frames require labels. Use “View full unlabelled sequence / interval
context” to inspect neighboring images, then return to the main interface.

Do not open previous label files or discuss other reviewers' decisions while
reviewing. No earlier labels, confidence, notes, comparison outcomes, or selection
reasons are included. Collection names are acquisition provenance, not answers.

This is a second pass by Reviewer A, using a separate progress binding. It measures
within-person consistency, NOT agreement between two independent humans. Keep your
previous labels and all AI decisions out of view. No second human is required for
this QC pass. The independence checkbox concerns blinded working conditions; it
does not create a second person or certify any benchmark. If someone else performs
this pass, tell the owner their actual identity before the result is imported.

Choose smoke_present, no_visible_smoke, or uncertain; record confidence and notes.
Inspect the full frame at 100%/zoom and temporal context. Cloud, fog, glare, darkness,
obscuration and ambiguous faint plumes may require uncertain. Low-confidence labels
must be uncertain. Check confirmations only when true. Do not correct source clocks,
choose a global smoke onset, label unassigned context frames, or certify whole
intervals from sampled absence. Absence of visible smoke is not proof of no fire.

At each break click Save progress file and retain the JSON. Browser autosave alone
is not portable. Restore progress with that JSON after moving folders or changing
browser. Export both positive and negative CSVs when done (allow both downloads,
or use the separate buttons shown). Return both CSVs, the progress JSON, confirmation
that Reviewer A performed this repeat pass (or disclose a different actual person).
The original metadata columns, identifiers and hashes must remain unchanged.

Images courtesy of HPWREN, University of California San Diego.
https://www.hpwren.ucsd.edu/ · https://www.hpwren.ucsd.edu/cc.html
CC BY-NC 4.0: https://creativecommons.org/licenses/by-nc/4.0/ . JPEGs unchanged;
credits and watermarks preserved. FIgLib: Dewangan et al. (2022), Remote Sensing
14(4),1007. “HPWREN data are not intended to be used as a decision-making tool,
or as a replacement for such tools.”
'''
    immutable(dest / 'README.txt', text)
    save(dest / 'context_manifest.json', {'native_images': checks, 'previous_labels_included': False})
    file_hashes = {p.relative_to(dest).as_posix(): sha256(p) for p in sorted(dest.rglob('*')) if p.is_file()}
    immutable(dest / 'package_checksums.sha256', ''.join(f'{h}  {name}\n' for name, h in file_hashes.items()))
    with zipfile.ZipFile(zip_path, 'x') as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():
                z.write(p, dest.name + '/' + p.relative_to(dest).as_posix(), compress_type=zipfile.ZIP_STORED if p.suffix == '.jpg' else zipfile.ZIP_DEFLATED)
    # ZIP payload identity covers all native images; their unchanged bytes were
    # fully decoded in the original package and just rehashed above.
    with zipfile.ZipFile(zip_path) as z:
        if z.testzip():
            raise ValueError('Follow-up ZIP CRC failed')
        if set(z.namelist()) != {dest.name + '/' + p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()}:
            raise ValueError('Follow-up ZIP membership failed')
        for name, digest in file_hashes.items():
            if hashlib.sha256(z.read(dest.name + '/' + name)).hexdigest() != digest:
                raise ValueError('Follow-up ZIP member checksum failed')
    receipt = {'assigned_frames': len(items), 'positive_frames': len(rows_by_kind['positive']),
               'negative_frames': len(rows_by_kind['negative']), 'context_native_frames': len(prior['items']),
               'previous_labels_included': False, 'same_human_repeat_review': True, 'independent_human_count_added': 0,
               'zip_path': str(zip_path), 'zip_bytes': zip_path.stat().st_size,
               'zip_sha256': sha256(zip_path), 'package_id': package['package_id']}
    save(root / 'followup_packages' / dest.name / 'receipt.json', receipt)
    return receipt
