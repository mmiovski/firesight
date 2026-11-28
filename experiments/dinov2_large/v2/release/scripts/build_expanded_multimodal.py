"""Execute expanded multimodal alignment, never train the four experiments."""
import argparse,yaml
from firesight.data.expanded_dataset import construct_expanded
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--predictions',required=True);p.add_argument('--parent-dataset',required=True);p.add_argument('--parent-metadata',required=True);p.add_argument('--config',default='configs/multimodal_delta.yaml');p.add_argument('--output',required=True);p.add_argument('--metadata',required=True);p.add_argument('--feature-parent');p.add_argument('--feature-metadata');a=p.parse_args()
 construct_expanded(a.predictions,a.parent_dataset,a.parent_metadata,yaml.safe_load(open(a.config)),a.output,a.metadata,a.feature_parent,a.feature_metadata)
