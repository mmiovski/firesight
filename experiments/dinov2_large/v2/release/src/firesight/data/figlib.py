"""Bounded, serial access to the official archived FIgLib dataset.

Filename offsets refer to visible-plume appearance, not verified frame labels.
No camera coordinates, incident identities, or local time zones are invented.
"""

from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import statistics
import time
from urllib.parse import unquote, urljoin, urlsplit

from PIL import Image, ImageChops
import requests

ARCHIVE_URL = "https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/index.html"
ARCHIVE_PREFIX = "/HPWREN-FIgLib-Data/"
IMAGE_RE = re.compile(r"^(?P<epoch>\d{10})_(?P<offset>[+-]\d+)\.jpe?g$", re.I)
# Split camera suffix from the right; event descriptions can contain - and _.
SEQUENCE_RE = re.compile(
    r"^(?P<date>\d{8})(?:\.(?P<clock>\d{6}))?[_-]"
    r"(?P<fire>.+?)[_-](?P<camera>[A-Za-z0-9]+-"
    r"(?:[nsew]|tcs\d+)-(?:mobo(?:-[cm])?|iqeye))$"
)


class BudgetExceeded(ValueError):
    """A configured storage or image-size limit would be exceeded."""


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self.hrefs.extend(v for k, v in attrs if k == "href" and v)


def official_url(url):
    """Validate archive URLs and escape literal plus signs in S3 object paths."""
    parsed = urlsplit(url)
    path = unquote(parsed.path)
    if (parsed.scheme != "https" or parsed.netloc != "cdn.hpwren.ucsd.edu"
            or not path.startswith(ARCHIVE_PREFIX) or ".." in path.split("/")
            or parsed.query or parsed.fragment):
        raise ValueError(f"Not an official archive URL: {url}")
    return parsed._replace(path=parsed.path.replace("+", "%2B")).geturl()


def links(html, base_url):
    parser = _Links()
    parser.feed(html)
    result = []
    for href in parser.hrefs:
        url = urljoin(base_url, href)
        try:
            url = official_url(url)
        except ValueError:
            continue
        if url not in result:
            result.append(url)
    return result


def utc_iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def parse_sequence(sequence_id):
    """Preserve raw identifiers; leave nonstandard camera names unresolved."""
    if not re.match(r"^\d{8}(?:[_.-])", sequence_id):
        raise ValueError(f"Invalid sequence ID: {sequence_id}")
    datetime.strptime(sequence_id[:8], "%Y%m%d")
    match = SEQUENCE_RE.fullmatch(sequence_id)
    fields = match.groupdict() if match else {}
    camera = fields.get("camera")
    fire = fields.get("fire")
    kind = "color" if camera and camera.endswith("-c") else (
        "monochrome" if camera and camera.endswith("-m") else "unspecified")
    # Generic FIRE and prescribed/structure descriptions cannot identify incidents.
    named = bool(fire and fire.casefold() != "fire")
    group = (f"candidate:{sequence_id[:8]}:{fire.casefold()}" if named
             else f"unresolved:{sequence_id}")
    return {
        "sequence_id": sequence_id, "date_token": sequence_id[:8],
        "year": int(sequence_id[:4]), "directory_clock_token": fields.get("clock"),
        "fire_name_token": fire, "camera_id": camera,
        "camera_site_token": camera.split("-")[0] if camera else None,
        "camera_view_token": camera.split("-")[1] if camera else None,
        "image_type_from_name": kind,
        "name_parse_status": "parsed" if match else "unresolved",
        "provisional_event_id": group,
        "event_grouping_basis": "same_date_and_name_only" if named else "sequence_only",
        "event_grouping_verified": False,
    }


