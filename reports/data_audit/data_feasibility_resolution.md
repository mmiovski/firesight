# FireSight data feasibility resolution — Task 2.5

Assessment: **2026-11-04**. **GO for Delta acquisition preparation only.** Public source access supports planning a bounded acquisition, but a defensible evaluation dataset is not ready. **NO-GO for full acquisition execution, weather alignment, or training in this task.** Synoptic approval and credentials remain pending. No cluster work, authenticated weather requests, commits, or pushes occurred.

## 1. Independent wildfire eligibility

The prior snapshot remains unchanged: **525 indexed sequences plus one archive-only candidate**, 439 conservative observation groups, 40,392 listed JPEGs, and 37.74 GB of advertised compressed archives. This assessment retains every raw sequence ID, prior group ID, candidate relationship, and camera-specific reference-epoch array. It adds eligibility decisions without replacing the earlier manifest or assigning dataset splits.

Include uncontrolled vegetation wildfires, regardless of natural/human cause; an escaped prescribed burn needs evidence of escape. Screen out controlled burns, vegetation management, drills, suppression ignitions, and structure/vehicle/industrial fires without documented wildland spread. Such exclusions are filename-based screening unless a cited record supports them; they are neither certified incident types nor fire-free negatives. Generic names and contradictory records stay on hold. A post-reference frame is never automatically smoke-positive.

| Frozen observation groups | Count | Treatment |
|---|---:|---|
| Named wildfire candidates | 167 | Provisionally include; camera-to-incident links inferred |
| Generic/uncertain | 237 | Hold for incident identification |
| Controlled/vegetation management | 16 | Exclude from target positives |
| Drills / suppression operations | 5 / 1 | Exclude from target positives |
| Structure / other non-wildland fires | 6 / 5 | Exclude from target positives |
| Border 11 record conflict | 1 | Hold |
| Empty malformed Gilman entry | 1 | Exclude; retain original identifier |

The 167 provisionally included groups represent **166 provisional named independent incidents** after tentatively treating the two clock-qualified Jim groups as one incident. Applying the remaining possible relationships within those eligible groups gives a **164-incident scenario**. Neither figure is a verified count or statistical bound. Including generic and conflicting groups expands the scenarios to 405 unmerged candidate groups versus 316 connected review components; those are not estimates of *eligible* wildfires.

Nine authoritative incident-existence records were checked, with seven wildland incident records linked to provisionally eligible imagery. **Zero independent captured wildfires have a fully verified sequence-to-incident assignment.** Incident existence, incident type, camera correspondence, group independence, and frame labels are separate claims. Existing grouping confidence is preserved; new eligibility confidence distinguishes filename screening, record-supported inference, and conflicting evidence.

Priority findings:

