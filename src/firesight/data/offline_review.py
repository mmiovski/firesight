"""Build hash-bound, independent, browser-only human review packages.

Native images are copied, never transformed. Original assignment CSVs are immutable.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shlex
import shutil
import subprocess
import tarfile
import time
import zipfile

from PIL import Image

REVIEW_FIELDS = {'reviewer_id', 'label', 'confidence', 'full_context_verified',
                 'blind_independent_review', 'rationale', 'reviewed_utc'}
ASSETS = Path(__file__).with_name('offline_review_assets')


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def safe_relative(value: str) -> str:
    p = PurePosixPath(value)
    if (not value or p.is_absolute() or any(x in {'', '.', '..'} for x in value.split('/'))
            or '\\' in value or '\x00' in value or any(ord(c) < 32 for c in value)):
        raise ValueError(f'Unsafe package path: {value!r}')
    return value


def assignments(root: Path, reviewer: str) -> tuple[list[dict], dict]:
    items, headers = [], {}
    for kind in ('positive', 'negative'):
        path = root / f'reviewer_{reviewer}_{kind}_blind.csv'
        with path.open(newline='', encoding='utf-8') as stream:
            reader = csv.DictReader(stream)
            headers[kind] = reader.fieldnames
            for row in reader:
                if None in row or any(row[k] for k in REVIEW_FIELDS):
                    raise ValueError('Assignment must have complete metadata and blank review fields')
                group = row['sequence_id'] if kind == 'positive' else row['interval_id']
                source = row['cache_path'] if kind == 'positive' else row['delta_native_path']
                filename = PurePosixPath(source).name
                relative = safe_relative(f'images/{kind}/{group}/{filename}')
                items.append({'kind': kind, 'group': group, 'path': relative,
                              'source_path': source, 'row': row})
    if len({x['row']['image_key'] for x in items}) != len(items):
        raise ValueError('Repeated assignment identity')
    if len({x['path'] for x in items}) != len(items):
        raise ValueError('Package path collision')
    return items, headers


REMOTE_TAR = r'''
import hashlib, json, pathlib, sys, tarfile
items=json.load(sys.stdin)
roots=[pathlib.Path('/work/hdd/bidb/mmiovski/firesight')]
for item in items:
 p=pathlib.Path(item['source_path'])
 if not any(p.resolve().is_relative_to(root) for root in roots) or not p.is_file() or p.is_symlink():
  raise ValueError('Source outside allowed dataset or not a regular file')
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''): h.update(block)
 if h.hexdigest()!=item['row']['member_sha256']: raise ValueError('Delta source checksum mismatch: '+item['row']['image_key'])
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|') as tar:
 for item in items:
  p=pathlib.Path(item['source_path']); info=tarfile.TarInfo(item['path'])
  info.size=p.stat().st_size; info.mode=0o644; info.mtime=0
  with p.open('rb') as f: tar.addfile(info,f)
'''


def unpack_verified(chunk: Path, items: list[dict], cache: Path) -> None:
    expected = {x['path']: x for x in items}
    with tarfile.open(chunk, 'r:') as tar:
        members = tar.getmembers()
        if (len(members) != len(expected) or {x.name for x in members} != set(expected)
                or any(not x.isfile() or x.size <= 0 or x.size > 100_000_000 for x in members)):
            raise ValueError('Unexpected, missing, unsafe, or oversized transferred member')
        for member in members:
            safe_relative(member.name)
            dest = cache / member.name
            if dest.exists():
                if sha256(dest) != expected[member.name]['row']['member_sha256']:
                    raise ValueError('Existing local image conflicts with assignment')
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            partial = dest.with_name(dest.name + '.transfer-part')
            with tar.extractfile(member) as source, partial.open('wb') as output:
                shutil.copyfileobj(source, output)
            if sha256(partial) != expected[member.name]['row']['member_sha256']:
                raise ValueError('Transferred member checksum mismatch')
            os.replace(partial, dest)


def fetch(items: list[dict], cache: Path, socket: Path, chunk_size: int = 60) -> None:
    """Restartable read-only transfer through the user's existing SSH master only."""
    cache.mkdir(parents=True, exist_ok=True)
    pending = []
    for x in items:
        path = cache / x['path']
        if path.exists():
            if sha256(path) != x['row']['member_sha256']:
                raise ValueError('Retained local payload checksum mismatch; will not overwrite')
        else:
            pending.append(x)
    ssh = ['ssh', '-S', str(socket), '-o', 'BatchMode=yes', '-o', 'ProxyCommand=false',
           '-o', 'ConnectTimeout=15', 'mmiovski@login.delta.ncsa.illinois.edu']
    # Missing socket or any SSH failure stops; never initiates a replacement master.
    if not socket.exists():
        raise RuntimeError('Existing Delta SSH ControlMaster is unavailable')
    for start in range(0, len(pending), chunk_size):
        batch = pending[start:start + chunk_size]
        chunk = cache / 'transfer.tar.part'
        before = time.monotonic()
        command = 'timeout --kill-after=10s 600s /u/mmiovski/firesight/.venv/bin/python -c ' + shlex.quote(REMOTE_TAR)
        with chunk.open('wb') as out:
            result = subprocess.run(ssh + [command], input=json.dumps(batch).encode(), stdout=out,
                                    stderr=subprocess.PIPE, timeout=630, check=False)
        if result.returncode:
            raise RuntimeError('Delta transfer stopped: ' + result.stderr.decode(errors='replace')[-2000:])
        unpack_verified(chunk, batch, cache)
        chunk.unlink()  # Only this builder's temporary transfer container.
        receipt = {'finished_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                   'source': 'Delta via existing SSH ControlMaster',
                   'count': len(batch), 'elapsed_s': round(time.monotonic() - before, 3),
                   'images': [{'image_key': x['row']['image_key'], 'sha256': x['row']['member_sha256'],
                               'source_path': x['source_path'], 'bytes': (cache / x['path']).stat().st_size}
                              for x in batch]}
        with (cache / 'transfer_receipts.jsonl').open('a') as log:
            log.write(json.dumps(receipt) + '\n')
        print(f'Transferred and checksum-verified {start + len(batch)}/{len(pending)} missing images', flush=True)


