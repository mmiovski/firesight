# Task 8 — Label adjudication and dataset eligibility

## Decision for review

The raw dataset is intact and the first adjudication pass is reproducible. **Final benchmark labels, reliable detection-delay evaluation, and fire-free false-alarm evaluation are not yet ready.** This task establishes supported observations, explicit holds and a prioritized independent-review queue; it does not claim that all 18,953 priority images have been visually adjudicated.

Approved Task 6 (`8e2f31a`) and Task 7 (`73f0bcd34f6eb8cf8ecc2a3c523251a02c1db54a`) were pushed to GitHub `main`. The remote hash matched Task 7 and the working tree was clean before Task 8. Task 8 remains uncommitted. No final multimodal dataset or experiment splits were constructed.

## Evidence and actual review

The checksum-bound Task 7 catalog covers **524 acquired sequences, 41,670 JPEG-named members, 41,669 decoded images and 41,110 distinct valid encoded contents/decoded RGB arrays**. These are not certified independent captures or wildfire counts. The original acquisition inventory, scientific eligibility, aliases, quarantines and source archives are unchanged. The one empty Border36 member remains technically excluded; CoolFire remains outside the acquired scope.

New review material contains 240 late full-frame thumbnails (one for every requested priority sequence), 54 additional images near the earliest published boxes in nine sequences, and 64 larger HPWREN negative follow-ups. The 54 images have paired full context and source-region views; these are internal analysis aids, not replacement source images or publication-ready crops. The review is one assistant assessor, not independent human certification. No label is propagated to unviewed images, adjacent frames or duplicate sequences.

| FIgLib result | All acquired members | Original priority pool |
|---|---:|---:|
| Decoded images | 41,669 | 18,953 |
| Directly reviewed images | 294 | 264 |
| Visually supported smoke-present | 131 | 123 |
| Preliminary no-visible-smoke | 12 | 8 |
| Reviewed but uncertain | 151 | 133 |
| Decoded, unreviewed, label uncertain | 41,375 | 18,689 |
| Technical exclusions | 1 | 1 |
| Independently verified image labels | 0 | 0 |

The 131 smoke-positive members contain **130 distinct encoded images**, spanning 81 conservative leakage groups; these are not 81 independently established fires. Preliminary absence refers to what is visible at the retained review resolution, not proof that no fire or subpixel smoke existed. Clouds, distant haze, nighttime glow, glare and occlusion remain uncertain rather than becoming negative labels.

