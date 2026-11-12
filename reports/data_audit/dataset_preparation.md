# Dataset preparation and alignment assessment — Task 7

Audit date: 2026-11-11. Task 6 is finalized in local commit `8e2f31a`; it was not pushed. Task 7 changes remain uncommitted. This assessment preserves raw evidence and proposes an alignment policy; it does not construct final multimodal inputs, assign smoke labels, or train a model.

## Extraction and catalog

**Extraction complete: 524/524 acquired archives, 41,670 JPEG-named members, 41,669 successfully decoded JPEGs and one zero-byte member.** All original files remain preserved. The compute job completed successfully; the image catalog and validation results reconcile exactly with the frozen source metadata.

| Measure | Actual result |
| --- | ---: |
| Raw JPEG-named members | 41,670 |
| Decoded JPEGs | 41,669 |
| Distinct encoded-member hashes, including the empty member | 41,111 |
| Distinct valid encoded images / decoded RGB arrays | 41,110 / 41,110 |
| Literal camera/epoch keys, including the empty member | 41,045 |
| Redundant encoded / decoded-pixel members | 559 / 559 |
| Camera IDs / IDs without a current-site match | 144 / 31 |

The sole failure is `20231110.112257-Border36Fire-om-w-mobo-c/1699646403_+02226.jpg`: zero bytes, SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. Its original archive SHA-256 is `5097a327a82e26746c7c27ad3e3d1ff84f84eac8093047fba88e80c26d9e34e1`; archive integrity and source preservation passed. This member is technically unusable, retained and flagged rather than replaced; the sequence's other **78 images decode**. No transfer corruption or new acquisition exclusion is inferred.

Decoded dimensions are 2048×1536 (11,144), 3072×2048 (29,957), 1600×1200 (407), 2560×1920 (81) and 1280×960 (80). All decoded files are stored as RGB. There are **2,061 nominal monochrome-camera members across 22 `-m` IDs**; coloured overlays mean the strict whole-array grayscale test is false even for nominal monochrome views. JPEG RGB mode must not be mistaken for sensor modality.

The catalog preserves filename times from 2016-06-04 18:00 UTC through 2026-10-16 19:12:21 UTC. EXIF original datetime exists in 20,362 images, but **none carries an EXIF original timezone offset**. Relative-cadence screening flags 441 intervals in 92 sequences; these are gap flags, not 441 proven missing images. Four sequences contain repeated epochs, three have multiple references (Club colour/monochrome and WitchCreek), and the 180 timestamp-only members of `20200831_FIRE_wc-n-mobo-c` have no onset reference. Do not interpolate missing frames or invent onsets.

The frozen acquisition catalog SHA-256 is `99625f5cac17372864308f469a2289bd7e39c6e199ffce61bbda82849712dbcc`. Its complete partition is **524 verified archives, 37,674,897,661 compressed bytes and 41,670 raw JPEG members**, one explicitly excluded CoolFire source anomaly, and the verified empty Gilman placeholder. Task 7 does not change acquisition decisions, archive bytes, receipts, budgets or the three scientific quarantines. All 30 ordinary metadata revisions and Bernardo's explicitly scoped preservation policy remain attached to their source records.

Each archive receives a fresh source SHA-256/size check, gzip CRC/EOF and safe-tar/membership validation before extraction. Literal paths, all non-image members and malformed-but-explicitly-preserved Bernardo aliases remain intact. Every JPEG undergoes Pillow verification and full decoding, dimension/mode checks, encoded-file hashing, decoded RGB hashing and EXIF inspection. Corrupt images remain accounted for with a failure status; they cannot become eligible. Owned partial extraction resumes only after matching its existing prefix. Completed cache receipts are rebound to the source catalog, implementation and record hashes and rehash their cached payload on reuse. Conflicts are refused.

The reproducible image catalog records object/sequence/camera IDs, literal member paths, archive/listing provenance, source revisions, raw/pixel hashes, decoding results, UTC filename epochs and Pacific rendering, publisher offsets/references, EXIF, original eligibility and scientific quarantine. `smoke_label` remains unset and benchmark eligibility false. Offsets are publisher annotations, not verified frame labels. EXIF without a timezone cannot independently certify UTC. A full-corpus burned-in-clock/OCR audit has not been performed.

