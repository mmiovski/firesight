# Task 9 — Revised allocation and four-experiment preparation

Completed 2026-11-14. **Preparation complete; actual model training has NOT started.** The active protocol is `task9-two-split-soft-supervision-v4`, dataset `v4_two_split`. There is one training set and one combined test set, with no validation phase. **Post-review correction: inherited Stage 2 LoRA is frozen in Stage 3; inherited LoRA and temporal representations are frozen in Stage 4.** The frozen-stage policy is `frozen_staged_v1`; the approved dataset is unchanged. The earlier human-only and selective-label reports describe preserved historical stages, not the active allocation.

## Exact allocation

| Active cohort / reference provenance | Observations | No-smoke | Smoke |
|---|---:|---:|---:|
| Training: human | 762 | 580 | 182 |
| Training: uncertain teacher predictions | 15,183 | 14,382 | 801 |
| **Training total** | **15,945** | **14,962** | **983** |
| Combined test: human | 667 | 528 | 139 |
| Combined test: high-confidence pseudo references | 7,261 | 6,478 | 783 |
| **Combined test total** | **7,928** | **7,006** | **922** |

Training contains 15,588 FIgLib images (405 human, 15,183 model-generated) and 357 human HPWREN observations. Test contains 7,562 FIgLib images (301 human, 7,261 pseudo) and 366 human HPWREN observations. The human test subset is exactly the requested 397 former validation plus 270 former test observations. All test references remain provenance-tagged. The 505 follow-up reviews remain revisions of the original 1,668 human records, not additional observations or independent reviewers.

The requested training pool is 23,742 uncertain FIgLib images plus 965 eligible human training observations, or 24,707 proposals. Test has deterministic priority. Reconciliation excludes:

| Training exclusion | Uncertain predictions | Human | Total |
|---|---:|---:|---:|
| Reserved test event/duplicate component | 8,243 | 203 | 8,446 |
| Reserved overlapping test weather context component | 252 | 0 | 252 |
| Duplicate within remaining training pool | 64 | 0 | 64 |
| **Total** | **8,559** | **203** | **8,762** |

Thus 24,707 − 8,762 = 15,945 training observations. **Zero were excluded for low confidence.** Including every requested uncertain frame would violate the requested event/duplicate separation. No requested test observation is lost to deduplication; all 7,928 survive. Canonical identity prefers a human reference, then lexical image key. Every decision and duplicate pointer is in `allocation_decisions.parquet`; every source row remains indexed. Another 9,781 parent observations are outside the explicitly requested pools (`not_requested`), not silently promoted or discarded. The parent index still has 42,416 observations: all 41,669 decoded FIgLib images plus 747 human HPWREN images. The known zero-byte member remains separately accounted and ineligible; acquisition sources are unchanged.

## Uncertainty-aware binary supervision

Human labels are authoritative hard targets with weight 1. For every retained uncertain model observation, target q is its existing calibrated teacher smoke probability, stored at float32 precision; its original probability, binary prediction, uncertainty/support flags and label provenance remain unchanged. There is no third class and no new teacher inference or calibration.

For model records, fixed weight is:

`w = max(0.01, 0.25 × (0.25 + 0.75 × abs(2q − 1)) × support_factor × isolated_flip_factor × scientific_hold_factor)`