[FIgLib's documentation](https://www.hpwren.ucsd.edu/FIgLib/) and the [original paper](https://www.mdpi.com/2072-4292/14/4/1007) describe publisher annotations. The paper's earlier dataset used a before/after reference convention and documented annotation limitations. Current publicly indexed CSV/VOC annotations cover only **nine sequences /309 box-bearing frames**; an unlisted frame is not a negative. The [publication-linked original lists](https://gitlab.nrp-nautilus.io/-/snippets/63) were recovered with hashes: 16 sequences /1,351 current members are author-flagged as mislabeled/questionable. This adds a derived hold for review, without changing source eligibility or automatically contradicting visible smoke. Two original priority sequences /147 members are affected: `20190716_FIRE_bl-s-mobo-c` and `20200813_Ranch2Fire_wilson-e-mobo-c`. Their inspected late frames show smoke, but that does not resolve the authors' annotation concerns. The [publication repository README](https://gitlab.nrp-nautilus.io/anshumand/pytorch-lightning-smoke-detection/-/blob/master/README.md) specifically describes erroneous negative binary annotations in this list. Its additional label metadata are derived pickle files and its raw-label locations are private training-system paths; neither was executed or interpreted as independently adjudicated labels. The small public directory/README snapshots are retained. After this hold the original priority queue has 238 sequences /18,806 decoded images; the full original queue remains retained.

## Onsets and detection delay

Per-view first-visible-smoke intervals are supported provisionally for five reviewed sequences. Bounds mean `(last supported absent, first supported present]`; intervening ambiguous frames remain uncertain. These are visibility intervals, not ignition times, global network detection times, or independently certified benchmark onsets.

| Sequence | Lower exclusive UTC epoch | Upper inclusive UTC epoch | Width |
|---|---:|---:|---:|
| `20160604_FIRE_rm-n-mobo-c` | 1465065540 | 1465065660 | 120 s |
| `20160604_FIRE_smer-tcs3-mobo-c` | 1465065608 | 1465065728 | 120 s |
| `20160619_FIRE_om-e-mobo-c` | 1466359297 | 1466359477 | 180 s |
| `20160718_FIRE_lp-n-iqeye` | 1468872852 | 1468873212 | 360 s |
| `20160718_FIRE_mw-e-mobo-c` | 1468872361 | 1468872541 | 180 s |

Other reviewed views are left-censored, lack a confidently visible plume, or retain timing/annotation holds. In particular, no smoke-positive label is generated from offset ≥0. Some publisher-box regions remain visually ambiguous even in the detailed views; that is a review limitation, not proof that the box is wrong. **Zero sequences currently qualify for independently verified detection-delay measurement.** Review native imagery around each transition, retain uncertainty bounds, and report interval-censored delay rather than silently substituting filename zero. Assess recall conditional on visibility and report view-dependent onset separately from incident discovery time.

## Event identity, duplicates and camera history

The retained graph assigns every acquired sequence to one of **327 conservative leakage groups**; 240 priority sequences occupy **150 groups /34 current-site proxies**. A group is a split constraint, not a physical-event assertion. Encoded and pixel hashes, same-camera epochs, candidate incident associations and explicit ambiguity links remain separate evidence.

* **Whittier:** direct [FIgLib publisher identification](https://www.hpwren.ucsd.edu/FIgLib/), the [dated Santa Ynez North Peak camera account](https://www.hpwren.ucsd.edu/news/20170815/) and the [official incident](https://www.fire.ca.gov/incidents/2017/7/8/whittier-fire) support one named wildfire for the color/monochrome pair. Two sensor views are not two independent events. This is one directly documented physical-event association; it is not a full-corpus event census.
* **Bunnie:** the [official incident](https://www.fire.ca.gov/incidents/2023/8/9/bunnie-fire) corroborates name/date/location; the two Cuyamaca variants share 80 exact images but their references differ by 59 s. Keep them together and leave the preferred onset unresolved. The Big Black Mountain association remains probable.
* **Cranston:** the [official start](https://www.fire.ca.gov/incidents/2018/7/25/cranston-fire) is 11:41 AM on July 25, 2018. This corroborates the named incident, not camera first visibility or ignition. The scene association remains probable rather than triangulated.
* **Lilac/Pala:** official [Lilac](https://www.fire.ca.gov/incidents/2025/1/21/lilac-fire) and [Pala](https://www.fire.ca.gov/incidents/2025/1/21/pala-fire) are separately reported January 21 incidents at different coordinates/times. Their Red Mountain sequences share 53 exact images. Keep one leakage group and uncertain scene-to-incident attribution; do not merge the physical fires from image overlap.
* **Garden/Resort:** 81 exact shared JPEGs establish repeated imagery, not whole-archive identity or the correct named fire. Resort's existing scientific quarantine remains.
* **WitchCreek:** preserve 158 members /79 byte-identical annotation pairs and both reference times, 19 s apart. Original non-target eligibility and quarantine remain.
* **Bernardo August 1:** preserve 122 literal JPEG members /81 encoded contents and 41 individually proven aliases. Raw preservation does not validate alias offsets or labels; quarantine remains. This is distinct from the January Bernardo sequence.

The five historical Woodson samples from Task 7 do not justify applying its 2026 timing defect to all years. LP's documented bad reference frame, Jim's early timing discrepancy, Club's two references and Pauma's same-camera/epoch but different pixels remain held or grouped as previously documented. No re-encoding candidate becomes an exact duplicate automatically.

Camera history supports site identity in some periods, but not exact coordinates or unchanged views throughout. The [dated 2021–22 HPWREN report](https://www.hpwren.ucsd.edu/news/20230219/index.html) adds evidence for newer site installations; Task 7 retains Boucher relocation, Cuyamaca temporary deployment and camera replacements. `bh` and Black Mountain `bl2` remain distinct. Historical exact-coordinate certifications remain **zero**. Current-site proxies are acceptable only in explicitly qualified sensitivity experiments, not claimed historical camera ground truth.

## HPWREN negatives and the Woodson discrepancy

Task 7 screened all **720 images /16 intervals /eight color cameras**, at reduced resolution. Task 8 inspected **64 larger full-frame follow-ups** (first, 15th, 30th and final frame of every interval), preserving each observation and page hash. It found 28 preliminary no-visible-smoke frames and 36 uncertain follow-ups, with **zero independently verified fire-free frames or camera-hours**. No favorable four-frame sample certifies its entire interval.

The original data span **11.7333 endpoint camera-hours** across two synchronized short windows, not 12 continuous or independent hours. Seven daylight intervals were earlier screening candidates. Task 8 withholds Otay east's 45 daylight frames because a persistent eastern valley veil cannot be confidently separated from smoke. Six other daylight intervals /270 frames /**4.4 endpoint camera-hours** remain candidates for full-resolution independent review. They are not eligible certified negatives. The eight night intervals remain visibility-limited; San Miguel develops severe fog-like/lens obscuration of uncertain cause. Stable landmarks support short-window continuity, not historical deployment or perfect camera freshness.

**Mt. Woodson remains on timing hold for all 90 frames.** All 90 nested EXIF `DateTimeOriginal` values say year 2000, agreeing with the printed year and contradicting filename year 2026. For example, `1786816493.jpg` has EXIF `2000:08:15 17:54:33`; `1793868893.jpg` has `2000:11:05 08:53:55`. No EXIF timezone offset was provided. [HPWREN's access documentation](https://www.hpwren.ucsd.edu/caminst.html) describes the yellow timestamp as server-added and cautions that data can be incorrect. Thus a device-clock explanation is not established; stale/replayed images, ingest/archive behavior or another defect remain possible. No 26-year shift is applied. Independent server/archive history is required to establish capture year and incident/weather matching.

The retained bounded NIFC incident assessment still contains regional fire/prescribed-fire overlap candidates, including TAFFLE and THOMAS MTN RX. Discovery proximity does not prove visible smoke, missing out-times do not prove an incident remained active, and absent incident records cannot prove a fire-free view. Mexico, small/unreported incidents, older long-duration fires and uncertain visibility prevent universal certification. No correspondence was sent and no additional imagery was acquired.

The set is insufficient for a false-alarm benchmark: two dates, two time windows, no paired monochrome negatives, weak night visibility and no independent certification. Proposed next acquisition, **not executed**, is 96 certified camera-hours: eight sites ×four seasons ×three time-of-day strata ×one hour, spread across different days, with documented deployments, usable night/monochrome views and explicit haze/fog/rain strata. Preserve uncertain visibility masks rather than certify obscured scenes. A zero-alarm Poisson upper bound would be approximately `−ln(0.05)/hours` only under its exposure assumptions; correlated simultaneous views and two short dates do not justify operational false-alarm claims.

## Eligibility and split recommendation

| Configuration | Single-assessor review candidates | Current limitation |
|---|---:|---|
| Image only | 141: 129 smoke +12 preliminary absence | 119 sequences /80 risk groups; target origin and independent label review still needed |
| Temporal | 139 | Removes timing-held observations; continuity/gaps and onset uncertainty remain |
| Environmental/current-site proxy | 129: 121 smoke +8 preliminary absence | Retrospective coverage available, but historical location is a proxy |
| Geospatial/current-site proxy | 129 | Same location qualification; source-date/datum limitations retained |
| Historically verified geospatial | 0 | Historical exact deployments not established |
| Final benchmark | 0 | Independent human adjudication and defensible event identities incomplete |

These counts are per original member, not deduplicated training examples. The corpus's 361 quarantined members remain outside these candidate promotions. Eligibility is derived and configuration-specific; original source decisions are retained verbatim. Retrospective ERA5-Land is approved; operational latency is a separate concern. Half of the candidate-negative filename times fall beyond the acquired weather end, and Woodson's times are not established. Do not fill or shift them silently. For future construction use the reviewed Task 7 strategy: completed-hour weather context, spatial-proxy masks, fixed event-year land cover, versioned terrain and no final feature assembly until approval.

The paper's original lists assign 144/64/62 sequences to train/validation/test, covering 270 current sequence IDs; 254 are unassigned. **25 current conservative risk components straddle those original partitions.** This flags incompatibility with our current event-disjoint protocol, not proof that every conservative link is one physical fire or a reproduction of the paper's evaluation.

Recommend an approximately 70/15/15 split of adjudicated physical-event/leakage groups, stratified by year, site, sensor and visible conditions, with sufficiently many independent events in each evaluation partition to report event-level uncertainty. Keep all repeated captures, re-encodings, paired modalities and uncertain event aliases in one partition. Hold out contiguous negative intervals/days as units. Never randomly split adjacent frames. Report a separate chronological stress test when the later-year labels suffice.

A separate site-held-out study is structurally feasible: holding out each of the 34 priority proxy sites and purging every event-risk group also seen there leaves **125–149 of150 risk groups** for training. Actual labeled physical-event counts and historical deployments must be adjudicated before choosing folds. Do not claim camera generalization from a split that trains on another camera's view of the held-out fire. No final train/validation/test assignments were made.

## Reproduction, validation and resources

All generated evidence remains ignored under `data/interim/label_adjudication/v1/`: source snapshots/quality lists, per-cell plans and hashes, reviewer registry, actual observations, complete image/negative label Parquet manifests, sequence onset intervals, all 524 event-group assignments, split feasibility and the original 18,953-image review queue. Original and superseded intermediate derived results are retained; only `assessment/` is the final current assessment. The source catalog SHA-256 remains `cc7042e77881acf20bcba389817c3b2fbe9b9a9c5fed8e7a60cd311d05825d70`.

Reproduce with `.venv/bin/python scripts/adjudicate_labels.py --preparation-root data/interim/dataset_preparation/v1 --adjudication-root data/interim/label_adjudication/v1`. Inputs and reviewer identities are pinned; changed evidence requires a new version. A repeated run reproduces the same label decisions and counts. Review imports require matching item/image/page hashes and plan/receipt membership. Crop-only absence, low-confidence decisive labels, unregistered reviewers and changed sources are refused. Future independent reviewers must be registered honestly in a new version; repeated assistant observations do not constitute independent human agreement.

Review rendering used one bounded CPU preparation job on the explicitly authorized `bidb-delta-gpu` allocation: **23819372**, completed in **2m16s**, CPU **23.458s**, peak RSS **606,516 KiB**. It rendered review material from the existing cache, reserving but not computing on a GPU. No bulk processing occurred on login nodes. Local review generation used the existing small negative sample. The 38.02 GB extracted cache and 37.67 GB compressed FIgLib source data were reused without re-extraction or deletion.

Validation/publication status and measured Task 8 storage are recorded below. No new monitoring automation, acquisition worker, model job or final feature construction was started. Retain Delta raw/project evidence until final artifacts have been exported and independently verified outside Delta; deletion needs separate authorization.

HPWREN/UC San Diego imagery and annotations retain their provenance and original imprints. Follow [HPWREN attribution and CC BY-NC 4.0 terms](https://www.hpwren.ucsd.edu/cc.html), credit HPWREN and cite the FIgLib paper. Internal ROI aids always retain paired full context and are not cleared for external publication; source files remain unchanged.

### Final validation evidence

* **409 tests pass locally and on Delta**, with 37 existing Rasterio dependency deprecation warnings on each system. New tests cover image/page/catalog binding, crop-only absence refusal, reviewer agreement/conflicts, unreviewed-count accuracy, onset censoring, missing intervals, quarantine preservation, safe packet restart/conflict refusal, input-version refusal and event-purged site holdouts.
* Delta rebuilt the complete assessment **twice**, matching the uploaded local summary, both image-label tables, review decisions, onset intervals, negative intervals and event-group assignments. The canonical acquisition catalog remains SHA-256 `99625f5cac17372864308f469a2289bd7e39c6e199ffce61bbda82849712dbcc`; its completed acquisition state was not modified.
* Scheduled validation job **23819694 completed** in **1m27s**, CPU **17.058s**, peak RSS **1,123,524 KiB**. Alongside rendering job 23819372, this makes two bounded CPU preparation jobs, both completed with no GPU computation. The final scheduler check found no active Task 8 jobs; no recurring monitor was created.
* The first remote reproduction preflight located two Task 7 inputs outside the assumed metadata directory; existing files were preserved and their verified locations reused. A subsequent login-command attempt exceeded its 180-second bound while loading dependencies/running tests. It stopped before the scheduled replacement was submitted. Neither interrupted attempt is counted as a test pass. The completed scheduled run supplies the reported result.
* At **2026-11-12 02:35:21 UTC**, the Delta Task 8 evidence/reproduction tree contained **347 file entries**, **126,512,027 logical path bytes**, **77,466,420 unique-inode logical bytes** and **70,378,496 allocated bytes**. The path total includes hard links; it is not additional payload storage. The unique-inode totals include read-only links to existing Task 7 metadata, not a new copy of the image corpus. Subsequent small source-probe and final-audit delivery receipts retain their own sizes/checksums. The local final evidence set before the last source probe was 172 files /57,087,734 logical bytes.
* Generated manifests, sheets, evidence and environments remain ignored by Git. Source/configuration/report whitespace checks pass. Task 8 code, tests and this audit are uncommitted, as requested.

**Review needed before final construction:** approve the derived eligibility policy; complete independent native-image adjudication (18,689 priority decoded images still unreviewed); adjudicate the remaining physical-event/scene associations and timing holds; certify suitable negative intervals and approve a targeted expansion if a false-alarm benchmark is required. The review queue and provenance make these pending decisions explicit. No model-ready label set or reliable detection-delay/false-alarm benchmark is claimed.

Final publication storage check (**2026-11-12 02:44:24 UTC**): **363 file entries;126,685,853 logical path bytes;77,640,246 unique-inode logical bytes;78,066,688 allocated bytes** in the Delta Task 8 evidence/reproduction tree. This includes the retained audit revisions and read-only Task 7 metadata links. The final small audit addendum is additional metadata, not new imagery; the checksum-bound receipt is retained as `final_validation/final_delivery_v2.json` locally.
