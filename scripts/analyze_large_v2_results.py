"""Verify preserved v2 exports and reproduce v1/A/B tables; no training or tuning."""
import argparse,json,os
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from firesight.evaluation.experiment_archive import verify_inventory,sha256,assert_equivalent
from firesight.evaluation.large_v2_results import audit_arm,canonical_configuration,compare,supervision_entropy,MODES
from firesight.data.model_dataset import verify_artifact


def main(archive, output, v1, teacher_binding=None):
    archive=Path(archive);out=Path(output);out.mkdir(parents=True,exist_ok=True);v1=Path(v1)
    inventory=json.loads((archive/'source_inventory.json').read_text())
    transfer=verify_inventory(archive,inventory)
    dataset=archive/'dataset';verify_artifact(dataset)
    if sha256(dataset/'checksums.json')!='80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202':raise ValueError('Wrong approved dataset')
    if sha256(dataset/'samples.parquet')!=sha256(v1/'data/v4_two_split/samples.parquet'):raise ValueError('v1 cohort changed')
    audits={};runs={'v1':v1/'results'}
    for label,arm in [('A','arm_a_control'),('B','arm_b_weak_half')]:
        root=archive/'run'/arm;runs[label]=root
        audits[label],_=audit_arm(dataset,root,archive/'compact'/arm,label)
        for mode in MODES:
            cfg=yaml.safe_load((archive/'release/configs/ablations/large_v2'/arm/(mode+'.yaml')).read_text())
            if cfg!=audits[label]['configs'][mode]:raise ValueError('Executed configuration differs from submitted release')
    for mode in MODES:
        if canonical_configuration(audits['A']['configs'][mode])!=canonical_configuration(audits['B']['configs'][mode]):raise ValueError('Undeclared experimental difference')
    tables,uncertainty=compare(dataset,runs,out,teacher_binding=json.loads(Path(teacher_binding).read_text()) if teacher_binding else None)
    entropy=pd.DataFrame([r for arm in ['A','B'] for r in supervision_entropy(pd.read_parquet(dataset/'samples.parquet'),arm)])
    entropy.to_csv(out/'supervision_entropy.csv',index=False)
    excess=pd.DataFrame(tables['loss_strata']).merge(entropy[['version','human','binary_reference','soft_target_entropy_sum']],on=['version','human','binary_reference'],validate='many_to_one')
    excess['excess_bce_sum']=excess.weighted_loss_sum-excess.soft_target_entropy_sum
    excess.to_csv(out/'loss_above_entropy.csv',index=False)
    expected=pd.read_csv(archive/'run/arm_b_weak_half/comparison_metrics.csv')
    actual=pd.read_csv(out/'metrics.csv')
    for _,r in expected.iterrows():
        new=actual[(actual.version==r.arm)&(actual['mode']==r['mode'])&(actual.cohort==r.cohort)].iloc[0]
        for key in ['n','accuracy','precision','recall','f1','auroc','average_precision','brier','ece_10_bins','tn','fp','fn','tp']:
            if not np.isclose(new[key],r[key],rtol=1e-10,atol=1e-12):raise ValueError('Original comparison mismatch')
    policy=json.loads((archive/'submission/calibration_policy.json').read_text())
    if policy['status']!='UNAVAILABLE_UPSTREAM_TEACHER_EXPOSURE' or policy['candidate_status']!='NOT_FITTED' or policy['test_labels_used']:raise ValueError('Invalid calibration')
    accounting=pd.read_csv(archive/'provenance/job_accounting.txt',sep='|',dtype=str)
    jobs=accounting[accounting.JobID.isin([str(i) for i in range(24139747,24139757)])].copy()
    if len(jobs)!=10 or not jobs.State.eq('COMPLETED').all() or not jobs.ExitCode.eq('0:0').all():raise ValueError('Jobs not successfully complete')
    jobs['ElapsedRaw']=jobs.ElapsedRaw.astype(int);jobs.to_csv(out/'job_accounting.csv',index=False)
    resources=[]
    for label,audit in audits.items():
        for mode,r in audit['results'].items():resources.append({'version':label,'mode':mode,**r['resource_measurements'],'trainable_parameters':json.loads((archive/'compact'/('arm_a_control' if label=='A' else 'arm_b_weak_half')/'checkpoint_audit.json').read_text())['models'][mode]['trainable_parameters']})
    pd.DataFrame(resources).to_csv(out/'resources.csv',index=False)
    validation={'status':'PASSED','training_commit':inventory['training_commit'],'transfer':transfer,'dataset_sha256':sha256(dataset/'checksums.json'),'all_original_scores_reproduced':True,'arm_design_identical_except_declared_weighting_and_owned_paths':True,'human_n':667,'pseudo_n':7261,'combined_n':7928,'training_n':15945,'jobs_completed_zero_exit':10,'gpu_hours_elapsed_one_gpu_per_job':float(jobs.ElapsedRaw.sum()/3600),'calibration':policy['status'],'new_training_or_threshold_fitting':False,'arms':audits}
    (out/'validation.json').write_text(json.dumps(validation,indent=2,allow_nan=False)+'\n')
    # Prediction-only fixed scientific plots; no threshold optimization.
    os.environ.setdefault('MPLCONFIGDIR',str(archive/'analysis_runtime/matplotlib'))
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.hashsalt':'firesight-large-v2'})
    figures=out/'figures';figures.mkdir(exist_ok=True);colors={'v1':'#7e8790','A':'#337faa','B':'#d17c31'}
    def save(name,fig):
        fig.savefig(figures/(name+'.png'),dpi=180,bbox_inches='tight');fig.savefig(figures/(name+'.svg'),bbox_inches='tight',metadata={'Date':None});plt.close(fig)
    human=actual[actual.cohort.eq('human_reference')]
    fig,axs=plt.subplots(1,3,figsize=(12,4))
    for ax,key,title in zip(axs,['recall','f1','auroc'],['Smoke recall at 0.5','Smoke F1 at 0.5','AUROC']):
        for i,v in enumerate(['v1','A','B']):
            s=human[human.version.eq(v)].set_index('mode').loc[list(MODES)];ax.bar(np.arange(4)+(i-1)*.24,s[key],.24,label=v,color=colors[v])
        ax.set(xticks=range(4),xticklabels=['Frozen','LoRA','Temporal','Fusion'],ylim=(0,1),title=title);ax.tick_params(axis='x',rotation=18)
    axs[0].set_ylabel('Human-reference score');axs[-1].legend(loc='lower right');fig.suptitle('667 human observations; one seed; no test-set tuning');fig.tight_layout();save('human_comparison',fig)
    hist=pd.DataFrame(tables['training_history']);fig,axs=plt.subplots(1,4,figsize=(13,3.7))
    for ax,mode in zip(axs,MODES):
        for version in ['v1','A','B']:
            s=hist[(hist.version==version)&(hist['mode']==mode)];ax.plot(s.epoch,s.training_loss,label=version,color=colors[version])
        ax.set(title=mode,xlabel='Fixed epoch');ax.grid(alpha=.2)
    axs[0].set_ylabel('Weighted batch-mean BCE');axs[-1].legend();fig.suptitle('Training objectives: normalized total mass, different supervision mixture');fig.tight_layout();save('training_losses',fig)
    joined=pd.read_parquet(out/'joined_test_predictions.parquet');h=joined[joined.human_annotation_available]
    from firesight.data.autolabel import binary_metrics
    fig,axs=plt.subplots(1,4,figsize=(13,3.7))
    for ax,mode in zip(axs,MODES):
        ax.plot([0,1],[0,1],'--',color='.7')
        for version in ['v1','A','B']:
            bins=binary_metrics(h.label.to_numpy(),h[version+'_'+mode].to_numpy())['reliability_bins'];ax.plot([b['mean_probability'] for b in bins],[b['observed_smoke_fraction'] for b in bins],'.-',label=version,color=colors[version])
        ax.set(title=mode,xlim=(0,1),ylim=(0,1),xlabel='Mean predicted smoke probability')
    axs[0].set_ylabel('Observed human smoke fraction');axs[-1].legend();fig.suptitle('Descriptive reliability, 10 fixed bins; no fitted calibration');fig.tight_layout();save('human_reliability',fig)
    groups=pd.DataFrame(tables['group_metrics']);g=groups[groups.provenance.eq('human_reference')&groups.tp.add(groups.fn).gt(0)]
    fig,axs=plt.subplots(1,4,figsize=(13,4))
    for ax,(group,s) in zip(axs,g.groupby('group')):
        for i,v in enumerate(['v1','A','B']):
            r=s[s.version.eq(v)].set_index('mode').loc[list(MODES)];ax.bar(np.arange(4)+(i-1)*.24,r.recall,.24,color=colors[v],label=v)
        sequence=s.sequence_ids.iloc[0];title={'alloc4-27dd71d73a8c469a':'Cranston (hp-n)','alloc4-40c8a89350e54540':'Red Mountain view (rm-n)','alloc4-c565ce28f6b01af0':'Otay Mountain view (om-e)','alloc4-e977f28216c3b18c':'Mt. San Miguel view (sm-n)'}[group]
        ax.set(title=title+'\n'+str(int(s.tp.iloc[0]+s.fn.iloc[0]))+' human smoke frames',xticks=range(4),xticklabels=['Frozen','LoRA','Time','Fusion'],ylim=(0,1));ax.tick_params(axis='x',rotation=30)
    axs[0].set_ylabel('Human smoke recall at 0.5');axs[-1].legend();fig.suptitle('Four smoke-containing held-out components, not four independently certified events');fig.tight_layout();save('group_recall',fig)
    print(json.dumps({k:v for k,v in validation.items() if k!='arms'},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',required=True);p.add_argument('--output',required=True);p.add_argument('--v1',default='experiments/dinov2_large/v1');p.add_argument('--teacher-binding');a=p.parse_args();main(a.archive,a.output,a.v1,a.teacher_binding)