## Events, captures and scientific eligibility

Whole-corpus comparison proves exact image-content overlap in five cross-sequence pairs: MLOSouth2/MLOSouth3 (9 shared observations), the two July 18, 2023 BH-w generic clips (53), the two BunnieFire CP-w clips (80), Garden/orphan Resort RM-s (81), and Liliac/Pala RM-s (53). These establish shared observations, not whole-archive identity or the physical fire represented. The Garden/Resort result now covers all 81 JPEG contents, extending the earlier three-pair sample; the scientific hold remains.

The generic/named Pauma pair shares **80 same-camera/epoch keys with different decoded pixels**. Preserve the earlier reencoding hypothesis and sampled visual evidence; different hashes alone do not certify separate captures. All equal-content and same-camera/epoch risks are recorded with distinct evidence bases.

Restricting the previous 331 guards to acquired records leaves **330 components**; adding complete observation evidence yields **327 conservative leakage components, 108 containing multiple sequences**. These are proposed split constraints, not 327 independent fires. No partition is assigned, no original eligibility decision is changed, and no raw duplicate is removed. Distinct hashes and camera/epoch keys are observational counts, not certified physical-capture counts.

The acquired provisional wildfire review pool is **267 sequences / 21,158 raw members (21,157 decoded images)**, updated for preserved publisher-inventory corrections and CoolFire's exclusion. This is an annotation-review pool, not a supervised training set. A metadata screen leaves **240 sequences / 18,954 raw members (18,953 decoded images)** with a current-site proxy and without existing sequence timing/scientific holds; these still need frame labels, incident adjudication and historical-location review. The full inventory retains seven sequence timing holds (660 members), including conservative sequence-level protection for the known LP frame defect. No screen promotes benchmark eligibility. The earlier **170-event scenario** remains a hypothesis rather than a verified count of independent captured fires. Different agency IDs, sequence directories, camera views and annotation variants cannot establish independent incidents. Existing evidence includes 25,931 operational/perimeter records; these are neither distinct-fire counts nor automatic imagery-to-incident matches. See [Task 2.6](incident_resolution.md) for the 237 uncertain identities and competing candidates.

Preserve these separate holds:

| Observation | Existing decision and Task 7 treatment |
| --- | --- |
| Garden / Resort RM-s | Preserve the orphan Resort scientific quarantine; shared image evidence does not prove whole-archive identity or establish which incident appears. Other Resort cameras remain separate review candidates. |
| WitchCreek | 158 members, 79 byte-identical paired captures carrying two references 19 seconds apart. Keep both tracks and non-target eligibility; do not select an onset. |
| Bernardo | 122 members, including 41 pinned byte-identical literal-name aliases; 81 distinct encoded contents. Unsupported alias offsets remain unresolved; preserve scientific quarantine and every original. |
| CoolFire | Explicit acquisition exclusion; never count its malformed annotations as verified or eligible. |
| Jim | Preserve both 09:21 timing holds and later 11:01/11:02 clips; do not shift earlier clips by two hours. |
| Club | Preserve both reference tracks 360 seconds apart; observation equality cannot adjudicate onset. |
| Pauma | Generic/named views with shared camera/epochs can be reencodings despite different hashes; group conservatively. |
| 2016 LP reference | `1466359453_+00000.jpg` retains its −1,350-second overlay conflict and frame-level timing/label hold; no hypothetical correction applied. |
| Lachman / Palisades | Preserve the cross-January-1/January-7 leakage guard; dates alone cannot establish independent fires. |

## Camera location and deployment evidence

