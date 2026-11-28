"""Archive fixtures and local JPEGs only: tests never contact HPWREN."""

from hashlib import sha256
from io import BytesIO

from PIL import Image
import pytest
import requests

from firesight.data.figlib import (
    ARCHIVE_URL, ArchiveClient, BudgetExceeded, discover_sequences,
    inspect_sequence, official_url, parse_image, parse_sequence,
    select_images, validate_image,
)

BASE = "https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/20200727_Border11Fire_lp-s-mobo-c/"
IMAGE_URL = BASE + "1595860000_%2B00000.jpg"


def jpeg_bytes(color="red"):
    output = BytesIO()
    Image.new("RGB", (8, 6), color).save(output, format="JPEG")
    return output.getvalue()


class Response:
    def __init__(self, body, status=200, headers=None):
        self.body, self.status_code = body, status
        self.headers = headers if headers is not None else {"Content-Length": str(len(body))}
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        self.closed = True

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)

    def iter_content(self, chunk_size):
        yield self.body


def fake_client(monkeypatch, responses, **kwargs):
    client = ArchiveClient(interval_s=0, **kwargs)
    calls = []
    iterator = iter(responses)

    def get(url, **options):
        calls.append((url, options))
        result = next(iterator)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(client.session, "get", get)
    monkeypatch.setattr("firesight.data.figlib.time.sleep", lambda seconds: None)
    return client, calls


def test_discovery_deduplicates_and_excludes_unrelated_links():
    html = """
    <a href='20170708_Whittier_syp-n-mobo-c/index.html'>color</a>
    <a href='20170708_Whittier_syp-n-mobo-c/index.html'>duplicate</a>
    <a href='20200906-BobcatFire-wilson-e-mobo-c/'>hyphen form</a>
    <a href='Tar/index.html'>archives</a>
    <a href='https://other.example/20170708_Whittier_syp-n-mobo-m/'>foreign</a>
    """
    rows = discover_sequences(html)
    assert len(rows) == 2
    assert rows[0]["fire_name_token"] == "Whittier"
    assert rows[1]["fire_name_token"] == "BobcatFire"
    assert rows[0]["sequence_url"].startswith(ARCHIVE_URL.rsplit("/", 1)[0])


@pytest.mark.parametrize("sequence_id,fire,camera,kind", [
    ("20170708_Whittier_syp-n-mobo-m", "Whittier", "syp-n-mobo-m", "monochrome"),
    ("20230809.111733-BunnieFire-cp-w-mobo-c", "BunnieFire", "cp-w-mobo-c", "color"),
    ("20231003.210106-Fallbrook_RV-rm-s-mobo-m", "Fallbrook_RV", "rm-s-mobo-m", "monochrome"),
    ("20160619_FIRE_lp-e-iqeye", "FIRE", "lp-e-iqeye", "unspecified"),
    ("20190814_FIRE-pi-s-mobo-c", "FIRE", "pi-s-mobo-c", "color"),
    ("20220905-FairviewFire-smer-tcs3-mobo-c", "FairviewFire", "smer-tcs3-mobo-c", "color"),
])
def test_sequence_naming_variants(sequence_id, fire, camera, kind):
    row = parse_sequence(sequence_id)
    assert (row["fire_name_token"], row["camera_id"], row["image_type_from_name"]) == (fire, camera, kind)
    assert row["event_grouping_verified"] is False


def test_grouping_is_provisional_and_generic_names_stay_separate():
    a = parse_sequence("20170708_Whittier_syp-n-mobo-c")
    b = parse_sequence("20170708_Whittier_syp-n-mobo-m")
    assert a["provisional_event_id"] == b["provisional_event_id"]
    assert parse_sequence("20160619_FIRE_lp-e-iqeye")["provisional_event_id"] != parse_sequence("20160619_FIRE_om-e-mobo-c")["provisional_event_id"]
    odd = parse_sequence("20250123_GilmanFire_tdllns-mobo-c")
    assert odd["camera_id"] is None and odd["name_parse_status"] == "unresolved"
    with pytest.raises(ValueError):
        parse_sequence("20261399_FIRE_lp-n-mobo-c")


@pytest.mark.parametrize("url", [
    "http://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/index.html",
    "https://example.com/HPWREN-FIgLib-Data/index.html",
    "https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/%2e%2e/private",
    "https://cdn.hpwren.ucsd.edu/live.jpg",
    BASE + "file.jpg?token=secret",
])
def test_rejects_untrusted_urls(url):
    with pytest.raises(ValueError):
        official_url(url)


