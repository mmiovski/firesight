"""Import the owner's completed A/B evidence, without training or final construction."""
import argparse
import json
from pathlib import Path
from firesight.data.human_review_import import build_import

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reviewer-a',type=Path,required=True)
    p.add_argument('--reviewer-b',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path('data/interim/human_label_adjudication/v1'))
    p.add_argument('--downloads',type=Path,default=Path('/Users/mmiovski/Downloads'))
    args=p.parse_args()
    repo=Path(__file__).resolve().parents[1]
    summary,*_=build_import(repo,args.reviewer_a,args.reviewer_b,args.output,args.downloads)
    print(json.dumps(summary,indent=2))
