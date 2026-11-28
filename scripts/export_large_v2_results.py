"""Preserve completed v2 payloads; read source artifacts, write a new export only."""
import json,hashlib,subprocess,tarfile,os,platform
from pathlib import Path

def main(export_root):
    from firesight.models.inference_checkpoint import export_all
    BASE=Path('/work/hdd/bidb/mmiovski/firesight')
    RUN=BASE/'experiments/dinov2_large_v2_supervision_20261118'
    COMMIT='ee1504d0cc38569fa437773e320482efb649af47'
    RELEASE=Path('/u/mmiovski/firesight/.cache/training_releases')/COMMIT
    META=Path('/projects/bidb/mmiovski/firesight/manifests/training/dinov2_large_v2_supervision_20261118')
    OUT=Path(export_root)
    if OUT.exists() and any(OUT.iterdir()):raise FileExistsError('Export destination must be new or empty')
    OUT.mkdir(parents=True,exist_ok=True)
    def save(path,value):
     body=json.dumps(value,indent=2,allow_nan=False)+'\n'
     if path.exists() and path.read_text()!=body:raise FileExistsError(path)
     path.write_text(body)
    def sha(path):
     h=hashlib.sha256()
     with path.open('rb') as f:
      for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
     return h.hexdigest()
    for arm in ['arm_a_control','arm_b_weak_half']:
     audit=export_all(RUN/arm,BASE/'models/dinov2-task9',BASE/'processed/multimodal/v4_two_split',OUT/'compact'/arm/'models',COMMIT)
     audit.update(status='PASSED',validation_scope='CPU deserialization, official architecture schema, exact tensor round-trip, optimizer membership, frozen predecessor tensor identity; no new forward or optimization',runtime={'python':platform.python_version(),'torch':__import__('torch').__version__})
     save(OUT/'compact'/arm/'checkpoint_audit.json',audit)
    ids=','.join(map(str,range(24139747,24139757)))
    accounting=subprocess.check_output(['sacct','-j',ids,'--parsable2','--format=JobID,JobName%60,State,ExitCode,ElapsedRaw,AllocTRES,MaxRSS,NodeList,Start,End'],text=True)
    (OUT/'job_accounting.txt').write_text(accounting)
    files=[];seen={}
    def addtree(root,prefix,filter_fn=lambda p:True):
     for p in sorted(root.rglob('*')):
      if p.is_symlink():raise ValueError('Unexpected symlink: '+str(p))
      if p.is_file() and filter_fn(p):files.append((prefix+'/'+p.relative_to(root).as_posix(),p))
    addtree(RUN,'run')
    addtree(META,'submission',lambda p:'validation_source' not in p.parts and p.name!='validation_source.tar.gz')
    addtree(OUT/'compact','compact')
    addtree(BASE/'processed/multimodal/v4_two_split','dataset')
    for folder in ['src','scripts','configs','tests']:
     addtree(RELEASE/folder,'release/'+folder,lambda p:'__pycache__' not in p.parts and p.suffix in {'.py','.yaml','.json','.html','.js','.css','.md'})
    for n in ['pyproject.toml','README.md']:
     if (RELEASE/n).is_file():files.append(('release/'+n,RELEASE/n))
    files += [('provenance/job_accounting.txt',OUT/'job_accounting.txt'),('dependencies/model_sources.json',BASE/'models/dinov2-task9/model_sources.json')]
    entries=[]
    for rel,p in files:
     st=p.stat();key=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
     digest=seen.get(key)
     if digest is None:digest=sha(p);seen[key]=digest
     entries.append({'relative_path':rel,'source_path':str(p),'bytes':st.st_size,'sha256':digest})
    if len({e['relative_path'] for e in entries})!=len(entries):raise ValueError('Duplicate destination')
    inv={'training_commit':COMMIT,'run_id':RUN.name,'files':entries,'source_files_modified':False,'optimization_performed':False,'logical_bytes':sum(e['bytes'] for e in entries),'unique_inode_bytes':sum(k[2] for k in seen)}
    save(OUT/'source_inventory.json',inv)
    bundle=OUT/'v2_artifacts.tar.gz'
    if bundle.exists():raise FileExistsError('Preserve existing bundle')
    with tarfile.open(bundle.with_suffix('.gz.part'),'w:gz',compresslevel=2) as tar:
     for rel,p in files:tar.add(p,arcname=rel,recursive=False)
     tar.add(OUT/'source_inventory.json',arcname='source_inventory.json')
    bundle.with_suffix('.gz.part').rename(bundle)
    receipt={'status':'EXPORTED','bundle':str(bundle),'bytes':bundle.stat().st_size,'sha256':sha(bundle),'files':len(entries),'logical_bytes':inv['logical_bytes'],'unique_inode_bytes':inv['unique_inode_bytes'],'training_commit':COMMIT}
    save(OUT/'bundle_receipt.json',receipt)
    print(json.dumps(receipt,indent=2))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export-root',required=True,help='A new user-owned Delta export directory; existing bundle conflicts stop safely')
    main(parser.parse_args().export_root)