- **Garden versus Resort, 2024-11-08:** CAL FIRE documents [Garden](https://www.fire.ca.gov/incidents/2024/11/8/garden-fire) near Fallbrook, starting at displayed 12:48, and [Resort 2](https://www.fire.ca.gov/incidents/2024/11/8/resort-2-fire) near Warner Springs, starting at 15:40. These are distinct incident records. The orphan `20241108_ResortFire_rm-s-mobo-c` shares Garden's 81 listed filenames and one previously downloaded byte-identical frame. Quarantine that Resort/RM sequence; keep Garden and Resort separate. Resort's other three cameras reference approximately 15:40–15:49 Pacific, supporting—but not proving—the Resort 2 association. The source pages do not explicitly state their display timezone; Pacific is a comparison assumption. Full duplicate-sequence identity remains unverified.
- **Jim, 2022-03-02:** four sequences have `0921`/`1101` names and camera references roughly 100 minutes apart. A [Cleveland National Forest BAER release](https://inci-web-media-bucket.s3.us-gov-west-1.amazonaws.com/s3fs-public/2022-10/pict20220215-192751-0.pdf) documents a Jim wildfire. Its indexed official text was accessible; direct PDF retrieval failed. Use one provisional incident alias, retain both original groups and all onset times, and require clip-time review. The release does not verify either clip assignment or an ignition timestamp.
- **Border 11:** FIgLib's four camera/imager sequences reference 2020-07-28 03:25 UTC, equivalent to July 27 20:25 PDT. [CAL FIRE](https://www.fire.ca.gov/incidents/2020/7/28/border-11-fire) displays July 28 07:49 AM. Even interpreting that display as UTC leaves a conflict. Hold the association; do not repair filenames or move onset times.
- **Club, 2025-08-23:** a [public water-district/WEROC board packet, p. 35](https://www.mwdoc.com/wp-content/uploads/2025/05/090225-PO-Final.pdf) corroborates a local Club fire. Keep one candidate across four sequences. Both STARR sequences contain reference epochs six minutes apart; external incident existence does not resolve those annotations.
- **Non-target and comparison cases:** the [Navy's Bonhomme Richard account](https://www.navy.mil/Press-Office/News-Stories/display-news/Article/2816283/navy-releases-extensive-bonhomme-richard-fire-report-major-fires-review/) supports shipboard-fire exclusion. [Palisades](https://www.fire.ca.gov/incidents/2025/1/7/palisades-fire), [Emerald](https://www.fire.ca.gov/incidents/2022/2/10/emerald-fire), and [Bunnie](https://www.fire.ca.gov/incidents/2023/8/9/bunnie-fire) records support named candidates, without certifying camera assignments. Bunnie's repeated camera clips are not independent ignitions. The prior 2016 filename/overlay discrepancy and other onset conflicts remain flagged.

## 2. Archived negative-footage pilot

Reused four prior listings and fetched two Otay listings. Selected **12 consecutive minute-cadence frames per interval**, with half-open Pacific windows 10:25–10:37 and 18:05–18:17 on **2026-10-15**, well over 24 hours old. No sparse subsampling within these windows was used.

| Camera | Daylight JPEG bytes | Dusk JPEG bytes | Frames |
|---|---:|---:|---:|
| `lp-s-mobo-c` | 5,090,248 | 3,611,861 | 24 |
| `hp-n-mobo-c` | 8,000,139 | 4,977,171 | 24 |
| `om-e-mobo-c` | 4,433,433 | 2,942,439 | 24 |
| **Total** | | **29,055,291 bytes (29.06 MB)** | **72** |

Additional downloaded response bodies total **29,060,691 bytes**, including the two 2,700-byte listings. Previously cached metadata copies and locally generated review sheets are not additional network downloads. All new data, manifests, and review artifacts together occupy about **33.2 MB** before the final validation record. The **100,000,000-byte limit was respected**. A persistent reservation ledger charges incomplete/retried bodies and bounds each JPEG to 2 MB; a crash cannot silently reset consumed budget. Requests are serial, at least one second apart, with bounded retries and no live-image access.

All 72 JPEGs fully decode at **3072×2048 RGB**. No duplicate file hashes, duplicate decoded-pixel hashes, repeated epochs, corrupted files, or cadence-gap flags were found. Each of the six full three-hour listings contains 180 timestamps, with no missing-minute flags; only the selected frames were downloaded. Selected intervals have 58–61-second spacing and 658–659 seconds between observed endpoints, totaling **1.0978 observed camera-hours**. Do not count six advertised three-hour blocks as 18 evaluated camera-hours, or extend exposure beyond downloaded endpoints.

Filename epochs are interpreted as UTC; date directories and Q blocks use Pacific civil time. EXIF DateTimeOriginal has no timezone and differs by **0–5 seconds** from filename time when interpreted as UTC. Six manually inspected headers support the Pacific conversion: Lyons/Otay explicitly show PDT; High Point's civil display agrees with Pacific without an explicit timezone in the inspected header. Representative overlaid epochs differ from filenames by 0.873–5.361 seconds at Lyons and 2.402–4.909 seconds at High Point. These are internally consistent timing diagnostics, not independent clock calibration.

**MP4 correction:** the published frontend uses `camera/YYYY/YYYYMMDD/Qn.mp4`. The prior feasibility probe and initial Task 2.5 probes omitted year/date directories; their 403 responses did not establish video unavailability. Corrected HEAD requests returned **200 for all six blocks**, advertising **410,310,018 bytes** combined. No video bodies were downloaded or decoded. Incorrect-path probe evidence remains preserved. The [current guide](https://www.hpwren.ucsd.edu/cameras/help.html) documents recent three-hour videos and an approximately 90-day retrospective interface; access and continuity outside the tested camera/date blocks remain unverified.

Visual review covered all frames in contact sheets, six readable headers, and two preserved historical/recent pairs. No obvious localized plume or flame was identified at contact-sheet scale. Daylight horizon haze, dusk shadows, glare/vignetting, and a small cloud patch are present. Diffuse haze could include smoke; dense fog, rain, moving overcast, full night, and seasonal diversity were not demonstrated. These are **visually plausible negative candidates**, not certified smoke-free footage.

Independent checking found the [Henderson fire](https://www.fire.ca.gov/incidents/2026/10/15/henderson-fire) in San Diego County on the pilot date, starting at displayed 14:35 and active during dusk. Its relevance to these camera views and transported smoke is unresolved. The morning precedes that displayed start, but this does not establish absence of other fires. **Verified fire-free exposure remains zero; all smoke labels remain null.** No false-alarm rate was computed.

For validation, review full-resolution sequences and adjacent context with independent annotators; cross-check incident activity, prescribed-burn/drill records, and smoke transport where available. An empty incident search alone cannot certify absence, particularly near Mexico or for small/unreported fires. Record ambiguous/unobservable periods and exclude them from certified-negative exposure. Recent imagery can support a prospective recent-camera benchmark after verification and substantially longer observation. It cannot alone supply historically matched negatives for the 2016–2026 FIgLib cohort. Older recordings are needed for that comparison to limit season, hardware, and year confounding; [HPWREN's storage-migration account](https://www.hpwren.ucsd.edu/news/20250701/index.html) describes cold storage and manual restoration. The legacy camera-location HTTPS endpoint timed out; no restoration or correspondence request was sent.

## 3. Camera metadata

Parsed the preserved public [camera catalog](https://www.hpwren.ucsd.edu/cameras/sites.js) as JSON data without evaluating JavaScript or using embedded frontend API keys. Of **145 parsed FIgLib camera IDs**, **114 exactly match current cameras at 36 sites**, all with finite, range-valid site coordinates and viewing azimuths. No matched imager-suffix conflicts were found. **31 IDs remain unmapped**, plus the malformed Gilman sequence has no parsed camera. No coordinates were filled from similar identifiers or a shared prefix.

The manifest preserves site names/IDs, raw and validated latitude/longitude, elevation, imager/active flags, azimuth, horizontal view, raw roll/pitch/yaw and AGL, source hash, observed FIgLib years, provisional incident counts, and uncertainty flags. The frontend explicitly formats elevation as meters; the catalog does not explicitly declare coordinate datum or AGL units. Calibration values, including zeros, are not proof of survey accuracy. **These are camera-site coordinates, not wildfire or smoke-plume locations.**

| Pilot camera/site | Latitude, longitude | Site elevation | Azimuth / horizontal view | Provisional named incidents |
|---|---|---:|---|---:|
| Lyons Peak south | 32.70153, −116.76457 | 1,132 m | 180° / 90° | 7 |
| High Point north | 33.36302, −116.83622 | 1,871 m | 0° / 90° | 13 |
| Otay Mountain east | 32.59480, −116.84470 | 1,087 m | 90° / 90° | 4 |

**45 cameras** appear in multiple provisionally eligible incidents and receive high review priority, including all pilot cameras. Four high-priority legacy `sp-*` cameras remain unmatched. Other gaps include IQeye and unsuffixed imagers, `ml`, `mw`, `lo`, `so`, and older SMER IDs. Do not silently map them to current `mlo`, `stgo`, or other similar names.

[HPWREN's history](https://www.hpwren.ucsd.edu/news/20231231/) lists archive additions at Lyons Peak in 2004/2017, High Point in 2012/2017, and Otay in 2015/2017; these are not continuous availability or exact deployment dates. Its [2025 review](https://www.hpwren.ucsd.edu/news/20260101/) documents Santiago Peak destruction in the 2024 Airport Fire and rebuilding near fall 2025, plus camera upgrades at several sites. Historical location, relocation, and calibration continuity remain unverified for every mapping. Lyons/Otay 2020 images show recognizable terrain compared with 2026, with framing/overlay differences; High Point has identifier-level historical support only in this pilot. No geometric registration or geographic inference was performed.

## 4. Synoptic feasibility and user actions

**Application and extended-history request already submitted; approval and credentials pending. Do not apply again.** The [academic program](https://synopticdata.com/open-access-program/) requires an eligible U.S. academic affiliation/.edu registration, a scoped research purpose, region, dates, and variables. Standard approved access advertises one concurrent response, up to one year of history, annual renewal, attribution and result-sharing obligations. Extended history/networks are considered individually; price and exact entitlement are unconfirmed.

The public [network directory](https://synopticdata.com/demo-page) advertises RAWS **network 2** from 1997, ASOS/AWOS **1** from 1996, HPWREN **81** from 2004, and SDGE **139** from 2010. These aggregate records make 2016–2026 coverage plausible, not verified per station or account. Public Synoptic-aggregated MesoWest lists identify candidate stations: [Otay/Lyons regional list](https://mesowest.utah.edu/cgi-bin/droman/nearby_stns.cgi?lat=32.57611&lon=-116.78667&stn=MAVC1) includes OTYC1/HP025/OTMSD at Otay and HP002/SDLPK at Lyons; a [Palomar regional list](https://mesowest.utah.edu/cgi-bin/droman/nearby_stns.cgi?lat=33.06917&lon=-116.74111&stn=WCHC1) includes PAMC1/PAMSD. These are candidates, not computed nearest stations, verified colocations, or historical coverage matches. The public station detail interface did not yield usable coverage metadata in this review.

Core variable candidates are temperature, relative humidity, wind speed/direction and gust; precipitation, pressure, radiation and fuel variables depend on sensors. [NWS guidance](https://www.weather.gov/media/mfr/spring2018.pdf) supports commonly hourly automated observations; HPWREN's guide discusses finer SDGE sampling. Actual cadence, averaging windows, units, QC, missing periods and sensor availability must be verified. API variable names for optional concepts must be checked before use. Minute-cadence imagery does not imply minute-cadence historical weather.

Required actions on the **existing request**:

1. Await the response; confirm approved dates extend through retained 2016 events and geography covers all retained camera regions, beyond the three pilot sites. Confirm network permissions, concurrency, expiry, charges if any, and whether issued credentials need different account/token provisioning. A new token alone does not establish extended access. Keep credentials private; none were requested or stored here.
2. After approval, in a separately authorized task, inspect [metadata](https://docs.synopticdata.com/services/metadata) using historical date ranges, inactive stations, complete metadata, per-sensor periods, station history and siting history. Check relocated coordinates/elevation and variable histories. Metadata period endpoints do not prove observations are complete or accessible.
3. Subsequently validate tiny observation windows in 2016, an intermediate year and 2026 before bulk planning. [Access limits](https://docs.synopticdata.com/services/api-performance-and-limits) are rolling lookbacks; successful responses may omit older observations. Check returned dates and response summaries. Requests are limited to 100,000 station-hours; local/network eligibility and cost must be confirmed. [Time-series inputs](https://docs.synopticdata.com/services/time-series) use UTC, with UTC output available.

No Synoptic API requests, authentication attempts, weather downloads or station-to-camera spatial joins were performed. Station/sensor historical coverage and observational access **cannot yet be verified**. [ERA5-Land](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land?tab=overview) remains a documented fallback: global hourly reanalysis since 1950, 0.1° grid/native 9 km. It is not local station observation, and access was not tested.

## 5. Artifacts, reproducibility and validation

Tracked additions are the two small feasibility/pilot modules, two command-line scripts, focused tests, reviewed `configs/feasibility.yaml`, this report, and README/ignore updates. No new dependencies were installed. All paths follow the existing configurable data root.

Generated artifacts are isolated under ignored `data/interim/figlib/resolution/`:

- `event_eligibility.json`: frozen memberships/onsets, eligibility/confidence, incident evidence, candidate relationships and scenario counts.
- `camera_metadata.json`: exact mappings, site metadata, historical caveats, source hash and priority.
- `negative_pilot_manifest.json`: source URLs, UTC/Pacific timestamps, dimensions/hashes, continuity, EXIF diagnostics, null labels and review evidence.
- `weather_requirements.json`, public probe evidence, pinned listings, video HEAD records, review sheets, transfer ledger and validation summary.

JPEGs are under ignored `data/raw/hpwren_pilot/`. Prior samples and manifests remain unchanged. Reproduce with:

```sh
python scripts/figlib_feasibility.py
python scripts/hpwren_negative_pilot.py --offline
python -m pytest --basetemp=.cache/pytest
```

The first command uses frozen local inventories only. The pilot's default online mode acquires missing pinned files; `--offline` verifies cached decoding/checksums without HTTP. Reviewed observations and decisions live in the versioned configuration; source snapshots remain local/ignored.

Validation: **93 tests passed**, Python 3.11.18, dependency consistency passed. New checks cover incident-type screening, preservation of onset arrays, uncertain/excluded eligibility, stale decisions, duplicate camera mappings, invalid coordinates, Pacific/DST boundaries, continuity/exposure, URL layout/age guards, persistent budgets, incomplete/corrupt downloads and offline hash verification. All pilot images were redecoded and hash-checked offline; derived manifests reproduce byte-for-byte with zero HTTP. Generated data are ignored, while this report is reviewable in Git. Expected probe failures are recorded: six malformed-layout MP4 HEADs returned 403 before correction, the legacy-location endpoint timed out, and direct Jim PDF retrieval failed. No full archives/videos or weather observations were downloaded.

## 6. Decision before Delta preparation

Proceed to **preparation planning** with the existing archive-size inventory and this explicit quarantine/eligibility policy. Before acquisition execution, resolve the intended retrospective versus prospective evaluation cohort; arrange sufficient independently reviewed negative camera-hours, historical restoration/mapping evidence where needed, and approved Synoptic historical scope. Prioritize Garden/Resort duplication, Border 11 timing, Jim clip clocks, Club onset conflicts and legacy camera mappings. Confirm actual Delta allocation/storage quotas in the later cluster task. No other cluster's maintenance changes this assessment.

HPWREN archived imagery is © The Regents of the University of California under [CC BY-NC 4.0 and HPWREN's conditions](https://www.hpwren.ucsd.edu/cc.html). Credit HPWREN/UC San Diego, retain original watermarks, cite FIgLib's [dataset paper](https://doi.org/10.3390/rs14041007), and include HPWREN's prescribed disclaimer in publications. Automated access to data under 24 hours old needs separate permission; commercial use has separate conditions. No such access or commercial permission is assumed here.
