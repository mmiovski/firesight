# Task 9 — Executed multimodal alignment and training preparation

**Current Task 9 protocol:** use [the revised allocation and four-experiment preparation](dataset_allocation.md), dataset `v4_two_split`: 15,945 training observations, one combined 7,928-observation test, and no validation phase. The human-only design below and [v3 automatic-labeling stage](automatic_labeling.md) remain historical evidence. No training was performed for this allocation revision.

Completed 2026-11-14 UTC. **Dataset construction and all six bounded real-GPU smoke tests passed.** No full ablation training was launched. Task 9 changes remain uncommitted for independent review; previous acquisition data, ledgers, annotations, and quarantines were preserved.

## Labels and scope

The original 1,668 Reviewer A annotations and all 505 follow-up annotations passed assignment, package-version, image-identity, and hash validation. The follow-up changes 30 labels (21 smoke → absence, seven uncertain → absence, two uncertain → smoke). It supersedes only that same person's earlier decision; both rounds, notes, confidence, evidence, and original files remain in `annotation_revisions.json` and `source_evidence/`.

The final 1,668 labels contain **418 smoke-present and 1,250 no-visible-smoke**, all reported high confidence. Of these, 921 are FIgLib sequence frames (418 smoke, 503 absence), and 747 are HPWREN candidate-negative frames, now image-level absence labels. There is **one human reviewer**, not two independent votes. Reviewer B remains preserved AI-assisted evidence and contributes neither independent certification nor agreement statistics. No additional human labels were requested.

Only these human-reviewed observations enter supervised training/evaluation. The complete decoded FIgLib index retains 41,669 image members (41,110 distinct decoded pixel arrays in Task 7); the other **40,748 FIgLib members** have an explicit unlabelled-pool index and are not promoted to labels. The supervised 1,668 observations have distinct encoded and decoded identities. These counts are neither independent captures across the entire source corpus nor independent wildfire counts.

The full-catalog guard preserves ResortFire (81 members), WitchCreek (158), and BernardoFire (122) scientific quarantines. None enters the labeled supervised cohort. Uncertain/held observations cannot receive definitive evaluation targets; medium-confidence supported labels can be training-only at reduced weight. Currently the follow-up leaves zero uncertain labels in the 1,668 selected rows. Image-level absence does not certify a fire-free interval.

## Executed alignment

- **Weather:** 24 ordered hourly UTC endpoints ending at `floor(capture_time, hour)`, never a later hour; no interpolation toward future observations. Exact acquired nearest-grid coordinates are checked against the source CSV. Eight channels are `t2m`, `d2m`, `u10`, `v10`, `sp`, `tp`, `ssrd`, `swvl1`, retaining K, K, m/s, m/s, Pa, m, J/m², m³/m³. Accumulated fields remain as supplied by the time-series product; no undocumented conversion to rates. There are **535 distinct grid/hour atoms**. Physically invalid or nonfinite values become NaN with explicit masks, without clipping or altering raw sources; **1,860 tensor values** are masked (repeated contexts included). Scalers use unique training grid/hour atoms only.
- **Spatial provenance:** 1,627 images have current-site proxy coordinates; **zero have verified historical deployment coordinates**. Forty-one `lp-n-iqeye` frames have unresolved locations and remain image-only. An additional 120 `hp-n-mobo-m` frames were resolved by that exact monochrome camera ID in the already-frozen official `sites.js`, not by assuming the color camera's location. The added mapping, coordinates, grid and publisher SHA are recorded separately; Task 6's registry is unchanged. Grid-scale weather represents regional context, not a local smoke or camera measurement. Current-site proxy and historical uncertainty flags accompany every applicable row.
- **Temporal images:** up to four same-camera/same-sequence observations targeted at −180, −120, −60 and 0 seconds, nearest within 30 seconds and never later than the anchor. Missing slots retain masks. Common-cohort temporal windows require all four; the early frames and two-minute IQEye cadence therefore reduce eligibility. No synthetic images or future frames are introduced.
- **Terrain:** acquired 3DEP patches are hash checked, camera containment checked, and reprojected to local UTM for metric elevation/slope/aspect summaries. Bilinear elevation reprojection requires valid source support and does not fill missing terrain. Source resolution/version and vertical-datum uncertainty remain recorded; the SOJR substitution provenance is not erased.
- **Land cover:** prior local event/reference year, fixed within each sequence; selected years are 2015, 2016, 2017, 2018 and 2025. Native categorical fractions use 16 NLCD classes, unknown fraction and valid fraction, without bilinear class interpolation. Combined terrain/land cover has **27 features over 14 site/year cases**. At least 80% terrain and land-cover support is required for geographic eligibility. These patches characterize the camera vicinity, not a fire perimeter or verified viewed footprint.
- **Missingness/scaling:** raw tensors retain NaNs and explicit masks. Only model input substitutes normalized zero alongside masks. Geography scaling uses unique training site/year cases, never validation/test. The all-values-complete common subset has **513 samples**; strict historically verified geography has **zero**. These sensitivity subsets are exported alongside the practical proxy-based cohort.

