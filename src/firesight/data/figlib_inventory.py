"""Deterministic FIgLib inventory summaries and provisional incident grouping.

No incident is externally confirmed here. Ambiguous links create review/guard
components, never silently replace the conservative event-group memberships.
"""

from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from itertools import combinations
import json
import re
import statistics
from urllib.parse import urlsplit

from .figlib import parse_image, utc_iso

GENERIC_NAMES = {
    "", "fire", "bbm", "prescribed", "prescribedfire", "vegmgt", "vegmgmt",
    "wildlanddrills", "structurefire", "structfire", "house", "housefire",
    "cardboardfire", "inmexico", "fireinmexico", "insidemexico", "rangefire", "typicalrangefire",
}


def normalize_name(value):
    return re.sub(r"[^a-z0-9]", "", (value or "").casefold())


def informative_name(value):
    name = normalize_name(value)
    return name not in GENERIC_NAMES and not re.fullmatch(r"(?:mlosouth|pinossouth|otaysouth)\d*", name)


def category_from_name(value):
    """Screen descriptive names; categories require later human verification."""
    name = normalize_name(value)
    words = re.findall(r"[a-z0-9]+", (value or "").casefold())
    if any(word in name for word in ["prescribed", "vegmgt", "vegmgmt", "drills", "backfireoperation"]):
        return "managed_fire_candidate"
    if any(word in name for word in ["structure", "structfire", "housefire", "jeeponfire", "cardboard", "ussbonhomme", "mulch"]) or "rv" in words or name == "house":
        return "non_wildland_candidate"
    return "wildfire_candidate" if informative_name(value) else "unknown_fire_type"


def archive_metadata(record):
    headers = {key.lower(): value for key, value in record.get("headers", {}).items()}
    length = headers.get("content-length")
    return {
        "url": record["url"], "format": "tgz", "head_status": record["status_code"],
        "compressed_bytes": int(length) if length and length.isdigit() and record["status_code"] == 200 else None,
        "etag": headers.get("etag"), "last_modified": headers.get("last-modified"),
        "accept_ranges": headers.get("accept-ranges"), "content_type": headers.get("content-type"),
        "storage_class": headers.get("x-amz-storage-class"), "header_error": record.get("error"),
    }


def compact_inspection(inspection):
    annotated = inspection["images"]
    timestamp_only, unparsed = [], []
    for url in inspection["unparsed_jpeg_urls"]:
        filename = urlsplit(url).path.rsplit("/", 1)[-1]
        match = re.fullmatch(r"(\d{10})\.jpe?g", filename, re.I)
        if match:
            epoch = int(match[1])
            timestamp_only.append({"filename": filename, "source_url": url, "capture_epoch_s": epoch,
                                   "capture_timestamp_utc": utc_iso(epoch), "offset_from_visible_plume_s": None,
                                   "reference_epoch_s": None, "smoke_label": None,
                                   "metadata_basis": "timestamp_only_filename_no_onset_annotation"})
        else:
            unparsed.append(url)
    images = sorted(annotated + timestamp_only, key=lambda row: (row["capture_epoch_s"], row["filename"]))
    result = {**{key: value for key, value in inspection.items() if key != "images"},
              "jpeg_count": len(images), "annotated_jpeg_count": len(annotated),
              "timestamp_only_jpeg_count": len(timestamp_only),
              "unparsed_jpeg_urls": unparsed,
              "first_image": images[0] if images else None,
              "last_image": images[-1] if images else None,
              "capture_epoch_sequence_sha256": sha256("\n".join(str(row["capture_epoch_s"]) for row in images).encode()).hexdigest(),
              "annotated_filename_list_sha256": sha256("\n".join(row["filename"] for row in annotated).encode()).hexdigest() if annotated else None}
    if timestamp_only and not annotated:
        epochs = [row["capture_epoch_s"] for row in timestamp_only]
        ordered = sorted(epochs)
        deltas = [b - a for a, b in zip(ordered, ordered[1:])]
        positive = [delta for delta in deltas if delta > 0]
        cadence = statistics.median(positive) if positive else None
        result.update({"listing_in_temporal_order": epochs == ordered,
                       "duplicate_capture_epochs": [epoch for epoch, n in Counter(epochs).items() if n > 1],
                       "median_interval_s": cadence, "interval_histogram_s": dict(Counter(deltas)),
                       "gaps_over_1_5x_median": [{"after_epoch_s": a, "before_epoch_s": b, "gap_s": b - a}
                                                for a, b in zip(ordered, ordered[1:]) if cadence and b - a > 1.5 * cadence]})
    return result


