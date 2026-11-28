"""Apply the documented conservative confidence policy, without refitting a model."""
import argparse
from firesight.data.selective_labels import revise_labels
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--original',required=True);p.add_argument('--output',required=True);a=p.parse_args();revise_labels(a.original,a.output)
