# Task 9 correction — Full-corpus binary automatic labeling and expanded alignment

**Current allocation:** [v4 two-partition preparation](dataset_allocation.md) supersedes the v3 selective training and human-only evaluation allocation described below. All teacher predictions, probabilities, labels and historical measurements in this report are preserved. The new combined pseudo/human test is explicitly a provenance-stratified reference benchmark.

Completed 2026-11-14. **The supervised binary labeler was trained, every decoded FIgLib image received a prediction, and the expanded model-ready datasets passed validation.** This supersedes the earlier interpretation that restricted supervised datasets to human-reviewed frames. Human-only v1 artifacts and their audit history remain intact. No four-experiment full training run was launched; all changes remain uncommitted.

## Scope and exact reconciliation

The 505 follow-up reviews revise the existing 1,668 human observations; they are not 505 new independent images or reviewers. There are 418 human smoke labels and 1,250 human absence labels: 921 FIgLib frames plus 747 HPWREN candidate-negative frames. Reviewer A remains authoritative. Reviewer B is retained as AI-assisted evidence and was not a training target or independent human vote.

There are **41,669 decoded FIgLib prediction records**, plus the separately accounted known zero-byte, undecodable member (see `undecodable_members.parquet`). It has no probability or binary prediction and is never silently labeled no-smoke. All decoded images have a finite smoke probability and binary smoke/no-smoke prediction; uncertain is **not** a learned output class.

| Count | Images |
|---|---:|
| all decoded binary records | 41,669 |
| human annotations total | 1,668 |
| human authoritative figlib | 921 |
| human figlib training eligible | 608 |
| human followup revisions | 505 |
| model generated figlib | 40,748 |
| model generated reliable but not training eligible | 9,745 |
| model generated training eligible | 7,261 |
| model generated uncertain | 23,742 |
| threshold high confidence model generated | 18,142 |
| undecodable members | 1 |

For model-generated FIgLib targets, training-eligible + uncertain + reliable-but-not-training-eligible partition all 40,748 observations without human labels. Threshold-high-confidence is a separate overlapping diagnostic: a high class score can still be outside feature support, a temporal outlier, scientifically excluded, reserved for evaluation, or a redundant training duplicate. Human labels remain authoritative even when their model prediction is wrong or uncertain. All uncertainty, original scientific eligibility and rejection reasons remain visible.

The source corpus contains 41,110 distinct decoded pixel arrays, not 41,669 independent captures. Exact decoded-pixel duplicates are suppressed only in training indexes, preferring human-labeled observations; every original inference record is preserved. The expanded builder suppressed 30 otherwise selected redundant training rows. Prediction-disagreement pixel groups: 0.

## Actual labeler and split discipline

