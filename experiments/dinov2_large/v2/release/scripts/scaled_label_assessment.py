"""Reproduce Task 8B labels without acquisition, rendering or training."""
import argparse
from pathlib import Path
from firesight.data.scaled_adjudication import build_scaled_assessment
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--task8-root',type=Path,default=Path('data/interim/label_adjudication/v1'))
 p.add_argument('--root',type=Path,default=Path('data/interim/scaled_label_adjudication/v1'))
 a=p.parse_args();build_scaled_assessment(a.task8_root,a.root)