Current exact camera IDs provide conditional site proxies for **452 sequences / 36,135 members**; **72 sequences / 5,535 members** lack that mapping. No historical coordinate/viewpoint mapping has been certified. Current camera-to-ERA5 grid displacement ranges from **0.437 to 6.153 km**; this is displacement, not an error estimate. Legacy `SP` correspondence to Santiago Peak is supported by a [dated installation article](https://www.hpwren.ucsd.edu/news/20180812/), but does not justify backfilling today's `stgo` coordinates or optical geometry.

Official records provide concrete deployment risks: the [2019 review](https://www.hpwren.ucsd.edu/news/20200229/) describes Boucher Hill's tower relocation, Cuyamaca's temporary move, Lyons Peak replacement and Mount Laguna Observatory upgrades. The [2024 review](https://www.hpwren.ucsd.edu/news/20250101/index.html) describes further camera changes, fire damage and multiple fires visible from Santiago Peak. These establish investigation priorities rather than exact validity epochs. Boucher Hill is `bh`; negative camera `bl-n-mobo-c` maps to **Black Mountain, Rancho Penasquitos (`bl2`)**, not Boucher Hill. Publisher coordinate datum is unspecified; EPSG:4326 remains an operational assumption.

Strict historical geospatial eligibility requires dated deployment coordinates and viewpoint evidence. Conditional current-site proxies can support explicitly qualified retrospective sensitivity experiments; camera coordinates must never be presented as fire/plume locations. Site patches are not viewsheds. Preserve deployment epochs as missing rather than inventing dates.

## HPWREN candidate-negative review

All **720 JPEGs across 16 intervals and eight cameras** were re-decoded and hash-checked against Task 6, and all were screened chronologically in 48 contact sheets. Selected full-resolution follow-ups were also inspected. This is single-assessor screening, not independent full-resolution certification of every frame. All sequences have minute cadence (59–61 seconds); actual endpoint spans total **11.733333 sampled camera-hours**, not 12 hours of continuous video or 11.7 independent environmental hours; the sites share only two short sampling windows. All 720 encoded and RGB hashes are distinct; 90 images are 2048×1536 and 630 are 3072×2048. Changing overlays prevent whole-image hashes from ruling out a frozen underlying scene.

| Camera | August 15 daylight screen | November 5 night screen |
| --- | --- | --- |
| BL-n | Distant haze, foreground tower and exposure variation; no unambiguous plume at screening scale | Strong lamp/city glare and color noise; dark terrain |
| BM-s | Mostly clear, small clouds and distant haze; no unambiguous plume at screening scale | Nearly black terrain, horizon glow |
| HP-n | Wispy high cloud, horizon clouds/haze; no unambiguous ground plume at screening scale | Dark terrain and city glow |
| LP-s | High cloud/haze, visible ridges; no unambiguous ground plume at screening scale | Black terrain and urban glow |
| OM-e | High cloud and haze band; no unambiguous ground plume at screening scale | Black foreground and settlement lights |
| PI-s | High clouds/haze; overhead housing occlusion | Dark terrain and housing silhouette |
| SM-s | High cloud/haze and central tower occlusion | Moving fog-like veil/lens obscuration and lamp glare; cause unresolved |
| WC-n | Visible ridges/haze; **timing hold** | Dark terrain and moving light of unknown origin; **timing hold** |

**New WC timing evidence:** a frame under the 2026-08-15 archive (`1786816493.jpg`) displays `2000-08-15 10:54:33.991 PDT`; a November example (`1793868893.jpg`) displays `2000-11-05 00:53:55.187 PST`. Preserve both filename and overlay values, example hashes and paths. These two full-frame observations justify an interval-level hold on **90 members**, not a claim that all frames were OCR-checked or actually captured in 2000. A camera-clock defect is plausible; no 26-year shift is applied. Five FIgLib reference-frame follow-ups from 2018, 2019, 2022, 2024 and 2025 show consistent years and Pacific times (0 seconds in the three compact clocks; +1.770/+1.392 seconds in the later explicit-zone overlays). This sample does not certify complete sequences or historical coordinates, and does not justify extending the 2026 hold backward. Their original hashes and full-frame readings are retained.

Bounded [official NIFC WFIGS](https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations/FeatureServer/0) queries retained **2,061 August-window and 1,337 November-window records**, with complete pagination inside the specified California region and 90-day discovery windows. The derived interval assessment keeps candidates within 100 km of each current camera proxy, discovered before sample end, with missing fire-out or a fire-out no earlier than the preceding day. Missing fire-out is common and **does not establish ongoing activity**; full containment is not extinguishment.

Recent candidates include TAFFLE (29.8 km from HP, discovered about 21.7 hours before the August interval) and a THOMAS MTN prescribed-fire record (32.4 km from HP, about 35.5 hours before the November interval). These are review leads, not identified visible smoke. The radius is not a viewshed; transported smoke, older incidents, unreported fires and Mexican origins can be missed. [CAL FIRE's index](https://www.fire.ca.gov/incidents/2026) also cannot certify absence, particularly for small incidents.

**Certified fire-free footage remains 0 hours / 0 intervals.** Seven daylight intervals without the new WC timing hold provide **5.133333 endpoint camera-hours / 315 frames** for independent full-resolution adjudication. They are not certified negatives. Eight night intervals lack dependable smoke-absence visibility; changing obscuration is not automatically fog or smoke. Landmark continuity within 45 minutes does not prove historical camera continuity.

The current two-date, eight-color-camera sample is insufficient for a defensible false-alarm benchmark: day/night is confounded with season, there are no certified negatives, and usable night, dawn/dusk, rain/fog and historical matched deployment coverage are deficient. First independently adjudicate existing daylight candidates; then request targeted historical, season/time/weather-matched intervals and suitable monochrome/night views. Existing historical archive AccessDenied responses remain unresolved; no restoration request, outreach or new image acquisition occurred.

## Environmental and geographic coverage

| Source | Assessment |
| --- | --- |
| ERA5-Land | 33 nodes, 95,064 hours/node, eight variables, 2016-01-01 00:00 through 2026-11-04 23:00 UTC. All FIgLib filename times fit the acquired extent and proposed preceding 24-hour context; 36,135 members have a conditional current-site spatial match (36,134 of those members decode). |
| Candidate negatives | All 360 August frames fit weather coverage by filename; 45 WC frames remain timing-uncertain. All 360 November frames exceed the final weather endpoint and lack complete contexts. Do not carry November 4 weather forward. |
| Shared weather | 36,135 conditional members reduce to **907 distinct grid/hour context endpoints**, with up to 180 members sharing one context. Image counts greatly overstate independent environmental samples. |
| Numerical QC | **18,444 members** have at least one flagged hour within their preceding 24-hour context, from small negative precipitation/radiation values. No raw values were changed. Flagged values are not reliable physical negative rainfall or radiation. |
| DEM | 36/36 current-site rasters. SOJR uses a dated 1/3 arc-second (~10 m) NAD83/NAVD88-metre tile; the other 35 are dynamic mixed-resolution exports with incomplete native resolution/date/datum evidence. Output spacing does not establish source resolution. |
| Annual NLCD | 396 patches = 36 sites × 2015–2025, categorical 30 m EPSG:5070. Current coverage supports the proposed preceding-year rule; historical location and exact service collection/publication provenance remain conditional. |

DEM centre elevations differ from catalog elevations by −74.8 to +16.5 m; none exceeds a 100 m screening threshold. This is a consistency check, not survey validation: platform height, reference datum, local terrain and catalogue elevation semantics differ. SOJR's output is 65×65 F32 in EPSG:3857 at 20.509 projected metres/pixel; preserve its ~10 m native-source provenance. Mercator pixel lengths are not ground distances; future slope/aspect work requires an appropriate local metric grid and datum-aware interpretation. Modern terrain may postdate historical fires; exact local survey epochs remain unknown. Do not claim invariant pre-fire terrain or silently fill NoData.

The [ERA5-Land time-series product](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries) is hourly, distributed on a 0.1° grid from a ~9 km native model. It describes grid-scale conditions rather than ridge winds or plume conditions. Its [ARCO guide](https://confluence.ecmwf.int/pages/viewpage.action?pageId=536218894) documents hourly deaccumulated fields and roughly five-day availability latency. **Retrospective ERA5-Land experiments are approved; operational latency does not block these experiments.** It must still be disclosed for any future real-time deployment claim.

[USGS Annual NLCD](https://www.usgs.gov/centers/eros/science/annual-national-land-cover-database) documentation describes current releases, but the acquired WCS rasters do not explicitly declare the exact collection version or per-raster publication date. Preserve that uncertainty. Select the preceding **local event/reference calendar year**, held fixed across the related clips after event-year adjudication. Avoid per-frame year switching at midnight/New Year. The `expected_nlcd_year`/`nlcd_year()` UTC calculation is a coverage probe only, not a finalized feature assignment; uncertain event years require review. A prior-year product reduces post-fire contamination but does not prove operational availability of its revised release.

## Recommended alignment strategy for review

| Decision | Selected baseline and alternatives |
| --- | --- |
| Image time | Preserve Unix filename UTC and explicit Pacific rendering; hold conflicting observations. Never reinterpret naive EXIF as UTC or overwrite clock evidence. |
| Weather time | Use the **last completed UTC hour, floor(t)**. Instantaneous values refer to that endpoint; hourly precipitation/radiation refer to the interval ending there. Reject nearest-hour rounding or future interpolation because they can use later weather. |
| Time series | Use **24 hourly endpoints ending at floor(t)** for all eight variables. Longer 72/168-hour context is a later sensitivity option; do not fabricate minute-scale variability between hourly endpoints. ARCO is already deaccumulated: no second differencing. |
| Weather space | Use the already acquired nearest 0.1° grid for the camera site, marked as a conditional historical proxy. Bilinear interpolation needs additional neighboring nodes; current data do not support it. Do not invent terrain lapse corrections or call this fire-location weather. |
| Geographic features | After review, derive site-context elevation/terrain summaries in a suitable ground-metric projection, and prior-event-year NLCD class fractions using nearest-neighbor categorical resampling, held fixed across all images of an event. Keep resolution, source/date/datum and valid-area denominator; no claim of plume-area features or viewsheds. |
| Missing/QC data | Per-variable validity masks and context completeness. Preserve tiny-negative TP/SSRD source values and mask flagged feature values under a reviewed policy; do not silently clip, zero-fill, forward-fill outside coverage or discard an entire context for one numerical flag. Fit any imputation/scaling on training data only. |
| Event grouping | Preserve existing conservative incident-risk components and augment with whole-corpus encoded/pixel equality and same-camera/epoch observation risks. These are leakage guards, not verified physical fires. |
| Splits | Assign entire adjudicated event/risk components to one partition; keep alias/reencoded captures, all related cameras and contiguous negative intervals together. Add held-out-site and chronological sensitivity evaluations. Avoid random frame splits and event sampling weighted by duplicate member count. No split is assigned in Task 7. |
| Scientific holds | Keep raw observations available with explicit holds, but exclude unadjudicated labels/onsets, uncertain timing and unresolved historical locations from strict claims. An image-only or qualified proxy sensitivity study may use an explicitly reviewed subset; quarantine is never silently lifted. |

Masking/cropping burned-in dates, site IDs and logos should be reviewed before model input construction to limit shortcut leakage; preserve raw pixels and check that crops do not remove smoke. Feature normalization, split assignment, annotation adjudication and final model-ready weather/image/geographic joins remain deferred.

## Reproduction, validation and storage

Task 7 compute used `bidb-delta-gpu` only, with explicit user authorization for bounded CPU preparation under that allocation. A GPU is reserved by Slurm but no GPU processing or training is performed. Login nodes are used only for setup, metadata inspection, tests and submission.

```sh
# Run on an allocated compute node, with paths from configs/dataset_preparation.yaml:
.venv/bin/python scripts/prepare_figlib.py \
  --catalog /projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/catalog.json \
  --cache-root /work/hdd/bidb/mmiovski/firesight/processed/dataset_preparation/v1/figlib \
  --metadata-root /projects/bidb/mmiovski/firesight/manifests/dataset_preparation/v1 --workers 8
# Metadata-only summary; no image decoding:
.venv/bin/python scripts/assess_prepared_figlib.py \
  --metadata-root /projects/bidb/mmiovski/firesight/manifests/dataset_preparation/v1 \
  --split-guards /projects/bidb/mmiovski/firesight/manifests/interim/figlib/incident_resolution_v1/split_guards.json \
  --output /projects/bidb/mmiovski/firesight/manifests/dataset_preparation/v1/catalog_assessment.json
.venv/bin/python -m pytest -q
```

Important evidence is stored under Delta projects `manifests/dataset_preparation/v1`; extracted raw-member cache lives on HDD `processed/dataset_preparation/v1/figlib`. Ignored local metadata under `data/interim/dataset_preparation/v1/` contains the frozen-input snapshot, conditional coverage assessment, environment QC, camera history, regional incident evidence, per-interval visual notes, timestamp conflicts and contact sheets. Original Task 6 and FIgLib manifests remain unchanged. Full-corpus decoded RGB arrays are hashed transiently, not stored as a new uncompressed image dataset.

**375 tests passed locally and 375 on Delta.** Tests cover source/checkpoint conflicts, unsafe paths, partial extraction, pilot-to-full restart without rewriting completed receipts, decoding failure accounting, a zero-byte member not being miscounted as a duplicate pixel array, DST/UTC context boundaries, missing weather, coordinate uncertainty and conservative leakage evidence. The 37 warnings concern upstream affine/rasterio deprecations. The complete metadata assessment reproduced **byte-for-byte** offline. All five preserved acquisition/auxiliary input hashes, original eligibility, literal timestamp/offset/reference multisets and source identities reconcile unchanged. `git diff --check` passes; generated data, images and caches remain ignored.

| Processing/storage measurement | Actual result |
| --- | ---: |
| Full Slurm job | `23815403`, COMPLETED, exit 0, `gpub005` |
| Full job elapsed / total CPU | 16m 26s / 55m 20.826s |
| Resources | 8 CPUs, 32 GiB requested, one GPU reserved and unused; one-hour interactive limit |
| Slurm-reported peak RSS | 33,520,720 KiB (~31.97 GiB) |
| Extracted regular payload | 38,018,715,462 bytes |
| Cache logical / allocated tree | 38,018,981,130 / 38,062,624,768 bytes |
| Cache files, including owners/locks | 43,300 |
| Retained 524 source archive files, logical / allocated | 37,674,897,661 / 37,676,118,016 bytes |
| Projects Task 7 metadata at post-extraction checkpoint | 376,679,048 logical / 377,913,344 allocated bytes, 605 files |
| Lossless image catalog Parquet | 11,368,288 bytes |

The two-archive pilot additionally used a 26-second bounded job. Both preparation jobs are terminal and no new monitoring automation exists. The initial full submission used a two-hour standard queue request; its persisted scheduling amendment moved the **same job** to a one-hour A40/A100 interactive queue without duplicate submission or checkpoint reset. CPU use in the GPU allocation was explicitly authorized. Peak reported RSS was close to the reservation: budget **48–64 GiB** for a fresh full pass or benchmark fewer workers before repeating at 32 GiB. No GPU computation occurred.

Parquet SHA-256 is `cc7042e77881acf20bcba389817c3b2fbe9b9a9c5fed8e7a60cd311d05825d70`; the 155,757,953-byte JSON catalog stays on Delta. Python 3.11.18, pandas 3.1.1, PyArrow 26.0.1 and Pillow 13.0.0 are recorded with the execution receipt. The catalog implementation SHA-256 is `009f5e02e4a393ce140c83a03207252965695e2ba4375c6f476bb05daf5ec032`.

The Projects measurement precedes the final small review-evidence/report copy; its subsequent publication receipt records the later storage totals and every transmitted checksum. The full cache remains on Delta, while the Mac receives only metadata and five bounded historical clock-review copies. No source dataset, completed auxiliary patch, previous receipt or raw duplicate was removed. Task 6 alone is committed; Task 7 remains uncommitted and nothing was pushed.

## Readiness and data use

Raw preservation and retrospective feature-coverage assessment can proceed independently of frame-label adjudication. A scientifically defensible supervised early-detection/false-alarm benchmark still requires smoke/onset labels, independent negative adjudication, historical camera evidence and incident grouping review. Review the proposed alignment/QC policy before constructing multimodal inputs. Do not equate raw members, distinct hashes, camera/time keys, independent captures, physical fires or eligible training examples.

Retain HPWREN/UC San Diego attribution, source links and indication of derived contact sheets/catalogs; archived imagery remains subject to [CC BY-NC 4.0 and HPWREN conditions](https://www.hpwren.ucsd.edu/cc.html). Cite [Dewangan et al. (2022)](https://doi.org/10.3390/rs14041007) and carry HPWREN's required decision-tool disclaimer in publications. Cite Copernicus/ECMWF [ERA5-Land DOI](https://doi.org/10.24381/ee82e357), CC BY 4.0; retain USGS source provenance for its public-domain products. Delta is temporary storage: keep original data until final artifacts are exported and independently verified elsewhere; remote teardown requires separate authorization.
