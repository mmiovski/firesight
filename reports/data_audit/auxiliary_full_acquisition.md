# Auxiliary acquisition — Task 6

Status: **Task 6 acquisition complete with a documented SOJR source substitution.** ERA5-Land 33/33 grid nodes, Annual NLCD 396/396 patches and DEM 36/36 sites are acquired and independently verified on Delta. The 720-image candidate set is unchanged. Acquisition is closed; no GPU processing, alignment, training or recurring monitors are running.

Task 5 was validated with 302 local tests and committed/pushed from the Mac as `9f51556`. Its raw sources, private account configuration, immutable metadata, and scientific uncertainties were preserved. The completed FIgLib worker remains disabled and its recurring monitor remains deleted. Task 6 changes were approved for commit on 2026-11-11. The later vision backbone is **DINOv2-Large**; no training is performed here.

## SOJR pre-staged substitution — 2026-11-11

SOJR (`sojr-s-mobo-c`, 33.37862, −116.6223) now has a real terrain raster. The [official TNM Access API](https://tnmaccess.nationalmap.gov/api/v1/products) returned six dated 1/3 arc-second tiles. We selected the newest catalogued tile, **USGS 1/3 Arc Second n34w117 20260915**, source ID `6aa9fa861ba49b23655bd181`; its official [GeoTIFF](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/historical/n34w117/USGS_13_n34w117_20260915.tif) and [vendor metadata](https://thor-f5.er.usgs.gov/ngtoc/metadata/waf/elevation/1-3_arc-second/CA_SanDiegoCo_D24/USGS_13_n34w117_20260915.xml) are retained. No failed exportImage/WCS request was retried, no other provider was used, and no 1 arc-second fallback was needed.

The tile is NAD83/EPSG:4269, 10,812×10,812 F32, **1/3 arc-second (~10 m native spacing)**. The vendor XML explicitly declares metres and NAVD88. Publication is 2026-09-15; its broad metadata range 1951-01-01–2025-09-06 does not establish a SOJR-specific survey date or historical availability. This replaces the unavailable dynamic, mixed-resolution service for SOJR only; equivalent source detail, dates or datum for the other 35 exports are not assumed.

The original request bbox is longitude −116.6273..−116.6173, latitude 33.37362..33.38362, with the existing operational EPSG:4326 assumption. Projection and the original service's default square-pixel aspect adjustment produce EPSG:3857 bounds `[-12983001.59243791, 3945001.423908353, -12981668.509842867, 3946334.5065033957]`: **65×65 F32, 20.508963 projected metres/pixel**. The square padding slightly expands longitude; the requested coverage is fully included. An independent frozen BM service-extent regression checks this geometry rule.

Bilinear horizontal reprojection uses valid source support only, retains NAVD88 heights without vertical conversion, and refuses missing contributors rather than filling terrain holes. Source NoData is −999999; output NoData is −9999 with **zero missing pixels**. Patch elevations are **1389.329–1576.917 m**, centre **1506.666 m**. All 484 source blocks decoded locally, and a second independent extraction was byte-identical. Delta independently verified both file sizes/SHA-256 values and decoded/validated only the small patch, without bulk source processing on its login node.

| Payload | Bytes | SHA-256 |
|---|---:|---|
| Original source tile | 476,631,743 | `d36a615cdda24d81d4268984fbf97b0b0227a8c31fbdda85f963afb85a9f9f45` |
| Derived SOJR patch | 14,785 | `c59a360e30a58c4a55cfec1736167c51a3f1acd86060846c77a427f96a61e1cc` |

Globus tasks `69287af8-de11-11f1-9266-0affc602d875` (source) and `923c2eff-de11-11f1-80a7-0affc602d875` (patch) both **SUCCEEDED**, with checksum verification enabled, zero faults, no mirroring/deletion and independent Delta verification. No existing remote file was overwritten. New HDD roots are `raw/auxiliary_task6/sojr_tnm_v1` and `processed/auxiliary_task6/sojr_tnm_v1` under `/work/hdd/bidb/mmiovski/firesight`. Mac source/staging hard links are retained. New-source budget is separately pinned at 700 MB with a 600 MB per-tile limit; previous ledgers/budgets were not reset.

Current measured HDD storage, including owner markers and directories:

| Directory suffix | Logical bytes | Allocated tree bytes |
|---|---:|---:|
| `raw/auxiliary_task6/v1` | 426,365,273 | 430,977,024 |
| `raw/auxiliary_task6/sojr_tnm_v1` | 476,631,868 | 476,663,808 |
| `processed/auxiliary_task6/v1` | 285,107,973 | 285,253,632 |
| `processed/auxiliary_task6/sojr_tnm_v1` | 14,909 | 28,672 |

The canonical USGS manifest now contains **432 patches (36 DEM + 396 NLCD), 4,028,487 patch bytes**, with the original 431 records exactly unchanged. All 1,625 previously transferred files and 47 reused pilot payloads passed fresh local/destination checks as applicable. Weather, candidate imagery, FIgLib catalog and scientific eligibility remain unchanged. Original failures, closed-missing history, service snapshots and budgets are retained in immutable before/recovery records; the active missing flag is resolved only by this independently verified substitution.

**345 tests pass locally and 345 on Delta**, including 15 terrain regressions for grid geometry, both authorized native resolutions, realistic values, hashes, CRS, truncation, out-of-coverage bounds, overwrite protection and refusal to fill even one missing native pixel. Rasterio 1.4.4 is an optional terrain dependency; exact GDAL/PROJ versions and derivation are recorded. Upstream affine deprecation warnings do not affect results. No acquisition workers, FireSight launchd jobs, active recurring FireSight automations or matching cron entries remain; no monitors were created.

Evidence and pre-change snapshots are under `data/interim/auxiliary_task6/sojr_tnm_v1`; the checksum-bound immutable Delta projects revision is `/projects/bidb/mmiovski/firesight/manifests/auxiliary_task6/sojr_tnm_v1/evidence-c59a360e30a58c4a`. The source catalog, retrieval times/headers, vendor XML, SHA-256 identities, complete source-block validation, output geometry, reproduction proof, transfers and before/after manifest hashes are retained. The main new projects evidence bundle measured 2,394,009 logical bytes and 2,428,928 allocated tree bytes, with all 12 destination checksums verified; this excludes the subsequent small final-audit copy. These are integrity checks, not independent ground-survey accuracy certification. Historical camera positions/viewpoints, terrain temporal suitability, negative certification and existing scientific quarantines still need review before preprocessing. No alignment/training was started. Task 6 source, configuration, tests and this report are approved for a local commit; acquisition evidence remains ignored.

## Preserved earlier SOJR failures

The earlier `sojr_recovery_v1` revision closed SOJR as missing after two original HTTP 502 exports, one recovery JSON export HTTP 504, a direct-GeoTIFF REST export HTTP 504, and a WCS capability HTTP 504. Fresh service metadata returned HTTP 200 and matched its original snapshot. No raster was returned by those attempts. The bounded client retained request URLs/parameters, timestamps and statuses; gateway response bodies were not captured. No failed export request was retried for the later pre-staged substitution.

Those original ledgers, budgets, coordinates, service snapshots and the exact earlier missing-state manifests/report remain unchanged in the recovery evidence and new `before/` snapshots. The previous 20 MB recovery budget retains its conservative 6,011,123-byte charge. At that historical closure 330 tests passed on each system and coverage was 35/36. Current coverage is 36/36 with 345 passing tests on each system, as recorded above. The former failure remains in `resolved_failures`, linked to its source substitution; it is no longer an active missing record. This preserves the failed interfaces as evidence without claiming that they returned the replacement raster.

## Verified results — initial acquisition plus SOJR substitution

| Component | Reconciled result |
|---|---|
| ERA5-Land | 33/33 jobs, 95,064 hours/node, 2016-01-01–2026-11-04 inclusive; 3,137,112 point-hours and 25,096,896 variable values; 165 CSV groups in 33 source ZIPs (148,129,008 bytes) |
| Weather completeness/QC | Zero missing hours/values, duplicates, grid mismatches or broad physical-screen failures. 52,582 precipitation and 53,716 radiation values have small-negative flags; 3,031,053 point-hours pass every stated numeric screen. This is not a training-eligibility count. |
| Weather anomalies | Minimum precipitation −4.701542×10⁻⁸ m; minimum radiation −4 J/m². Original values are preserved. Flagged inputs are masked for derivations; no clipping or further de-accumulation. |
| USGS (current, including SOJR substitution) | 36/36 DEM sites, 396/396 Annual NLCD patches; 432 rasters, 4,028,487 bytes including nine reused pilot rasters |
| Candidate imagery | 720 decoded JPEGs, 16 intervals at eight sites; 287,485,733 referenced JPEG bytes. 38 pilot images reused, 682 new images. All 720 encoded-file hashes differ; independent scene/capture eligibility is not established. |
| Candidate time coverage | 12 nominal camera-hours; **11.733333 adjacent sampled camera-hours** at minute cadence. These are JPEG sequences, not full-frame-rate MP4 footage. **Verified fire-free: 0 hours**; no unresolved/gapped selected intervals. |
| New Delta files | 1,625 original files plus the source tile and SOJR patch = 1,627 independently SHA-256-verified files. All 47 reused pilot payloads (38 JPEGs + nine rasters) separately rechecked on Delta. |

The eight camera IDs are `lp-s-mobo-c`, `hp-n-mobo-c`, `om-e-mobo-c`, `bl-n-mobo-c` (current site `bl2`), `bm-s-mobo-c`, `pi-s-mobo-c`, `sm-s-mobo-c`, and `wc-n-mobo-c`. Each has 45 minute-spaced frames from 2026-08-15 daytime and 45 from 2026-11-05 nighttime. Neither weather/visibility diversity nor smoke absence is certified.

**Resolved source gap:** SOJR is now present through the pre-staged 1/3 arc-second substitution above. Original SOJR failures and separate BI HTTP 504 recovery remain preserved; no previous budget or completed record was reset.

## Transfer, storage and reproducibility

| Globus task | Scope | Result |
|---|---|---|
| `0cac748e-dd82-11f1-b357-02ffc7f41b19` | 1,559 files / 426,365,160 source bytes | SUCCEEDED, zero faults; every destination size/SHA-256 independently passed |
| `71b0ad8a-dd82-11f1-abbe-0affd629e535` | 66 files / 285,107,854 table bytes | SUCCEEDED, zero faults; every destination size/SHA-256 independently passed |

Checksum verification, exact file lists, quota checks and no destination deletion/mirroring were enforced. Transfer IDs, submission reservations, ownership markers and receipts persist in `.cache/task6/*_transfer_state.json`. Ambiguous lost submission replies stop for reconciliation instead of creating replacement tasks; known active tasks are monitored before checking files they may still be writing. Source originals and Mac staging hard links remain; no cleanup of earlier acquisitions was performed.

Actual measured Delta consumption (logical files / allocated tree, including markers/directories):

| Directory | Logical bytes | Allocated bytes |
|---|---:|---:|
| `/work/hdd/bidb/mmiovski/firesight/raw/auxiliary_task6/v1` | 426,365,273 | 430,977,024 |
| `/work/hdd/bidb/mmiovski/firesight/processed/auxiliary_task6/v1` | 285,107,973 | 285,253,632 |
| `/projects/bidb/mmiovski/firesight/manifests/auxiliary_task6/v1` | 3,854,679 | 3,891,200 |

The projects measurement covers the 12 immutable evidence payloads under `evidence-938bbe08b742a90f`; their hashes all passed. It excludes the subsequent, separate final-audit publication. Reused pilot files remain in their prior Task 5 root and are not duplicated in these totals. Shared-allocation quota reported HDD 64.39 GiB used / 1000 GiB soft limit, projects 33.57 GiB / 500 GiB. These allocation numbers include other project contents and are not Task 6 dataset sizes. NVMe was not used. Delta is temporary: retain remote data until final artifacts are exported and verified elsewhere and teardown is separately authorized.

`data_locations.json` maps source-relative manifest paths to the HDD raw/processed roots and the retained Task 5 raw root; do not resolve them under Delta's home checkout. Important manifests, source listings/metadata, configuration, code hashes, tests and finite execution scripts are preserved in the immutable projects evidence bundle. Local `.cache/task6/` retains execution, storage, transfer and source-synchronization evidence; `data/interim/auxiliary_task6/v1/task6_status.json` records COMPLETE_WITH_SOURCE_SUBSTITUTION; prior partial/missing states remain in immutable snapshots.

Original validation: **330 tests passed locally and 330 on Delta**; latest substitution validation is 345 on both systems, with checksum-matched source/test files and XML/log evidence. `git diff --check` passes. All weather ZIP group reads passed CRC and time/grid/variable validation; original ZIP hashes, QC totals and Parquet hashes were independently reconciled. All 431 raster CRS/transforms and 720 JPEG decodes/checksums passed locally; all 16 temporal summaries reproduce. One initial remote test attempt returned no result at its short deadline; the bounded rerun and final suite passed. A local reproduction assertion needed JSON histogram-key normalization (integer keys become strings in JSON); canonical comparison passed without changing imagery or thresholds. No scientific validation exception was introduced.

The original FIgLib catalog remains byte-identical locally and in durable Delta projects storage: `99625f5cac17372864308f469a2289bd7e39c6e199ffce61bbda82849712dbcc`. The old launchd service remains unloaded; its deleted recurring monitor was not recreated. Task 4's 524 verified archives / 41,670 raw JPEG members, CoolFire exclusion, empty placeholder and ResortFire/WitchCreek/BernardoFire scientific quarantines are unchanged. Raw membership does not establish distinct captures or usable training examples.

Before alignment: retain the explicit SOJR source-resolution/substitution provenance and evaluate historical terrain suitability; certify historical camera deployment/location/viewpoint histories; adjudicate numerical QC policy and operational weather latency; establish NLCD publication availability and appropriate field-of-view geography; certify negative intervals independently and expand missing condition/season coverage; retain existing FIgLib eligibility/quarantine decisions. No weather/image joins, final model inputs, GPU processing, annotation, negative certification, training or ablations were performed. Task 6 source/configuration/tests/report are approved for commit; subsequent Task 7 changes remain uncommitted.

## Scope and safeguards

- Weather: 33 deduplicated current-catalog grid nodes, eight variables, 2016-01-01 through **2026-11-04**, the end date in the freshly retrieved CDS form. One long-period request per node, at most two outstanding requests, persistent request identities and a 2 GB source-download cap. Successful full-decade responses establish that daily request expansion is unnecessary.
- USGS: 36 current sites, one 65×65 3DEP patch per site and eleven 40×40 Annual NLCD patches (2015–2025), each about 1.2 km square. Nine pilot rasters are reused. WCS availability 1985–2025 is evaluated; years before 2015 are outside the pre-event-year requirement for this 2016–2026 study.
- HPWREN initial expansion: eight distinct current sites × two 45-minute intervals = **12 nominal camera-hours**, no more than 720 JPEGs, and a persistent **1 GB** download cap. This is a bounded review set, not a completed false-alarm evaluation corpus. August daytime and November nighttime selections target season/lighting diversity; actual weather and visibility remain unverified. Pilot overlaps are reused.

Each component holds an exclusive lock and pins its configuration. Source downloads are checksummed, signed CDS result URLs are not saved or logged, partial downloads have checksum-bound range checkpoints, and ambiguous submissions or conflicting files stop safely. Budgets cannot be reset by rerunning. A transient USGS HTTP 504 is retained in its request ledger; at most two attempts per source are allowed across restarts. Historical AccessDenied endpoints from Task 5 are not retried. No FIgLib data, source eligibility, quarantine, or acquisition state is changed.

Raw Task 6 sources: `data/raw/auxiliary_task6/v1`; source evidence and resumable jobs: `data/interim/auxiliary_task6/v1`; validated tables/derived features: `data/processed/auxiliary_task6/v1`. All are ignored by Git. Final copies use Delta HDD for sources and processed tables, projects storage for important manifests/audit, and no NVMe or GPU allocation. Staging uses hard links; existing pilot copies are retained. Globus checksum verification and independent destination SHA-256 are required; no mirroring, overwrite of conflicts, or deletion is allowed.

## Weather interpretation and QC

Variables: temperature/dewpoint (K), u/v wind (m/s), pressure (Pa), precipitation (m per preceding hour), downward solar radiation (J/m² per preceding hour), and top-layer soil water (m³/m³, 0–7 cm). UTC times, request coordinates and exact returned coordinates are retained. Precipitation and radiation are **already hourly de-accumulated**; no additional differencing is applied. Radiation/3600 is only a derived hourly mean flux.

ZIP/CSV membership, CRC, timestamps, duplicates, bounds, grid coordinates and variable completeness are checked on the Mac. Missing source hours are explicit, reindexed as missing without inventing values. QC bits distinguish missing values (1), broad physical screens (2), and small negative numerical anomalies (4). Broad screens are documented in the source; they are research checks, not proof of publisher error. Original values remain in the source ZIP and validated Parquet. Derived humidity, wind speed and mean solar flux use masked inputs in a separate Parquet; no raw clipping is performed.

These are retrospective reanalysis observations. The product typically lags real time by about five days, so valid time before an image does **not** establish operational availability. Historical point acquisition does not assign current camera coordinates to historical imagery. No joins or temporal model inputs are built.

## Spatial and historical limits

The preserved camera mapping contains 145 FIgLib identifiers, 114 exact current-catalog matches, 36 sites and 33 grid nodes; 31 identifiers remain unmapped and **zero historical locations/viewpoints are certified**. Published coordinate datum is unspecified; EPSG:4326 is an operational assumption. Site patches do not represent camera fields of view, fire locations, or plume geography.

The 35 original 3DEP exports use a dynamic multi-resolution mosaic; SOJR uses the dated 1/3 arc-second tile documented above. Export spacing in EPSG:3857 is not native source resolution; original acquisition dates and vertical datums are not inferred. Native Annual NLCD patches preserve EPSG:5070, 30 m spacing, categories/NoData, coverage metadata, year and retrieval checksums. The WCS does not explicitly declare an exact collection release or each raster's publication date. Public USGS documentation announces Collection 1.2 through 2025; do not silently assign that release to every returned WCS raster.

For 2016–2026 images, plan land-cover year = image year − 1 (2015–2025), without applying the join now. Same-year land cover can encode post-event information. A real-time study also requires evidence that the selected product was published before prediction time; pre-event year alone is insufficient.

## Candidate review protocol

Keep three separate sets: unreviewed candidates, independently certified fire-free intervals, and excluded/unresolved intervals. Acquisition assigns no smoke labels. Review complete contiguous intervals at usable resolution with a full-frame scan and temporal playback, including any smoke outside the foreground; record reviewer, evidence, decision and uncertainty. Inspect night visibility, exposure, occlusion, haze/cloud/fog, precipitation, timestamp gaps, frozen/duplicate frames and viewpoint changes. Mark intervals unsuitable or uncertain when smoke absence cannot be established. Cross-check incident records across the visible region and neighboring cameras, while retaining the distinction between “no known incident” and “no visible smoke.” Use a second independent review/adjudication for certification. Keep all cameras from the same site, overlapping event and contiguous time period grouped when planning train/test splits. Do not count paired cameras or alias members as independent scenes.

Historical archive probes in Task 5 found eight AccessDenied body responses despite some successful HEAD metadata with DEEP_ARCHIVE storage class. Permissions/restoration require HPWREN assistance; storage class alone does not prove the cause. No repeat probing, restoration request, or message to an external party is performed here. Accessible 2026 material proceeds separately. Fog/rain coverage and independently verified fire-free hours must not be claimed from the sampling plan.

## Sources and use conditions

- [ERA5-Land time-series dataset](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries), DOI [10.24381/ee82e357](https://doi.org/10.24381/ee82e357), [product guide](https://confluence.ecmwf.int/pages/viewpage.action?pageId=536218894): cite Copernicus/ECMWF and dataset DOI, CC BY 4.0; retain uncertainty and retrospective availability limitations.
- [Annual NLCD](https://www.usgs.gov/centers/eros/science/about-annual-nlcd), [data services](https://www.mrlc.gov/data-services-page), [3DEP service](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer): USGS public-domain data; preserve source/year and service evidence.
- [HPWREN current catalog](https://www.hpwren.ucsd.edu/cameras/sites.js), [archive interface guide](https://www.hpwren.ucsd.edu/cameras/help.html), [conditions](https://www.hpwren.ucsd.edu/cc.html): retain HPWREN/UC San Diego attribution and applicable CC BY-NC 4.0/noncommercial conditions and disclaimers. Cite Dewangan et al., Remote Sensing 14(4),1007 (2022) for FIgLib. Raw FIgLib members remain distinct from unique captures and eligible examples; earlier quarantines and provenance are unchanged.
