"""Inventory/grouping fixtures; no HTTP calls or dataset split assignments."""

from copy import deepcopy
import json

import pytest
import requests

from firesight.data.figlib import ARCHIVE_URL, ArchiveClient, inspect_sequence, links, official_url, parse_sequence
from firesight.data.figlib_inventory import (
    archive_metadata, build_event_manifest, category_from_name, compact_inspection,
    prefix_reference_evidence, match_camera_ids,
)


def sequence(identifier, epoch=1600000000, indexed=True):
    return {**parse_sequence(identifier), "sequence_url": ARCHIVE_URL.replace("index.html", identifier + "/index.html"),
            "in_main_index": indexed, "inspection": {"reference_epochs_s": [epoch], "jpeg_count": 81}, "archives": []}


def inventory(*rows):
    return {"index_html_sha256": "frozen-test-snapshot", "sequences": list(rows)}


def test_same_named_fire_camera_views_grouped_with_onsets_preserved():
    first = sequence("20200727_Border11Fire_lp-s-mobo-c", 1595906705)
    second = sequence("20200727_Border11Fire_om-e-mobo-c", 1595906737)
    result = build_event_manifest(inventory(first, second))
    assert len(result["groups"]) == 1
    group = result["groups"][0]
    assert group["confidence"] == "inferred_high"
    assert group["camera_reference_span_s"] == 32
    assert not group["externally_confirmed"]
    assert [member["reference_epochs_s"][0] for member in group["members"]] == [1595906705, 1595906737]
    assert not result["policy"]["split_assignments_created"]


def test_generic_cross_camera_names_not_merged_but_have_review_link():
    first = sequence("20160619_FIRE_lp-e-iqeye", 1466359453)
    second = sequence("20160619_FIRE_om-e-mobo-c", 1466359480)
    result = build_event_manifest(inventory(first, second))
    assert len(result["groups"]) == 2
    assert len(result["candidate_links"]) == 1
    assert not result["candidate_links"][0]["merged_into_event_id"]
    assert len(result["split_guard_components"]) == 1
    assert all(group["confidence"] == "unresolved" for group in result["groups"])


def test_same_view_generic_imager_pair_needs_close_onset():
    first = sequence("20210302_FIRE_lp-e-mobo-c", 1614700000)
    second = sequence("20210302_FIRE_lp-e-mobo-m", 1614700001)
    assert len(build_event_manifest(inventory(first, second))["groups"]) == 1
    second["inspection"]["reference_epochs_s"] = [1614700060]
    assert len(build_event_manifest(inventory(first, second))["groups"]) == 2


def test_distinct_informative_names_not_merged_on_time_alone():
    result = build_event_manifest(inventory(sequence("20200806_BorderFire_lp-s-mobo-c"), sequence("20200806_SpringsFire_lp-w-mobo-c")))
    assert len(result["groups"]) == 2 and not result["candidate_links"]


def test_cross_date_continuation_is_flagged_not_silently_merged():
    first = sequence("20240908_BridgeFire_wilson-e-mobo-c")
    second = sequence("20240909_BridgeFire_stgo-e-mobo-c", 1600086400)
    result = build_event_manifest(inventory(first, second))
    assert len(result["groups"]) == 2
    assert result["candidate_links"][0]["reason"] == "same_informative_name_on_nearby_dates"
    second = sequence("20241009_BridgeFire_stgo-e-mobo-c", 1600086400)
    assert not build_event_manifest(inventory(first, second))["candidate_links"]


def test_clock_qualified_aliases_are_explicit_candidates():
    result = build_event_manifest(inventory(sequence("20220302-Jimfire-0921-stgo-e-mobo-c"), sequence("20220302-Jimfire-1101-stgo-s-mobo-c", 1600007200)))
    assert len(result["groups"]) == 2
    assert result["candidate_links"][0]["reason"] == "possible_clock_qualified_name_alias"


@pytest.mark.parametrize("name,category", [
    ("USSBonhommeRichard", "non_wildland_candidate"),
    ("Fallbrook_RV", "non_wildland_candidate"),
    ("PrescribedFireNearWitchCreek", "managed_fire_candidate"),
    ("AppleFire-backfire-operation", "managed_fire_candidate"),
    ("WILDLAND-DRILLS", "managed_fire_candidate"),
    ("FIRE", "unknown_fire_type"),
    ("MLOSouth1", "unknown_fire_type"),
    ("Whittier", "wildfire_candidate"),
])
def test_event_categories_are_name_based_candidates(name, category):
    assert category_from_name(name) == category


