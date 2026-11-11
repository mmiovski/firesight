"""Run one explicitly bounded auxiliary pilot; never starts bulk acquisition."""
import argparse
from pathlib import Path
import json
import yaml
from firesight.data.auxiliary import negative_pilot, terrain_pilot, weather_pilot_step, validate_weather_downloads

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',choices=['negative','terrain','weather'])
    p.add_argument('--config',type=Path,default=Path('configs/auxiliary.yaml'))
    p.add_argument('--offline',action='store_true')
    a=p.parse_args()
    if a.offline and a.source!='negative':p.error('--offline is supported for negative validation only')
    c=yaml.safe_load(a.config.read_text())
    if a.source=='negative':
        result=negative_pilot(c,offline=a.offline);print(json.dumps(result['summary'],indent=2))
    elif a.source=='terrain':
        print(json.dumps(terrain_pilot(c),indent=2))
    else:
        result=weather_pilot_step(c);print(json.dumps({k:v for k,v in result.items() if k!='jobs'},indent=2))
        if result['complete']:print(json.dumps(validate_weather_downloads(c),indent=2))
