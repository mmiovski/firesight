"""Reproducible, bounded initial FIgLib sample. No archives or videos downloaded."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
import yaml

from firesight.data.figlib import (
    ArchiveClient, BudgetExceeded, discover_sequences, inspect_sequence,
    links, select_images,
)

REPO = Path(__file__).resolve().parents[1]


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    partial.replace(path)


def stored_bytes(*directories):
    return sum(path.stat().st_size for directory in directories if directory.exists()
               for path in directory.rglob("*") if path.is_file())


def duplicate_groups(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row["validation"][key]].append(row["image_id"])
    return [members for members in groups.values() if len(members) > 1]


def run(config_path, offline=False, refresh=False):
    config = yaml.safe_load(config_path.read_text())
    settings = config["figlib"]
    if not 0 < settings["max_total_bytes"] <= 500_000_000 or not 0 < settings["max_images"] <= 200:
        raise ValueError("Initial sample is limited to 500 MB and 200 JPEG files")
    if settings["request_interval_s"] < 1:
        raise ValueError("Archive sampling requires at least one second between requests")
    if offline and refresh:
        raise ValueError("Offline and refresh cannot be combined")
    data_root = Path(config["data"]["root"])
    if not data_root.is_absolute():
        data_root = REPO / data_root
    raw = data_root / config["data"]["raw"] / "figlib"
    interim = data_root / config["data"]["interim"] / "figlib"
    snapshots = interim / "discovery"
    snapshots.mkdir(parents=True, exist_ok=True)
    prior_path = interim / "sample_manifest.json"
    prior = json.loads(prior_path.read_text()) if prior_path.exists() else {"images": []}
    hashes = {row["image_id"]: row["validation"]["sha256"] for row in prior["images"]}
    review_path = interim / "manual_review.json"
    review = json.loads(review_path.read_text()) if review_path.exists() else {}
    reviews = {row["image_id"]: row for row in review.get("images", [])}
    client = ArchiveClient(settings["request_interval_s"], settings["attempts"], offline)
    rows, inspections, failures, statuses = [], [], [], Counter()
    try:
        index_html = client.fetch_text(settings["index_url"], snapshots / "archive.html", refresh)
        sequences = discover_sequences(index_html, settings["index_url"])
        if not sequences:
            raise ValueError("No sequences discovered; archive format may have changed")
        by_id = {row["sequence_id"]: row for row in sequences}
        selected_ids = settings["sample_sequences"]
        if len(selected_ids) != len(set(selected_ids)):
            raise ValueError("Duplicate configured sequence IDs")
        missing = set(selected_ids) - by_id.keys()
        if missing:
            raise ValueError(f"Configured sequences missing from official index: {sorted(missing)}")
        tar_html = client.fetch_text(urljoin(settings["index_url"], "Tar/index.html"), snapshots / "formats.html", refresh)
        archive_urls = links(tar_html, urljoin(settings["index_url"], "Tar/index.html"))
        named_groups = defaultdict(list)
        for sequence in sequences:
            if sequence["event_grouping_basis"] == "same_date_and_name_only":
                named_groups[sequence["provisional_event_id"]].append(sequence["sequence_id"])
        inventory = {
            "schema_version": 1, "index_url": settings["index_url"],
            "snapshot_saved_at_utc": datetime.fromtimestamp((snapshots / "archive.html").stat().st_mtime, timezone.utc).isoformat(),
            "index_html_sha256": sha256(index_html.encode()).hexdigest(),
            "sequence_count": len(sequences),
            "sequences_by_year": dict(sorted(Counter(row["year"] for row in sequences).items())),
            "sequences_by_image_type_token": dict(Counter(row["image_type_from_name"] for row in sequences)),
            "unresolved_sequence_names": [row["sequence_id"] for row in sequences if row["name_parse_status"] != "parsed"],
            "repeated_date_name_candidate_groups": {key: ids for key, ids in named_groups.items() if len(ids) > 1},
            "compressed_archive_urls": archive_urls,
            "archive_format_counts": dict(Counter(Path(urlsplit(url).path).suffix for url in archive_urls)),
            "sequences": sequences,
        }
        save_json(interim / "archive_inventory.json", inventory)
        manifest = {
            "schema_version": 1, "index_url": settings["index_url"],
            "index_html_sha256": inventory["index_html_sha256"],
            "path_base": "configured_data_root",
            "label_policy": "Offsets indicate plume-reference timing only; all smoke labels remain null pending manual review.",
            "images": rows,
        }
        existing_images = list(raw.rglob("*.jpg")) + list(raw.rglob("*.jpeg")) if raw.exists() else []
        if len(existing_images) > settings["max_images"]:
            raise BudgetExceeded("Existing sample already exceeds JPEG count limit")
        count = len(existing_images)
        if stored_bytes(raw, interim) >= settings["max_total_bytes"]:
            raise BudgetExceeded("Existing sample already exceeds storage limit")
        for sequence_id in selected_ids:
            sequence = by_id[sequence_id]
            html = client.fetch_text(sequence["sequence_url"], snapshots / f"{sequence_id}.html", refresh)
            inspection = inspect_sequence(html, sequence["sequence_url"])
            if not inspection["images"]:
                raise ValueError(f"No annotated JPEGs parsed for {sequence_id}")
            selected = select_images(inspection["images"], settings["target_offsets_s"])
            inspections.append({
                **sequence, **inspection, "sequence_html_sha256": sha256(html.encode()).hexdigest(),
                "selected_filenames": [image["filename"] for image in selected],
            })
            print(f"{sequence_id}: {inspection['jpeg_count']} available; {len(selected)} selected", flush=True)
            for image in selected:
                image_id = f"{sequence_id}/{image['filename']}"
                destination = raw / image_id
                try:
                    if not destination.exists() and count >= settings["max_images"]:
                        raise BudgetExceeded("JPEG count limit reached")
                    remaining = settings["max_total_bytes"] - stored_bytes(raw, interim) - 2_000_000
                    validation, status = client.download_jpeg(
                        image["source_url"], destination,
                        min(settings["max_image_bytes"], remaining), hashes.get(image_id),
                    )
                    statuses[status] += 1
                    if status == "downloaded" and destination not in existing_images:
                        count += 1
                    rows.append({
                        **sequence, **image, "image_id": image_id,
                        "local_path": destination.relative_to(data_root).as_posix(),
                        "validation": validation,
                        "manual_review": reviews.get(image_id),
                        "sequence_quality_notes": review.get("sequence_notes", {}).get(sequence_id, []),
                    })
                    save_json(prior_path, manifest)  # Recover completed files after interruption.
                except (OSError, ValueError, requests.RequestException) as error:
                    failures.append({"image_id": image_id, "error": f"{type(error).__name__}: {error}"})
                    print(f"FAILED {image_id}: {error}", flush=True)
        save_json(interim / "selected_sequences.json", inspections)
        save_json(prior_path, manifest)
        summary = {
            "sequence_count": len(sequences), "sequences_by_year": inventory["sequences_by_year"],
            "selected_sequence_count": len(inspections), "image_count": len(rows),
            "jpeg_bytes": sum(row["validation"]["file_bytes"] for row in rows),
            "sample_tree_bytes_before_run_summary": stored_bytes(raw, interim),
            "sample_years": sorted({row["year"] for row in rows}),
            "sample_image_types": dict(Counter(row["image_type_from_name"] for row in rows)),
            "sample_phases": dict(Counter(row["relative_phase"] for row in rows)),
            "byte_duplicate_groups": duplicate_groups(rows, "sha256"),
            "pixel_duplicate_groups": duplicate_groups(rows, "rgb_pixel_sha256"),
            "dimension_counts": dict(Counter(f"{row['validation']['width']}x{row['validation']['height']}" for row in rows)),
            "failed_downloads": failures, "network_attempt_errors": client.failures,
            "network_request_count": client.request_count, "network_body_bytes": client.transfer_bytes,
            "acquisition_status_counts": dict(statuses),
        }
        save_json(interim / "run_summary.json", summary)
        if stored_bytes(raw, interim) > settings["max_total_bytes"]:
            raise BudgetExceeded("Final sample exceeds storage limit")
        print(json.dumps(summary, indent=2), flush=True)
        return 1 if failures else 0
    finally:
        client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=REPO / "configs/data.yaml")
    parser.add_argument("--offline", action="store_true", help="Rebuild manifests from cached indexes and verified files; no HTTP")
    parser.add_argument("--refresh", action="store_true", help="Explicitly refresh cached HTML listings")
    args = parser.parse_args()
    raise SystemExit(run(args.config, args.offline, args.refresh))
