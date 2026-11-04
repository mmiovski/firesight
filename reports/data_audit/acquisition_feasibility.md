# FireSight acquisition feasibility

November 3, 2026 (America/Denver). Scope: inventory, provisional incident grouping, bounded access probes, and an acquisition proposal. **Full acquisition is awaiting review.**

## 1. FIgLib inventory and storage

The [main index](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/index.html) lists **525 sequences**. The [Tar index](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/index.html) adds one sequence candidate: **526 listings and 526 `.tgz` objects investigated**, with all listing requests and archive HEAD probes returning HTTP 200. Headers establish availability/size, not archive integrity.

Main-index year counts: 2016: 14, 2017: 41, 2018: 66, 2019: 91, 2020: 92, 2021: 13, 2022: 23, 2023: 36, 2024: 69, 2025: 50, 2026: 30. Including the additional sequence changes 2024 to 70. Parsed type tokens across all 526 entries are 480 color, 26 monochrome, and 20 unspecified; camera IDs and original names are preserved, including one unresolved name.

| Measured item | Result |
| --- | ---: |
| Nonempty sequence listings | 525 |
| Listed JPEGs, not necessarily unique or valid | 40,392 |
| JPEGs with plume-relative filename offsets | 40,212 |
| Timestamp-only JPEGs without onset offsets | 180 |
| MP4 links enumerated, not downloaded/fully probed | 524 |
| All compressed `.tgz` sizes from HEAD | **37,741,834,539 bytes / 37.74 GB / 35.15 GiB** |
| Main-index `.tgz` total | 37,682,808,284 bytes |
| Largest `.tgz` | 170,084,254 bytes / 170.08 MB |

**Resource and metadata exceptions:**

- `20241108_ResortFire_rm-s-mobo-c` is absent from the main index, but its direct listing contains 81 annotated JPEGs and an MP4 link. Its 59,026,255-byte archive is reachable. All 81 filenames/epochs match `20241108_GardenFire_rm-s-mobo-c`; one downloaded frame from each is **byte-identical**. This suggests duplicate/alias curation, not an additional independent fire. Whole-sequence byte identity and the correct incident name remain unverified. Literal `+` links in the orphan HTML initially returned 403; encoding them as `%2B` succeeds. The reusable client now handles this and has a regression test.
- `20250123_GilmanFire_tdllns-mobo-c` has an empty listing and a **150-byte archive**, with a malformed camera suffix. It is a likely placeholder, not usable imagery established by this audit. A separate correctly named GilmanFire sequence exists. Both IDs remain recorded; the name hint is an explicit review link, not a repair or merge.
- `20200831_FIRE_wc-n-mobo-c` contains 180 epoch-only JPEG filenames. Capture times are recoverable; smoke-onset offsets are not. No onset or smoke labels were invented.
- **53 annotated sequences lack an exact zero frame; 92 sequences trigger internal-gap flags** (>1.5× their median interval). Three have inconsistent derived references: PrescribedFireNearWitchCreek (19-second spread) and the two Starr Clubfire imagers (360-second spreads). All reference values are retained. The earlier 2016 overlay-clock concern remains flagged.
- No equal archive ETag-and-size pairs were found. This does not exclude repeated imagery, as the GardenFire/ResortFire evidence shows. Multipart S3 ETags are not MD5 checksums. Full image decoding, archive membership, and cryptographic integrity remain untested outside the small samples.

**Storage proposal, not a measured extraction total:** allow 1.05–1.25× compressed size for extracted raw data (**39.63–47.18 GB**), or **77.37–84.92 GB** retaining both archives and extraction. One-archive-at-a-time extraction needs approximately 179–213 MB extra for the largest archive under that assumption. The orphan gzip footer reports 59,515,904 uncompressed tar bytes *modulo 4 GiB*; this single diagnostic is not a global expansion guarantee. Only a 65,536-byte prefix and 8-byte footer were fetched, never a full archive. Estimates exclude MP4s, auxiliary collections, negatives, processing products, and model caches; HPWREN's broader library-size statement has a different scope.

## 2. Independent-fire grouping

`event_grouping_manifest.json` preserves every sequence ID, view/imager ID, and camera-specific reference timestamp(s), with evidence, confidence, review flags, and explicit unresolved relationships.

Same-date informative names and same-view color/monochrome pairs with references within two seconds are grouped provisionally. Cross-camera generic `FIRE` records remain separate. Cross-date names, Jimfire clock qualifiers, nearby references, and duplicate/name hints become explicit review links.

Results: **439 conservative groups, 438 with listed imagery**. Name-only screening identifies 22 managed-fire and 11 non-wildland candidate groups. Excluding those and the empty entry leaves **405 potential wildland or unclassified groups**; following all plausible links gives **315 components**. Thus **roughly 315–405 is a working scenario estimate**, not a verified wildfire count, confidence interval, or proven bound. There are 168 named wildfire-candidate groups and 237 nonempty unclassified groups; all category assignments need review. **Zero incident groups were independently confirmed.**

