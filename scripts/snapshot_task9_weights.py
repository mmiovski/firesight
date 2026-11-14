"""Read-only SHA-256 snapshot of existing real model weights; never load a model."""
import argparse,json
from pathlib import Path
from firesight.data.offline_review import sha256
from firesight.data.human_review_import import save
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--compare');a=p.parse_args()
 base=Path('/work/hdd/bidb/mmiovski/firesight')
 roots=[base/'models/dinov2-task9',base/'experiments/task9-smoke',base/'experiments/automatic_labeling/v1']
 weights={str(f):{'sha256':sha256(f),'bytes':f.stat().st_size} for root in roots for f in sorted(root.rglob('*')) if f.is_file() and f.suffix in ['.pt','.pth','.npz']}
 if not weights:raise ValueError('Expected existing trained/pretrained weights not found')
 if a.compare and json.loads(Path(a.compare).read_text())!=weights:raise ValueError('A pre-existing model weight changed')
 save(Path(a.output),weights);print('Unchanged real-weight files:',len(weights))