def test_epoch_offset_timezone_and_unknown_labels():
    row = parse_image(IMAGE_URL)
    assert row["filename"] == "1595860000_+00000.jpg"
    assert row["capture_timestamp_utc"].endswith("+00:00")
    before = parse_image(BASE + "1595859940_-00060.jpg")
    after = parse_image(BASE + "1595860180_%2B00180.jpg")
    assert before["reference_epoch_s"] == row["reference_epoch_s"] == after["reference_epoch_s"]
    assert all(item["smoke_label"] is None for item in [before, row, after])
    with pytest.raises(ValueError):
        parse_image(BASE + "1595860000.jpg")


def test_sequence_order_gaps_duplicate_epochs_and_reference_conflict():
    html = """
    <a href='1595860180_%2B00180.jpg'>later</a>
    <a href='1595859940_-00060.jpg'>before</a>
    <a href='1595860000_%2B00000.jpg'>zero</a>
    <a href='1595860000_%2B00001.jpg'>conflicting offset</a>
    <a href='unannotated.jpg'>unknown</a>
    <a href='video.mp4'>video</a>
    <a href='full.tgz'>archive</a>
    <a href='../other/1595860000_%2B00000.jpg'>other directory</a>
    """
    row = inspect_sequence(html, BASE + "index.html")
    assert row["jpeg_count"] == 4
    assert not row["listing_in_temporal_order"]
    assert row["duplicate_capture_epochs"] == [1595860000]
    assert row["reference_epochs_s"] == [1595859999, 1595860000]
    assert row["median_interval_s"] == 120
    assert len(row["mp4_urls"]) == len(row["archive_urls"]) == len(row["unparsed_jpeg_urls"]) == 1
    missing = inspect_sequence("""
    <a href='1595859940_-00060.jpg'>before</a>
    <a href='1595860000_%2B00000.jpg'>zero</a>
    <a href='1595860060_%2B00060.jpg'>after</a>
    <a href='1595860240_%2B00240.jpg'>gap</a>
    """, BASE + "index.html")
    assert missing["gaps_over_1_5x_median"][0]["gap_s"] == 180


def test_selection_deduplicates_without_crossing_reference():
    rows = [parse_image(BASE + name) for name in [
        "1595859940_-00060.jpg", "1595860000_%2B00000.jpg", "1595860060_%2B00060.jpg"]]
    result = select_images(rows, [-120, -60, 0, 1, 60])
    assert len(result) == 3
    assert result[0]["requested_offsets_s"] == [-120, -60]
    assert select_images(rows[2:], [-60, 0]) == []


def test_full_jpeg_validation_and_corrupt_or_wrong_format(tmp_path):
    path = tmp_path / "image.jpg"
    path.write_bytes(jpeg_bytes())
    result = validate_image(path)
    assert result["decode_ok"] and (result["width"], result["height"]) == (8, 6)
    assert not result["pixels_are_grayscale"]
    assert result["sha256"] == sha256(path.read_bytes()).hexdigest()
    path.write_bytes(jpeg_bytes("gray"))
    assert validate_image(path)["pixels_are_grayscale"]
    path.write_bytes(b"not an image")
    with pytest.raises(OSError):
        validate_image(path)
    path.write_bytes(jpeg_bytes()[:-20])
    with pytest.raises(OSError):
        validate_image(path)
    Image.new("RGB", (8, 6)).save(path, format="PNG")
    with pytest.raises(ValueError, match="not JPEG"):
        validate_image(path)


def test_download_retries_network_and_short_body_then_reuses(monkeypatch, tmp_path):
    body = jpeg_bytes()
    client, calls = fake_client(monkeypatch, [
        requests.ConnectionError("disconnected"),
        Response(body[:10], headers={"Content-Length": str(len(body))}),
        Response(body),
    ])
    destination = tmp_path / "image.jpg"
    result, status = client.download_jpeg(IMAGE_URL, destination, 10000)
    assert len(calls) == 3 and len(client.failures) == 2
    assert status == "downloaded" and result["decode_ok"]
    assert not destination.with_name("image.jpg.part").exists()
    result2, status2 = client.download_jpeg(IMAGE_URL, destination, 10000, result["sha256"])
    assert result2 == result and status2 == "reused_verified" and len(calls) == 3
    assert calls[0][1]["allow_redirects"] is False
    client.close()