def test_managed_and_non_wildland_groups_not_counted_as_verified_wildfires():
    rows = inventory(sequence("20200712_USSBonhommeRichard_sm-w-mobo-c"), sequence("20231026.103052-prescribed-vo-w-mobo-c"), sequence("20170708_Whittier_syp-n-mobo-c"))
    result = build_event_manifest(rows)
    assert result["summary"]["externally_confirmed_events"] == 0
    assert result["summary"]["potential_wildland_or_unknown_conservative_groups"] == 1
    assert all(not group["category_verified"] for group in result["groups"])


def test_unavailable_listing_and_prior_clock_issue_carried_forward():
    row = sequence("20241108_ResortFire_rm-s-mobo-c", indexed=False)
    row["inspection"] = None
    row["listing_error"] = {"status_code": 403}
    row["archive_prefix_evidence"] = {"reference_epochs_s": [1731098589]}
    result = build_event_manifest(inventory(row), {row["sequence_id"]: ["clock concern"]})
    group = result["groups"][0]
    assert "contains_archive_only_sequence" in group["review_flags"]
    assert "prior_visual_timestamp_concern" in group["review_flags"]
    assert group["members"][0]["reference_evidence"] == "archive_prefix_filename_only"


def test_grouping_deterministic_under_input_reordering_and_does_not_mutate():
    rows = inventory(sequence("20170708_Whittier_syp-n-mobo-c"), sequence("20170708_Whittier_syp-n-mobo-m", 1600000001), sequence("20160619_FIRE_lp-e-iqeye"))
    original = deepcopy(rows)
    first = build_event_manifest(rows)
    assert rows == original
    rows["sequences"].reverse()
    assert json.dumps(first, sort_keys=True) == json.dumps(build_event_manifest(rows), sort_keys=True)
    with pytest.raises(ValueError, match="Duplicate"):
        build_event_manifest(inventory(original["sequences"][0], original["sequences"][0]))


def test_header_size_and_etag_are_metadata_not_checksum_claims():
    result = archive_metadata({"url": "https://example/archive.tgz", "status_code": 200,
                               "headers": {"Content-Length": "59026255", "ETag": '"multipart-8"', "Accept-Ranges": "bytes"}})
    assert result["compressed_bytes"] == 59026255
    assert result["etag"] == '"multipart-8"' and "checksum" not in result
    assert archive_metadata({"url": "x", "status_code": 403, "headers": {"content-length": "100"}})["compressed_bytes"] is None
    assert archive_metadata({"url": "x", "status_code": 200, "headers": {"content-length": "unknown"}})["compressed_bytes"] is None


def test_compact_listing_keeps_onset_and_source_endpoints():
    html = "<a href='1595859940_-00060.jpg'>before</a><a href='1595860000_%2B00000.jpg'>zero</a>"
    full = inspect_sequence(html, ARCHIVE_URL.replace("index.html", "20200727_Border11Fire_lp-s-mobo-c/index.html"))
    small = compact_inspection(full)
    assert "images" not in small and small["jpeg_count"] == 2
    assert small["reference_epochs_s"] == [1595860000]
    assert small["first_image"]["offset_from_visible_plume_s"] == -60
    assert small["last_image"]["offset_from_visible_plume_s"] == 0


def test_prefix_reference_has_explicit_partial_evidence():
    sequence_id = "20241108_ResortFire_rm-s-mobo-c"
    prefix = {"url": "https://example/archive.tgz", "first_tar_members": [{"name": f"Data/{sequence_id}/1731097569_-01020.jpg"}], "uncompressed_tar_bytes_mod_2_32": 59515904}
    result = prefix_reference_evidence(prefix, sequence_id)
    assert result["reference_epochs_s"] == [1731098589]
    assert not result["full_listing_or_archive_integrity_verified"]


def test_head_probe_caches_and_never_uses_get(monkeypatch, tmp_path):
    class Head:
        status_code = 200
        headers = {"Content-Length": "90000000", "ETag": '"parts-8"'}
        def raise_for_status(self): pass
        def close(self): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def iter_content(self, *args, **kwargs): raise AssertionError("HEAD body must not be read")
    client = ArchiveClient(interval_s=0)
    calls = []
    def head(url, **kwargs):
        calls.append(url)
        assert kwargs["allow_redirects"] is False
        return Head()
    def get(*args, **kwargs): raise AssertionError("Archive GET forbidden")
    monkeypatch.setattr(client.session, "head", head)
    monkeypatch.setattr(client.session, "get", get)
    path = tmp_path / "headers.json"
    url = ARCHIVE_URL.replace("index.html", "Tar/20170708_Whittier_syp-n-mobo-c.tgz")
    first = client.fetch_headers(url, path)
    assert client.fetch_headers(url, path) == first
    assert first["headers"]["content-length"] == "90000000" and len(calls) == 1
    assert client.transfer_bytes == 0
    client.close()


