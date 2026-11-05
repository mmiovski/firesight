"""Bounded public archived JPEG pilot, reusing the FIgLib serial retry policy."""

from datetime import datetime
import json
from pathlib import Path
import re
import time
from urllib.parse import unquote, urlsplit

import requests

from .feasibility import PACIFIC
from .figlib import ArchiveClient, BudgetExceeded, utc_iso, validate_image


def public_archive_url(url, now=None):
    """Restrict requests to public historical lists/JPEG/video HEAD, never live APIs."""
    parsed = urlsplit(url)
    path = unquote(parsed.path)
    if parsed.scheme != 'https' or parsed.netloc != 'cdn.hpwren.ucsd.edu' or parsed.query or parsed.fragment:
        raise ValueError('Not a public HPWREN archive URL')
    camera = r'[A-Za-z0-9]+-(?:[nsew]|tcs\d+)-(?:mobo(?:-[cm])?|iqeye)'
    image = re.fullmatch(rf'/MTA/({camera})/large/(\d{{8}})/Q([1-8])/(\d{{10}})\.jpg', path)
    listing = re.fullmatch(rf'/hpwren-cameras/({camera})/(\d{{4}})/(\d{{8}})/(\d{{8}})_({camera})_Q([1-8])\.txt', path)
    video = re.fullmatch(rf'/hpwren-cameras/({camera})/(\d{{4}})/(\d{{8}})/Q([1-8])\.mp4', path)
    if image:
        from .feasibility import pilot_urls
        pilot_urls(image[1], image[2], int(image[3]), int(image[4]))
        latest = int(image[4])
    elif listing or video:
        if listing:
            if listing[1] != listing[5] or listing[3] != listing[4] or listing[2] != listing[3][:4]:
                raise ValueError('Inconsistent listing path')
            date, quaver = listing[3], int(listing[6])
        else:
            if video[2] != video[3][:4]:
                raise ValueError('Inconsistent video year/date')
            date, quaver = video[3], int(video[4])
        # Conservatively require the entire local day to be more than 24h old.
        from datetime import timedelta
        latest = (datetime.strptime(date, '%Y%m%d').replace(tzinfo=PACIFIC) + timedelta(days=1)).timestamp()
    else:
        raise ValueError('Unsupported public archive path')
    if latest > (time.time() if now is None else now) - 86400:
        raise ValueError('Refusing data newer than 24 hours')
    return url


class PilotClient(ArchiveClient):
    """Global transfer accounting includes failed/retried response bodies.

    The persistent ledger is a conservative reservation budget: a crash cannot
    erase prior downloaded bytes and permit another unbounded run. No MP4 GET.
    """
    def __init__(self, ledger, max_bytes=100_000_000, **kwargs):
        super().__init__(**kwargs)
        self.ledger_path = Path(ledger)
        self.ledger = json.loads(self.ledger_path.read_text()) if self.ledger_path.exists() else {
            'reserved_body_bytes': 0, 'actual_body_bytes': 0, 'requests': []}
        if not 0 < max_bytes <= 100_000_000:
            raise ValueError('Pilot hard cap is 100 MB')
        self.max_bytes = max_bytes

    def _save(self):
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        part = self.ledger_path.with_suffix('.part')
        part.write_text(json.dumps(self.ledger, indent=2, sort_keys=True) + '\n')
        part.replace(self.ledger_path)

    def _request(self, url, method):
        public_archive_url(url)
        if method != 'HEAD' and url.endswith('.mp4'):
            raise ValueError('MP4 body downloads are disabled for this pilot')
        if self.offline:
            raise FileNotFoundError(f'Offline cache miss: {url}')
        if self.last_request is not None:
            time.sleep(max(0, self.interval_s - (time.monotonic() - self.last_request)))
        self.last_request = time.monotonic()
        self.request_count += 1
        response = self.session.request(method, url, stream=True, timeout=(10, 35), allow_redirects=False)
        try:
            response.raise_for_status()
            if response.status_code != 200:
                raise ValueError(f'Unexpected HTTP {response.status_code}')
        except Exception:
            response.close()
            raise
        return response

    def fetch(self, url, destination, max_object_bytes=2_000_000, expected_sha256=None, jpeg=False):
        public_archive_url(url)
        path = Path(destination)
        if path.exists():
            from hashlib import sha256
            digest = sha256(path.read_bytes()).hexdigest()
            if expected_sha256 and digest != expected_sha256:
                raise ValueError(f'Cached bytes changed: {path}')
            return (validate_image(path) if jpeg else {'sha256': digest, 'file_bytes': path.stat().st_size}), 'reused_verified'
        if self.offline:
            raise FileNotFoundError(f'Offline cache miss: {path}')
        if max_object_bytes < 1 or max_object_bytes > 2_000_000:
            raise ValueError('Pilot object limit must be 1..2000000 bytes')
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + '.part')
        for attempt in range(self.attempts):
            reserved = self.ledger['reserved_body_bytes']
            if reserved + max_object_bytes > self.max_bytes:
                raise BudgetExceeded('Persistent total pilot transfer budget exhausted')
            # Persist before the request; retain the reservation if the process dies.
            self.ledger['reserved_body_bytes'] += max_object_bytes
            self._save()
            received = 0
            record = {'url': url, 'method': 'GET', 'checked_at_utc': utc_iso(time.time()), 'status': None}
            try:
                with self._request(url, 'GET') as response:
                    record['status'] = response.status_code
                    declared = response.headers.get('Content-Length')
                    if declared is not None and int(declared) > max_object_bytes:
                        raise BudgetExceeded('Object Content-Length exceeds pilot limit')
                    with part.open('wb') as output:
                        # Read at most the reserved size; no body read after cap.
                        while received < max_object_bytes:
                            chunk = response.raw.read(min(65536, max_object_bytes-received))
                            if not chunk:
                                break
                            received += len(chunk)
                            self.transfer_bytes += len(chunk)
                            output.write(chunk)
                    if declared is None and received == max_object_bytes:
                        raise BudgetExceeded('Undelimited object reached reserved cap')
                    if declared is not None and received != int(declared):
                        raise OSError('Incomplete response body')
                result = validate_image(part) if jpeg else {'file_bytes': received}
                from hashlib import sha256
                result['sha256'] = sha256(part.read_bytes()).hexdigest()
                if expected_sha256 and result['sha256'] != expected_sha256:
                    raise ValueError('Source changed from pinned checksum')
                part.replace(path)
                return result, 'downloaded'
            except (requests.RequestException, OSError, ValueError) as error:
                record['error'] = f'{type(error).__name__}: {error}'
                status_response = getattr(error, 'response', None)
                if status_response is not None:
                    record['status'] = status_response.status_code
                if isinstance(error, BudgetExceeded):
                    raise
                self._retry(error, attempt)
            finally:
                part.unlink(missing_ok=True)
                record['body_bytes'] = received
                self.ledger['requests'].append(record)
                self.ledger['actual_body_bytes'] += received
                self.ledger['reserved_body_bytes'] -= max_object_bytes-received
                self._save()

    def head(self, url, cache):
        public_archive_url(url)
        # Parent implementation caches HTTP failures and does not GET video bodies.
        return self.fetch_headers(url, cache)
