"""Fixed final evaluation after training; no fitting, threshold or checkpoint selection."""
import argparse,json,subprocess,sys,time
from pathlib import Path
import pandas as pd
from firesight.data.model_dataset import verify_artifact
from firesight.data.offline_review import sha256
from firesight.evaluation.combined_test import metrics
from firesight.evaluation.large_diagnostics import curves,grouped_intervals
from firesight.models.experiment_plan import MODES
import yaml


def write(path,value):
    if path.exists():raise FileExistsError('Preserve existing evaluation: '+str(path))
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def main(a):
    config_root=Path(a.configs);configs={m:yaml.safe_load((config_root/(m+'.yaml')).read_text()) for m in MODES};first=configs['image'];control=first['controlled_supervision'];root=Path(control['arm_root']);dataset=Path(first['dataset_root']);verify_artifact(dataset)
    audit_path=Path(control['calibration_policy_path']);assert sha256(audit_path)==control['calibration_policy_sha256'];audit=json.loads(audit_path.read_text())
    if audit['status']!='UNAVAILABLE_UPSTREAM_TEACHER_EXPOSURE' or audit['candidate_status']!='NOT_FITTED' or audit['test_labels_used']:raise ValueError('Unreviewed calibration status')
    frame=pd.read_parquet(dataset/'samples.parquet');test=frame[frame.split.eq('test')].copy();joined=test.copy();assert len(test)==7928
    for mode in MODES:
        if configs[mode]['controlled_supervision']!=control:raise ValueError('Mixed arm configuration')
        stage=root/mode;prediction=stage/'test_predictions.parquet'
        subprocess.run([sys.executable,'scripts/predict_final_checkpoint.py','--config',str(config_root/(mode+'.yaml')),'--checkpoint',str(stage/'final.pt'),'--output',str(prediction),'--authorize-inference'],check=True)
        binding=json.loads(prediction.with_suffix('.binding.json').read_text());assert binding['prediction_sha256']==sha256(prediction) and binding['dataset_sha256']==sha256(dataset/'checksums.json')
        p=pd.read_parquet(prediction)
        if not p.image_key.is_unique or set(p.image_key)!=set(test.image_key):raise ValueError('Incomplete combined test inference')
        g=test.merge(p,on='image_key',validate='one_to_one');result=metrics(g,g.student_probability.to_numpy())
        for name,subset in [('combined_reference',g),('human_reference',g[g.human_annotation_available]),('pseudo_reference',g[~g.human_annotation_available])]:result[name]['average_precision']=curves(subset.label,subset.student_probability)[1]
        result.update(arm=control['arm'],dataset_sha256=sha256(dataset/'checksums.json'),prediction_sha256=sha256(prediction),calibrated_metrics={'status':'UNAVAILABLE','reason':audit['status'],'candidates_not_fitted':['bias_only','regularized_platt'],'fallback':'raw_fixed_0.5'},test_cohort_status='previously examined exploratory cohort; pseudo labels are reference agreement')
        write(stage/'combined_test_metrics.json',result);joined=joined.merge(p.rename(columns={'student_probability':mode}),on='image_key',validate='one_to_one')
    human=joined[joined.human_annotation_available];write(root/'grouped_uncertainty.json',grouped_intervals(human))
    # Both arms compare to archived v1, never select a winner for training/checkpoint policy.
    reference=Path('experiments/dinov2_large/v1/results');comparison=human[['image_key','split_group_id','label']].copy();pairs=[];modes=[];archived_ap={}
    for mode in MODES:
        original=pd.read_parquet(reference/mode/'test_predictions.parquet');old=test.merge(original,on='image_key',validate='one_to_one');archived_ap[mode]={name:curves(g.label,g.student_probability)[1] for name,g in [('combined_reference',old),('human_reference',old[old.human_annotation_available]),('pseudo_reference',old[~old.human_annotation_available])]}
        v1=original.rename(columns={'student_probability':'v1_'+mode});comparison=comparison.merge(v1,on='image_key',validate='one_to_one');comparison[control['arm']+'_'+mode]=human.set_index('image_key').loc[comparison.image_key,mode].to_numpy();pairs.append(('v1_'+mode,control['arm']+'_'+mode));modes +=['v1_'+mode,control['arm']+'_'+mode]
    if a.control_root:
        other=Path(a.control_root)
        if control['arm']!='B' or other!=root.parent/'arm_a_control' or json.loads((other/'evaluation_complete.json').read_text())['status']!='COMPLETE':raise ValueError('Arm A evaluation dependency missing')
        for mode in MODES:
            prediction_path=other/mode/'test_predictions.parquet';proof=json.loads(prediction_path.with_suffix('.binding.json').read_text())
            if proof['prediction_sha256']!=sha256(prediction_path) or proof['dataset_sha256']!=sha256(dataset/'checksums.json'):raise ValueError('Arm A predictions changed after evaluation')
            p=pd.read_parquet(prediction_path).rename(columns={'student_probability':'A_'+mode});comparison=comparison.merge(p,on='image_key',validate='one_to_one');modes.append('A_'+mode);pairs.append(('A_'+mode,control['arm']+'_'+mode))
    write(root/'comparison_uncertainty.json',grouped_intervals(comparison,modes=modes,pairs=pairs))
    tables=[]
    for label,path in [('v1',reference),(control['arm'],root)]+([('A',Path(a.control_root))] if a.control_root else []):
        for mode in MODES:
            report=json.loads((path/mode/'combined_test_metrics.json').read_text())
            for cohort in ['combined_reference','human_reference','pseudo_reference']:
                values=dict(report[cohort])
                if label=='v1':values['average_precision']=archived_ap[mode][cohort]
                tables.append({'arm':label,'mode':mode,'cohort':cohort,**{k:values.get(k) for k in ['n','accuracy','precision','recall','f1','auroc','average_precision','brier','ece_10_bins','tn','fp','fn','tp']}})
    pd.DataFrame(tables).to_csv(root/'comparison_metrics.csv',index=False)
    write(root/'evaluation_complete.json',{'status':'COMPLETE','arm':control['arm'],'test_n':7928,'human_n':667,'pseudo_n':7261,'models':list(MODES),'calibration':audit['status'],'threshold':.5,'test_selection':False,'training':False})
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--configs',required=True);p.add_argument('--control-root');main(p.parse_args())