The 169 review relationships form 335 guard components across all categories. These flag possible leakage, not confirmed incidents or split assignments. Resolve aliases, continuations, background fires, and time-only links before splitting. Post-reference frames remain unverified smoke labels.

## 3. Matched HPWREN fire-free footage

The [current user guide](https://www.hpwren.ucsd.edu/cameras/help.html) describes retrospective image lists, epoch-named JPEGs, standardized MP4s, Pacific-time three-hour blocks, and a 90-day browsing window. The [migration account](https://www.hpwren.ucsd.edu/news/20250701/index.html) describes tiered/Glacier storage and staff restoration of older material; its 30/90-day descriptions differ. Treat retention as a documented target, not universal camera/day availability.

Exact-ID matching against the [public camera catalog](https://www.hpwren.ucsd.edu/cameras/sites.js) found **114 currently active matches among 145 parsed FIgLib imager IDs**, with 31 unmatched. An unchanged identifier does not establish unchanged historical hardware or viewpoint; no coordinates or geospatial mappings were extracted.

Actual probes for October 15, 2026:

| Probe | Result |
| --- | --- |
| LP South color, Q4/Q7; HP North color, Q4/Q7 | Four HTTP-200 lists; 180 frames each; approximately one-minute cadence |
| Santa Ynez North monochrome, Q4/Q7 | HTTP 403 AccessDenied |
| Same Santa Ynez imager, July 7, 2017 list | HTTP 403 AccessDenied |
| One LP South JPEG | HTTP 200; decoded 3072×2048; 424,407 bytes |
| LP South Q4 MP4 HEAD | HTTP 403; no video downloaded |

A 403 does not distinguish missing objects from access/storage restrictions. A recent matched pilot is feasible; continuous historical coverage is unproven. Autumn 2026 cannot cover all 2016–2026 seasons/viewpoints. Targeted HPWREN restoration and camera-history clarification will be needed; no request was sent.

**No period is certified fire-free.** Review entire contiguous clips, compare incident/context records and other views, and independently annotate/adjudicate; retain uncertainty under poor visibility. Absence from FIgLib or incident logs is insufficient. Match season/light/viewpoint and include haze, fog, clouds, dusk/night plus ordinary conditions. A 100,000-frame pilot needs **40–120 GB** at an assumed 0.4–1.2 MB/frame; one million needs 0.4–1.2 TB. These are planning scenarios.

## 4. Synoptic historical-weather feasibility

[Open Access](https://synopticdata.com/open-access-program/) currently requires eligible U.S. academic affiliation/.edu registration and approval for a defined region/project. Standard access advertises **up to one year of history** and one concurrent response; extended history/networks require scoped approval. This does not cover the full 2016–2026 requirement by default.

Two credential-free tests were performed and saved: a California RAWS station-metadata query (`network=2`) and a one-hour KSAN time-series query in June 2016. **Both returned HTTP 401, “Missing token”; zero observation records were obtained.** These failures establish an authentication requirement, not absent stations or absent historical records.

Synoptic [network documentation](https://docs.synopticdata.com/services/networks) and its [provider demo](https://synopticdata.com/demo-page) identify RAWS as network 2 with network-level records extending before 2016. Southern California coverage is plausible, but **no account-accessible station/sensor coverage near the cameras has been verified**. Network history does not establish continuous data at a particular station. Use [Metadata](https://docs.synopticdata.com/services/metadata) with sensor periods of record, historical station/siting metadata, and an observation-time range; do not select only currently active stations.

Desired variables are temperature, relative humidity, wind speed/direction/gust, precipitation, and pressure; fuel moisture/temperature where available. [Time Series](https://docs.synopticdata.com/services/time-series) returns station-native timestamps, with UTC inputs/default outputs. RAWS is typically hourly ([federal access overview](https://www.wildfire.gov/page/access)); other station/sensor cadences vary and need measurement. Minute-resolution imagery does not imply minute-resolution weather. The [API limits](https://docs.synopticdata.com/services/api-performance-and-limits) include 100,000 station-hours per time-series request and account-specific regional/rolling historical restrictions; a syntactically successful response can still omit out-of-contract history.

**Manual action:** apply if eligible or discuss research access with Synoptic. Request the Southern California HPWREN footprint, RAWS/other networks, 2016–2026, variables, and extended-history entitlement explicitly. Keep the approved token outside Git; validate small 2016/2020/2026 windows, sensor coverage, QC, and gaps before bulk use. No credentials were requested or used.

[ERA5-Land](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land?tab=overview) is the fallback: global hourly reanalysis from 1950, 0.1° grid/native ~9 km. It is not a substitute for local station measurements without assessing terrain/resolution limitations. CDS access/terms and actual requested-period availability still require checking; no reanalysis was downloaded.

## 5. Proposed Delta acquisition and storage

[Delta storage documentation](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/data_mgmt.html) lists nominal defaults: home 100 GB, shared projects 500 GB, work/HDD 1,000 GB; NVMe is available by request. These are not verified account resources. Projects/work are documented without routine purging, but are not archival backup. Node-local `/tmp` is transient; allocation expiry affects access, with a 30-day data-management grace period.

After separate authorization, run **`accounts` and `quota`** on Delta to identify the local allocation code and actual group/user byte and file limits, existing usage, and headroom. Confirm allowed transfer execution hosts and outbound HTTPS with NCSA. No login, account lookup, or quota check occurred in this task.

| Proposed location | Role |
| --- | --- |
| `/projects/<allocation>/firesight/raw/` | Immutable compressed originals, if quota permits |
| `/projects/<allocation>/firesight/manifests/` | Validated inventory, hashes, review/validation state; no second full raw copy |
| `/work/hdd/<allocation>/firesight/interim/` | Bounded extraction/validation staging |
| `/work/hdd/<allocation>/firesight/processed/` | Reproducible processing products |
| Granted NVMe or job-local `/tmp` | Disposable hot training cache; copy needed results out before cleanup |

**Recommended route:** direct HTTPS from HPWREN to an NCSA-approved transfer/compute location, avoiding the Mac as bulk staging. [NCSA recommends Globus for large transfers](https://docs.ncsa.illinois.edu/en/latest/common/transfer.html); documented collections include NCSA Delta and ACCESS Delta. Globus transfers between [configured collections](https://docs.globus.org/api/transfer/overview/), so a public CDN URL is not by itself a source collection. Use Globus if HPWREN or an institutional staging host supplies a suitable source; none was verified here.

Proposed handling: start one transfer; increase to two only after HPWREN/NCSA agreement. Honor rate limits/Retry-After/backoff. Resume `.part` files after object-identity/range checks (HTTP 206 was verified). Validate length, SHA-256, gzip/tar traversal, safe paths, and JPEG decoding; retain URL/ETag/date/logs. Local hashes do not establish publisher authenticity. Promote atomically, extract one archive at a time, then use moderate-size validated shards and selective fast-storage caching. Avoid repeated extraction and excessive small-file I/O. No transfer implementation or Slurm scripts were created.

FIgLib archives plus full extraction and a 100k-frame negative pilot imply roughly **117–205 GB before processing/caches/checkpoints**. Plan at least ~250 GB headroom for that initial scenario and reassess larger negative collections and derived products; a 1 TB work allocation may be appropriate but is unverified. Arrange durable external retention before allocation expiry.

## 6. Validation, deliverables, and next decisions

- **54 tests pass**, preserving the original 27. Coverage includes HEAD-only access, caching, alternate filename schemas, grouping uncertainty, determinism, duplicate-list detection, empty entries, and URL escaping.
- Rebuild both JSON manifests from cached evidence with zero HTTP; final validation records their reproducible hashes. Generated metadata/downloads remain ignored; this report and implementation are reviewable. No dependencies or ML frameworks were installed.
- New JPEG downloads total **3 files / 1,278,909 bytes** (one candidate negative and two duplicate-check frames), all decoded. The 65,544 archive-range bytes and small HTML/metadata probes keep new acquisition far below 100 MB. No full archive, video, or bulk weather data was downloaded.
- Public-access failures are preserved: Synoptic 401s; negative-footage 403s; the orphan raw-plus 403 that was resolved. The empty listing, onset conflicts, and unverified labels/groupings remain data issues, not silently corrected results.

Ignored artifacts in `data/interim/figlib/feasibility/`: `archive_inventory.json`, `event_grouping_manifest.json`, `camera_match_inventory.json`, `feasibility_assessment.json`, run/validation records, and cached evidence/probes. HTML preserves every filename; JSON retains identifiers, URLs, formats, sizes, temporal summaries, and reference evidence.

```sh
source .venv/bin/activate
python scripts/figlib_inventory.py --offline
python scripts/figlib_group_events.py
mkdir -p .cache
python -m pytest --basetemp=.cache/pytest
```

**Before proceeding:** review duplicate/alias cases, event taxonomy, onset/clock anomalies and negative-label rules; decide which historical negative windows need restoration; obtain Synoptic eligibility/extended-history approval and a private token; verify Delta allocation/quota/transfer policy and storage budget; then approve the full acquisition scope. No dataset splits, weather alignment, geospatial processing, cluster connections, commits, or pushes were performed.

Imagery credit: HPWREN, University of California San Diego ([HPWREN](https://www.hpwren.ucsd.edu/)); copyright is held by the Regents of the University of California. Cite [Dewangan et al. (2022)](https://doi.org/10.3390/rs14041007). Current [HPWREN conditions](https://www.hpwren.ucsd.edu/cc.html) license archived data under CC BY-NC 4.0 for noncommercial use; commercial and automated real-time uses have separate conditions. All imagery probed here is older than 24 hours. Preserve credit/license/modification notices and use the prescribed publication wording. HPWREN requires: “HPWREN data are not intended to be used as a decision-making tool, or as a replacement for such tools.” No external messages or registration requests were sent.