def discover_sequences(html, index_url=ARCHIVE_URL):
    found = {}
    base_path = urlsplit(index_url).path.rsplit("/", 1)[0] + "/"
    for url in links(html, index_url):
        path = unquote(urlsplit(url).path)
        relative = path.removeprefix(base_path)
        parts = relative.rstrip("/").split("/")
        if len(parts) == 2 and parts[-1] == "index.html":
            sequence_id = parts[0]
        elif len(parts) == 1 and path.endswith("/"):
            sequence_id = parts[0]
        else:
            continue
        if re.match(r"^\d{8}[_.-]", sequence_id):
            found[sequence_id] = {**parse_sequence(sequence_id), "sequence_url": url}
    return sorted(found.values(), key=lambda row: row["sequence_id"])


def parse_image(url):
    filename = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
    match = IMAGE_RE.fullmatch(filename)
    if not match:
        raise ValueError(f"Unrecognized annotated image: {filename}")
    epoch = int(match["epoch"])
    offset = int(match["offset"])
    return {
        "filename": filename, "source_url": url, "capture_epoch_s": epoch,
        "capture_timestamp_utc": utc_iso(epoch), "offset_from_visible_plume_s": offset,
        "reference_epoch_s": epoch - offset,
        "reference_timestamp_utc": utc_iso(epoch - offset),
        "timestamp_basis": "filename_unix_epoch_interpreted_as_UTC",
        "offset_basis": "documented_filename_offset_from_visible_plume",
        "relative_phase": "before" if offset < 0 else ("reference" if offset == 0 else "after"),
        "smoke_label": None, "smoke_label_status": "not_manually_verified",
    }


def inspect_sequence(html, sequence_url):
    urls = links(html, sequence_url)
    parent = urlsplit(sequence_url).path.rsplit("/", 1)[0] + "/"
    urls = [url for url in urls if urlsplit(url).path.rsplit("/", 1)[0] + "/" == parent]
    images, unparsed = [], []
    for url in urls:
        if unquote(urlsplit(url).path).lower().endswith((".jpg", ".jpeg")):
            try:
                images.append(parse_image(url))
            except ValueError:
                unparsed.append(url)
    original_epochs = [row["capture_epoch_s"] for row in images]
    images.sort(key=lambda row: (row["capture_epoch_s"], row["filename"]))
    epochs = [row["capture_epoch_s"] for row in images]
    deltas = [b - a for a, b in zip(epochs, epochs[1:])]
    positive = [delta for delta in deltas if delta > 0]
    cadence = statistics.median(positive) if positive else None
    gaps = [{"after_epoch_s": a, "before_epoch_s": b, "gap_s": b - a}
            for a, b in zip(epochs, epochs[1:]) if cadence and b - a > cadence * 1.5]
    return {
        "images": images, "jpeg_count": len(images), "unparsed_jpeg_urls": unparsed,
        "mp4_urls": [url for url in urls if url.lower().endswith(".mp4")],
        "archive_urls": [url for url in urls if url.lower().endswith((".tgz", ".tar.gz", ".zip", ".tar"))],
        "listing_in_temporal_order": original_epochs == sorted(original_epochs),
        "duplicate_capture_epochs": [value for value, n in Counter(epochs).items() if n > 1],
        "reference_epochs_s": sorted({row["reference_epoch_s"] for row in images}),
        "reference_frame_count": sum(row["offset_from_visible_plume_s"] == 0 for row in images),
        "median_interval_s": cadence,
        "interval_histogram_s": dict(sorted(Counter(deltas).items())),
        "gaps_over_1_5x_median": gaps,
        "offset_range_s": [min(row["offset_from_visible_plume_s"] for row in images),
                           max(row["offset_from_visible_plume_s"] for row in images)] if images else [],
    }


def select_images(images, target_offsets):
    """Nearest available frame per target, deduplicated, without crossing onset."""
    chosen = {}
    for target in target_offsets:
        candidates = [row for row in images if (
            row["offset_from_visible_plume_s"] < 0 if target < 0 else
            row["offset_from_visible_plume_s"] > 0 if target > 0 else
            row["offset_from_visible_plume_s"] == 0)]
        if not candidates:
            continue
        row = min(candidates, key=lambda row: (
            abs(row["offset_from_visible_plume_s"] - target), row["capture_epoch_s"]))
        chosen.setdefault(row["filename"], {**row, "requested_offsets_s": []})["requested_offsets_s"].append(target)
    return sorted(chosen.values(), key=lambda row: row["capture_epoch_s"])


