"""Refine frozen eligibility/camera inventories. This command never accesses HTTP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import yaml

from firesight.data.feasibility import camera_inventory, refine_eligibility

REPO = Path(__file__).resolve().parents[1]


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + '.part')
    part.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
    part.replace(path)


def locations(config):
    data = config['data']
    root = Path(data['root'])
    root = root if root.is_absolute() else REPO / root
    return root / data['interim'] / 'figlib', root / data['raw']


def run(config_path, decisions_path):
    stage, _ = locations(yaml.safe_load(config_path.read_text()))
    prior = stage / 'feasibility'
    output = stage / 'resolution'
    decisions = yaml.safe_load(decisions_path.read_text())
    previous = json.loads((prior / 'event_grouping_manifest.json').read_text())
    inv = json.loads((prior / 'archive_inventory.json').read_text())
    events = refine_eligibility(previous, decisions)
    events['provenance'] = {'prior_manifest_sha256': sha256((prior / 'event_grouping_manifest.json').read_bytes()).hexdigest(),
                            'decisions_yaml_sha256': sha256(decisions_path.read_bytes()).hexdigest()}
    cameras = camera_inventory(inv, events, (prior / 'research/hpwren_sites.js').read_text(), decisions['pilot']['cameras'])
    for camera in cameras['cameras']:
        camera['documented_site_history'] = decisions.get('camera_site_history', {}).get(camera['site_id'], [])
    save(output / 'weather_requirements.json', decisions.get('weather_requirements', {}))
    save(output / 'event_eligibility.json', events)
    save(output / 'camera_metadata.json', cameras)
    print(json.dumps({'events': events['summary'], 'cameras': cameras['summary']}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=REPO / 'configs/data.yaml')
    parser.add_argument('--decisions', type=Path, default=REPO / 'configs/feasibility.yaml')
    args = parser.parse_args()
    run(args.config, args.decisions)
