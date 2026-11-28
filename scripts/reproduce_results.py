"""Reproduce the completed Large v1 and v2 results with pandas/numpy; no images, Torch or fitting."""
import argparse,json
from pathlib import Path
from firesight.evaluation.large_v2_results import audit_arm,canonical_configuration,compare,MODES
from firesight.evaluation.experiment_archive import verify_inventory,reproduce_evaluation,assert_equivalent
from firesight.data.model_dataset import verify_artifact


def main(package,dataset,v1,output):
    root=Path(package);dataset=Path(dataset)
    verify_inventory(root,json.loads((root/'CHECKSUMS.json').read_text()))
    first=Path(v1)
    verify_inventory(first,json.loads((first/'CHECKSUMS.json').read_text()))
    verify_artifact(dataset)
    reproduce_evaluation(dataset,first/'results')
    audits={};runs={'v1':Path(v1)/'results'}
    for version,name in [('A','arm_a_control'),('B','arm_b_weak_half')]:
        audits[version],_=audit_arm(dataset,root/'run'/name,root/'compact'/name,version,require_full_archive=False)
        runs[version]=root/'run'/name
    for mode in MODES:
        if canonical_configuration(audits['A']['configs'][mode])!=canonical_configuration(audits['B']['configs'][mode]):raise ValueError('Arm designs differ')
    out=Path(output)
    if out.exists() and any(out.iterdir()):raise FileExistsError('Use an empty output directory to preserve previous results')
    compare(dataset,runs,out,teacher_binding=json.loads((root/'provenance/teacher_model_binding.json').read_text()))
    import pandas as pd
    archived=pd.read_csv(root/'analysis/metrics.csv')
    actual=pd.read_csv(out/'metrics.csv')
    assert_equivalent(actual.to_dict('records'),archived.to_dict('records'))
    print(json.dumps({'status':'PASSED','versions':['v1','A','B'],'cohorts':{'human':667,'pseudo':7261,'combined':7928},'threshold':.5,'calibration_fitting':False,'training':False},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--package',default='experiments/dinov2_large/v2');p.add_argument('--dataset',default='experiments/dinov2_large/v1/data/v4_two_split');p.add_argument('--v1',default='experiments/dinov2_large/v1');p.add_argument('--output',required=True);a=p.parse_args();main(a.package,a.dataset,a.v1,a.output)
