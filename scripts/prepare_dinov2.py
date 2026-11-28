"""Stage pinned official DINOv2 artifacts, with strict identities and no overwrites.

For Delta, transfer through the established Globus collections and verify the
same hashes before extracting the source archive. No model execution occurs here.
"""
import argparse,hashlib,json,zipfile
from pathlib import Path
import requests
from firesight.data.offline_review import sha256,safe_relative

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--spec',default='experiments/dinov2_large/v1/dependencies/model_sources.json');p.add_argument('--output',required=True);p.add_argument('--extract-source',action='store_true');a=p.parse_args()
 spec=json.loads(Path(a.spec).read_text());out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 for f in spec['files']:
  target=out/f['name'];partial=target.with_suffix(target.suffix+'.part')
  if target.exists():
   if sha256(target)!=f['sha256']:raise ValueError('Existing model artifact conflict')
   continue
  offset=partial.stat().st_size if partial.exists() else 0
  with requests.get(f['url'],headers={'Range':f'bytes={offset}-'} if offset else {},stream=True,timeout=(20,90)) as response:
   response.raise_for_status()
   if offset and response.status_code!=206:raise ValueError('Range resume unavailable; retained partial needs reconciliation')
   total=offset
   with partial.open('ab' if offset else 'xb') as stream:
    for block in response.iter_content(1024*1024):
     total+=len(block)
     if total>f['bytes']:raise ValueError('Pinned artifact byte limit exceeded')
     stream.write(block)
  if total!=f['bytes'] or sha256(partial)!=f['sha256']:raise ValueError('Pinned official artifact identity mismatch')
  with zipfile.ZipFile(partial) as z:
   if z.testzip():raise ValueError('Artifact CRC failed')
  partial.rename(target)
 manifest=out/'model_sources.json'
 if manifest.exists():
  old=json.loads(manifest.read_text())
  if old['commit']!=spec['commit'] or [(x['name'],x['sha256']) for x in old['files']]!=[(x['name'],x['sha256']) for x in spec['files']]:raise ValueError('Model source manifest conflict')
 else:manifest.write_text(json.dumps(spec,indent=2)+'\n')
 if a.extract_source:
  prefix='dinov2-'+spec['commit']+'/'
  with zipfile.ZipFile(out/'dinov2-source.zip') as z:
   if sum(x.file_size for x in z.infolist())>200000000:raise ValueError('Source archive unexpectedly large')
   for member in z.infolist():
    if not member.filename.startswith(prefix):raise ValueError('Wrong source commit directory')
    relative=safe_relative(member.filename.rstrip('/'));target=out/relative
    if member.is_dir():target.mkdir(parents=True,exist_ok=True);continue
    data=z.read(member)
    if target.exists():
     if target.read_bytes()!=data:raise ValueError('Source extraction conflict')
    else:
     target.parent.mkdir(parents=True,exist_ok=True)
     with target.open('xb') as stream:stream.write(data)
 print(json.dumps({'status':'VERIFIED','commit':spec['commit'],'files':spec['files']},indent=2))
