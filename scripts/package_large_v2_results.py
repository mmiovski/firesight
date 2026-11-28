"""Select a checksum-bound public v2 package; preserve private/raw/restart artifacts."""
import argparse,csv,json,shutil
from pathlib import Path
from firesight.evaluation.experiment_archive import sha256,verify_inventory


def copy_exact(source,dest):
    if dest.exists():
        if sha256(source)!=sha256(dest):raise FileExistsError('Conflicting public artifact: '+str(dest))
    else:
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)


def checksums(root):
    root=Path(root)
    files=[{'relative_path':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':sha256(p)} for p in sorted(root.rglob('*')) if p.is_file() and p.name!='CHECKSUMS.json']
    (root/'CHECKSUMS.json').write_text(json.dumps({'files':files,'scope':'All publication payloads except this self-referential manifest'},indent=2)+'\n')
    return verify_inventory(root,{'files':files})


def package(archive,output,v1):
    archive=Path(archive);out=Path(output);v1=Path(v1);out.mkdir(parents=True,exist_ok=True)
    original=json.loads((archive/'source_inventory.json').read_text());verify_inventory(archive,original)
    for folder in ['compact','submission','dependencies','provenance','release']:
        for p in sorted((archive/folder).rglob('*')):
            if p.is_file():copy_exact(p,out/folder/p.relative_to(archive/folder))
    for p in sorted((archive/'run').rglob('*')):
        relative=p.relative_to(archive/'run')
        if p.is_file() and p.suffix!='.pt' and 'representation_cache' not in relative.parts:
            copy_exact(p,out/'run'/relative)
    for name in ['source_inventory.json','bundle_receipt.json','transfer_verification.json']:
        copy_exact(archive/name,out/'provenance'/name)
    for name in ['DINOv2_LICENSE.txt','DINOv2_MODEL_CARD.md']:
        copy_exact(v1/'dependencies'/name,out/'dependencies'/name)
    reference={'dataset_directory':'../v1/data/v4_two_split','checksums_sha256':sha256(v1/'data/v4_two_split/checksums.json'),'new_raw_data_publication':False,'files':json.loads((v1/'data/v4_two_split/checksums.json').read_text())}
    (out/'dataset_reference.json').write_text(json.dumps(reference,indent=2)+'\n')
    decisions=[]
    for e in original['files']:
        relative=e['relative_path'];published=out/relative
        if published.is_file():status='new_publication';public=str(published)
        elif relative.startswith('dataset/'):
            status='existing_v1_derived_dataset';public=str(v1/'data/v4_two_split'/relative.removeprefix('dataset/'))
        else:status='full_local_archive_only';public=''
        decisions.append({**e,'mac_path':str((archive/relative).resolve()),'publication_status':status,'published_path':public})
    with (out/'artifact_inventory.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(decisions[0]),lineterminator='\n');w.writeheader();w.writerows(decisions)
    (out/'artifact_inventory.json').write_text(json.dumps({'training_commit':original['training_commit'],'files':decisions},indent=2)+'\n')
    return checksums(out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',required=True);p.add_argument('--output',default='experiments/dinov2_large/v2');p.add_argument('--v1',default='experiments/dinov2_large/v1');a=p.parse_args();print(json.dumps(package(a.archive,a.output,a.v1),indent=2))
