"""Construct only the requested two-split dataset; never load or train a model."""
import argparse
from firesight.data.two_split import construct
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for key in ['parent','parent-metadata','human-parent','output','metadata']:p.add_argument('--'+key,required=True)
 a=p.parse_args();construct(a.parent,a.parent_metadata,a.human_parent,a.output,a.metadata)
