"""Extract pinned DINOv2 features and train only the binary automatic labeler."""
import argparse,json
from pathlib import Path
from firesight.models.automatic_labeler import extract_features,train_and_predict
from firesight.data.selective_labels import revise_labels
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plan',required=True);p.add_argument('--parent-dataset',required=True);p.add_argument('--model-root',required=True);p.add_argument('--output',required=True);p.add_argument('--batch-size',type=int,default=16);p.add_argument('--workers',type=int,default=8);a=p.parse_args()
 root=Path(a.output);policy=json.loads((Path(a.parent_dataset)/'feature_schema.json').read_text())['preprocessing']
 extract_features(a.plan,policy,a.model_root,root/'features',a.batch_size,a.workers)
 train_and_predict(a.plan,root/'features/features.npy',root/'labels')

 revise_labels(root/'labels',root/'labels_selective_v2')
