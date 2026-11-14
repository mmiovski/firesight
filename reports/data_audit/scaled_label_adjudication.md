# Task 8B — Scaled label adjudication and negative expansion

## Review decision

The expanded pass supports a small **provisional training-candidate set**, not a certified evaluation dataset. Human confirmation and event/timing adjudication are the limiting dependencies. No training, final multimodal construction, final folds or ablation changes were performed.

Approved Task 8 was validated with **409 tests**, committed as `593b37bd84770b3d9df6f8f6d250e84a2da8378d`, and pushed to GitHub `main`; the remote hash matched and the working tree was clean before Task 8B. Task 8B remains uncommitted. All acquisition archives, source eligibility, scientific quarantines, receipts and prior review versions are preserved.

## Scaled FIgLib review

The unchanged source catalog contains **41,669 decoded members /41,110 distinct decoded pixel arrays**. Its SHA-256 is `cc7042e77881acf20bcba389817c3b2fbe9b9a9c5fed8e7a60cd311d05825d70`. Neither count establishes independent image captures, wildfires or eligible examples.

The deterministic selector covers **all 150 conservative leakage groups** represented in the original 240-sequence priority pool. It chooses one view per group, favoring an unheld view with prior visible-smoke evidence, and four nearest frames at nominal offsets −600, −120, +120 and +900 seconds. This creates **600 temporal anchors /50 checksum-bound full-frame contact sheets**. Exact repeated pixels within a selected component are suppressed; other cameras and repeated sequences remain linked in the complete catalog. Selection is deliberately enriched for useful transitions, so label proportions are not prevalence estimates. Nominal offsets guide selection only and never assign labels.

One assistant visually inspected every anchor, recording 110 smoke-present, 177 preliminary absence and 313 uncertain observations, with confidence, rationale, reviewer identity, display resolution and page/source hashes. These are scaled full-frame observations, not native-resolution benchmark adjudications. The new pass adds **596 distinct previously unreviewed members**; four overlap Task 8. There is no sequence-wide propagation to intervening images. Three additional member labels derive only from consistent exact decoded-pixel matches within the same leakage group, with explicit source keys; these are not independent observations. Timestamp matches and re-encodings do not propagate labels.

| Result | Task 8 | Task 8B cumulative |
|---|---:|---:|
| Directly reviewed FIgLib members | 294 | **890** |
| Smoke-present members | 131 | **240** |
| Preliminary no-visible-smoke members | 12 | **189** |
| Directly reviewed but uncertain | 151 | **464** |
| Independently human-verified labels | 0 | **0** |
| Original priority decoded members still unreviewed | 18,689 | **18,093** |

The cumulative decisive totals include **239 directly reviewed +one derivative smoke member**, and **187 directly reviewed +two derivative absence members**. Other decoded, unreviewed frames remain uncertain; the original empty technical member remains excluded. The review does not claim completion of all priority imagery.

After preserving publisher-questionable and scientific holds, image-only review candidates number **424 members /423 distinct pixel arrays: 237 smoke and 187 absence**. They span **119 leakage groups**, including 104 with supported smoke, **70 camera identifiers /28 known current-site proxies**, and 2016–2026. Only six candidates are from sensor IDs ending `-m`; monochrome diversity remains weak. Candidate counts are422 for temporal use and 412 each for weather/current-site and geospatial/current-site proxy experiments. Historical exact coordinates and final benchmark eligibility remain unverified. The original candidate pool, timing decisions and three scientific quarantines are unchanged.

## Onset and independent-event assessment

There are now **85 provisional per-view visibility brackets in 83 leakage groups**, compared with five in Task 8. They mean `(last sampled supported absence, first sampled supported smoke]`; widths range120–3,000 seconds. Most new bounds are coarse screening candidates. They do not establish that earlier faint smoke was absent at native resolution, that visibility was continuous, or that the publisher reference is correct. Preserve intervening ambiguity and review every native frame around a candidate transition before claiming first-visible-smoke timing. Independently qualified delay benchmarks remain **zero**.