def inspect_image(path: Path, expected_sha: str) -> dict:
    if sha256(path) != expected_sha:
        raise ValueError(f'Image checksum mismatch: {path}')
    with Image.open(path) as im:
        if im.format != 'JPEG':
            raise ValueError('Assigned image is not JPEG')
        im.verify()
    with Image.open(path) as im:
        im.load()
        width, height = im.size
        pixel_sha = hashlib.sha256(f'{im.size}:RGB:'.encode() + im.convert('RGB').tobytes()).hexdigest()
    return {'width': width, 'height': height, 'bytes': path.stat().st_size,
            'decoded_rgb_sha256': pixel_sha}


README = '''FIRESIGHT — REVIEWER {reviewer}

START
Download this ZIP completely from Google Drive. Unzip it into a local folder;
do not review inside Drive's preview or inside the ZIP. Keep all files together.
Double-click index.html (or open it in Chrome, Edge, Firefox or Safari).
No installation, Python, server, internet or Delta connection is required.

YOUR ASSIGNMENT
921 sequence frames and 747 candidate-interval frames (1,668 total), full resolution.
Both reviewers independently assess the same assignments. Collection titles and
filenames describe acquisition provenance, NOT a correct smoke label. No AI labels
or other reviewer decisions are included. Work independently before adjudication.

REVIEW
Choose a sequence/interval. Use Previous / Next (or arrow keys), Fit, 100%, zoom
buttons, mouse wheel and drag-to-pan. Open original image shows the native file.
Inspect neighboring frames to assess context. All timestamps displayed are UTC
source timestamps; do not correct clocks or infer a universal smoke-onset time.

Choose one label, confidence, and concise notes for each image:
  Smoke present: a visible smoke plume; flame alone is not a smoke label.
  No visible smoke: no plume visible in an adequately observable field of view.
  Uncertain: cloud/fog/haze/glare/darkness/blur/faint plume/timing ambiguity.
Use uncertain for low-confidence decisions. Notes should describe the evidence or
ambiguity. Check the full-frame/context and independent-review confirmations only
when true. Neither confirmation is automatically selected. An assessment counts
as filled with label, confidence and notes; filled is not independent certification.
A no-visible-smoke frame does not certify an interval as fire-free or rule out a
regional incident. Do not infer fire-free camera-hours from these sparse frames.

SAVE AND RETURN
Edits autosave in this browser when supported. Browser storage can be lost when
the folder/profile changes or the browser is cleared; it is NOT the portable copy.
At every break click Save progress file; check that the JSON actually downloaded.
Next session, reopen index.html and Restore progress from that JSON if needed.
Only a backup bound to Reviewer {reviewer}'s exact assignments can be restored.
Restoring replaces current browser assessments after confirmation. Never exchange
progress or decisions with the other reviewer before both reviews are finalized.

Click Export label CSVs to download the positive and negative CSVs. If the browser
blocks the second download, use the two separate download buttons that appear.
Partial exports are permitted and retain blank unreviewed rows; completed exports
require every assigned row to have label, confidence and notes. The export preserves
original column names/order, identifiers, hashes and source paths. Notes may contain
commas or line breaks. Do not edit metadata columns or use spreadsheets to resave IDs.
Return BOTH exported CSVs and your latest progress JSON to the project owner. No
need to resend images. Keep a backup until your returned files have been verified.

FILES
original_labels/: your original blank positive and negative CSVs, byte-for-byte.
images/: native JPEGs grouped by sequence or candidate interval, never resized.
assignment_manifest.json: image IDs, checksums, native dimensions and portable paths.
validation.json: preparation checks; package_checksums.sha256: package file hashes.
data.js / core.js / app.js / styles.css: offline interface, no external dependencies.
The original CSV source paths point to acquisition locations. The interface uses
portable image paths instead; do not change those original CSV values.

ATTRIBUTION
Images courtesy of HPWREN, University of California San Diego.
https://www.hpwren.ucsd.edu/ · https://www.hpwren.ucsd.edu/cc.html
FIgLib: Dewangan et al., Remote Sensing (2022), 14(4), 1007.
Copyright Regents of the University of California. JPEG bytes are unchanged.
Retain HPWREN attribution and watermarks; HPWREN imagery is shared under its
Creative Commons Attribution–NonCommercial conditions (CC BY-NC 4.0). Review is
research annotation. License: https://creativecommons.org/licenses/by-nc/4.0/
Required publication disclaimer: “HPWREN data are not intended to be used as a
decision-making tool, or as a replacement for such tools.”
'''


