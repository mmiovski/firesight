import importlib.util
from pathlib import Path
from hashlib import sha256

import pytest

from firesight.data.figlib_acquisition import file_hash,read_json,save_json,verify_existing,record_verification
from test_figlib_acquisition import fixture

spec=importlib.util.spec_from_file_location('acquire_run',Path(__file__).parents[1]/'scripts/figlib_acquire_run.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)


def test_report_updates_only_execution_block_and_never_fakes_inventory_completion(tmp_path):
    _,catalog,_,_=fixture(tmp_path)
    report=tmp_path/'report.md';report.write_text('historical before\n'+runner.START+'\nold status\n'+runner.END+'\nhistorical after\n')
    value=runner.snapshot(read_json(catalog),'test','RUNNING')
    assert value['scope']['verified_archives']==0 and not value['scope']['inventory_complete']
    runner.update_report(report,value)
    text=report.read_text()
    assert text.startswith('historical before\n') and text.endswith('\nhistorical after\n')
    assert '**RUNNING**' in text and '**0 / 1 archives**' in text
    assert 'entire approved raw-acquisition scope is reconciled' not in text


@pytest.mark.parametrize('failure',['limit','exception'])
def test_worker_stops_with_logs_instead_of_claiming_partial_inventory_complete(tmp_path,monkeypatch,failure):
    _,catalog,staging,_=fixture(tmp_path)
    monkeypatch.setattr(runner,'REPO',tmp_path)
    def step(*args,**kwargs):
        if failure=='exception':raise ValueError('insufficient storage')
        return {'complete':True}
    monkeypatch.setattr(runner,'automate',step)
    report=tmp_path/'report.md';report.write_text(runner.START+'\n'+runner.END)
    output=tmp_path/'logs'
    with pytest.raises(ValueError):
        runner.run({'catalog':str(catalog),'staging_root':str(staging)},'test',output,report)
    progress=read_json(output/'progress.json')
    assert progress['status']=='STOPPED' and not progress['scope']['inventory_complete']
    assert (output/'execution.jsonl').read_text().count('"status": "STOPPED"')==1
    assert 'Stopped safely' in report.read_text()
    assert not (output/'worker.lock').exists()


def test_final_storage_requires_verified_ledger_and_reconciles_existing_files(tmp_path):
    body,catalog,_,key=fixture(tmp_path)
    raw=tmp_path/'raw/figlib';raw.mkdir(parents=True)
    record=read_json(catalog)['objects'][key];archive=raw/record['filename'];archive.write_bytes(body)
    receipts=tmp_path/'manifests/acquisition/receipts'
    receipt,_=verify_existing(catalog,record['sequence_ids'][0],archive,sha256(body).hexdigest(),receipts)
    record_verification(catalog,receipt)
    config={'delta_catalog':str(catalog),'delta_destination':str(raw),'delta_receipts':str(receipts)}
    summary=runner.storage_summary(config,file_hash(catalog))
    assert summary['archive_count']==1 and summary['logical_bytes']==len(body)
    # Compression/tail packing may allocate fewer bytes than the logical length.
    assert summary['allocated_bytes']==archive.stat().st_blocks*512
    expected_manifests=sum(p.stat().st_blocks*512 for p in receipts.parent.rglob('*') if p.is_file() and not p.is_symlink())
    assert summary['manifest_allocated_bytes']==expected_manifests
    with pytest.raises(ValueError,match='ledger differs'):runner.storage_summary(config,'0'*64)
    archive.write_bytes(b'changed')
    with pytest.raises(ValueError,match='size mismatch'):runner.storage_summary(config,file_hash(catalog))


def test_worker_reconciles_one_listing_then_returns_to_normal_validation(tmp_path,monkeypatch):
    from firesight.data.figlib_acquisition import IntegrityFailure
    import firesight.data.figlib_listing_revision as revision
    _,catalog,staging,_=fixture(tmp_path);monkeypatch.setattr(runner,'REPO',tmp_path)
    calls=[]
    def step(*args,**kwargs):
        calls.append('normal-validation')
        if len(calls)==1:raise IntegrityFailure('JPEG count differs from frozen listing')
        raise ValueError('stop test after resuming normal validation')
    def recover(*args,**kwargs):
        calls.append('per-object-evidence');return {'revision_id':'test/v1'}
    monkeypatch.setattr(runner,'automate',step)
    monkeypatch.setattr(revision,'reconcile_failed_listing',recover)
    report=tmp_path/'report.md';report.write_text(runner.START+'\n'+runner.END)
    with pytest.raises(ValueError,match='stop test'):
        runner.run({'catalog':str(catalog),'staging_root':str(staging),'inventory':'frozen.json'},'test',tmp_path/'logs',report)
    assert calls==['normal-validation','per-object-evidence','normal-validation']
    log=(tmp_path/'logs/execution.jsonl').read_text()
    assert 'RECONCILING_LISTING' in log and read_json(tmp_path/'logs/progress.json')['status']=='STOPPED'


def test_worker_stops_if_per_object_reconciliation_cannot_prove_correspondence(tmp_path,monkeypatch):
    from firesight.data.figlib_acquisition import IntegrityFailure
    import firesight.data.figlib_listing_revision as revision
    _,catalog,staging,_=fixture(tmp_path);monkeypatch.setattr(runner,'REPO',tmp_path)
    calls=[]
    def step(*args,**kwargs):calls.append(1);raise IntegrityFailure('JPEG count differs from frozen listing')
    def refuse(*args,**kwargs):raise ValueError('exact membership mismatch')
    monkeypatch.setattr(runner,'automate',step);monkeypatch.setattr(revision,'reconcile_failed_listing',refuse)
    report=tmp_path/'report.md';report.write_text(runner.START+'\n'+runner.END)
    with pytest.raises(ValueError,match='exact membership'):
        runner.run({'catalog':str(catalog),'staging_root':str(staging),'inventory':'frozen.json'},'test',tmp_path/'logs',report)
    assert calls==[1] and read_json(tmp_path/'logs/progress.json')['status']=='STOPPED'


@pytest.mark.parametrize('operational',[False,True])
def test_exclusion_enabled_worker_only_handles_metadata_refusal(tmp_path,monkeypatch,operational):
    from firesight.data.figlib_acquisition import IntegrityFailure
    import firesight.data.figlib_listing_revision as revision
    import firesight.data.figlib_source_exclusion as exclusion
    _,catalog,staging,_=fixture(tmp_path);monkeypatch.setattr(runner,'REPO',tmp_path)
    c=read_json(catalog);c['source_anomaly_policy']={'policy_id':exclusion.POLICY};save_json(catalog,c)
    calls=[]
    def step(*a,**k):
        calls.append('validate')
        if calls==['validate']:raise IntegrityFailure('JPEG count differs from frozen listing')
        raise RuntimeError('end after safe resume')
    def reconcile(*a,**k):
        if operational:raise ValueError('remote evidence acknowledgement failed')
        raise revision.MetadataReconciliationRefused('unexplained href/text disagreement')
    def exclude(*a,**k):calls.append('exclude');return {'exclusion_id':'test/v1'}
    monkeypatch.setattr(runner,'automate',step)
    monkeypatch.setattr(revision,'reconcile_failed_listing',reconcile)
    monkeypatch.setattr(exclusion,'exclude_failed_source',exclude)
    report=tmp_path/'report.md';report.write_text(runner.START+'\n'+runner.END)
    with pytest.raises((RuntimeError,ValueError)):
        runner.run({'catalog':str(catalog),'staging_root':str(staging),'inventory':'frozen.json'},'test',tmp_path/'logs',report)
    assert calls==(['validate'] if operational else ['validate','exclude','validate'])


def test_worker_recovers_journaled_metadata_failure_after_restart(tmp_path,monkeypatch):
    import firesight.data.figlib_source_exclusion as exclusion
    _,catalog,staging,key=fixture(tmp_path);monkeypatch.setattr(runner,'REPO',tmp_path)
    c=read_json(catalog);c['source_anomaly_policy']={'policy_id':exclusion.POLICY}
    c['objects'][key].update(status='quarantined',phase='staging_failure',
        errors=[{'type':'IntegrityFailure','message':'JPEG count differs from frozen listing'}])
    save_json(catalog,c);calls=[]
    def recover(*a):
        calls.append('recover-before-staging');state=read_json(catalog)
        state['objects'][key]['status']='pending';save_json(catalog,state);return {}
    def stage(*a,**kw):calls.append('normal-staging');raise RuntimeError('end test')
    monkeypatch.setattr(runner,'recover_source_metadata',recover);monkeypatch.setattr(runner,'automate',stage)
    report=tmp_path/'report.md';report.write_text(runner.START+'\n'+runner.END)
    with pytest.raises(RuntimeError,match='end test'):
        runner.run({'catalog':str(catalog),'staging_root':str(staging)},'test',tmp_path/'logs',report)
    assert calls==['recover-before-staging','normal-staging']