ERA5-Land is used for the authorized retrospective experiments. UTC availability constraints prevent using future valid times, but do not turn reanalysis into operationally available weather. Publication latency and possible retrospective revisions remain a deployment limitation. The [official time-series product](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries) documents hourly 0.1° nearest-grid series; no new weather acquisition was needed.

## Grouped splits and actual eligibility

The split guard is built over the entire source catalog, including unlabelled images: encoded/pixel duplicates, camera/capture-time identities, existing event/leakage groups and documented physical event IDs are unioned. Reviewed observations are additionally joined across local acquisition days and shared weather-hour atoms. The seeded split search uses counts and class/group balance, never model performance. It does not establish that unnamed events on different days are physically independent; unresolved historical event relationships remain a disclosed risk.

There are **14 split components: 11 conservative FIgLib fire/day components and three HPWREN acquisition days**, originating from 12 reviewed FIgLib views/risk groups. The two 2018-06-14 events are conservatively kept together. Only Whittier has a verified physical-event ID in this reviewed set. Component counts must not be reported as 14 independently verified wildfires.

All six default ablations use the **identical 1,561-sample common cohort**:

| Partition | Samples | Smoke | Absence | Split components | FIgLib views |
|---|---:|---:|---:|---:|---:|
| Train | 894 | 260 | 634 | 7 | 7 |
| Validation | 397 | 66 | 331 | 3 | 2 |
| Test | 270 | 73 | 197 | 3 | 2 |

The requested target was 70/15/15; actual grouped counts differ because whole days/events and class support are preserved. The full image-specific cohort has one additional training component/view. The immutable split IDs and membership are in `samples.parquet`, `split_evidence.json`, and `leakage_components.json`.

- **test**: `20160619_FIRE_om-e-mobo-c`, `20180725_Cranston_hp-n-mobo-c`. HPWREN acquisition day: 2026-10-15.
- **train**: `20160718_FIRE_lp-n-iqeye`, `20170708_Whittier_syp-n-mobo-c`, `20180611_fallbrook_rm-w-mobo-c`, `20180614_Bridle_hp-n-mobo-c`, `20180614_Hope_wc-e-mobo-c`, `20180704_Benton_hp-n-mobo-c`, `20180720_Cinnamon_wc-e-mobo-c`, `20190529_94Fire_lp-s-mobo-c`. HPWREN acquisition day: 2026-09-15.
- **validation**: `20160604_FIRE_rm-n-mobo-c`, `20180706_FIRE_sm-n-mobo-c`. HPWREN acquisition day: 2026-08-15.

Maximum modality-specific subsets (use only as separately disclosed sensitivity experiments):

| Configuration | Train | Validation | Test | Total |
|---|---:|---:|---:|---:|
| Image-only frozen DINOv2-Large + head | 965 | 421 | 282 | 1668 |
| Image-only DINOv2-Large + LoRA | 965 | 421 | 282 | 1668 |
| Image + causal temporal context | 894 | 397 | 270 | 1561 |
| Environmental-only GRU | 924 | 421 | 282 | 1627 |
| Image + environmental fusion | 924 | 421 | 282 | 1627 |
| Temporal image + environment + geography | 894 | 397 | 270 | 1561 |

The split is event/component-held-out, **not camera-held-out**: `hp-n-mobo-c` appears in all three partitions; other train/validation camera overlaps are recorded in the samples. Only two smoke-bearing view/components support each common held-out partition, so event-level uncertainty is substantial. No test sample was used for smoke optimization, threshold selection or checkpoint selection. The 2016–2019 FIgLib versus 2026 HPWREN source/year difference remains a shortcut/confounding risk despite matched pre-smoke absences and grouped days. Historical event and camera uncertainty is retained rather than inventing identities.

## Reproducible artifacts and execution

Local model-ready artifact: `data/processed/multimodal/v1`; durable evidence: `data/interim/multimodal/v1`.

Delta model-ready artifact: `/work/hdd/bidb/mmiovski/firesight/processed/multimodal/v1`; evidence: `/projects/bidb/mmiovski/firesight/manifests/multimodal/v1`. Existing native image paths are indexed rather than duplicating the image corpus.

