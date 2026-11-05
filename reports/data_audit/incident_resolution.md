# FIgLib comprehensive incident resolution — Task 2.6

Audit date: 2026-11-04. This is a versioned review of all **237 initially uncertain sequences (18,556 listed JPEGs)**. It preserves Task 2.5 and does not certify new incident identities or frame labels.

## Outcome and experimental use

| Initially uncertain status | Sequences | Listed JPEGs | Recommended use |
| --- | ---: | ---: | --- |
| Confirmed wildfire association | 0 | 0 | No new independently verified imagery-to-incident links |
| Probable wildfire candidate | 17 | 1,138 | Provisional acquisition/annotation review pool; inspect and adjudicate before supervised use |
| Visually plausible smoke, identity unresolved | 10 | 772 | Smoke annotation review; do not assume wildfire eligibility |
| Confirmed non-target incident | 0 | 0 | No new positively established non-target identities |
| Unresolved or conflicting evidence | 210 | 16,646 | Preserve for targeted investigation; no automatic target labels |

All 237 can support metadata/integrity work. **Zero are newly ready for an independent-fire benchmark, automatic smoke labels, or onset-latency ground truth.** Contact-sheet screening is a single-auditor assessment, not frame adjudication. An eligible wildfire can contain smoke-free frames; non-target and prescribed fires can contain smoke. Neither event type nor a positive filename offset supplies a smoke label.

The 17 probable sequences comprise:

| Candidate association | Generic views | Evidence and limitation |
| --- | ---: | --- |
| 2016-06-04 Temecula | 2 | Publisher boxes, coherent multi-view references, NIFC OBJECTID 26243; incident assignment inferred |
| 2016-06-19 Border 3 | 3 | Publisher boxes, NIFC 181153 and matching FRAP IRWIN; one LP reference image timing-quarantined |
| 2016-07-18 Feather | 3 | Publisher boxes and NIFC 124984; camera-to-incident attribution remains provisional |
| 2018-07-06 West | 2 | Named FIgLib view, nearby references and representative imagery; Pendleton Complex is another operational candidate |
| 2019-06-10 Pauma | 1 | 80 shared capture epochs with named same-camera sequence; two visually matching reencoded pairs; reporting-time conflict retained |
| 2019-07-16 Meadow | 1 | BL-s view and named HP-n view 212 seconds apart; NIFC 5906; later MG/SO views remain identity holds |
| 2019-07-28 Dehesa | 1 | Named LP-n view, smoke-like change and NIFC 66750; cross-view identity inferred |
| 2019-08-13 Topanga | 1 | Named same-site view 58 seconds away; public timing candidates do not independently verify attribution |
| 2019-08-14 Border | 1 | Named view 208 seconds away; reused Border name is not a unique incident identifier |
| 2025-01-01 Lachman/Palisades | 2 | Two references near 00:12 Pacific and documented holdover account; individual camera attribution unverified |

The ten visually plausible cases are 2016-07-11 ML-n; 2017-12-07 BH-w; 2019-07-16 MG-n/SO-w; 2019-08-29 BL-n; 2019-09-24 LP-n; 2019-10-06 OM-n; 2020-05-21 OM-s; and both 2020-09-30 `inMexico` views. Their record candidates and competing interpretations are explicit in the manifests. Dark smoke near development, for example, does not establish wildland fuel.

## Search scope, provenance and limits

Every uncertain sequence was inspected through its cached listing, original camera/date/name, filename epochs and offsets, temporal-quality metadata, and previous candidate relationships. Source HTML hashes and unchanged original member metadata accompany each result. No camera location or direction was converted into a fire location.

The audit collected **21,665 NIFC working incident records** over California discovery-time windows covering all target dates, generally seven days before through the next day, and **4,266 CAL FIRE FRAP perimeter-attribute records** for 2016–2026. These are 25,931 records, not 25,931 independent wildfires. Paginated queries request attributes without geometry; original responses, query URLs, counts and hashes are pinned. All 237 sequences have temporal NIFC candidates; 228 have FRAP calendar candidates. This broad search retains alternatives rather than selecting the nearest clock time.

