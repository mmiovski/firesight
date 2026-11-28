"""Review package identity, safe transfers, and browser interchange regressions."""
import csv
import io
import json
from pathlib import Path
import subprocess
import shutil
import tarfile

from PIL import Image
import pytest

from firesight.data.offline_review import (
    ASSETS, REVIEW_FIELDS, assignments, inspect_image, safe_relative, sha256, unpack_verified,
)


def jpeg(tmp_path):
    p = tmp_path / 'sample.jpg'
    Image.new('RGB', (24, 18), '#456789').save(p, 'JPEG')
    return p


def test_native_decode_and_checksum(tmp_path):
    p = jpeg(tmp_path)
    info = inspect_image(p, sha256(p))
    assert (info['width'], info['height']) == (24, 18)
    with pytest.raises(ValueError, match='checksum'):
        inspect_image(p, '0' * 64)
    bad = tmp_path / 'bad.jpg'
    bad.write_bytes(b'not an image')
    with pytest.raises(Exception):
        inspect_image(bad, sha256(bad))


@pytest.mark.parametrize('p', ['../bad', '/absolute', 'a/../b', 'a//b', 'a/./b', 'a\\b', 'a/\x00b', 'a/\nb'])
def test_unsafe_path(p):
    with pytest.raises(ValueError):
        safe_relative(p)


def test_literal_filename_preserved():
    name = 'images/positive/a/123_%%2B001.jpg'
    assert safe_relative(name) == name


def make_tar(tmp_path, members):
    path = tmp_path / 'chunk.tar'
    with tarfile.open(path, 'w') as tar:
        for name, data, kind in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.type = kind
            tar.addfile(info, io.BytesIO(data))
    return path


def test_transfer_exacts_and_recovery(tmp_path):
    p = jpeg(tmp_path)
    relative = 'images/positive/s/native%%2B.jpg'
    items = [{'path': relative, 'row': {'member_sha256': sha256(p)}}]
    chunk = make_tar(tmp_path, [(relative, p.read_bytes(), tarfile.REGTYPE)])
    cache = tmp_path / 'cache'
    unpack_verified(chunk, items, cache)
    assert (cache / relative).read_bytes() == p.read_bytes()
    unpack_verified(chunk, items, cache)  # Safe repeat, verified bytes are retained.
    (cache / relative).write_bytes(b'conflict')
    with pytest.raises(ValueError, match='conflicts'):
        unpack_verified(chunk, items, cache)
    assert (cache / relative).read_bytes() == b'conflict'


@pytest.mark.parametrize('case', ['missing', 'unexpected', 'symlink', 'duplicate', 'changed'])
def test_transfer_rejects_incomplete_or_conflicting_members(tmp_path, case):
    p = jpeg(tmp_path)
    relative = 'images/positive/s/native.jpg'
    items = [{'path': relative, 'row': {'member_sha256': sha256(p)}}]
    members = [(relative, p.read_bytes(), tarfile.REGTYPE)]
    if case == 'missing':
        members = []
    elif case == 'unexpected':
        members += [('images/extra.jpg', p.read_bytes(), tarfile.REGTYPE)]
    elif case == 'symlink':
        members[0] = (relative, b'', tarfile.SYMTYPE)
    elif case == 'duplicate':
        members *= 2
    elif case == 'changed':
        members[0] = (relative, b'changed', tarfile.REGTYPE)
    chunk = make_tar(tmp_path, members)
    with pytest.raises(ValueError):
        unpack_verified(chunk, items, tmp_path / 'cache')
    assert not (tmp_path / 'cache' / relative).exists()


def test_actual_assignments_blank_equal_and_complete():
    root = Path(__file__).resolve().parents[1] / 'data/interim/scaled_label_adjudication/v1/human_review'
    if not root.exists():
        pytest.skip('Immutable local human assignments are not installed')
    a, ah = assignments(root, 'A')
    b, bh = assignments(root, 'B')
    assert a == b and ah == bh
    assert len(a) == 1668
    assert sum(x['kind'] == 'positive' for x in a) == 921
    assert sum(x['kind'] == 'negative' for x in a) == 747
    assert all(not x['row'][k] for x in a for k in REVIEW_FIELDS)