def build(root: Path, cache: Path, downloads: Path, reviewer: str) -> dict:
    items, headers = assignments(root, reviewer)
    counts = {k: sum(x['kind'] == k for x in items) for k in headers}
    if counts != {'positive': 921, 'negative': 747}:
        raise ValueError('Unexpected approved assignment counts')
    dest = downloads / f'FireSight_Reviewer_{reviewer}'
    zip_path = dest.with_suffix('.zip')
    if dest.exists() or zip_path.exists():
        raise FileExistsError('Refusing to overwrite an existing review package')
    csv_hashes = {k: sha256(root / f'reviewer_{reviewer}_{k}_blind.csv') for k in headers}
    package_id = hashlib.sha256(json.dumps({'reviewer': reviewer, 'csv_sha256': csv_hashes}, sort_keys=True).encode()).hexdigest()
    payload = {'schema': 'firesight-offline-package-v1', 'package_id': package_id,
               'reviewer_id': f'reviewer_{reviewer}', 'headers': headers,
               'original_csv_sha256': csv_hashes, 'items': []}
    dest.mkdir()
    for i, item in enumerate(items):
        info = inspect_image(cache / item['path'], item['row']['member_sha256'])
        if item['row'].get('rgb_pixel_sha256') and info['decoded_rgb_sha256'] != item['row']['rgb_pixel_sha256']:
            raise ValueError('Decoded image differs from prepared catalog')
        target = dest / item['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cache / item['path'], target)  # Independent package-owned bytes.
        payload['items'].append({k: v for k, v in {**item, **info}.items() if k != 'source_path'})
        if (i + 1) % 200 == 0:
            print(f'Reviewer {reviewer}: decoded and copied {i+1}/{len(items)} images', flush=True)
    (dest / 'original_labels').mkdir()
    for kind in headers:
        source = root / f'reviewer_{reviewer}_{kind}_blind.csv'
        shutil.copyfile(source, dest / 'original_labels' / source.name)
    for name in ('index.html', 'core.js', 'app.js', 'styles.css'):
        shutil.copyfile(ASSETS / name, dest / name)
    (dest / 'README.txt').write_text(README.format(reviewer=reviewer), encoding='utf-8')
    manifest_text = json.dumps(payload, ensure_ascii=True, indent=2) + '\n'
    (dest / 'assignment_manifest.json').write_text(manifest_text)
    # Classic script works on file:// without fetch, a server or CORS exceptions.
    (dest / 'data.js').write_text('window.FIRESIGHT_PACKAGE = ' + json.dumps(payload, ensure_ascii=True) + ';\n')
    validation = {'schema': 'firesight-offline-validation-v1', 'reviewer_id': payload['reviewer_id'],
                  'package_id': package_id, 'image_counts': counts, 'total_images': len(items),
                  'original_csv_sha256': csv_hashes, 'all_native_jpeg_decoded': True,
                  'all_member_sha256_match': True, 'preliminary_labels_included': False,
                  'image_bytes': sum(x['bytes'] for x in payload['items'])}
    (dest / 'validation.json').write_text(json.dumps(validation, indent=2) + '\n')
    checks = {p.relative_to(dest).as_posix(): sha256(p) for p in sorted(dest.rglob('*')) if p.is_file()}
    (dest / 'package_checksums.sha256').write_text(''.join(f'{h}  {p}\n' for p, h in checks.items()))
    with zipfile.ZipFile(zip_path, 'x', allowZip64=True) as z:
        for file in sorted(dest.rglob('*')):
            if file.is_file():
                z.write(file, dest.name + '/' + file.relative_to(dest).as_posix(),
                        compress_type=zipfile.ZIP_STORED if file.suffix.lower() == '.jpg' else zipfile.ZIP_DEFLATED)
    validation['zip_bytes'] = zip_path.stat().st_size
    validation['zip_sha256'] = sha256(zip_path)
    print(json.dumps(validation), flush=True)
    return validation


def validate_package(dest: Path) -> dict:
    p = json.loads((dest / 'assignment_manifest.json').read_text())
    items = p['items']
    expected = {x['path'] for x in items}
    actual = {x.relative_to(dest).as_posix() for x in (dest / 'images').rglob('*') if x.is_file()}
    if expected != actual or len(items) != len(expected):
        raise ValueError('Package image membership mismatch')
    for item in items:
        info = inspect_image(dest / item['path'], item['row']['member_sha256'])
        if any(info[k] != item[k] for k in info):
            raise ValueError('Image validation changed')
    for kind, digest in p['original_csv_sha256'].items():
        if sha256(dest / 'original_labels' / f'{p["reviewer_id"]}_{kind}_blind.csv') != digest:
            raise ValueError('Original CSV changed')
    for line in (dest / 'package_checksums.sha256').read_text().splitlines():
        digest, relative = line.split('  ', 1)
        safe_relative(relative)
        if sha256(dest / relative) != digest:
            raise ValueError('Package file changed: ' + relative)
    zip_path = dest.with_suffix('.zip')
    with zipfile.ZipFile(zip_path) as z:
        if z.testzip() is not None:
            raise ValueError('ZIP CRC failure')
        files = {x.relative_to(dest).as_posix() for x in dest.rglob('*') if x.is_file()}
        if set(z.namelist()) != {dest.name + '/' + x for x in files}:
            raise ValueError('ZIP membership mismatch')
        for relative in files:
            with z.open(dest.name + '/' + relative) as f:
                h = hashlib.sha256()
                for b in iter(lambda: f.read(1048576), b''):
                    h.update(b)
            if h.hexdigest() != sha256(dest / relative):
                raise ValueError('ZIP payload mismatch')
    return {'reviewer_id': p['reviewer_id'], 'images': len(items),
            'image_bytes': sum(x['bytes'] for x in items), 'zip_bytes': zip_path.stat().st_size,
            'zip_sha256': sha256(zip_path), 'validated': True}