The artifact contains the image/label index, temporal indices/ages/masks, `[1668,24,8]` weather array and mask, `[1668,27]` geographic array and mask, labels, train-only normalization, feature schema, grouped splits, per-ablation/common subsets, missingness subsets, and per-view onset intervals. `checksums.json` binds 17 dataset files; its SHA-256 is `86f67f62646791e248cdf1495d0e6b62a2d8b691e49b86c9b685419e9b8b7abd`. Source evidence binds both human rounds, original assignments, AI-only B evidence, frozen source manifests, input hashes, and software. The full/unlabelled catalogs remain indexed with eligibility and provenance.

Local reproduction:

```bash
.venv/bin/python scripts/build_multimodal.py --config configs/multimodal.yaml
.venv/bin/python scripts/validate_multimodal.py --root data/processed/multimodal/v1 --metadata data/interim/multimodal/v1 --image-package /Users/mmiovski/Downloads/FireSight_Reviewer_A
```

Delta reproduction uses `configs/multimodal_delta.yaml` and `--prepared-samples /projects/bidb/mmiovski/firesight/manifests/multimodal/v1`, with new output/metadata directories. Conflicting existing outputs are refused. `scripts/validate_multimodal.py --reproduce-config ... --work <new-directory>` was actually executed under the bounded allocation. It independently rebuilt features from the acquired weather/raster sources: all temporal, label, weather, mask and sample/split arrays matched exactly; geographic floats matched at rtol 1e−5 / atol 1e−4 with exact masks. All **1,668 Delta native image hashes** matched. The model loader's 18 local probes cover six modes × three partitions.

## DINOv2-Large infrastructure and real GPU result

