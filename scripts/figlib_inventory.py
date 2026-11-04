"""Collect only FIgLib HTML listings and archive HEAD metadata; no image/archive bodies."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import shutil
from urllib.parse import unquote, urljoin, urlsplit

import requests
import yaml

from firesight.data.figlib import ArchiveClient, discover_sequences, inspect_sequence, links, parse_sequence
from firesight.data.figlib_inventory import archive_metadata, compact_inspection, prefix_reference_evidence

REPO = Path(__file__).resolve().parents[1]


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    partial.replace(path)


def collect(config_path, offline=False, refresh=False):
    if offline and refresh:
        raise ValueError("Offline and refresh cannot be combined")
    config = yaml.safe_load(config_path.read_text())
    stage = Path(config["data"]["root"]) / config["data"]["interim"] / "figlib"
    if not stage.is_absolute():
        stage = REPO / stage
    output = stage / "feasibility"
    cache = output / "discovery"
    index_url = config["figlib"]["index_url"]
    interval = config["figlib"]["request_interval_s"]
    if interval < 1:
        raise ValueError("Inventory requests must be at least one second apart")
    client = ArchiveClient(interval_s=interval, attempts=config["figlib"]["attempts"], offline=offline)
    try:
        main = client.fetch_text(index_url, cache / "archive.html", refresh)
        tar_url = urljoin(index_url, "Tar/index.html")
        tar = client.fetch_text(tar_url, cache / "formats.html", refresh)
        indexed = discover_sequences(main, index_url)
        archives = defaultdict(list)
        for url in links(tar, tar_url):
            name = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
            if name.endswith(".tgz"):
                archives[name[:-4]].append(url)
        sequences = {row["sequence_id"]: row for row in indexed}
        for sequence_id in archives.keys() - sequences.keys():
            sequences[sequence_id] = {**parse_sequence(sequence_id), "sequence_url": urljoin(index_url, sequence_id + "/index.html")}
        errors_path = output / "listing_errors.json"
        errors = json.loads(errors_path.read_text()) if errors_path.exists() and not refresh else {}
        rows = []
        for number, sequence_id in enumerate(sorted(sequences), 1):
            row = {**sequences[sequence_id], "in_main_index": sequence_id in {item["sequence_id"] for item in indexed}}
            if row["name_parse_status"] != "parsed" and "_" in sequence_id[9:]:
                name_hint, suffix = sequence_id[9:].rsplit("_", 1)
                row["unresolved_name_hint"] = {"fire_name_token_candidate": name_hint, "camera_suffix_raw": suffix, "verified": False}
            listing = cache / "sequences" / f"{sequence_id}.html"
            previous = stage / "discovery" / f"{sequence_id}.html"
            if not listing.exists() and previous.exists() and not refresh:
                listing.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(previous, listing)
            if row["sequence_url"] in errors and not refresh:
                row["listing_error"] = errors[row["sequence_url"]]
                row["inspection"] = None
            else:
                try:
                    html = client.fetch_text(row["sequence_url"], listing, refresh)
                    row["listing_html_sha256"] = sha256(html.encode()).hexdigest()
                    row["inspection"] = compact_inspection(inspect_sequence(html, row["sequence_url"]))
                    if row["inspection"]["jpeg_count"] == 0:
                        row["listing_error"] = "No JPEG links parsed"
                except (requests.RequestException, OSError, ValueError) as error:
                    response = getattr(error, "response", None)
                    row["listing_error"] = {"message": f"{type(error).__name__}: {error}",
                                            "status_code": response.status_code if response is not None else None}
                    row["inspection"] = None
                    errors[row["sequence_url"]] = row["listing_error"]
                    save_json(errors_path, errors)
            row["archives"] = []
            for url in archives[sequence_id]:
                headers = client.fetch_headers(url, cache / "headers" / f"{sequence_id}.json", refresh)
                row["archives"].append(archive_metadata(headers))
            prefix_path = output / "research" / "orphan_archive_range_probe.json"
            if not row["in_main_index"] and prefix_path.exists():
                record = json.loads(prefix_path.read_text())
                row["archive_prefix_evidence"] = prefix_reference_evidence(record, sequence_id)
            rows.append(row)
            if number % 20 == 0 or number == len(sequences):
                if not offline:
                    print(f"Inspected {number}/{len(sequences)} sequences; {client.request_count} new HTTP requests; {client.transfer_bytes} HTML bytes", flush=True)
                save_json(output / "inventory_progress.json", {"completed": number, "total": len(sequences), "last_sequence_id": sequence_id, "http_requests": client.request_count})
        header_objects = [archive for row in rows for archive in row["archives"]]
        etags = defaultdict(list)
        for archive in header_objects:
            if archive["etag"] and archive["compressed_bytes"]:
                etags[(archive["etag"], archive["compressed_bytes"])].append(archive["url"])
        summary = {
            "main_index_sequences": len(indexed), "archive_only_sequences": len(rows) - len(indexed),
            "all_sequence_candidates": len(rows), "compressed_archive_count": len(header_objects),
            "main_index_sequences_by_year": dict(Counter(row["year"] for row in indexed)),
            "all_candidates_by_year": dict(Counter(row["year"] for row in rows)),
            "image_type_token_counts": dict(Counter(row["image_type_from_name"] for row in rows)),
            "listed_jpeg_count": sum((row["inspection"] or {}).get("jpeg_count", 0) for row in rows),
            "mp4_count": sum(len((row["inspection"] or {}).get("mp4_urls", [])) for row in rows),
            "listing_errors": [{"sequence_id": row["sequence_id"], "error": row["listing_error"]} for row in rows if row.get("listing_error")],
            "missing_or_failed_archive_headers": [archive["url"] for archive in header_objects if archive["compressed_bytes"] is None],
            "total_known_compressed_bytes": sum(archive["compressed_bytes"] or 0 for archive in header_objects),
            "indexed_known_compressed_bytes": sum(archive["compressed_bytes"] or 0 for row in rows if row["in_main_index"] for archive in row["archives"]),
            "largest_archive_bytes": max((archive["compressed_bytes"] or 0 for archive in header_objects), default=0),
            "possible_duplicate_objects_same_etag_and_size": [urls for urls in etags.values() if len(urls) > 1],
            "unresolved_sequence_names": [row["sequence_id"] for row in rows if row["name_parse_status"] != "parsed"],
        }
        summary["listed_annotated_jpeg_count"] = sum((row["inspection"] or {}).get("annotated_jpeg_count", 0) for row in rows)
        summary["listed_timestamp_only_jpeg_count"] = sum((row["inspection"] or {}).get("timestamp_only_jpeg_count", 0) for row in rows)
        summary["sequences_with_listed_imagery"] = sum((row["inspection"] or {}).get("jpeg_count", 0) > 0 for row in rows)
        summary["sequences_without_reference_annotations"] = [row["sequence_id"] for row in rows if row["inspection"] and not row["inspection"]["reference_epochs_s"]]
        summary["missing_archive_links"] = [row["sequence_id"] for row in rows if not row["archives"]]
        summary["reference_epoch_conflicts"] = [row["sequence_id"] for row in rows if row["inspection"] and len(row["inspection"]["reference_epochs_s"]) > 1]
        summary["sequences_without_zero_frame"] = [row["sequence_id"] for row in rows if row["inspection"] and row["inspection"]["annotated_jpeg_count"] and not row["inspection"]["reference_frame_count"]]
        summary["sequences_with_internal_gap_flags"] = [row["sequence_id"] for row in rows if row["inspection"] and row["inspection"]["gaps_over_1_5x_median"]]
        summary["sequences_with_unparsed_jpeg_names"] = [row["sequence_id"] for row in rows if row["inspection"] and row["inspection"]["unparsed_jpeg_urls"]]
        summary["listed_jpegs_by_year"] = dict(Counter({year: sum((row["inspection"] or {}).get("jpeg_count", 0) for row in rows if row["year"] == year) for year in sorted({row["year"] for row in rows})}))
        for key, output_key in [("annotated_filename_list_sha256", "possible_duplicate_annotated_frame_lists"), ("capture_epoch_sequence_sha256", "possible_duplicate_capture_epoch_lists")]:
            signatures = defaultdict(list)
            for row in rows:
                inspection = row["inspection"]
                if row["camera_id"] and inspection and inspection["jpeg_count"] and inspection.get(key):
                    signatures[(row["camera_id"], inspection[key])].append(row["sequence_id"])
            summary[output_key] = [ids for ids in signatures.values() if len(ids) > 1]
        inventory = {"schema_version": 1, "index_url": index_url, "index_html_sha256": sha256(main.encode()).hexdigest(),
                     "tar_index_html_sha256": sha256(tar.encode()).hexdigest(),
                     "scope": "All main-index sequences plus archive-only candidates; HTML and HEAD only",
                     "summary": summary, "sequences": rows}
        save_json(output / "archive_inventory.json", inventory)
        save_json(output / "inventory_run.json", {"http_requests": client.request_count, "html_bytes_received": client.transfer_bytes, "network_errors": client.failures})
        print(json.dumps({key: summary[key] for key in ["main_index_sequences", "all_sequence_candidates", "sequences_with_listed_imagery", "listed_jpeg_count", "listed_annotated_jpeg_count", "listed_timestamp_only_jpeg_count", "compressed_archive_count", "total_known_compressed_bytes"]}, indent=2), flush=True)
        return inventory
    finally:
        client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=REPO / "configs/data.yaml")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    collect(args.config, args.offline, args.refresh)