@pytest.mark.skipif(shutil.which('node') is None, reason='Optional browser-core tests need Node.js')
def test_browser_csv_backup_and_reviewer_isolation(tmp_path):
    """Run the exact shipped browser interchange code, parse its CSV with Python."""
    core = ASSETS / 'core.js'
    program = r'''
const assert=require('node:assert/strict'),C=require(process.argv[1]);
const row={image_key:'id:literal%%2B.jpg',member_sha256:'abc',cache_path:'/original/unchanged',reviewer_id:'',label:'',confidence:'',full_context_verified:'',blind_independent_review:'',rationale:'',reviewed_utc:''};
const p={package_id:'A-binding',reviewer_id:'reviewer_A',headers:{positive:Object.keys(row)},items:[{kind:'positive',row}]};
const value={reviewer_id:'reviewer_A',label:'uncertain',confidence:'low',full_context_verified:'true',blind_independent_review:'true',rationale:'Cloud, "haze"\nΔ second line',reviewed_utc:'2026-11-12T12:00:00.000Z'};
assert.equal(C.complete(value),true);
assert.equal(C.complete({...value,label:'smoke_present'}),false);
assert.equal(C.complete({...value,rationale:''}),false);
const rr={[row.image_key]:value};
const backup=C.backup(p,rr);
assert.deepEqual(C.validateBackup(JSON.parse(JSON.stringify(backup)),p),rr);
assert.throws(()=>C.validateBackup(backup,{...p,reviewer_id:'reviewer_B'}));
assert.throws(()=>C.validateBackup(backup,{...p,package_id:'changed-assignment'}));
let changed=JSON.parse(JSON.stringify(backup));changed.reviews[row.image_key].member_sha256='changed';assert.throws(()=>C.validateBackup(changed,p));
changed=JSON.parse(JSON.stringify(backup));changed.reviews.unknown=changed.reviews[row.image_key];assert.throws(()=>C.validateBackup(changed,p));
assert.throws(()=>C.checkReview({...value,label:'AI_suggested'},p.reviewer_id));
assert.throws(()=>C.checkReview({...value,reviewer_id:'reviewer_B'},p.reviewer_id));
assert.throws(()=>C.checkReview({...value,full_context_verified:'yes'},p.reviewer_id));
assert.throws(()=>C.checkReview({...value,reviewed_utc:'yesterday'},p.reviewer_id));
assert.throws(()=>C.checkReview({...value,extra:'field'},p.reviewer_id));
process.stdout.write(JSON.stringify({csv:C.exportCSV(p,'positive',rr),blank:C.exportCSV(p,'positive',{})}));
'''
    r = subprocess.run(['node', '-e', program, str(core.resolve())], capture_output=True, text=True, check=True)
    result = json.loads(r.stdout)
    row = list(csv.DictReader(io.StringIO(result['csv'])))[0]
    assert row['rationale'] == 'Cloud, "haze"\nΔ second line'
    assert row['image_key'] == 'id:literal%%2B.jpg'
    assert row['cache_path'] == '/original/unchanged'
    assert row['label'] == 'uncertain'
    blank = list(csv.DictReader(io.StringIO(result['blank'])))[0]
    assert all(blank[k] == '' for k in REVIEW_FIELDS)


def test_browser_assets_no_server_or_external_dependency():
    html = (ASSETS / 'index.html').read_text()
    app = (ASSETS / 'app.js').read_text()
    assert 'connect-src \'none\'' in html
    assert 'data.js' in html and 'core.js' in html
    assert 'fetch(' not in app and 'XMLHttpRequest' not in app
    assert 'encodeURIComponent' in app
    assert 'localStorage.setItem' in app and 'validateBackup' in app
    assert 'full_context_verified' in app and 'blind_independent_review' in app


@pytest.mark.skipif(shutil.which('node') is None, reason='Optional browser-core tests need Node.js')
@pytest.mark.parametrize('reviewer', ['A', 'B'])
def test_complete_actual_assignment_csv_roundtrip(reviewer):
    """Fill disposable test labels only; never write decisions to real assignments."""
    root = Path(__file__).resolve().parents[1] / 'data/interim/scaled_label_adjudication/v1/human_review'
    if not root.exists():
        pytest.skip('Immutable human assignments not installed')
    items, headers = assignments(root, reviewer)
    package = {'package_id': 'TEST_ONLY_' + reviewer, 'reviewer_id': 'reviewer_' + reviewer,
               'headers': headers, 'items': items}
    program = r'''
const C=require(process.argv[1]),assert=require('node:assert/strict');
let input='';process.stdin.on('data',x=>input+=x);process.stdin.on('end',()=>{
 const p=JSON.parse(input),reviews={};
 for(const x of p.items) reviews[x.row.image_key]={reviewer_id:p.reviewer_id,label:'uncertain',confidence:'low',full_context_verified:'false',blind_independent_review:'false',rationale:'TEST ONLY, "not a scientific decision"\nΔ / smoke?',reviewed_utc:'2026-11-12T12:00:00.000Z'};
 const saved=C.backup(p,reviews), restored=C.validateBackup(JSON.parse(JSON.stringify(saved)),p);
 assert(p.items.every(x=>C.complete(restored[x.row.image_key])));
 process.stdout.write(JSON.stringify({positive:C.exportCSV(p,'positive',restored),negative:C.exportCSV(p,'negative',restored)}));
});
'''
    r = subprocess.run(['node', '-e', program, str((ASSETS / 'core.js').resolve())],
                       input=json.dumps(package), capture_output=True, text=True, check=True)
    exported = json.loads(r.stdout)
    for kind, count in [('positive', 921), ('negative', 747)]:
        reader = csv.DictReader(io.StringIO(exported[kind]))
        rows = list(reader)
        assert reader.fieldnames == headers[kind]
        assert len(rows) == count
        original = [x['row'] for x in items if x['kind'] == kind]
        for old, new in zip(original, rows, strict=True):
            assert all(new[k] == old[k] for k in headers[kind] if k not in REVIEW_FIELDS)
            assert new['reviewer_id'] == 'reviewer_' + reviewer
            assert new['label'] == 'uncertain'
            assert new['rationale'] == 'TEST ONLY, "not a scientific decision"\nΔ / smoke?'