The official [DINOv2 implementation and weights](https://github.com/facebookresearch/dinov2) are pinned to source commit `7764ea0f912e53c92e82eb78a2a1631e92725fc8`. The 1,217,586,395-byte ViT-L/14 checkpoint has SHA-256 `d5383ea8f4877b2472eb973e0fd72d557c7da5d3611bd527ceeb1d7162cbf428`. Source and weights transferred through Globus task `4bdac0ad-dfe4-11f1-a1f9-0affc602d875` (SUCCEEDED, three files / 1,220,589,120 bytes) and passed independent Delta hashes. Vendor source is verified against the pinned ZIP; weight loading is strict and offline during compute.

The baseline freezes the 304,368,640-parameter encoder and trains a classification head. LoRA trains rank-eight, alpha-16 qkv adapters in all 24 blocks plus its head. The remaining configurations add causal image GRU, mask-aware weather GRU and geographic features as appropriate, with frozen image backbone. Environmental-only mode does not read images. Image input uses 224×224 aspect-preserving letterboxing, ImageNet normalization and a fixed top-2.5% banner mask on model input only; original pixels are untouched. Resizing may lose small smoke plumes and masking does not prove complete removal of publisher overlays; higher-resolution sensitivity remains future work.

Six runtime configs in `configs/ablations/task9/` explicitly use **batch size two** (the construction config's nominal batch eight is overridden). AdamW, train-only class weights, finite-gradient checks, checkpoint binding/restoration, deterministic seed, validation AUROC early stopping, and sequential Slurm planning are implemented. Full training requires explicit future execution authorization. The isolated runtime at `/work/hdd/bidb/mmiovski/firesight/environments/training-task9` inherits Delta's `pytorch-conda/2.8` stack (PyTorch 2.8.0+cu128 / Python 3.11.13); the existing project environment and local Mac remain free of new Torch installations.

**Slurm job 23949856**, account `bidb-delta-gpu`, one NVIDIA A40, eight CPUs / 48 GiB reservation, completed exit 0 in **7m56s**, including tests/reproduction. Reported batch MaxRSS was 11,532,448 KiB. The six fresh smoke processes took 147.4 seconds total. Each performed two warm-up and five measured forward/backward updates (ten measured samples), finite losses/gradients and exact trainable-state checkpoint restoration. LoRA updates were specifically confirmed. These are execution checks, not trained-model performance results; the four-image validation probes do not estimate accuracy or AUROC.

| Mode | Measured samples/s | Peak allocated GPU GiB | Trainable parameters | 20-epoch planning point, GPU h | Suggested reserved minutes |
|---|---:|---:|---:|---:|---:|
| `image` | 98.45 | 1.175 | 133,506 | 0.142 | 30 |
| `image_lora` | 42.02 | 2.062 | 919,938 | 0.219 | 40 |
| `temporal` | 52.64 | 1.223 | 460,930 | 0.187 | 34 |
| `environment` | 495.45 | 0.025 | 24,450 | 0.054 | 30 |
| `image_environment` | 94.87 | 1.176 | 157,570 | 0.127 | 30 |
| `full` | 51.71 | 1.223 | 490,914 | 0.189 | 34 |

The measured peak is PyTorch allocated memory, not total process/device footprint. These are warm-cache, batch-two, 224-pixel measurements on A40, not full-epoch throughput or predictions for other batch sizes/GPU types. Startup-separated estimates total **0.92 GPU-hours** for one seed and up to 20 epochs per mode; conservative individual reservations total **3.3 GPU-hours**, excluding queue time. Three seeds would approximately triple that allowance. No early-stopping savings are assumed. Validation steady-state throughput was not measured: the estimate assumes the training rate and adds the entire cold validation-probe overhead once per epoch plus 60 seconds per run, with 1.5–3× planning allowances and a 30-minute minimum reservation. This is a planning assumption, not a guarantee.

The original GPU summary's naive 20.51-hour projection multiplied cold worker startup across every validation frame; it is preserved as raw evidence but **superseded for scheduling** by `execution/job-23949856/resource_estimates.json` and the tested startup-separated estimator. Future smoke orchestration uses the corrected estimator. Rendered full-training plans remain unsubmitted; their generic four-hour ceiling is deliberately conservative and can be reduced using these measurements. No smoke checkpoint may be treated as a trained benchmark or reused to initialize a fresh comparative run.

## Validation, storage and remaining limits

- Local full suite: **482 passed, one skipped**, 40 warnings. Skip is Torch-only training checks because Torch is intentionally absent on the Mac. Warnings are Rasterio matrix-operator deprecations.
- Delta project-environment full suite: **473 passed, five skipped**, 40 warnings; Torch suite is skipped in that environment and four optional Node/browser tests are unavailable there. Delta's separate training runtime: **10 passed** (all seven model/LoRA/checkpoint tests plus three loader tests). Added resource-estimation regressions: **five passed** locally and on Delta. The final estimator/orchestrator change did not modify the GPU-tested model/loader/training implementations; old job scripts and output are preserved.
- End-to-end checks passed: label/hash identity, global duplicate/event/component independence, no shared weather atoms across partitions, causal temporal order, UTC context, camera/grid containment, geographic support, NaN/mask consistency, train-only scaling, held/uncertain eligibility, and both classes in common partitions. No full training/test-performance estimate was produced.

Measured Delta storage after construction/execution publication (logical / allocated bytes; directory entries included):

| Artifact | Logical bytes | Allocated bytes |
|---|---:|---:|
| Model-ready dataset | 2,871,459 | 2,916,352 |
| Durable metadata, evidence and receipts | 31,684,462 | 31,760,384 |
| Pinned model/source | 1,224,926,675 | 1,225,523,200 |
| Six smoke checkpoints/logs | 8,890,972 | 8,929,280 |
| Separate NVMe reproduction/test outputs | 17,886,969 | 17,965,056 |

Deployment bundles and source backups are additionally retained as execution evidence, not duplicated raw datasets. Final artifacts and provenance must be exported and verified outside temporary Delta storage before any separately authorized teardown. No remote data was deleted. No Task 9 compute job remains queued/running and no recurring monitor was created.

**Metrics:** image-level classification on the disclosed single-human held-out labels is implemented and usable. Certified false alarms per camera-hour remain unavailable: independently certified fire-free/visibility/clock exposure is zero, and minute-sampled absence frames are not continuous exposure. Strict independently certified onset-delay measurement is unavailable. Twelve single-human per-view onset intervals support an explicitly provisional, interval-censored delay interface; it refuses timing holds and defaults to independent assurance, never substitutes ignition time or a point onset. No model delay has been calculated from a smoke-test checkpoint.

**Ready for the next execution milestone:** the model-ready common cohort and six ablation configurations are constructed and validated. Remaining scientific limits are the single-human label standard, small held-out event/view counts, unresolved physical identities and historical coordinates, source/year confounding, missing weather values, camera overlap and lack of certified continuous negatives. These are recorded eligibility/interpretation limits, not a request for additional manual labeling or a block on the authorized initial retrospective experiments. Full ablation training remains the next separately authorized execution milestone.


## Superseding Task 9 correction — full-corpus automatic labels

The v1 human-only interpretation above is superseded by [the completed automatic-labeling and expanded-alignment audit](automatic_labeling.md). The binary supervised labeler now supplies a prediction and uncertainty record for all 41,669 decoded FIgLib images, with human labels authoritative and model targets restricted to eligible training observations. A new immutable `multimodal/v3_auto` dataset and exactly four approved experiment configurations replace the earlier six-mode default. The v1 artifacts and original report snapshot remain preserved; no full experiments have been launched.
