"""Build provisional groups and explicit unresolved links; never assign dataset splits."""

import argparse
import json
from pathlib import Path
import yaml
from firesight.data.figlib_inventory import build_event_manifest, match_camera_ids

REPO = Path(__file__).resolve().parents[1]


def run(config_path):
    config = yaml.safe_load(config_path.read_text())
    stage = Path(config["data"]["root"]) / config["data"]["interim"] / "figlib"
    if not stage.is_absolute():
        stage = REPO / stage
    base = stage / "feasibility"
    inventory = json.loads((base / "archive_inventory.json").read_text())
    review_path = stage / "manual_review.json"
    notes = json.loads(review_path.read_text()).get("sequence_notes", {}) if review_path.exists() else {}
    manifest = build_event_manifest(inventory, sequence_notes=notes)
    output = base / "event_grouping_manifest.json"
    output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    catalog_path = base / "research" / "hpwren_sites.js"
    if catalog_path.exists():
        matches = match_camera_ids(inventory["sequences"], catalog_path.read_text())
        (base / "camera_match_inventory.json").write_text(json.dumps(matches, indent=2, sort_keys=True) + "\n")
    print(json.dumps(manifest["summary"], indent=2))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=REPO / "configs/data.yaml")
    args = parser.parse_args()
    run(args.config)