def validate_image(path):
    """Fully decode JPEG, hash file and RGB pixels, and expose EXIF without guessing."""
    path = Path(path)
    with Image.open(path) as image:
        if image.format != "JPEG":
            raise ValueError("Image is not JPEG")
        if image.width * image.height > 50_000_000:
            raise ValueError("Image exceeds pixel safety limit")
        image.verify()
    with Image.open(path) as image:
        image.load()
        rgb = image.convert("RGB")
        red, green, blue = rgb.split()
        gray = (ImageChops.difference(red, green).getbbox() is None
                and ImageChops.difference(red, blue).getbbox() is None)
        exif = image.getexif()
        exif_ifd = exif.get_ifd(34665) if 34665 in exif else {}
        original = exif_ifd.get(36867, exif.get(36867))
        offset = exif_ifd.get(36881, exif.get(36881))
        return {
            "decode_ok": True, "format": image.format, "width": image.width,
            "height": image.height, "mode": image.mode, "pixels_are_grayscale": gray,
            "file_bytes": path.stat().st_size, "sha256": sha256(path.read_bytes()).hexdigest(),
            "rgb_pixel_sha256": sha256(f"{image.size}:RGB:".encode() + rgb.tobytes()).hexdigest(),
            "exif_datetime": str(exif.get(306)) if exif.get(306) is not None else None,
            "exif_datetime_original": str(original) if original is not None else None,
            "exif_offset_time_original": str(offset) if offset is not None else None,
        }