The teacher uses the pinned official DINOv2-Large ViT-L/14 encoder and the existing 224-pixel, aspect-preserving image policy. The official [DINOv2 linear-evaluation implementation](https://github.com/facebookresearch/dinov2/blob/main/dinov2/eval/linear.py) provides the feature-readout approach; this project uses a regularized logistic head with **one smoke logit**, mathematically a strictly two-class classifier. There is no uncertain logit, uncertain loss target, offset-derived target or assumed post-reference smoke label.

All 42,416 inputs (41,669 FIgLib plus 747 human negative candidates) were loaded and independently checked against native image hashes inside the allocated GPU job. Fixed 1,024-dimensional features were saved in restartable, checksum-bound shards. The feature artifact is bound to the ordered inference plan, preprocessing and official model source/checkpoint. GPU: NVIDIA A100-SXM4-40GB; measured extraction time for the successful attempt: 1689.7 seconds. No corpus images or model weights were downloaded again.

The binary head fits only the 965 binary human-labeled training observations. Uncertain human annotations are excluded from the binary loss; after the completed follow-up, none remain in this selected human set. The original grouped validation (421 observations) and test (282) identities remain frozen. Existing global duplicate, event-risk, camera/time and leakage components are retained; complete linked sequences are reserved, not just individually labeled frames. Expanded training also blocks components overlapping held-out acquisition days or weather contexts.

L2 regularization was selected from 0.0001, 0.001, 0.01 and 0.1 using validation AUROC, with Brier score as tie-breaker. Selected L2: 0.01. A monotone affine Platt calibrator was fitted on **leave-one-training-component-out** logits. Validation selects numerical confidence thresholds; test labels do not fit coefficients or calibration. The development-policy revision informed by the initial test audit is disclosed below. Regression coverage explicitly flips test labels and checks that coefficients, calibration and thresholds do not change. The [calibration literature](https://proceedings.mlr.press/v70/guo17a.html) motivates evaluating probabilities rather than treating raw network scores as reliable; actual Brier/ECE results below determine what happened here.

The held-out components are conservative leakage guards, not verified independent fire counts. There are only two FIgLib smoke-bearing views/components and one negative acquisition-day component in each held-out partition. Event-group metrics and camera metrics are preserved in `performance.json`. Only Whittier has a verified physical-event identity in this reviewed subset; unresolved identities are not invented.

## Measured human-held-out performance

These are the **automatic labeler's** measurements, not results of the four full experiments. Precision and recall use smoke as the positive class at binary probability 0.5. ECE uses ten fixed probability bins and is descriptive on this small, correlated sample.

| Split / probabilities | N | Precision | Recall | F1 | AUROC | Brier | ECE |
|---|---:|---:|---:|---:|---:|---:|---:|
| validation / uncalibrated | 421 | 0.589 | 0.955 | 0.728 | 0.988 | 0.158 | 0.356 |
| validation / calibrated | 421 | 0.984 | 0.909 | 0.945 | 0.988 | 0.048 | 0.135 |
| test / uncalibrated | 282 | 0.971 | 0.452 | 0.617 | 0.869 | 0.188 | 0.266 |
| test / calibrated | 282 | 1.000 | 0.247 | 0.396 | 0.869 | 0.142 | 0.129 |

`performance.json` also contains FIgLib-only performance (separating the HPWREN source), confusion matrices, reliability bins, per-component and per-camera errors, and the regularization search. `human_model_disagreements.parquet` preserves 162 disagreements without changing the human targets. The quality audit includes 500 component-bootstrap resamples to expose instability with only three test components; those intervals are not a population-wide performance guarantee.

### Confidence and uncertainty policy

The first policy allowed 0.5 cuts and called every binary output threshold-high-confidence. Its held-out no-smoke precision was only 0.792, exposing inadequate protection against false absences. That policy and its structural v2 dataset are preserved as diagnostic evidence and are superseded for training. The final policy sets conservative minimum class-confidence floors of 0.90 for no-smoke and 0.80 for smoke. Above those floors, choose the validation cut with greatest recall/coverage satisfying observed precision ≥0.95, at least 20 selected examples, at least two components, and a frame-level Wilson lower-bound heuristic ≥0.8. If a class has no supported cut, no model targets for that class are confidence-eligible; binary predictions still exist. The Wilson calculation is not an event-independent 95% confidence interval because adjacent frames are correlated.

| Class | Class-confidence cut | Val selected | Val precision | Val recall | Test selected | Test precision | Test recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| no-smoke | 0.90000 | 187 | 1.000 | 0.527 | 122 | 0.967 | 0.565 |
| smoke | 0.80000 | 30 | 1.000 | 0.455 | 7 | 1.000 | 0.096 |

Full precision/recall curves and selected thresholds are preserved. The numerical threshold search uses validation labels only, and fitting/calibration never uses test labels. However, the initial test audit motivated this more conservative policy. These reported results are therefore exploratory event-held-out development measurements, not an untouched confirmatory final-test claim. Additional quality gates require similarity within the empirical training-feature support and reject isolated binary flips surrounded by agreeing predictions at adjacent ≤90-second steps. The support cut is the fifth percentile of leave-training-component-out nearest cosine similarity (0.56538). These checks reduce selection risk; they do not prove unseen-domain correctness.

The temporal rule is an offline quality filter only: it never forces monotonic smoke progression, changes a human label, supplies a new onset truth, or puts future images into a model's temporal input. 242 FIgLib predictions were flagged as isolated flips. The post-threshold/support/temporal-filter precision and recall are separately recorded in `quality_analysis.json`; they must not be inferred from the threshold-only table.

The four selected false-absence test frames all belong to `20160619_FIRE_om-e-mobo-c` (Otay Mountain East), which had zero smoke recall at probability 0.5. An AI-assisted native-source contact-sheet check shows a bright distant-ridgeline scene with small pale plumes; loss of weak distant signal after resizing/global encoding is a plausible cause, not a proven explanation. Human targets were not changed, and this spot-check is not independent human certification.

Likely systematic risks include tiny early plumes at 224-pixel resolution, clouds/haze/lighting confusion, camera/view changes, old-versus-new source-year differences and prevalence shift. Camera/component disagreement concentrations quantify observed errors; these hypotheses are not new human adjudications. Calibration and feature support are conditional on the small human-reviewed distribution. Model-generated labels remain provisional training supervision, never benchmark truth.

## Full-corpus distribution and scientific exclusions

| UTC recording year | Prediction records | Binary smoke predictions | Uncertain model predictions | Training-eligible FIgLib |
|---|---:|---:|---:|---:|
| 2016 | 974 | 90 | 651 | 79 |
| 2017 | 3263 | 236 | 1900 | 155 |
| 2018 | 5279 | 494 | 2490 | 778 |
| 2019 | 7080 | 294 | 4021 | 456 |
| 2020 | 7290 | 393 | 4828 | 1236 |
| 2021 | 1016 | 24 | 742 | 107 |
| 2022 | 1809 | 134 | 1047 | 524 |
| 2023 | 2880 | 114 | 1668 | 422 |
| 2024 | 5648 | 533 | 3598 | 1431 |
| 2025 | 4024 | 454 | 2320 | 1522 |
| 2026 | 2406 | 227 | 1168 | 1159 |

These smoke counts are model predictions, not measured smoke prevalence. Overall smoke recall at probability 0.5 remains 0.247; the policy does not fix that recall or relabel undetected smoke as reliable absence. It abstains from low-confidence supervision while still emitting all binary predictions. The quality audit records per-reason exclusions and class balance. There are 115 FIgLib training leakage components, which must not be described as independently verified wildfires.

All original data and prior decisions are retained. ResortFire, WitchCreek and BernardoFire scientific quarantines remain excluded from supervised eligibility. Other publisher/scientific holds remain visible. The existing provisional scientific candidate scope is kept for expanded training; unresolved/non-target records outside that scope still receive full binary inference but are not silently promoted to training. Timing holds restrict temporal/environmental eligibility. No malformed annotation was reinterpreted to generate a target.

## Expanded multimodal artifacts and four approved experiments

Expanded Delta dataset: `/work/hdd/bidb/mmiovski/firesight/processed/multimodal/v3_auto`.
Metadata: `/projects/bidb/mmiovski/firesight/manifests/multimodal/v3_auto`.
Teacher features, parameters, original predictions and final `labels_selective_v2`: `/work/hdd/bidb/mmiovski/firesight/experiments/automatic_labeling/v1`.
The corresponding label manifests, metadata and model-ready arrays are also staged under local ignored `data/interim/automatic_labeling/v1`, `data/interim/multimodal/v3_auto` and `data/processed/multimodal/v3_auto`.

The primary final label manifest is `data/interim/automatic_labeling/v1/labels_selective_v2/figlib_labels.parquet`. `training_targets.parquet` contains only 8,226 eligible targets (including human HPWREN observations); `human_evaluation_targets.parquet` contains only the 667 common-cohort human evaluation targets. Their binding records the final dataset checksum. A binary prediction must never be used as a target without its eligibility index.

The image-level Parquet manifest includes original IDs, source URL/archive and image SHA-256, native member path, decoded-pixel hash, camera, sequence, capture/reference timestamps, event-risk component and physical-event ID where known; smoke probability, binary prediction, calibrated confidence, model version, authoritative target/provenance, human revision, uncertainty, feature support, temporal flags, training/evaluation eligibility and explicit reasons. `model_binding.json`, feature bindings and output checksums identify the exact fitted parameters, source weights and human split IDs.

The aligned artifact contains all 42416 input rows with image indexes, labels/provenance, causal four-frame temporal indexes/ages/masks, 24-hour UTC weather context and masks, 27 terrain/land-cover features and masks, grouped splits and per-configuration eligibility indexes. There are 9907 distinct weather atoms and 163 site/year geographic cases. No new weather/geospatial acquisition was performed. ERA5-Land is used retrospectively with UTC floor matching; current-site proxies, historical coordinate uncertainty and missingness remain explicit. Terrain uses metric derivatives and valid support, NLCD uses prior local event/reference year and native categorical fractions. Train-only scalers are separate for expanded and human-only cohorts.

The approved experiments now are exactly: frozen DINOv2-Large + head; image LoRA; temporal LoRA; temporal LoRA + weather/geography with concatenate-then-gate fusion. All LoRA modes freeze base weights and train rank-eight qkv adapters in all 24 blocks. The full model concatenates temporal, weather and geographic embeddings, computes a learned sigmoid gate from that concatenated vector, gates it elementwise, then classifies. The old six-mode v1 smoke configuration is preserved as history and is no longer the default experiment plan.

| Mode | Expanded common train (human / model) | Human-only common train | Same human validation | Same human test | Maximum modality-specific train |
|---|---:|---:|---:|---:|---:|
| `image` | 6911 (894 / 6017) | 894 | 397 | 270 | 8226 |
| `image_lora` | 6911 (894 / 6017) | 894 | 397 | 270 | 8226 |
| `temporal_lora` | 6911 (894 / 6017) | 894 | 397 | 270 | 7377 |
| `full_lora_gate` | 6911 (894 / 6017) | 894 | 397 | 270 | 6911 |

The expanded and human-only comparators use identical held-out image identities. Configs are in `configs/ablations/approved_four/`; `scripts/run_ablations.py` renders only these four and defaults to no submission. The final rebuild reuses the checksum-verified v2 aligned feature arrays after checking every source row, hash, split and capture timestamp; it recomputes eligibility, duplicate suppression and both training-only scalers. No source probability or human target changes. Source/year and camera overlap remain scientific limitations; this is event-component-held-out, not camera-held-out evaluation. Unknown historical coordinates do not become verified because a label is confident. The per-modality indexes preserve image-only opportunities when full environmental/geographic support is missing.

The original human-only teacher was evaluated as shown above. **No expanded-training ablation performance is claimed**: the four full experiments and their paired human-only runs remain unlaunched as requested. The dataset/index/config comparison is ready; predictive comparison must use those paired runs under separate full-experiment authorization.

## End-to-end validation and execution evidence

Labeling job 23964976 completed using `bidb-delta-gpu`. The earlier job 23963916 failed before extraction because of a CLI string/path mismatch; the source fix, original code and failed log are preserved. The corrected attempt reused the exact inference plan. No acquisitions, completion ledgers, images or v1 datasets were reset or overwritten.

Expanded construction/validation job 23971872 ran the remote suite, rebuilt features from the acquired sources, checked all manifest accounting and human-label identity, exact duplicate and event/day/weather leakage, causal temporal windows, masks and paired human-only evaluation. Metadata validation uses vectorized arrays to avoid repeated wide-row materialization. The 24 mode/cohort/partition loader combinations each exercise first/middle/last eligible observations (72 real loader probes).

All four corrected architectures also passed a bounded real-GPU execution/checkpoint smoke test (one warm-up plus two measured updates each). These checks are not full experiment training or scientific accuracy estimates:

| Mode | GPU | LoRA blocks | Trainable parameters | Short smoke samples/s | Peak allocated GiB | Checkpoint restore |
|---|---|---:|---:|---:|---:|---|
| `image` | NVIDIA A100-SXM4-40GB | 0 | 133,506 | 92.25 | 1.18 | True |
| `image_lora` | NVIDIA A100-SXM4-40GB | 24 | 919,938 | 43.52 | 2.06 | True |
| `temporal_lora` | NVIDIA A100-SXM4-40GB | 24 | 1,247,362 | 36.18 | 2.99 | True |
| `full_lora_gate` | NVIDIA A100-SXM4-40GB | 24 | 1,327,746 | 33.49 | 2.99 | True |

Local full-suite result: `496 passed, 2 skipped, 40 warnings in 13.03s`. Remote test-log summaries: `{"policy-tests-23963916.log": ["6 passed in 182.78s (0:03:02)"], "policy-tests-23964976.log": ["6 passed in 120.03s (0:02:00)"], "project-tests-23969464.log": ["489 passed, 6 skipped, 40 warnings in 147.53s (0:02:27)"], "project-tests-23971872.log": ["492 passed, 6 skipped, 40 warnings in 118.84s (0:01:58)"], "training-tests-23969464.log": ["27 passed in 14.60s"], "training-tests-23971872.log": ["30 passed in 4.80s"]}`. Optional Torch checks remain on Delta, not installed on the Mac. A separate local reconstruction from the verified feature cache matched all nine NumPy arrays exactly and preserved identical targets, splits and eligibility; this checks policy/scaler reproducibility without repeating the source acquisition. Source formatting, artifact checksums and generated-data Git exclusions passed. Local skips are the two optional Torch modules; Delta project-environment skips additionally include four optional Node/browser tests. The separate provided PyTorch runtime executed all 30 model/policy/loader checks. Warnings are existing Rasterio deprecations, not integrity failures. The resource estimates from the earlier small human-only six-mode pass do not describe these larger four-experiment datasets.

Completed model/dataset storage snapshot (logical / allocated bytes), excluding original acquired imagery and the already-present official DINO model. This snapshot precedes the final audit/target-table publication; that publication brought the project automatic-labeling metadata to at least 9,677,801 logical bytes:

| Generated artifact | Logical bytes | Allocated bytes |
|---|---:|---:|
| `/work/hdd/bidb/mmiovski/firesight/experiments/automatic_labeling/v1` | 416713481 | 417153024 |
| `/work/hdd/bidb/mmiovski/firesight/processed/multimodal/v3_auto` | 68527118 | 68562944 |
| `/projects/bidb/mmiovski/firesight/manifests/multimodal/v3_auto` | 739297 | 753664 |
| `/projects/bidb/mmiovski/firesight/manifests/automatic_labeling/v1` | 8690234 | 8753152 |

The retained diagnostic v2 cache additionally occupies 69,839,957 logical bytes plus 739,138 bytes of metadata; it remains preserved as evidence and a verified feature cache, not the canonical supervised dataset.

Finite local supervision is complete, and no labeling/validation Slurm job remains active. No recurring monitoring automation, raw acquisition, negative-footage collection or full ablation training was started. Remote project data remains preserved until separately authorized teardown after verified export outside Delta.

## Metric availability and next execution boundary

All final evaluation targets remain human labels. Model predictions are never used as evaluation truth, independent verification or inter-rater agreement. Independently certified fire-free hours remain zero; image-level no-smoke labels cannot support certified false alarms per camera-hour. Existing single-human per-view onset intervals remain provisional; model threshold crossings do not establish an independent onset-delay benchmark. Those metric interfaces continue to report unsupported status rather than invent a denominator or truth timestamp.

The expanded corpus has been **constructed and validated**, not left at another labeling-readiness assessment. Remaining uncertainty is represented in manifest flags and eligibility subsets. The next action is review of these uncommitted implementation/results before separately authorizing the four full experiments.


## Reproduction commands

Use the existing allocated Delta GPU runtime for `scripts/automatic_label_figlib.py`, providing `--plan`, `--parent-dataset`, `--model-root`, and `--output`. It verifies/reuses completed feature shards and produces both the original audit and final `labels_selective_v2` without an uncertain output class. Use a new output version for changed inputs or methods.

Run `scripts/build_expanded_multimodal.py` with the final `--predictions`, original v1 `--parent-dataset`/`--parent-metadata`, `configs/multimodal_delta.yaml`, and explicit new `--output`/`--metadata` roots. The optional `--feature-parent` and `--feature-metadata` use the verified diagnostic v2 feature cache while still rebuilding eligibility and fitting scalers only on the new training subset. The frozen alignment configuration remains the v1 geographic/weather specification; actual output paths are explicit CLI arguments and the active four training configurations point to v3.

`scripts/validate_expanded_loaders.py` validates all four modes and both cohorts. `scripts/analyze_automatic_labels.py` reproduces the quality reconciliation from the final metadata and dataset paths. `scripts/run_ablations.py --output <new-plan-directory>` renders the four expanded plans; add `--cohort human_only` for paired comparators. Do not submit full experiments until separately authorized.