def match_camera_ids(rows, catalog_js):
    """Match IDs against a static public catalog without evaluating JavaScript.

    No historical identity, viewpoint continuity, or coordinate mapping is inferred.
    """
    sites = json.JSONDecoder().raw_decode(catalog_js.split("=", 1)[1].lstrip())[0]
    cameras = {camera: info for site in sites.values() for camera, info in site.get("cams", {}).items()}
    ids = sorted({row["camera_id"] for row in rows if row["camera_id"]})
    matches = [{"figlib_camera_id": camera, "exact_current_catalog_match": camera in cameras,
                "current_active_flag": cameras.get(camera, {}).get("active"),
                "current_imager_type": cameras.get(camera, {}).get("imager"),
                "historical_viewpoint_match_verified": False} for camera in ids]
    return {"metadata_source": "https://www.hpwren.ucsd.edu/cameras/sites.js",
            "current_catalog_camera_count": len(cameras), "figlib_distinct_parsed_camera_ids": len(ids),
            "exact_matches": sum(row["exact_current_catalog_match"] for row in matches),
            "unmatched": [row["figlib_camera_id"] for row in matches if not row["exact_current_catalog_match"]],
            "cameras": matches}


def prefix_reference_evidence(record, sequence_id):
    """Derive an onset from a bounded tar-header filename, not a full listing."""
    names = [member["name"] for member in record.get("first_tar_members", [])
             if member["name"].endswith((".jpg", ".jpeg")) and f"/{sequence_id}/" in member["name"]]
    references = []
    for name in names:
        try:
            references.append(parse_image(name)["reference_epoch_s"])
        except ValueError:
            pass
    return {"source_url": record["url"], "evidence_basis": "bounded_archive_prefix_tar_member_filename",
            "first_tar_members": record.get("first_tar_members", []),
            "reference_epochs_s": sorted(set(references)),
            "full_listing_or_archive_integrity_verified": False,
            "uncompressed_tar_bytes_mod_2_32": record.get("uncompressed_tar_bytes_mod_2_32")}


def references(row):
    if row.get("inspection"):
        return row["inspection"]["reference_epochs_s"]
    return (row.get("archive_prefix_evidence") or {}).get("reference_epochs_s", [])


def _components(nodes, edges):
    neighbors = {node: set() for node in nodes}
    for left, right in edges:
        neighbors[left].add(right)
        neighbors[right].add(left)
    groups, seen = [], set()
    for node in sorted(nodes):
        if node in seen:
            continue
        stack, component = [node], []
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            component.append(current)
            stack.extend(sorted(neighbors[current] - seen))
        groups.append(sorted(component))
    return groups


def _identifier(prefix, members):
    return prefix + sha256("\n".join(sorted(members)).encode()).hexdigest()[:16]


def _minimum_gap(first, second):
    a = [epoch for row in first for epoch in references(row)]
    b = [epoch for row in second for epoch in references(row)]
    return min((abs(left - right) for left in a for right in b), default=None)