Each factor is 0.5 when its corresponding source flag is adverse, otherwise 1. Loss is the fixed minibatch mean of `w × BCEWithLogits(smoke_logit − no_smoke_logit, q)`. It does not divide by the sum of weights, which would cancel weak-label attenuation in a model-only minibatch. This is soft-target distillation, not an assertion that uncertain predictions are ground truth. Binary probabilities are supported directly by the [PyTorch BCE loss](https://docs.pytorch.org/docs/2.8/generated/torch.nn.BCEWithLogitsLoss.html).

Actual model weights range 0.015719–0.212496 (median 0.156928); all are positive. Human weights are 1. Total training weight is 2,927.93164, with weighted soft positive mass 628.62543 (21.47%). The hard class counts above describe preserved binary predictions; they are not the soft loss's target mass. No class reweighting or confidence threshold was selected using this test set.

The explicit all-uncertain training policy admits 655 scientifically held model records as weak training only: 636 publisher-questionable records, 17 Bernardo literal-alias cases, and two WitchCreek paired-reference cases. Their original eligibility is retained under `source_*`; scientific-hold/quarantine fields remain unchanged, accompanied by an explicit `weak_scientific_hold_override` and the extra half-weight. They are not newly adjudicated, definitive evaluation labels, or independent captures. Original quarantined data and evidence remain intact.

## Event, duplicate and feature independence

Conservative allocation components merge the original leakage components across the entire parent universe, plus encoded-file hashes, decoded-pixel hashes, camera/capture identities, and known physical-event associations. Unrequested rows can bridge components. All requested test components are reserved before training selection; components sharing exact test weather grid/hour atoms are also reserved.

Training has **184 components** and test **117**, with no overlap. Encoded/pixel identities, actual temporal image inputs, known event IDs, and weather atoms are also disjoint. There are 252 training and 165 test FIgLib sequences. These are conservative leakage groups and sequence directories, **not independently established wildfire counts**: no training row has a resolved `physical_event_id`; only 60 test rows have one shared physical-event ID. Unresolved identities remain source evidence, not inferred events. Both cohorts span 86 camera IDs, with 42 shared cameras, so this is not a camera-held-out experiment.

Normalizers are refit from unique training weather grid/hour atoms and training site/year feature records only. Test values do not fit scalers. Static terrain/site features may legitimately recur across events; that reuse is not described as camera independence.

## Aligned features and identical ablation cohorts

Raw weather/geographic tensors and masks are preserved exactly from v3. Weather is 24 ordered hourly UTC endpoints ending at the image's floored hour, never a later hour: temperature, dewpoint, wind u/v, surface pressure, precipitation, solar radiation and shallow soil water. Units and accumulated-field semantics remain in `feature_schema.json`. Exact grid keys, UTC endpoints and source hashes pass validation. ERA5-Land is retrospective context; operational latency is unchanged.

Geography has 27 terrain/land-cover summaries from the existing USGS 3DEP and historical Annual NLCD selection. Source site coordinates, year mappings and source-resolution/datum provenance are retained. No new coordinates, terrain values, interpolation of missing cells, or land-cover acquisitions were introduced. Zero locations are verified historical deployments; current-site proxies retain that uncertainty.

Causal visual context targets −180, −120, −60 and 0 seconds, same sequence/camera and leakage owner, nearest within 30 seconds and never in the future. Missing slots are masked. A decoded anchor always remains available; timing holds suppress history rather than inventing valid timing. Source onset-file split tags are historical metadata, not an active third partition.

| Feature coverage | Training | Combined test |
|---|---:|---:|
| Four actual temporal frames | 14,915 | 7,150 |
| Anchor only | 193 | 280 |
| Any weather values | 14,238 | 7,160 |
| All 192 weather values valid | 6,552 | 3,800 |
| All 27 geographic values valid | 14,238 | 7,330 |
| Unresolved camera locations | 1,707 | 598 |
| Unresolved timing hold | 0 | 170 |

Intermediate temporal counts remain explicitly masked. Geographic coverage can exceed weather coverage when timing is held. Missing values are NaN in artifacts and become zero **only after training-fitted normalization**, accompanied by masks. This is an unavailable-feature sentinel, not a fabricated measurement. All four ablations use exactly **15,945 train / 7,928 test**, including incomplete-modality observations. Full-cohort results therefore measure robustness with missingness; complete-modality counts above must not be implied for every sample.

## Corrected frozen four-stage execution plan — unsubmitted

The independent review correction changes training policy, not allocation. All configurations remain under `configs/ablations/two_split/`; `configs/two_split.yaml` now specifies `strict_copy_then_freeze` and `frozen_staged_v1`. The approved `v4_two_split` data, row order, labels, soft targets, weights, masks, normalization and partitions are unchanged.

| Stage | Initialization and trainable components | Frozen representations | Train/test eligibility | Future wall reservation |
|---|---|---|---|---:|
| 1 image | Official DINOv2-Large; train classification head only | Official vision backbone | 15,945 / 7,928 | 2h |
| 2 image_lora | Official initialization; train rank-8/alpha-16 qkv LoRA in all 24 blocks and classification head | Original base weights | 15,945 / 7,928 | 7h |
| 3 temporal_lora | Load Stage 2 final LoRA; train temporal GRU and new head | Entire adapted vision backbone, including LoRA | 15,945 / 7,928 | 2h 30m |
| 4 full_lora_gate | Load Stage 3 final LoRA and temporal GRU; train weather/geographic encoders, concatenate-then-gate fusion and new head | Entire adapted vision backbone and temporal GRU | 15,945 / 7,928 | 1h 15m |

Trainable parameter counts for the pinned DINOv2-Large architecture are respectively **133,506; 919,938; 460,930; 97,410**. The Stage 3 temporal encoder has 443,904 parameters; Stage 4 excludes them from optimization. These counts follow the implemented layer dimensions and prior actual Stage 1/2 model inspection; no real backbone was instantiated during this correction.

Every stage retains fixed 20 epochs, batch 2, four loader workers, seed 20261113, AdamW new-component/head LR 3e-4 and Stage 2 LoRA LR 1e-4, weight decay 0.01, clip 1, dropout 0.1, final-epoch checkpoint and threshold 0.5. No validation phase, early stopping, threshold fitting or best-checkpoint selection. Frozen base weights always stay frozen. LoRA receives only its Stage 2 training exposure; the temporal encoder receives only Stage 3 training exposure. Stage 4 adds no adaptation to either inherited representation. Stage 1/2 designs and all dataset cohorts are preserved.

The fixed runner explicitly configures `requires_grad` membership before constructing the optimizer. Approved downstream constructors also freeze inherited modules by default. Frozen modules remain in evaluation mode after every `model.train()` call, run without gradients, and use deterministic FP32 feature computation. Optimizers cannot contain frozen parameters. Inherited adapter/temporal tensors are compared bitwise against their parent-loaded state after resume and every epoch; a change fails before checkpoint publication.

Checkpoint transfer requires the exact parent mode, dataset and official model-source identities, complete fixed schedule, current stage policy, matching LoRA shape/rank, and exact representation membership. Stage 4 also requires the predecessor's freezing proof. Heads and optimizers are new. Final checkpoints retain the frozen LoRA/temporal tensors needed for downstream transfer and standalone inference; legacy jointly adapted or smoke checkpoints are rejected. Future outputs use a new `experiments/two_split_frozen_v1/` root, preserving the old unsubmitted plan as audit history.

### Frozen representation caches

Future authorized execution caches Stage 1 official vision features, Stage 3 adapted vision features, and Stage 4 frozen temporal states. Stage 4 reuses Stage 3's adapted vision cache without reopening native images. Train and test caches are separate, and test caches are built only in final inference after every training stage finishes. Stage 2 cannot use feature caching because LoRA is trainable.

Each immutable cache binds dataset checksum (including preprocessing, temporal membership and masks), official source identity, exact inherited representation tensor digest, partition, row-index digest and FP32 computation. Classification heads are excluded from feature identity. Files have SHA-256 checksums, exact row membership, dtype/dimension/finite-value checks, and explicit metadata. Incomplete or corrupt caches fail closed; conflicting files are never overwritten. Caches preserve missing temporal slots and do not alter image or label artifacts.

There are **16,636 training / 8,778 test unique temporal input images**. Across both partitions the official Stage 1 cache has 23,873 rows; the shared adapted-vision cache has 25,414 rows; the Stage 4 temporal cache has 23,873 rows. Estimated payload is **214,102,528 bytes** plus **585,280 row-index bytes** and small metadata (about 205 MiB total). These are future auxiliary caches outside the approved dataset, not newly generated corpus features during preparation.

### Revised resource estimates

The revised point estimate is **4.07 GPU-hours**. Training-job reservations total **12.75 GPU-hours**, with a separate **2-hour final evaluation reservation**, or **14.75 GPU-hours** in total. Every future job requests one A40/A100 GPU, eight CPUs and 48 GB RAM under `bidb-delta-gpu`; no job has been submitted for these experiments.

Stage 2 retains the measured historical A100 rate of 43.52 samples/s. Frozen vision uses the historical Stage 1 rate of 92.25 samples/s with 25% additional compute allowance for adapted vision. Cached head/temporal/full training rates of 1,000/500/500 rows/s, 50 ms native read/hash/decode per unique cache image, and 500 rows/s frozen temporal-cache construction are **unmeasured planning assumptions**, not new throughput measurements. Per-stage setup is 600 seconds, with 1.5–3× planning allowances and rounded reservations. The budget includes one final test pass and an additional conservative evaluation reservation; queue time is excluded. A40 performance, small-batch overhead and storage speed remain uncertain. No new real-model benchmark or optimizer step was run.

The future plan remains Stage 1 → Stage 2 → Stage 3 → Stage 4 → one final evaluation job for all four fixed checkpoints. Training never constructs a test loader; final evaluation never selects or tunes a checkpoint. `scripts/run_ablations.py` renders plans by default. Explicit future execution authorization remains mandatory. The original 29.5-hour jointly adapted plan is superseded, retained in the previous preparation evidence, and must not be submitted.

## Evaluation interpretation and scientific limitations

Prepared reports include fixed-threshold accuracy, precision, recall, F1, AUROC and confusion matrices for the combined test, human-only and pseudo-only strata; fixed ten-bin ECE and Brier diagnostics; leakage-component summaries and observed-frame physical-event summaries where IDs exist. Undefined single-class metrics remain unavailable. Event summaries do not manufacture incident detection or independent onset truth. Certified false alarms per camera-hour and independent onset delay remain unavailable: image-level absence does not establish fire-free hours.

**7,261/7,928 test observations (91.6%) have model-generated references.** Combined/pseudo scores measure teacher-reference agreement, not independent ground-truth accuracy or true-label calibration. Human-subset metrics are the primary human-reference interpretation, still based on one reviewer. Reviewer B remains AI-assisted evidence, not independent verification. The majority-no-smoke combined reference accuracy is already 88.37%; accuracy alone is misleading.

The old labeling teacher was trained on 203 human images within components now reserved to the student test; those images are excluded from student training. This and the teacher's use of old validation labels for policy selection mean pseudo references are not independently generated test truth. The original test audit also informed the historical confidence policy. Merging old validation into this test does not erase prior development exposure. No new tuning uses the combined test, but it is an exploratory reference benchmark, not an untouched confirmatory benchmark.

Other risks remain: the teacher's historical held-out smoke recall at 0.5 was only 0.247; soft-label distillation can reproduce its missed distant smoke. There are publisher box annotations in 41 train and 100 test images; the banner mask does not guarantee removal of boxes or other shortcuts. Historical camera locations, current-site proxies, weather scale, timing holds and the weak scientific-quarantine training override limit claims. Uncertain samples remain lower-weight evidence rather than certified observations.

## Executed validation and preserved state

- Local full suite: **510 passed, three skipped**, 40 existing warnings. Torch-dependent modules are skipped in the minimal Mac environment; no ML runtime was added locally.
- Delta full project suite: **506 passed, seven skipped**, 40 existing warnings; isolated PyTorch CPU fixture suite: **24 passed**. Fixtures test two-logit soft loss/gradients, nonzero weak weights, authoritative human labels, leakage/deduplication, causal/masked context, exact representation transfer, bad/mismatched checkpoints, no-validation policy and preparation authorization guard. No optimizer runs on actual model weights.
- Completed validation-only Slurm job **23976513**: 9m29s elapsed, eight allocated CPUs, max RSS 15,938,340 KiB. GPU visibility was disabled, using the earlier explicit CPU-preparation authorization. It verified all 17 artifact hashes, all 42,416 parent-row identities/probabilities/labels, **25,414 actual anchor/context image SHA-256 hashes**, and 24 native image/feature-loader probes across the four modes and both partitions. UTC/spatial matching, masks, group/context independence and common-cohort checks passed. Native decoding previously covered the complete corpus; this pass rehashed every actual input and decoded representative loader probes.
- The first validation-only attempt (23976108) stopped at a legacy filesystem fixture: GPFS reported 512 allocated bytes for a 619-byte logical file. The test now compares actual filesystem block counts rather than assuming allocation ≥ logical size. Production acquisition logic and data were not changed; failed logs and source backup remain preserved.
- Before/after SHA-256 snapshots agree for **all 17 existing real model-weight files**, also matching the failed attempt's starting snapshot. Source predictions, probabilities, human revisions, original data, acquisition ledgers and old datasets remain unchanged. No four-experiment training jobs, actual DINO inference, new model checkpoints, or monitoring jobs were started. No jobs remained in the user's queue at final validation inspection.

The new Delta HDD dataset is **69,139,232 logical bytes / 69,177,344 allocated bytes** (18 files). The projects metadata directory was 7,459,848 logical / 7,516,160 allocated bytes before final audit/plan publication; the final measured total is recorded in `preparation_complete.json`. No image corpus was recopied. Logs, immutable parent/source bindings, exclusions, all-row decisions and tests are retained locally and on Delta. Dataset/manifests/caches remain ignored by Git; source/config/tests/this audit remain uncommitted for review.

## Deliverables and readiness

- Local model-ready root: `data/processed/multimodal/v4_two_split/`; Delta root: `/work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split/`.
- Manifests: `data/interim/multimodal/v4_two_split/{training_manifest,combined_test_manifest,allocation_decisions}.parquet`, `groups.json`, `requested_pool_reconciliation.json`, `diagnostics.json` and execution evidence.
- Durable Delta metadata: `/projects/bidb/mmiovski/firesight/manifests/multimodal/v4_two_split/`.
- Plan: `scripts/run_ablations.py`; future-only runner: `scripts/train_fixed_ablation.py`; inference/evaluation: `scripts/predict_final_checkpoint.py` and `scripts/evaluate_combined_test.py`. All rendered jobs have `submitted: false` in `execution_plan/plan.json`.

The four experiments are technically prepared on the same validated cohorts. The disclosed reference-label and historical-event limitations remain scientific qualifications, not hidden changes to data. Frozen inheritance removes the earlier cumulative LoRA/temporal-adaptation confound. **Stop point reached: no actual training, trained-weight changes, commits or pushes.**

## Post-review frozen-stage verification

The correction passed **514 local tests (three skipped)** and **510 Delta project tests (seven skipped)**, with the same 40 existing warnings. The isolated Delta PyTorch CPU suite passed **43 tests**, covering all four gradient/optimizer contracts, bitwise frozen-weight preservation after a synthetic optimizer step, train/eval mode, final-checkpoint dependencies and copied keys, legacy/missing/incompatible predecessor rejection, cache-vs-direct logits, cache gradient detachment, wrong-partition/row/checksum/parameter rejection, and spawned cache-only loading. A small fixture proves Stage 4 reuses the exact Stage 3 vision cache after the fixture image has been removed; no corpus image is deleted.

Validation-only job 23979674 completed the full project suite and approved-dataset checksum checks, then exposed a synthetic test-fixture error: independently randomized toy bases did not mimic the loader's identical official initialization. The fixture now pins that toy base; the cache contract was not weakened. Recovery job **23979922 completed successfully**, with all 43 targeted tests passing in 7.59 seconds. The original failed logs and fixture source are preserved. A final recheck after making downstream constructors frozen by default, job **23980088**, passed all **43 tests in 10.09 seconds**. All validation jobs had GPU visibility disabled and ran only CPU fixtures under the previously authorized bounded preparation allocation. No real DINO model was loaded or optimized.

Before/after SHA-256 snapshots agree for **all 17 existing model-weight files**, across all three validation attempts. The approved dataset checksum manifest remains **`80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202`**, with every one of its 17 artifact files verified unchanged locally and on Delta. Training remains 15,945 observations; the sole combined test remains 7,928. No allocation, probability, human annotation, provenance, mask or feature tensor was changed.

Current code/test hashes, logs, resource estimates and unsubmitted execution plans are in `/projects/bidb/mmiovski/firesight/manifests/multimodal/v4_frozen_revision/` and local `.cache/task9_frozen_revision/`. Original allocation validation/completion receipts remain untouched. No actual training, corpus feature-cache construction, GPU benchmark, trained-weight change, commit, push or monitoring automation occurred. The future `experiments/two_split_frozen_v1/` output root must remain absent until execution is authorized.