def test_unavailable_head_is_preserved_for_offline_reproduction(monkeypatch, tmp_path):
    class Missing:
        status_code = 404
        headers = {}
        def close(self): pass
        def raise_for_status(self): raise requests.HTTPError("not found", response=self)
    client = ArchiveClient(interval_s=0)
    monkeypatch.setattr(client.session, "head", lambda *args, **kwargs: Missing())
    path = tmp_path / "missing.json"
    url = ARCHIVE_URL.replace("index.html", "Tar/missing.tgz")
    result = client.fetch_headers(url, path)
    assert result["status_code"] == 404 and "error" in result
    client.offline = True
    assert client.fetch_headers(url, path) == result
    with pytest.raises(FileNotFoundError):
        client.fetch_headers(url, tmp_path / "uncached.json")
    client.close()


def test_identical_camera_frame_lists_create_explicit_duplicate_review_link():
    first = sequence("20190610_FIRE_bh-w-mobo-c")
    second = sequence("20190610_Pauma_bh-w-mobo-c")
    first["inspection"]["annotated_filename_list_sha256"] = "same-frame-list"
    second["inspection"]["annotated_filename_list_sha256"] = "same-frame-list"
    result = build_event_manifest(inventory(first, second))
    assert len(result["groups"]) == 2
    assert result["candidate_links"][0]["reason"] == "same_camera_identical_listed_frames"
    assert not result["candidate_links"][0]["merged_into_event_id"]


def test_timestamp_only_filenames_count_without_inventing_smoke_reference():
    html = "<a href='1598900418.jpg'>one</a><a href='1598900478.jpg'>two</a>"
    full = inspect_sequence(html, ARCHIVE_URL.replace("index.html", "20200831_FIRE_wc-n-mobo-c/index.html"))
    result = compact_inspection(full)
    assert result["jpeg_count"] == result["timestamp_only_jpeg_count"] == 2
    assert result["annotated_jpeg_count"] == 0
    assert not result["reference_epochs_s"] and not result["unparsed_jpeg_urls"]
    assert result["first_image"]["offset_from_visible_plume_s"] is None
    assert result["median_interval_s"] == 60


def test_empty_listing_does_not_add_a_wildfire_estimate_and_name_hint_is_explicit():
    empty = sequence("20250123_GilmanFire_tdllns-mobo-c")
    empty["inspection"] = {"reference_epochs_s": [], "jpeg_count": 0}
    empty["unresolved_name_hint"] = {"fire_name_token_candidate": "GilmanFire", "verified": False}
    good = sequence("20250123_GilmanFire_tdlln-s-mobo-c")
    result = build_event_manifest(inventory(empty, good))
    assert len(result["groups"]) == 2
    assert result["summary"]["potential_wildland_or_unknown_conservative_groups"] == 1
    assert result["candidate_links"][0]["reason"] == "unresolved_name_hint_matches_informative_name"


def test_literal_plus_object_paths_are_encoded_once():
    base = ARCHIVE_URL.replace("index.html", "20241108_ResortFire_rm-s-mobo-c/index.html")
    raw = base.replace("index.html", "1731098589_+00000.jpg")
    encoded = raw.replace("+", "%2B")
    assert official_url(raw) == official_url(encoded) == encoded
    result = links("<a href='1731098589_+00000.jpg'>raw</a><a href='1731098589_%2B00000.jpg'>escaped</a>", base)
    assert result == [encoded]


def test_camera_matching_is_exact_and_does_not_infer_old_viewpoints_or_coordinates():
    catalog = 'var sites = {"a": {"lat": 33.0, "long": -117.0, "cams": {"lp-s-mobo-c": {"active": "y", "imager": "color"}}}};'
    rows = [sequence("20200727_Border11Fire_lp-s-mobo-c"), sequence("20160619_FIRE_lp-e-iqeye")]
    result = match_camera_ids(rows, catalog)
    assert result["exact_matches"] == 1 and result["unmatched"] == ["lp-e-iqeye"]
    assert all(not row["historical_viewpoint_match_verified"] for row in result["cameras"])
    assert '"lat"' not in json.dumps(result) and '"long"' not in json.dumps(result)
