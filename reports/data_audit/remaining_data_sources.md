# Remaining data sources — Task 5 pilot

2026-11-10, America/Denver. **Small pilots completed; full auxiliary acquisition is not authorized or started.** Raw streams, weather and geospatial records remain separate. Candidate negatives are not certified fire-free intervals.

## Task 4 handoff

Task 4 was independently rechecked and pushed as [`a01ba8d`](https://github.com/mmiovski/firesight/commit/a01ba8d081a7bc766f1aa2d61b3a7cbc2b46c6b5). The final ledger remains `99625f5cac17372864308f469a2289bd7e39c6e199ffce61bbda82849712dbcc`: **524 verified archives / 37,674,897,661 compressed bytes / 41,670 raw JPEG members**, one explicit CoolFire exclusion, one confirmed empty placeholder and three scientific quarantines. All 524 paths/sizes and recorded checksum/identity proofs agree; all 27 automated receipt file hashes/bindings passed. Three representative payloads passed fresh SHA-256 checks; this was not a repeated full-corpus payload hash scan. Storage still reconciles to 37,676,118,016 allocated archive bytes plus 226,848,768 manifest bytes. The first recheck exceeded its short timeout; a workload-appropriate bounded recheck passed through the same SSH master.

The acquisition LaunchAgent is **persistently disabled and unloaded**; its recurring heartbeat was **deleted**, with its old configuration, plist and logs preserved. No acquisition process, loaded worker, additional acquisition automation or user crontab remains. Unrelated schedules and Globus were not disabled. Evidence: ignored `.cache/task5/task4_independent_recheck.json` and `task4_monitor_shutdown.json`. The final Task 4 suite passed again (277 tests). Task 5 changes remain uncommitted.

## Camera coordinates and history

The newly retrieved [HPWREN catalog](https://www.hpwren.ucsd.edu/cameras/sites.js) exactly matches **114 of 145 FIgLib camera IDs**, spanning 36 current sites and **33 distinct nearest 0.1° grid nodes**. Thirty-one IDs remain unmatched; similar names are not substituted. The three pilot sites have unchanged published coordinates versus the prior mapping:

| Site / pilot camera | Published latitude, longitude | Current nearest ERA5 grid |
| --- | --- | --- |
| Lyons Peak / `lp-s-mobo-c` | 32.70153, −116.76457 | 32.7, −116.8 |
| High Point / `hp-n-mobo-c` | 33.36302, −116.83622 | 33.4, −116.8 |
| Otay Mountain / `om-e-mobo-c` | 32.59480, −116.84470 | 32.6, −116.8 |

These are publisher-verified **current site coordinates**, not independent surveys or fire/plume locations. The catalog does not explicitly state the datum; using EPSG:4326 is recorded as an operational assumption. **Zero historical camera-location/viewpoint mappings are verified.** Original deployment/hardware/relocation caveats remain; no current coordinates were assigned to historical images. Historical weather dates below are fixed-grid access tests only. The Lyons monochrome and color imagers share a view and are not independent scenes/incidents.

## HPWREN candidate-negative footage

The [public archive interface](https://www.hpwren.ucsd.edu/cameras/help.html) supplied **108 consecutive minute-cadence JPEGs**: `lp-s-mobo-c`, `hp-n-mobo-c` and `lp-s-mobo-m`, each with 12-frame windows on August 15 (10:25 Pacific), November 5 (10:25 Pacific) and November 5 (00:30 Pacific), 2026. All nine three-hour listings were retrieved and all images fully decoded/hash checked at 3072×2048 RGB; the monochrome camera stream is also JPEG-encoded in RGB. All nine recent video HEAD probes returned 200, but no full videos were downloaded. Filename epochs are UTC; directory dates and Q blocks are Pacific civil time, including the November standard-time offset. Source hashes, timezone-aware timestamps, ordered intervals, dimensions and continuity are preserved. The pilot never accesses live imagery.

Stored JPEGs total **50,142,026 bytes**; the persistent negative-pilot ledger charges **50,166,326 body bytes** including listings, well below its stricter 100 MB cap and the requested 1 GB maximum. Observed adjacent stream coverage is **1.6492 camera-hours**, or **1.0994 hours after collapsing simultaneous color/monochrome same-view periods**. Do not count the nine advertised three-hour blocks as 27 acquired camera-hours. Prior disjoint pilot coverage is 1.0978 stream-hours; combined stream exposure is 2.7469 hours, not verified-negative exposure. No duplicate content hashes, corrupted JPEGs or downloaded cadence gaps were found. **Verified fire-free exposure remains zero**; the separate verified-interval manifest is empty and every smoke label remains null.

Limited contact-sheet triage inspected first/middle/last reduced frames (27/108), showing daylight, thin clouds, distant haze, nighttime darkness/city lights and both image types. Haze origin remains unresolved; dense fog/rain and night smoke absence were not verified. No same-camera/date overlap was found in the frozen FIgLib inventory, but that does not establish absence of fires, prescribed burns or transported smoke. Full-resolution temporal review, visibility assessment and independent incident/smoke adjudication are required before certifying intervals. These pilots are preliminary source-access checks, not target annotations or a false-alarm benchmark.

Historical availability is narrower than successful HEAD responses imply. Of nine older video endpoints (three cameras × October 2016/January 2020/January 2026), eight returned HEAD 200 with `DEEP_ARCHIVE` metadata and one returned 403. **All eight tiny range body probes returned 403 `AccessDenied`** (888 response bytes combined), so none established downloadable historical video. Cold-storage status is documented; the response does not prove storage class alone caused the denial. Restoration and access permissions need clarification with HPWREN. No restore request, contact message or full video download was initiated. Recent pilots cover summer/autumn; winter, dense fog and broader historical continuity remain gaps. [HPWREN's migration account](https://www.hpwren.ucsd.edu/news/20250701/index.html) provides context for cold storage, not a guarantee that a particular clip can be restored.

## ERA5-Land access and pilot validation

The user's private CDS configuration passed **actual account authentication and dataset submission/download**, including an initial one-variable access probe. No key, account configuration, authentication header or temporary authorized result URL was copied to Git, reports, manifests or Delta. The [official dataset](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries) and its live request schema were preserved as public source metadata. API job IDs and exact nonsecret requests persist for restart recovery; an ambiguous interrupted submission stops instead of silently resubmitting.

The pilot downloaded nine grid/day requests: three deduplicated grid nodes × **2016-07-18, 2020-01-15 and 2026-10-15**. All eight requested variables are present in **45 CSV groups / 216 point-hours / 1,728 values**, with **zero missing values**, 24 ordered UTC hours per day and matching returned coordinates (floating-point tolerance only). The nine result ZIPs total **22,835 bytes**. Original ZIPs, member hashes, raw coordinates/timestamps, dataset DOI and request provenance are retained. No weather/image join was performed; historical camera validity remains unresolved.

| Source variable | Preserved units / interpretation |
| --- | --- |
| 2 m temperature / dewpoint | K |
| 10 m U / V wind | m s⁻¹; grid-scale eastward/northward components |
| Surface pressure | Pa |
| Total precipitation | m over the preceding hour |
| Surface solar radiation downward | J m⁻² over the preceding hour |
| Volumetric soil water level 1 | m³ m⁻³, top 0–7 cm |

The [current product guide](https://confluence.ecmwf.int/pages/viewpage.action?pageId=536218894) documents a 0.1° grid, hourly frequency, roughly five-day latency and **already de-accumulated** precipitation/radiation for this time-series product. Values are not differenced again; midnight represents the preceding hour across the day boundary. An hourly mean flux would divide the energy by 3,600. The pilot preserves **nine negative-value flags: six tiny precipitation values (minimum −1.1920974e−8 m) and three radiation values (minimum −2 J m⁻²)**. These may be numerical/de-accumulation artifacts; no root cause was proved and nothing was silently clipped. A QC policy is needed before use.

Wind speed and relative humidity were computed only as separate pilot diagnostics, retaining all source values/units. Future use must enforce valid-time/interval-end ≤ image timestamp and preserve missingness rather than filling from later observations. Retrospective reanalysis and same-day annual maps are not automatically available to a real-time detector: product latency and publication date require a separate availability policy. Mountain-site elevation, exposure and wind biases remain significant at this spatial resolution. The current public form ends at 2026-11-04; future 2026 dates were not requested.

## Terrain and historical land cover

The [USGS 3DEP service](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer) supplied **three 65×65 float DEM GeoTIFFs**, one per published pilot site. CRS/georeferencing and all pixels were validated. Center elevations are **1,130.13 m (Lyons), 1,870.53 m (High Point), 1,085.45 m (Otay)**. Exports use EPSG:3857 and approximately 20.3–20.5 projected-metre pixels; this is an export spacing, **not a claim of native source resolution**. The underlying mosaic is multi-resolution and identifies October 2026 source/service publication. Source acquisition dates and vertical datum are not established uniformly; no historical-terrain assumption or slope processing was added. The separate elevation-point endpoint returned HTTP 500; the raster service worked.

The [Annual NLCD coverage service](https://www.mrlc.gov/data-services-page), linked by [USGS](https://www.usgs.gov/centers/eros/science/annual-nlcd-data-access), supplied **six native 30 m, 40×40 categorical GeoTIFFs**: 2016 and 2024 at each site, restricted to 1.2 km square patches. GeoTIFF EPSG:5070, transforms, classes and no-data semantics passed. Center class is 52 (shrub/scrub) at all six samples; surrounding class counts are retained. These are camera-site samples, not land-cover summaries of the distant camera field of view.

The request's statement that the series ends in 2024 is outdated: [USGS now documents 1985–2025](https://www.usgs.gov/centers/eros/science/about-annual-nlcd), and the live DescribeCoverage response independently lists 2025. The pilot deliberately retains 2016/2024 comparisons: **2024 is two years earlier than 2026**, never an observation of 2025/2026 conditions. For event features, prefer an appropriate pre-event product and record source-year/publication mismatches; same-year annual mapping may include post-fire changes and leak the outcome. No nationwide mosaics were downloaded.

## Storage, reproducibility and next review

Separate ignored manifests under `data/interim/auxiliary_task5/` are `candidate_negative_manifest.json`, `verified_fire_free_intervals.json`, `era5_land_manifest.json`, `weather_observations_manifest.json`, `camera_coordinates_and_history.json`, `terrain_manifest.json` and `land_cover_manifest.json`. Source snapshots, transfer budgets, API job IDs and full retrieval evidence remain alongside them. Raw pilots are isolated under `data/raw/auxiliary_task5/`. Delta storage uses HDD `raw/auxiliary_task5`, projects `manifests/auxiliary_task5`, and reserves NVMe `auxiliary_task5` for later disposable processing; no processing data were created.

<!-- TASK5_TRANSFER_START -->
One bounded Globus pilot transfer `38cf8544-dd7a-11f1-9e9d-0effda64b40f` **SUCCEEDED**. The Mac collection initially denied the repository raw path before any task submission; verified hard links were staged under its existing approved staging directory without changing collection permissions. The original manifest/ownership state was retained. Independent Delta SHA-256 checks passed for **all 136 files / 50,399,695 logical bytes / 43,164,672 allocated bytes** on HDD, including JPEGs, small rasters, weather results and raw provenance sidecars. This is about 50.4 MB, not full-scale acquisition. Local originals and owned staging hard links remain; no remote data was deleted. Persistent task/preflight/verification state is `.cache/task5/raw_transfer_state.json`.
Important manifests and the compressed full metadata/source-evidence snapshot are published under projects `manifests/auxiliary_task5/pilot-v1/`. All **12 snapshot files** were independently SHA-256 checked: **867,525 logical bytes / 897,024 allocated bytes**. These scoped totals exclude the separately retained audit/test-validation copies. The completed FIgLib ledger was rechecked and is unchanged. Metadata publication and measurement evidence are `.cache/task5/metadata_publication.json` and `metadata_storage.json`; `validation_summary.json` records final pilot outcomes. No auxiliary dataset or GPU workflow remains running.
<!-- TASK5_TRANSFER_END -->

Reproduce the bounded workflows after `pip install -e '.[dev,auxiliary]'`:

```sh
python scripts/auxiliary_pilot.py negative --offline
python scripts/auxiliary_pilot.py terrain
python scripts/auxiliary_pilot.py weather
```

The negative offline mode redecodes/hashes existing frames. Terrain reruns verify cached source hashes; weather reuses pinned job IDs and payload hashes, validates all CSV groups and does not resubmit completed requests. Source specification changes fail closed. Full tests passed **302 locally and 302 on Delta**; Delta results are recorded in `.cache/task5/remote_tests.log`. No ML framework was installed; only optional `cdsapi` and `pyproj` support was added. Task 5 source/configuration/report remain uncommitted for review.

A provisional full scope is the **114 exact current camera IDs / 36 sites / 33 deduplicated weather nodes**, subject to historical mapping review. For 2016-01-01 through current availability (2026-11-04), 33 nodes × eight float32 fields would be about **100.4 MB of values** (3,137,112 point-hours), plus coordinates, quality flags, provenance and CSV/ZIP overhead; this is a planning bound, not acquired history or verified station coverage. Pilot JPEG density is about **30.4 MB per observed stream-hour**; 1,000 stream-hours would be roughly 30.4 GB before metadata/context, and continuous multi-camera years would be terabyte scale. Small site DEM/land-cover patches are cheap, but the eventual spatial scope must follow verified view geometry and event requirements rather than arbitrary nationwide downloads.

Review needs before full auxiliary acquisition: historical camera/coordinate continuity and unresolved IDs; HPWREN historical restoration/access; independent negative-interval visibility/fire/smoke verification; paired-imager/event leakage and season/year/hardware confounding; ERA5 numerical QC and operational availability; pre-event land-cover year selection; durable export capacity outside temporary Delta. CDS authentication and public USGS access are now confirmed; no additional account credential is currently required. Full auxiliary acquisition, GPU work, final multimodal alignment and training were not started.

Attribution: Data courtesy of HPWREN, University of California San Diego (https://www.hpwren.ucsd.edu/). Follow [HPWREN CC BY-NC 4.0 and attribution/citation conditions](https://www.hpwren.ucsd.edu/cc.html), including the FIgLib paper attribution where applicable; public access does not waive noncommercial conditions. ERA5-Land: Copernicus Climate Change Service/ECMWF, DOI [10.24381/ee82e357](https://doi.org/10.24381/ee82e357), CC BY 4.0; derived diagnostics are identified. USGS 3DEP/Annual NLCD provenance and public-domain source acknowledgements are retained.
