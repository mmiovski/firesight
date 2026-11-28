"""One exact, evidence-pinned raw-preservation policy; no general parser changes."""
from hashlib import sha256
from pathlib import PurePosixPath
import json
import tarfile

from .figlib import parse_image

POLICY_ID = 'figlib-bernardo-literal-aliases-v1'
SID = '20250801_BernardoFire_bl-n-mobo-c'
OBJECT_ID = '2ddc006983e4420c2101f77d'
ARCHIVE_SHA256 = 'ed5981043fee41cd03b1fa6f51d0b2762886c3c9606524770332a505b2e8d5b0'
MANIFEST_SHA256 = 'c57fdc89884f4f7e4215961051bcad7d3ad4cd0aae5889b3d39005d2014eccdb'
LISTING_SHA256 = 'c42df5fbf05a5bb7a2ed5ff9cccb598f8f1219eeb9273b64942ffcf4ab766457'
SOURCE_IDENTITY = {'url': f'https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/{SID}.tgz',
                   'bytes': 76174646, 'etag': '"bdf972e65ccefd19386503d52706ac53-10"'}
LAST_MODIFIED = 'Sat, 02 Aug 2025 00:21:08 GMT'
QUARANTINE = 'bernardo_literal_alias_offsets_unresolved'


def canonical_hash(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError('BernardoFire preservation policy: ' + message)


def checked_manifest(record):
    manifest = record.get('raw_member_preservation')
    require(isinstance(manifest, dict) and canonical_hash(manifest) == MANIFEST_SHA256,
            'missing or changed pinned raw-member manifest')
    require(record['object_id'] == OBJECT_ID and record['sequence_ids'] == [SID]
            and record['filename'] == SID + '.tgz', 'exception does not apply to this sequence')
    require(record['identity'] == SOURCE_IDENTITY and record['source_last_modified'] == LAST_MODIFIED,
            'source identity changed')
    require(record['listing_html_sha256'] == LISTING_SHA256, 'publisher listing identity changed')
    require(record.get('sha256', ARCHIVE_SHA256) == ARCHIVE_SHA256, 'archive identity changed')
    require(record.get('scientific_quarantine') == QUARANTINE, 'scientific quarantine is required')
    require(canonical_hash(record['eligibility']) == manifest['original_eligibility_sha256'],
            'original scientific eligibility changed')
    require(record['expected_jpegs'] == 122
            and record['expected_filename_sha256'] == manifest['supported_annotated_filename_sha256']
            and record['expected_epochs_sha256'] == manifest['supported_capture_epochs_sha256'],
            'expected preservation membership changed')
    return manifest


def validate_preservation(path, record, members, expanded_tar_bytes, *, decode_jpegs=False):
    """Called only AFTER the existing bounded gzip and safe-tar checks succeed.

    Every literal member path, type, size and content hash must equal the pinned
    manifest. No unsupported filename is parsed, decoded into a sign or renamed.
    """
    manifest = checked_manifest(record)
    require(not decode_jpegs, 'raw preservation does not decode images; use a later processing workflow')
    digest = sha256();size = 0
    with open(path, 'rb') as stream:
        while chunk := stream.read(1_048_576):digest.update(chunk);size += len(chunk)
    require(size == SOURCE_IDENTITY['bytes'] and digest.hexdigest() == ARCHIVE_SHA256,
            'compressed archive size/SHA-256 changed')
    expected = {row['path']: row for row in manifest['members']}
    require(len(expected) == 125 and len(members) == 125
            and {m.name for m in members} == set(expected), 'missing or unexpected tar members')
    actual = {}
    with tarfile.open(path, 'r|gz') as archive:
        for member in archive:
            row = expected.get(member.name)
            require(row is not None and member.name not in actual, 'unexpected or duplicate member')
            kind = 'file' if member.isfile() else 'directory' if member.isdir() else 'unsafe'
            require(kind == row['kind'] and member.size == row['bytes'], 'member type or size changed')
            digest = sha256();read = 0
            if member.isfile():
                with archive.extractfile(member) as stream:
                    while chunk := stream.read(1_048_576):digest.update(chunk);read += len(chunk)
            require(read == row['bytes'] and digest.hexdigest() == row['sha256'],
                    'member content SHA-256 changed: ' + member.name)
            actual[member.name] = {'bytes': read, 'sha256': digest.hexdigest()}
    require(set(actual) == set(expected), 'incomplete member verification')
    annotated = [row for row in manifest['members'] if row.get('jpeg_role') == 'annotated_capture']
    aliases = [row for row in manifest['members'] if row.get('jpeg_role') == 'malformed_literal_alias']
    require(len(annotated) == 81 and len(aliases) == 41, 'incorrect capture/alias accounting')
    pairs = manifest['alias_pairs']
    require(len(pairs) == 41 and {r['alias_path'] for r in pairs} == {r['path'] for r in aliases},
            'incomplete alias verification plan')
    capture_paths = {r['path'] for r in annotated}
    for pair in pairs:
        alias = pair['alias_path'];counterpart = pair['counterpart_path']
        require(counterpart in capture_paths and '%%2B' in PurePosixPath(alias).name,
                'alias must point to a normally named counterpart')
        require(actual[alias] == actual[counterpart]
                and actual[alias]['sha256'] == pair['shared_sha256'], 'nonidentical alias pair')
        require(int(PurePosixPath(alias).name[:10]) == pair['shared_epoch_prefix']
                == parse_image(PurePosixPath(counterpart).name)['capture_epoch_s'],
                'alias/counterpart timestamp-prefix mismatch')
        require(pair['offset_from_visible_plume_s'] is None and pair['reference_epoch_s'] is None
                and pair['smoke_label'] is None, 'unsupported alias annotation must remain unresolved')
    frames = sorted((parse_image(PurePosixPath(r['path']).name) for r in annotated),
                    key=lambda r: (r['capture_epoch_s'], r['filename']))
    names_hash = sha256('\n'.join(r['filename'] for r in frames).encode()).hexdigest()
    epochs_hash = sha256('\n'.join(str(r['capture_epoch_s']) for r in frames).encode()).hexdigest()
    require(names_hash == record['expected_filename_sha256'] and epochs_hash == record['expected_epochs_sha256'],
            'supported annotated frame inventory changed')
    jpeg_paths = [r['path'] for r in annotated + aliases]
    require(len({actual[p]['sha256'] for p in jpeg_paths}) == 81, 'distinct JPEG content count changed')
    return {'gzip_crc_eof': True, 'safe_tar_members': True, 'member_count': 125,
            'jpeg_count': 122, 'expanded_tar_bytes': expanded_tar_bytes,
            'annotated_filename_sha256': names_hash, 'capture_epochs_sha256': epochs_hash,
            'annotation_digest_basis': '81 supported literal filenames; 41 aliases excluded from annotation interpretation',
            'jpeg_decoding_performed': False, 'decoded_jpegs': [],
            'preservation_policy': POLICY_ID, 'raw_member_manifest_sha256': MANIFEST_SHA256,
            'complete_raw_membership_verified': True, 'alias_pairs_verified': 41,
            'annotated_capture_members': 81, 'malformed_alias_members': 41,
            'distinct_jpeg_content_sha256_count': 81, 'scientific_quarantine': QUARANTINE,
            'unsupported_alias_offsets_resolved': False, 'scientifically_eligible_examples_assigned': 0}


def receipt_matches_policy(record, integrity):
    """An ordinary gzip/tar receipt cannot satisfy this exceptional policy."""
    try:
        checked_manifest(record)
    except (ValueError, KeyError, TypeError):
        return False
    return (integrity.get('preservation_policy') == POLICY_ID
            and integrity.get('raw_member_manifest_sha256') == MANIFEST_SHA256
            and integrity.get('complete_raw_membership_verified') is True
            and integrity.get('alias_pairs_verified') == 41 and integrity.get('jpeg_count') == 122
            and integrity.get('member_count') == 125 and integrity.get('scientific_quarantine') == QUARANTINE
            and integrity.get('unsupported_alias_offsets_resolved') is False)
