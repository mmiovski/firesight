"""Replay the public Large v2 results with pandas/numpy; no images, Torch or fitting."""
import argparse,json
from pathlib import Path
from firesight.evaluation.large_v2_results import audit_arm,canonical_configuration,compare,MODES
from firesight.evaluation.experiment_archive import verify_inventory
from firesight.data.model_dataset import verify_artifact


def main(package,dataset,v1,output):
    root=Path(package);dataset=Path(dataset)
    verify_inventory(root,json.loads((root/'CHECKSUMS.json').read_text()))
    verify_artifact(dataset)
    audits={};runs={'v1':Path(v1)/'results'}
    for version,name in [('A','arm_a_control'),('B','arm_b_weak_half')]:
        audits[version],_=audit_arm(dataset,root/'run'/name,root/'compact'/name,version,require_full_archive=False)
        runs[version]=root/'run'/name
    for mode in MODES:
        if canonical_configuration(audits['A']['configs'][mode])!=canonical_configuration(audits['B']['configs'][mode]):raise ValueError('Arm designs differ')
    compare(dataset,runs,output,teacher_binding=json.loads((root/'provenance/teacher_model_binding.json').read_text()))
    print(json.dumps({'status':'PASSED','versions':['v1','A','B'],'cohorts':{'human':667,'pseudo':7261,'combined':7928},'threshold':.5,'calibration_fitting':False,'training':False},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--package',default='experiments/dinov2_large/v2');p.add_argument('--dataset',default='experiments/dinov2_large/v1/data/v4_two_split');p.add_argument('--v1',default='experiments/dinov2_large/v1');p.add_argument('--output',required=True);a=p.parse_args();main(a.package,a.dataset,a.v1,a.output)
