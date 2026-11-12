#!/usr/bin/env python3
import argparse
from firesight.data.review_packets import render_packets
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--catalog',required=True);p.add_argument('--plan',required=True);p.add_argument('--output-root',required=True)
    a=p.parse_args();render_packets(a.catalog,a.plan,a.output_root)