def build_event_manifest(inventory, sequence_notes=None, nearby_seconds=600, continuation_days=7):
    rows = sorted(inventory["sequences"], key=lambda row: row["sequence_id"])
    by_id = {row["sequence_id"]: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate sequence IDs in inventory")
    sequence_notes = sequence_notes or {}
    buckets = defaultdict(list)
    edges = []
    for row in rows:
        name = row["fire_name_token"]
        if informative_name(name):
            buckets[(row["date_token"], normalize_name(name))].append(row["sequence_id"])
    for ids in buckets.values():
        edges.extend((ids[0], other) for other in ids[1:])
    for first, second in combinations(rows, 2):
        camera_a, camera_b = first["camera_id"], second["camera_id"]
        if (first["date_token"] == second["date_token"] and camera_a and camera_b
                and camera_a.endswith(("-c", "-m")) and camera_b.endswith(("-c", "-m"))
                and camera_a[:-2] == camera_b[:-2] and camera_a[-1] != camera_b[-1]
                and normalize_name(first["fire_name_token"]) == normalize_name(second["fire_name_token"])
                and len(references(first)) == len(references(second)) == 1
                and abs(references(first)[0] - references(second)[0]) <= 2):
            edges.append((first["sequence_id"], second["sequence_id"]))
    groups = []
    for ids in _components(by_id, edges):
        members = [by_id[value] for value in ids]
        named = any(informative_name(row["fire_name_token"]) for row in members)
        onsets = [epoch for row in members for epoch in references(row)]
        span = max(onsets) - min(onsets) if onsets else None
        flags = set()
        if not named:
            flags.add("generic_or_location_only_incident_name")
        if any(row["name_parse_status"] != "parsed" for row in members):
            flags.add("unresolved_sequence_name")
        if any(len(references(row)) != 1 for row in members):
            flags.add("missing_or_inconsistent_reference_epoch")
        if any(row.get("listing_error") for row in members):
            flags.add("source_listing_unavailable_or_unparsed")
        if any(not row["in_main_index"] for row in members):
            flags.add("contains_archive_only_sequence")
        if any(sequence_notes.get(row["sequence_id"]) for row in members):
            flags.add("prior_visual_timestamp_concern")
        if span is not None and span > 1800:
            flags.add("camera_reference_span_over_30_minutes")
        categories = sorted({category_from_name(row["fire_name_token"]) for row in members})
        if any(value in categories for value in ["managed_fire_candidate", "non_wildland_candidate"]):
            flags.add("not_assumed_to_be_an_uncontrolled_wildfire")
        confidence = "unresolved"
        if len(ids) > 1 and span is not None and span <= 1800 and all(len(references(row)) == 1 for row in members):
            confidence = "inferred_high"
        elif named:
            confidence = "inferred_medium" if len(ids) > 1 else "inferred_single_view"
        member_records = [{
            "sequence_id": row["sequence_id"], "camera_id": row["camera_id"],
            "fire_name_token": row["fire_name_token"], "recording_year": row["year"],
            "date_token": row["date_token"], "sequence_url": row["sequence_url"],
            "in_main_index": row["in_main_index"],
            "reference_epochs_s": references(row),
            "reference_evidence": "full_sequence_filename_offsets" if row.get("inspection") else (
                "archive_prefix_filename_only" if row.get("archive_prefix_evidence") else "unavailable"),
            "prior_sequence_quality_notes": sequence_notes.get(row["sequence_id"], []),
            "listed_jpeg_count": (row.get("inspection") or {}).get("jpeg_count", 0),
            "unresolved_name_hint": row.get("unresolved_name_hint"),
        } for row in members]
        groups.append({
            "event_group_id": _identifier("fg1-", ids), "status": "inferred" if confidence != "unresolved" else "unresolved",
            "confidence": confidence, "externally_confirmed": False,
            "grouping_basis": "same_date_informative_name" if named else (
                "same_view_color_monochrome_reference_within_2s" if len(ids) > 1 else "unmerged_sequence"),
            "normalized_names": sorted({normalize_name(row["fire_name_token"]) for row in members}),
            "date_tokens": sorted({row["date_token"] for row in members}),
            "category_candidates": categories, "category_verified": False,
            "camera_reference_span_s": span, "manual_review_required": True,
            "review_flags": sorted(flags), "members": member_records,
        })
    groups.sort(key=lambda group: group["event_group_id"])
    group_rows = {group["event_group_id"]: [by_id[row["sequence_id"]] for row in group["members"]] for group in groups}
    links = []
    for first, second in combinations(groups, 2):
        a, b = group_rows[first["event_group_id"]], group_rows[second["event_group_id"]]
        gap = _minimum_gap(a, b)
        same_date = first["date_tokens"] == second["date_tokens"]
        informative_a = {normalize_name(row["fire_name_token"]) for row in a if informative_name(row["fire_name_token"])}
        informative_b = {normalize_name(row["fire_name_token"]) for row in b if informative_name(row["fire_name_token"])}
        day_gap = abs((datetime.strptime(first["date_tokens"][0], "%Y%m%d") - datetime.strptime(second["date_tokens"][0], "%Y%m%d")).days)
        reason = None
        hints_a = {normalize_name(row.get("unresolved_name_hint", {}).get("fire_name_token_candidate")) for row in a if row.get("unresolved_name_hint")}
        hints_b = {normalize_name(row.get("unresolved_name_hint", {}).get("fire_name_token_candidate")) for row in b if row.get("unresolved_name_hint")}
        same_frame_lists = any(
            left["camera_id"] and left["camera_id"] == right["camera_id"]
            and (left.get("inspection") or {}).get("annotated_filename_list_sha256")
            and left["inspection"]["annotated_filename_list_sha256"] == (right.get("inspection") or {}).get("annotated_filename_list_sha256")
            for left in a for right in b
        )
        if same_frame_lists:
            reason = "same_camera_identical_listed_frames"
        elif same_date and (hints_a.intersection(informative_b) or hints_b.intersection(informative_a)):
            reason = "unresolved_name_hint_matches_informative_name"
        elif same_date and gap is not None and gap <= nearby_seconds and (not informative_a or not informative_b):
            reason = "nearby_reference_times_with_ambiguous_names"
        elif 0 < day_gap <= continuation_days and informative_a.intersection(informative_b):
            reason = "same_informative_name_on_nearby_dates"
        elif same_date and informative_a and informative_b:
            core_a = {re.sub(r"(?<=fire)\d{4}$", "", name) for name in informative_a}
            core_b = {re.sub(r"(?<=fire)\d{4}$", "", name) for name in informative_b}
            if core_a.intersection(core_b):
                reason = "possible_clock_qualified_name_alias"
        if reason:
            links.append({"left_event_group_id": first["event_group_id"], "right_event_group_id": second["event_group_id"],
                          "reason": reason, "confidence": "inferred_medium" if reason == "same_informative_name_on_nearby_dates" else "ambiguous_low",
                          "minimum_reference_gap_s": gap, "merged_into_event_id": False, "manual_review_required": True})
    guard_sets = _components([group["event_group_id"] for group in groups], [(link["left_event_group_id"], link["right_event_group_id"]) for link in links])
    potential = {group["event_group_id"] for group in groups if any(category in ["wildfire_candidate", "unknown_fire_type"] for category in group["category_candidates"]) and any(member["listed_jpeg_count"] > 0 for member in group["members"])}
    guard_records = []
    for ids in guard_sets:
        guard_id = _identifier("guard1-", ids)
        guard_records.append({"split_guard_component_id": guard_id, "event_group_ids": ids,
                              "interpretation": "Potentially related observations; not a confirmed incident or an actual dataset split"})
        for group in groups:
            if group["event_group_id"] in ids:
                group["split_guard_component_id"] = guard_id
    return {
        "schema_version": 1, "policy_version": "figlib-provisional-v1",
        "source_index_html_sha256": inventory["index_html_sha256"],
        "policy": {"informative_same_date_names_grouped": True, "generic_same_date_names_automatically_merged": False,
                   "generic_same_view_imager_pair_tolerance_s": 2, "ambiguous_nearby_reference_threshold_s": nearby_seconds,
                   "cross_date_name_candidate_days": continuation_days, "external_incident_confirmation_performed": False,
                   "split_assignments_created": False, "ids_depend_on_frozen_membership": True},
        "summary": {
            "sequence_candidates": len(rows), "conservative_event_groups": len(groups),
            "groups_with_listed_imagery": sum(any(member["listed_jpeg_count"] > 0 for member in group["members"]) for group in groups),
            "externally_confirmed_events": 0,
            "confidence_counts": dict(Counter(group["confidence"] for group in groups)),
            "category_counts": dict(Counter(category for group in groups for category in group["category_candidates"])),
            "ambiguous_or_cross_date_links": len(links), "split_guard_components": len(guard_sets),
            "potential_wildland_or_unknown_conservative_groups": len(potential),
            "potential_wildland_or_unknown_linked_scenario_components": sum(bool(set(ids).intersection(potential)) for ids in guard_sets),
            "estimate_interpretation": "Scenario counts only, not verified wildfire counts or statistical bounds; resolve names, non-wildland cases and candidate links before splitting",
        },
        "groups": groups, "candidate_links": links, "split_guard_components": guard_records,
    }
