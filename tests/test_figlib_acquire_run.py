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
    assert summary['allocated_bytes']>=len(body) and summary['manifest_allocated_bytes']>0
    with pytest.raises(ValueError,match='ledger differs'):runner.storage_summary(config,'0'*64)
    archive.write_bytes(b'changed')
    with pytest.raises(ValueError,match='size mismatch'):runner.storage_summary(config,file_hash(catalog))