Sources: [NIFC WFIGS catalog](https://www.arcgis.com/home/item.html?id=b4402f7887ca4ea9a6189443f220ef28), [queried NIFC layer](https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations/FeatureServer/0), [official FRAP catalog](https://gis.data.ca.gov/maps/5e45da46469243adb490da1cf665aeb6/about), and [queried FRAP layer](https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/California_Historic_Fire_Perimeters/FeatureServer/0).

Important limits:

- IRWIN/WFIGS entries are operational records, including WF, RX and CX, with possible multiple agency identifiers for one physical incident. They are not certified final occurrence data. Meadow has a separate supporting-agency record; Vista, Dehesa and Club have competing records. Distinct IRWIN IDs alone do not prove independent fires.
- FRAP coverage is incomplete and release dependent. Its alarm-date attributes are treated as calendar dates rendered in UTC, never shifted into a previous Pacific day or used as exact ignition times. Requesting 2026 does not establish complete 2026 coverage.
- A discovery time can follow visible smoke or precede a later camera view. The seven-day window can miss longer-running fires; California-only queries do not resolve Mexican origins. Missing records do not establish absence of fire.
- [CAL FIRE incident pages](https://www.fire.ca.gov/incidents) provide useful corroboration but sometimes disagree with operational timestamps. A direct scripted request returned HTTP 403; public pages were also read through web search. No authentication or blocking circumvention was attempted. An initial long NIFC query returned HTTP 404; smaller batches succeeded. Three initial schema probes required local gzip decoding; raw bodies and decoded copies were retained and their transfers counted. No acquisition failures remain pending.
- [CONAFOR public summaries](https://www.conafor.gob.mx/transparencia/t-fincendios.html) were considered, but national summaries did not establish individual cross-border plume identities.
- [NASA FIRMS historical access](https://firms.modaps.eosdis.nasa.gov/download/) was considered. No thermal data or account access was acquired: historical retrieval may require Earthdata/email, and incident locations are unresolved. Thermal absence cannot exclude small/cool, obscured or between-overpass fires; see the [NASA MODIS fire guide](https://www.earthdata.nasa.gov/sites/default/files/imported/MODIS_C6_Fire_User_Guide_B.pdf).

## Bounded imagery and annotations

Reviewed **131 decoded JPEG files from 60 sequences**, including 35 initially uncertain sequences and named/anomaly comparison views. Of these, 123 are newly acquired and eight reuse prior samples. New JPEGs occupy **72,019,753 bytes**; the complete review set references 75,779,426 bytes. Total additional downloaded response bodies, including metadata and failed probes, are **86,117,587 bytes**, below the strict 100,000,000-byte cap. No archive or video body was downloaded. Generated contact sheets and repeated derived manifests consume additional local disk but are not additional downloads.

Serial requests, bounded object sizes, persisted reservations, failed-body accounting, retries, atomic replacement, cached-file hashes and offline mode constrain acquisition. The ledger must not be reset to resume this task. Cached JPEGs were fully decoded and dimension/hash results reproduced. There were no decode failures in the selected set; that does not establish archive-wide integrity.

The [publisher bounding-box catalog](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Miscellaneous/Labels/HPWREN-BB/CSV/index.html), linked from [FIgLib](https://www.hpwren.ucsd.edu/FIgLib/), contains nine CSVs relevant to these uncertain sequences: **309 box-bearing frames**. All filenames matched cached listings and coordinates were structurally valid; 18 downloaded box-bearing frames also passed decoded-dimension bounds checks. CSV fields are `MinX, MinY, MaxX, MaxY, Filename`; they contain no class, annotator, confidence or quality columns. Unlisted frames remain unknown, not negative. The known bad 2016 reference image also has a publisher box: exclude it from timing/label truth while preserving its annotation provenance. The remaining 308 boxes are review seeds, not 308 certified positives.

Filename Unix epochs remain UTC; overlays were compared under Pacific time with seasonal offsets. EXIF values without offset information do not independently establish a time zone. Timing discrepancies are recorded alongside originals; no source epoch or onset was overwritten.

## Revisited anomalies

**Garden versus Resort.** NIFC 423268 GARDEN and 423312 RESORT 2 have different incident identifiers and starts (12:48:32 versus 15:40:44 Pacific on November 8). The orphan Resort RM-s listing shares 81 filenames with Garden; all three sampled pairs at −600/0/+600 seconds are byte-identical. Hold that alias sequence, retain Garden and the other three Resort views. This does not claim all 81 files were downloaded or hashed. The whole Resort event is not excluded.

**Border 11.** NIFC 268649 gives July 27, 2020, 20:26:26 Pacific, with a matching FRAP IRWIN identifier. Four FIgLib references are July 28, 03:25:05–03:25:38 UTC, 48–81 seconds earlier. This supports restoring the four views as provisional wildfire candidates. The [CAL FIRE page](https://www.fire.ca.gov/incidents/2020/7/28/border-11-fire) displays July 28, 07:49 AM; retain that reporting conflict. UTC midnight rollover is not a one-day image error.

**Jim.** The 09:21 and 11:01/11:02 overlays agree with corresponding filename epochs; selected EXIF values support the same ordering. They are actual clips roughly 100 minutes apart, not evidence for a two-hour correction. NIFC 126810 discovery is 11:06 Pacific. Hold the two 0921 sequences for incident/timing review, retain the two later candidates, and keep all four guarded together. Do not exclude Jim wholesale or shift early frames forward.

**Club.** STARR color has 162 filenames but 87 capture epochs; monochrome has 160 filenames but 86 epochs. Two onset references differ by 360 seconds (08:54:35 and 09:00:35 Pacific). Four inspected same-imager pairs at two epochs are byte-identical despite different offsets. Preserve both annotation tracks, deduplicate verified observations, and hold onset-dependent evaluation. NIFC 492341/494911 have different operational IRWIN IDs; FRAP matches the latter. That does not establish two physical Club fires. Other views remain candidates.

**2016 LP overlay.** `1466359453_+00000.jpg` displays 10:41:43 Pacific versus filename-derived 11:04:13, a −1,350-second discrepancy. Neighbors at −120/+240 display the expected 11:02:13/11:08:13. Quarantine this frame for timing and label truth. Epoch 1466358103 would follow from trusting its overlay, but is only a hypothetical correction and is not applied. Retain the rest of LP and both other Border 3 candidate views; the [CAL FIRE Border page](https://www.fire.ca.gov/incidents/2016/6/19/border-fire) provides supporting incident context.

**Additional independence findings.** Pauma's generic/named color views share 80 capture epochs. Two sampled pairs have different byte/pixel hashes but matching scenes and overlays; mean absolute RGB differences are about 0.89–1.60 on a 0–255 scale. They are reencoding candidates, not exact duplicates. The [CAL FIRE Pauma page](https://www.fire.ca.gov/incidents/2019/6/10/pauma-fire) start of 14:25 disagrees with NIFC's 13:23; preserve both.

The [DOJ account](https://www.justice.gov/usao-cdca/pr/florida-man-arrested-federal-criminal-complaint-alleging-he-maliciously-started-what) describes an investigative determination that January 1 Lachman continued as January 7 Palisades. Its approximately 00:12 start is consistent with two generic references. This supports a **cross-date leakage guard**, not a verified camera assignment or a claim about criminal guilt. New Year's timing is not evidence that these sequences are fireworks or non-targets.

## Before/after accounting and independence

| Measure | Task 2.5 | Task 2.6 |
| --- | ---: | ---: |
| Preserved sequence candidates / listed JPEGs | 526 / 40,392 | 526 / 40,392 |
| Effective provisional candidate review pool | 249 / 18,802 JPEGs | 268 / 20,080 JPEGs |
| Provisional independent-fire scenario | 166 | 170 |
| Verified independent captured fires | 0 | 0 |
| Original ambiguous group links retained | 169 | 169 |
| Conservative guard components | 335 | 331 |

The earlier named category contains 250 sequences/18,883 JPEGs, including the already-held orphan Resort alias; effective baseline accounting removes it. The revised pool adds 17 generic candidates and four restored Border 11 views, and holds two early Jim views: **249 + 17 + 4 − 2 = 268**. Counts describe listed filenames, including duplicate observations and annotation variants.

The 170-event scenario is the previous 166 plus Border 11 and three provisional 2016 cohorts. Other promoted views attach to existing candidate incidents; January 1 does not add an independent Palisades fire. These are explicit hypotheses, not verified estimates, bounds or a finalized dataset size. All 237 individual incident identities remain unverified.

All 169 earlier candidate links survive. New named-view, holdover and ongoing/competing-incident guards yield 430 reasoned sequence links and 331 risk components (106 with multiple sequences). Guard components intentionally can contain distinct physical incidents; they prevent premature independence claims. The seven verified duplicate *image pairs* resolve observation-level issues, not all incident relationships. No train/validation/test splits were created.

The residual full-inventory partition is: 268 candidate-pool sequences; 210 unresolved generic sequences; 10 plausible-smoke identity holds; two early Jim holds; one orphan alias; 34 prior non-target-screened sequences; and one empty sequence. Prior screening is preserved, not upgraded to confirmed non-target truth.

## Camera and negative-footage feasibility

The inventory still has 31 camera identifiers without exact current-catalog matches and **zero verified historical camera-coordinate/viewpoint mappings**. Ranked missing-camera contributions are in `camera_history_priorities.json`; the largest current candidate contributions are SP-e (162 JPEGs), SP-n (156), SP-w (156), SP-s (153), followed by MW-e (81). Historical eligibility remains conditional.

An [official 2018 HPWREN article](https://www.hpwren.ucsd.edu/news/20180812/) explicitly connects legacy `SP` to Santiago Peak. This resolves a historical site-name correspondence, not hardware, viewpoint or coordinate continuity with today's `stgo`. Current coordinates are not backfilled. Old IQeye, MW, ML/LO/SO and unsuffixed camera IDs still need dated official installation/catalog evidence; similar names are insufficient.

The previous 72-frame negative pilot and all decisions remain unchanged: **zero verified negative camera-hours**. Henderson Fire's October 15 afternoon activity means dusk views require incident/view-relevance checks; morning frames also need independent adjudication. A fire elsewhere that day neither invalidates every camera nor certifies a negative interval. First review the existing pilot before acquiring more recent examples. Historical camera-day availability and matched retrospective non-event intervals will be needed for defensible false-alarm exposure; recent samples alone cannot supply that. No archive request or outreach was sent.

Synoptic's application and extended-history request remain submitted, with approval and credentials pending. No reapplication, credential request or weather API call occurred.

## Deliverables, reproduction and remaining work

Curated decisions are in `configs/incident_resolution.yaml`. Ignored versioned outputs are in `data/interim/figlib/incident_resolution_v1/`:

- `uncertain_sequence_results.json`: all 237 original members, linkage, status, image evidence and experimental-use fields.
- `metadata_linkage.json`, `public_incident_evidence.json`, `public_query_inventory.json`, `supporting_source_inventory.json`: candidate records and pinned provenance.
- `candidate_event_associations.json`, `sequence_eligibility.json`, `split_guards.json`: candidate scenarios, all 526 sequence recommendations and conservative guards.
- `publisher_box_evidence.json`, `representative_images.json`, `image_findings.json`: annotations, decoding/hashes and scoped image anomalies.
- `manual_review_queue.json`: all 237 cases ranked by imagery contribution, relationships, annotation evidence, competing records and camera gaps; separate anomaly/negative review tasks.
- `camera_history_priorities.json`, `resolution_summary.json`, `validation_summary.json`: feasibility priorities, counts and validation evidence.

Reproduce without network, from repository root:

```sh
.venv/bin/python scripts/collect_incident_records.py --offline
.venv/bin/python scripts/incident_review_images.py --offline
.venv/bin/python scripts/resolve_incidents.py
.venv/bin/python scripts/finalize_incident_resolution.py
TMPDIR="$PWD/.cache" .venv/bin/python -m pytest -q --basetemp=.cache/pytest
```

Validation: **124 tests passed**. All 131 representative JPEGs decoded and their hashes were verified offline; 12 core manifests reproduced byte for byte with zero HTTP requests. All 1,122 frozen prior-input hashes were unchanged. Generated metadata, JPEGs and review sheets remain ignored; this report and implementation are reviewable in Git. No dependency was added, and no commit or push occurred.

Delta preparation and storage planning can proceed using the inventory and scoped holds. **Final dataset construction and evaluation remain blocked by ground-truth work:** adjudicate frame labels/onsets, resolve high-priority candidate identities and duplicate agency records, confirm historical cameras, and establish independent negative intervals and exposure. Weather approval is a later alignment dependency. Start with the publisher-box cohorts and Pauma duplication, then the five anomaly cases and competing September/October 2019 incidents. Acquire full data on Delta only with the preserved provenance, resumable verification and explicit review policies; this task does not start that acquisition.

## Data-use conditions

Data courtesy of HPWREN, University of California San Diego ([HPWREN](https://www.hpwren.ucsd.edu/)).

Archived HPWREN imagery is copyright The Regents of the University of California and covered for noncommercial research by [CC BY-NC 4.0 and HPWREN's usage conditions](https://www.hpwren.ucsd.edu/cc.html). Credit HPWREN at UC San Diego, link the source, indicate derived annotations/contact sheets, and cite [Dewangan et al. (2022), FIgLib & SmokeyNet](https://doi.org/10.3390/rs14041007). Publications must carry HPWREN's stated decision-tool disclaimer. Commercial use and automated access to data less than 24 hours old have separate conditions on that page. This audit downloaded only older archived imagery; no commercial permission, real-time access or external application was requested.