class ArchiveClient:
    """One serial request/second by default; bounded retries and atomic JPEG writes.

    Existing files are decoded and checked against a prior manifest hash when
    supplied. These hashes establish local integrity, not publisher checksums.
    """

    def __init__(self, interval_s=1.0, attempts=3, offline=False):
        if interval_s < 0 or attempts < 1:
            raise ValueError("Invalid request/retry settings")
        self.interval_s, self.attempts, self.offline = interval_s, attempts, offline
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "FireSight-research/0.1 (bounded archived FIgLib audit)",
            "Accept-Encoding": "identity",
        })
        self.last_request = None
        self.request_count = 0
        self.failures = []
        self.transfer_bytes = 0

    def close(self):
        self.session.close()

    def _get(self, url):
        return self._request(url, "GET")

    def _request(self, url, method):
        url = official_url(url)
        if self.offline:
            raise FileNotFoundError(f"Offline cache miss: {url}")
        if self.last_request is not None:
            time.sleep(max(0, self.interval_s - (time.monotonic() - self.last_request)))
        self.last_request = time.monotonic()
        self.request_count += 1
        request = self.session.head if method == "HEAD" else self.session.get
        response = request(url, stream=True, timeout=(10, 60), allow_redirects=False)
        try:
            response.raise_for_status()
            if response.status_code != 200:
                raise ValueError(f"Unexpected HTTP status {response.status_code}: {url}")
        except Exception:
            response.close()
            raise
        return response

    def _retry(self, error, attempt):
        self.failures.append(f"{type(error).__name__}: {error}")
        if self.offline or attempt + 1 == self.attempts:
            raise error
        response = getattr(error, "response", None)
        status = response.status_code if response is not None else None
        if status is not None and status not in (408, 429, 500, 502, 503, 504):
            raise error
        wait = 2 ** attempt
        if response is not None and response.headers.get("Retry-After"):
            raw = response.headers["Retry-After"]
            try:
                delay = float(raw)
            except ValueError:
                delay = parsedate_to_datetime(raw).timestamp() - time.time()
            wait = max(wait, delay)
        if wait > 60:
            raise error  # Fail rather than retry earlier than the server permits.
        time.sleep(wait)

    def _chunks(self, response, limit):
        declared = response.headers.get("Content-Length")
        if declared is not None and int(declared) > limit:
            raise BudgetExceeded(f"Content-Length exceeds {limit} byte limit")
        count = 0
        for chunk in response.iter_content(chunk_size=64 * 1024):
            count += len(chunk)
            self.transfer_bytes += len(chunk)
            if count > limit:
                raise BudgetExceeded(f"Stream exceeds {limit} byte limit")
            yield chunk
        if declared is not None and count != int(declared):
            raise OSError(f"Incomplete response: expected {declared}, received {count}")

    def fetch_text(self, url, cache_path, refresh=False):
        path = Path(cache_path)
        if path.exists() and not refresh:
            return path.read_text()
        for attempt in range(self.attempts):
            try:
                with self._get(url) as response:
                    body = b"".join(self._chunks(response, 2_000_000))
                text = body.decode("utf-8")
                path.parent.mkdir(parents=True, exist_ok=True)
                partial = path.with_name(path.name + ".part")
                partial.write_text(text)
                partial.replace(path)
                return text
            except (requests.RequestException, OSError) as error:
                self._retry(error, attempt)

    def fetch_headers(self, url, cache_path, refresh=False):
        """Cache a HEAD result, including unavailable resources; never GET an archive.

        Content-Length is compressed-object size. Multipart S3 ETags are not MD5
        checksums. Cached failures are retained as evidence until explicit refresh.
        """
        path = Path(cache_path)
        if path.exists() and not refresh:
            return json.loads(path.read_text())
        if self.offline:
            raise FileNotFoundError(f"Offline header cache miss: {url}")
        record = None
        for attempt in range(self.attempts):
            try:
                with self._request(url, "HEAD") as response:
                    record = {"url": url, "method": "HEAD", "status_code": response.status_code,
                              "checked_at_utc": utc_iso(time.time()),
                              "headers": {key.lower(): value for key, value in response.headers.items()}}
                break
            except (requests.RequestException, OSError, ValueError) as error:
                try:
                    self._retry(error, attempt)
                except (requests.RequestException, OSError, ValueError):
                    response = getattr(error, "response", None)
                    record = {"url": url, "method": "HEAD", "checked_at_utc": utc_iso(time.time()),
                              "status_code": response.status_code if response is not None else None,
                              "headers": {key.lower(): value for key, value in response.headers.items()} if response is not None else {},
                              "error": f"{type(error).__name__}: {error}"}
                    break
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        partial.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        partial.replace(path)
        return record

    def download_jpeg(self, url, path, max_bytes, expected_sha256=None):
        url = official_url(url)
        frame = parse_image(url)
        if frame["capture_epoch_s"] > time.time() - 86400:
            raise ValueError("Refusing imagery newer than 24 hours")
        path = Path(path)
        if path.exists():
            try:
                result = validate_image(path)
                if expected_sha256 is None or result["sha256"] == expected_sha256:
                    return result, "reused_verified"
            except (OSError, ValueError):
                pass
        if self.offline:
            raise FileNotFoundError(f"Missing or failed verification in offline mode: {path}")
        if max_bytes <= 0:
            raise BudgetExceeded("No remaining download budget")
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        for attempt in range(self.attempts):
            try:
                with self._get(url) as response, partial.open("wb") as output:
                    for chunk in self._chunks(response, max_bytes):
                        output.write(chunk)
                result = validate_image(partial)
                if expected_sha256 is not None and result["sha256"] != expected_sha256:
                    raise ValueError("Downloaded bytes differ from prior manifest; review source revision")
                partial.replace(path)
                return result, "downloaded"
            except BudgetExceeded:
                raise
            except (requests.RequestException, OSError, ValueError) as error:
                self._retry(error, attempt)
            finally:
                partial.unlink(missing_ok=True)