The104 smoke-bearing leakage groups are **candidate split units, not104 verified independent wildfires**. The previously publisher-documented Whittier association remains one directly established named physical-event association. No additional probable association is silently promoted to confirmed event truth. Three further official incident readings were retained:

* [Valley, September 5,2020](https://www.fire.ca.gov/incidents/2020/9/5/valley-fire): official name/date/location corroborate the named sequence provisionally, but its reported16:02 start is later than the late reviewed source overlay. Investigate timing and reporting semantics before delay evaluation.
* [Fairview, September 5,2022](https://www.fire.ca.gov/incidents/2022/9/5/fairview-fire): the reported16:00 start is also later than the reviewed late source overlay. This is a documented discrepancy, not a reason to force either clock or onset to the incident report.
* [Eaton, January 7,2025](https://www.fire.ca.gov/incidents/2025/1/7/eaton-fire): the reported18:18 start and named regional view are consistent with its late illuminated plume, but do not independently certify camera onset.

These are structured readings from official pages, not claims that full incident HTML was successfully archived. The Bobcat page returned a generic incident wrapper without usable identity fields; a Bridge URL was unavailable. Both unsuccessful probes are retained. Official reporting times are not camera first-visibility ground truth. Existing Lilac/Pala attribution, Bunnie reference variants, Garden/Resort, WitchCreek, Bernardo, historical deployment and location uncertainties remain unchanged. **Zero physical events currently have independently certified benchmark annotation sets.** Event identities must be adjudicated alongside the labels, not inferred from directory names.

## Negative expansion, actual inspection and timing

The bounded expansion planned at most600 JPEGs /1 GB across three color sites, one monochrome camera, longer daylight intervals, an evening interval and a winter probe. It acquired **477 original JPEGs /235,621,275 bytes** with complete decoding and distinct encoded/pixel hashes. All477 transferred through checksum-enabled Globus task `0f0c6e5b-de47-11f1-9dc2-02ffe3faed53`; Delta independently verified every SHA-256. No existing Task 6 image or remote source archive was changed or deleted.

| New interval, Pacific date/time | Frames | Observed adjacent candidate hours |
|---|---:|---:|
| Black Mountain north color, Sep 15 09:03–10:59 | 117 | 1.93333 |
| Big Black Mountain south color, Sep 15 09:00–10:59 | 120 | 1.98306 |
| High Point north color, Sep 15 09:00–10:59 | 120 | 1.98333 |
| High Point north monochrome, Oct 15 09:00–09:59 | 60 | 0.98333 |
| High Point north monochrome, Oct 15 18:00–18:59 | 60 | 0.98361 |
| Black Mountain north winter, Feb 15 planned09:00–10:59 | **0** | **0** |

There are no >90-second internal gaps in the acquired intervals; Black Mountain's listing starts three minutes after the requested boundary, and no exposure is invented for those minutes. Exposure ends at observed endpoints. The winter listing was accessible, but its first selected original JPEG returnedHTTP403; the failure receipt was retained and the remaining denied JPEG requests were not attempted. HEAD confirmed an official59,206,029-byte winter MP4 exists; no video was downloaded or re-encoded in this task. The other probed MP4 s were also accessible. Video playback frequency must not be confused with new capture cadence.

Eight larger full-frame anchors per new interval were actually inspected: **40 observations,24 preliminary no-visible-smoke and 16 uncertain**. Black Mountain's downward/obstructed and washed-out view is uncertain. Big Black Mountain's sampled terrain lacks a discrete plume, with solar-glare limits. Early High Point color/monochrome low-cloud bands remain uncertain; later views show no discrete visible plume. The monochrome evening interval has usable early twilight terrain, but late darkening and city/sky glare limit absence judgments. No favorable sampled anchor labels its unviewed neighbors.

Combined with the720 preserved original candidates, there are now **1,197 images /21 acquired intervals /nine camera IDs /eight sites**,523,107,008 JPEGbytes, and 1,197 distinct encoded and pixel hashes. Candidate endpoint-adjacent exposure is **19.6 camera-hours**, not continuous or independent fire-free exposure. The combined large-follow-up observations include52 preliminary absence and 52 uncertain frames; the earlier reduced-resolution review of 720 remains separately documented. **Certified fire-free camera-hours remain zero.** No unviewed new image was labeled negative.

Timing diagnostics on all 477 new files recovered nested EXIF originals in 360;117 Black Mountain files lacked them. Assuming the naive originals represent UTC, differences from filenames are0–2 s for Big Black Mountain,1–6 s for High Point color,2–7 s for monochrome daytime and 2–23 s for monochrome evening. No EXIF timezone offset establishes that interpretation independently. Filenames, source overlays and device metadata remain distinct evidence; small agreement is useful but not external clock calibration.

The Woodson follow-up retrieved two north-view originals: Sep 15 has both overlay/EXIF year2026, while Oct 15 has year2000, matching the existing August/November conflict. Two south-camera listing probes returned 403. Together with the previous historical samples, this **rules out a defensible universal26-year correction**. Intermittent clock, ingest or replay causes remain unresolved. The prior90 candidates stay on timing hold; no timestamps were shifted and no historical deployment was inferred from current metadata.

## Incident corroboration and exposure limits

Official NIFC/WFIGS queries completed bounded California initial-location searches within−119..−114longitude /31..35latitude and 90-day discovery lookbacks. The February, September and October 15/16 queries returned 832,1,870,1,565 and 1,554 records respectively. October's evening images fall on October 16UTC and use that separate completed query; Pacific and UTC dates are not silently interchanged. Every response page and query parameter set is retained with SHA-256.

Conservative100 km current-site-proxy matches include SUNRISE/BURRELL on September 15, and MANN/ORANGE2 plus later HENDERSON/TENAJA records around the October evening interval. Missing fire-out dates are preserved as unknown, not proof of activity. Proximity and discovery windows neither establish a visible plume nor prove its absence. Older ongoing, unreported, cross-border and transported smoke can be missed. Certification should mean independently reviewed visible-smoke absence at the observed cadence and within the usable field of view, not proof of zero regional fire activity. It still requires native visual review, camera/time continuity and incident/visibility adjudication. Source endpoint: [official WFIGS incident service](https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations/FeatureServer/0).

[HPWREN documents approximately one-minute image capture and three-hour timelapses](https://www.hpwren.ucsd.edu/caminst.html). These samples can support a clearly named **minute-sampled false-alarm-episode benchmark** after independent review and gap/visibility masking. They cannot establish subminute alarm behavior or continuous smoke-free exposure. MP4 reconstruction preserves a different encoding, not extra independent frames. Report event aggregation, sample cadence, censored visibility, missed samples and exposure denominator explicitly. Even19.6 fully certified independent hours would provide only a small pilot; no operational FAR claim is justified now.

The expansion adds useful monochrome twilight and longer sequences, but only two new dates, three color sites and one monochrome site. It does not establish winter/spring, rain/fog, full darkness or independent-day coverage. Further acquisition should follow review of the existing material: first the accessible~59 MB winter MP4 with timestamp/frame mapping and re-encoding provenance, then independently chosen spring and poor-weather day/night intervals at underrepresented sites. Retain the proposed broader96-hour stratified target as an evaluation planning target, not as data acquired or certified here. Additional downloading alone cannot remove the human-verification bottleneck.

## Verification standard and precise remaining work

| Use | Recommended practical standard | Current status |
|---|---|---|
| Initial graduate-research training | AI screening followed by one identifiable human confirmation/correction at native scale; targeted adjudication for uncertainty and audit a sample with a second person | 423 distinct-content FIgLib confirmation candidates; none human-confirmed |
| Held-out smoke labels/onsets | Two human reviewers independently inspect native frames without AI/other-reviewer labels; a third adjudicator resolves disagreement; incident identity, timing and onset censoring separately checked | Blank independent forms prepared; no benchmark certification |
| Held-out negative intervals | Same two-human review plus native temporal coverage, visibility masks, camera/timestamp continuity and documented incident corroboration | 0 certified hours |

AI plus one human is efficient for provisional training, but model-assisted anchoring and shared errors make it weaker benchmark evidence. Two independent humans cost more but expose disagreement and support an auditable held-out set. Agreement is not infallibility: unclear cases stay uncertain and unobservable scenes are masked. The new verification-tier utility is deliberately stricter than Task 8's exploratory assessor-agreement flag; no two assistant identities or repeated AI review can satisfy human verification. All current derived independent-verification flags remain false.

Prepared ignored materials at `data/interim/scaled_label_adjudication/v1/human_review/` include:

1. **423-row training confirmation form**, one representative per exact content/leakage group, with hashes and native Delta cache paths.
2. **Two separate blinded positive forms:921 frames per reviewer**, spanning12 proposed chronological, unheld onset groups/views; all decoded frames of those views are included. This is a proposed review panel, not final evaluation folds or12 certified fires.
3. **Two separate blinded negative forms:747 frames per reviewer /11 intervals**, covering the six original daylight follow-up candidates plus all 477 new images, including uncertain conditions. Forms preserve original identities and Mac/Delta paths; they hide AI label decisions.
4. A review protocol, proposed onset-panel manifest and workload assumptions. Template regeneration refuses to overwrite changed human forms.

At an illustrative5 seconds/frame, the positive forms require 2.56 total person-hours for two reviewers and the negative forms2.08 hours: **4.63 person-hours of viewing**, plus roughly0.59 hour for training confirmation, incident/camera research, native zoom, transition refinement and disagreement adjudication. These are workload estimates, not completed work or guaranteed completion times. Stop acquiring redundant imagery until this review dependency is addressed.

## Sufficiency, splitting and readiness

The424 provisional FIgLib members plus 52 preliminary HPWREN absence observations are sufficient to define a **small human-confirmation pilot**, with marked class, sensor and condition bias. They are not a ready model-training dataset: independence, human labels and negative certification are incomplete. Do not expand to thousands of labels by assigning every post-reference frame smoke or every pre-reference frame absence.

There are119 currently labeled candidate leakage groups. Holding out each of the28 known labeled sites and purging linked groups using **all catalog views**, including unlabeled views, leaves100–118 labeled groups. This supports structural event/site-held-out planning, not valid folds yet. Require adjudicated physical-event IDs or conservatively retain risk components as split units; keep exact duplicates, re-encodings, sensor pairs and ambiguous aliases together. Separate contiguous negative interval/day units across splits, and conservatively link incident-overlapping negative days to the relevant positive event groups before splitting. The October15 HENDERSON overlap is a concrete review case; a negative label in one view does not make its weather/day independent of another view of a fire. Select event-held-out validation/test groups before final feature construction, preserve site-held-out and chronological stress tests as distinct studies, and report group-level uncertainty. The twelve-group human panel is only an economical starting point; it cannot support a broad generalization claim by itself.

For multimodal alignment, retain Task 7's approved retrospective ERA5-Land strategy and configuration-specific coverage masks. The412 proxy-supported candidates remain qualified current-site sensitivity cases, not historical-coordinate truth. New September/October negatives lie within acquired weather dates; original November5 gaps and Woodson timing holds remain. Environmental/geographic joins and final inputs are deferred. The existing DINOv2-Large backbone and ablation sequence are unchanged; no alternative model, GPU computation or training was introduced.

## Reproduction, storage and validation

New utilities select temporal anchors, validate checksum-bound reviews, preserve conservative exact-duplicate derivations, distinguish verification tiers, calculate observed exposure and generate non-overwriting human templates. Reproduce labels with `scripts/scaled_label_assessment.py` and the retained Task 8 inputs; `scripts/scaled_review_materials.py` regenerates unchanged blank queues. Immutable plans,600+40 actual observations, source response pages, request budgets, acquisition attempts, timing diagnostics, full derived manifests and exact execution sources remain ignored under the versioned Task 8B root. The superseded null-normalization intermediate is retained separately and is not the current assessment. Source catalogs, original scientific eligibility and prior outputs remain intact.

The bounded Delta render job was23820243. The new negative raw tree consumes **235,621,275logical /236,568,576allocated bytes** on Delta; the separate Task 8B evidence and validation-job measurements are recorded in the final validation addendum below. Mac originals and the owned Globus staging hard links are retained; no cleanup or remote deletion occurred.

[HPWREN data terms](https://www.hpwren.ucsd.edu/cc.html) apply: archived data older than 24 hours, CC BY-NC4.0 for this noncommercial research; preserve image imprints and attribution. **Data courtesy of HPWREN, University of California San Diego (https://www.hpwren.ucsd.edu/).** Cite Dewangan et al.(2022), *FIgLib & SmokeyNet*, Remote Sensing14(4),1007. Required publication statement: “HPWREN data are not intended to be used as a decision-making tool, or as a replacement for such tools.” No live automated acquisition was performed.

### Final validation addendum

**424 tests passed locally and on Delta**, with 37 existing Rasterio deprecation warnings. New regressions cover selection coverage and pixel-duplicate suppression, derivative-versus-direct evidence, conflicting votes, unsafe/altered packets, missing review observations, nullable quarantine handling, source preservation, versioned input changes, exposure gaps, human reviewer requirements and refusal to overwrite completed human forms. All tracked/new files passed whitespace checks. Downloads, generated manifests, environments and caches remain ignored by Git; only the intended source, tests and report are reviewable changes.

Delta job 23820736 completed the full suite, then failed in the orchestration comparison of integer dictionary keys against their JSON string representation. The saved summaries were already identical. This failure and its logs were preserved. Corrected reproduction job **23820882 completed in 1m05 s**, CPU30.970 s, peak RSS1,013,012 KiB. It reproduced the assessment twice, matched local/remote Parquet decisions, reviews, duplicate derivations and onset manifests, and independently decoded **all 477 new destination JPEGs**, matching their file and pixel hashes. Rendering job 23820243 took 2m44 s, CPU43.763 s, peak RSS844,644 KiB; the initial test job also took 2m44 s, peak RSS1,054,980 KiB. Each job reserved 2 CPUs/8 GB on the explicitly authorized allocation; no GPU computation occurred. The final queue was empty.

Before the small final report/log addendum, the canonical Delta Task 8B evidence occupied **101,213,088logical /101,584,896allocated bytes across 189 files**, separate from 235,621,275logical /236,568,576allocated new raw JPEG bytes. Mac Task 8B evidence occupied109,745,583logical bytes across 208 files at its measured snapshot, including the preserved superseded derived intermediate; raw JPEGs consumed235,621,275logical bytes, with staging hard links sharing their payload. Final evidence publication receipts retain exact file sizes/hashes and later accounting. The existing38.02 GB extracted FIgLib cache was reused. A bounded whole-project HDD status scan did not provide a usable result and was not repeated; no new claim is made about total historical project storage.

There are no outstanding acquisition workers or Task 8B jobs and no monitoring automation was created. Remaining issues are the denied winter JPEG interval, unresolved Woodson year/capture provenance, incident-versus-camera timing discrepancies, historical coordinates/viewpoints, weak condition/sensor coverage, and the explicit independent human-review workload. These are not silently counted as certified observations. Task 8B is ready for review of its provisional results and materials; it is not authorization to train. All Task 8B changes remain uncommitted.