@pytest.mark.parametrize("headers", [{"Content-Length": "10000"}, {}])
def test_budget_enforced_for_declared_and_streamed_sizes(monkeypatch, tmp_path, headers):
    client, calls = fake_client(monkeypatch, [Response(jpeg_bytes(), headers=headers)])
    destination = tmp_path / "large.jpg"
    with pytest.raises(BudgetExceeded):
        client.download_jpeg(IMAGE_URL, destination, 10)
    assert len(calls) == 1 and not destination.exists()
    assert not destination.with_name("large.jpg.part").exists()
    client.close()


def test_exhausted_incomplete_download_leaves_no_partial(monkeypatch, tmp_path):
    client, calls = fake_client(monkeypatch, [Response(b"short", headers={"Content-Length": "100"}) for _ in range(3)])
    destination = tmp_path / "image.jpg"
    with pytest.raises(OSError, match="Incomplete"):
        client.download_jpeg(IMAGE_URL, destination, 1000)
    assert len(calls) == 3 and not destination.exists()
    assert not destination.with_name("image.jpg.part").exists()
    client.close()


def test_http_404_is_not_retried_and_retry_after_is_honored(monkeypatch, tmp_path):
    client, calls = fake_client(monkeypatch, [Response(b"missing", status=404)])
    with pytest.raises(requests.HTTPError):
        client.fetch_text(BASE + "index.html", tmp_path / "404.html")
    assert len(calls) == 1
    client.close()
    client, calls = fake_client(monkeypatch, [Response(b"busy", 429, {"Retry-After": "7"}), Response(b"ok")])
    sleeps = []
    monkeypatch.setattr("firesight.data.figlib.time.sleep", sleeps.append)
    assert client.fetch_text(BASE + "index.html", tmp_path / "index.html") == "ok"
    assert sleeps[0] == 7
    assert client.fetch_text(BASE + "index.html", tmp_path / "index.html") == "ok"
    assert len(calls) == 2
    client.close()


def test_rate_limit_between_requests(monkeypatch, tmp_path):
    client, calls = fake_client(monkeypatch, [Response(b"one"), Response(b"two")])
    client.interval_s = 1
    clock = iter([10.0, 10.25, 11.0])
    sleeps = []
    monkeypatch.setattr("firesight.data.figlib.time.monotonic", lambda: next(clock))
    monkeypatch.setattr("firesight.data.figlib.time.sleep", sleeps.append)
    client.fetch_text(BASE + "one.html", tmp_path / "one.html")
    client.fetch_text(BASE + "two.html", tmp_path / "two.html")
    assert sleeps == [0.75] and len(calls) == 2
    client.close()


def test_offline_mode_checks_prior_hash_and_refuses_downloads(monkeypatch, tmp_path):
    client, calls = fake_client(monkeypatch, [], offline=True)
    path = tmp_path / "image.jpg"
    body = jpeg_bytes()
    path.write_bytes(body)
    assert client.download_jpeg(IMAGE_URL, path, 10000, sha256(body).hexdigest())[1] == "reused_verified"
    path.write_bytes(jpeg_bytes("blue"))
    with pytest.raises(FileNotFoundError):
        client.download_jpeg(IMAGE_URL, path, 10000, sha256(body).hexdigest())
    with pytest.raises(FileNotFoundError):
        client.fetch_text(BASE + "index.html", tmp_path / "missing.html")
    assert not calls
    client.close()


def test_recent_imagery_is_not_requested(monkeypatch, tmp_path):
    client, calls = fake_client(monkeypatch, [])
    monkeypatch.setattr("firesight.data.figlib.time.time", lambda: 1595860010)
    with pytest.raises(ValueError, match="newer than 24 hours"):
        client.download_jpeg(IMAGE_URL, tmp_path / "recent.jpg", 10000)
    assert not calls
    client.close()


def test_nested_exif_is_preserved_without_assigning_a_timezone(tmp_path):
    path = tmp_path / "exif.jpg"
    exif = Image.Exif()
    exif[306] = "2020:07:27 14:00:01"
    exif[34665] = {36867: "2020:07:27 14:00:00", 36881: "-07:00"}
    Image.new("RGB", (8, 6)).save(path, format="JPEG", exif=exif)
    result = validate_image(path)
    assert result["exif_datetime"] == "2020:07:27 14:00:01"
    assert result["exif_datetime_original"] == "2020:07:27 14:00:00"
    assert result["exif_offset_time_original"] == "-07:00"
