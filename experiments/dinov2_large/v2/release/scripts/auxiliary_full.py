"""Run an authorized Task 6 component with exclusive restartable state."""
import argparse
import fcntl
import json
from pathlib import Path
import time
import yaml
from firesight.data.figlib_acquisition import now,save_json
from firesight.data.auxiliary_full import weather_step, pinned_state

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',choices=['weather','geo','negative'])
    parser.add_argument('--config',default='configs/auxiliary_full.yaml')
    args=parser.parse_args();cfg=yaml.safe_load(Path(args.config).read_text())
    root=Path(cfg['metadata_root']);root.mkdir(parents=True,exist_ok=True)
    pinned_state(root/'execution_specification.json',cfg)
    with (root/(args.source+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        progress=root/(args.source+'_progress.json')
        try:
            save_json(progress,{'status':'RUNNING','updated_utc':now()})
            if args.source=='weather':
                while not weather_step(cfg):
                    save_json(progress,{'status':'WAITING_CDS','updated_utc':now()})
                    time.sleep(30)
            else:
                from firesight.data.auxiliary_full import acquire_geo,acquire_negative
                result=(acquire_geo if args.source=='geo' else acquire_negative)(cfg)
                if not result['complete']:
                    save_json(progress,{'status':'INCOMPLETE_SOURCE','updated_utc':now(),'failures':result.get('failures',{})})
                    raise SystemExit(2)
            save_json(progress,{'status':'COMPLETE','updated_utc':now()})
        except Exception as error:
            # Avoid logging exception text that could contain transient API URLs.
            save_json(progress,{'status':'STOPPED','error_type':type(error).__name__,'updated_utc':now(),
                                'reason':'Inspect component state and source evidence; no automatic restart'})
            print('STOPPED',args.source,type(error).__name__,'state preserved; credential-bearing exception text suppressed',flush=True)
            raise SystemExit(1)
