"""Read-only runtime guard for exact released source, fixed policy and dataset."""
import argparse,json
from pathlib import Path
from firesight.data.offline_review import sha256
from firesight.data.model_dataset import verify_artifact
from firesight.models.supervision_control import DATASET_SHA


def verify(release,manifest,policy):
    release=Path(release);receipt=json.loads(Path(manifest).read_text())
    for relative,expected in receipt['files'].items():
        if Path(relative).is_absolute() or '..' in Path(relative).parts or sha256(release/relative)!=expected:raise ValueError('Released source changed: '+relative)
    if sha256(Path(policy))!=receipt['calibration_policy_sha256']:raise ValueError('Calibration policy changed')
    root=Path(receipt['dataset_root']);assert sha256(root/'checksums.json')==DATASET_SHA;verify_artifact(root)
    model=Path(receipt['model_root']);spec=json.loads((model/'model_sources.json').read_text())
    if sha256(model/'model_sources.json')!=receipt['model_spec_sha256']:raise ValueError('Pretrained model specification changed')
    for entry in spec['files']:
        if sha256(model/entry['name'])!=entry['sha256']:raise ValueError('Pretrained artifact changed')
    return {'status':'VERIFIED','commit':receipt['commit'],'source_files':len(receipt['files']),'dataset_sha256':DATASET_SHA,'training':False}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['release','manifest','policy']:p.add_argument('--'+key,required=True)
    a=p.parse_args();print(json.dumps(verify(a.release,a.manifest,a.policy)))
