# DINOv2-Large: completed fixed-stage ablations and archival verification

Experiment: **Large v1**, archive `v1_18ff39b_20261118`. Training code: [`18ff39b35d90afa620e2e68b40da1ec9bba6c8b8`](https://github.com/mmiovski/firesight/commit/18ff39b35d90afa620e2e68b40da1ec9bba6c8b8). Dataset: approved `v4_two_split`, checksum manifest `80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202`. Report date: 2026-11-18, America/Denver.

**Measured outcome:** the frozen-backbone baseline had the highest human-reference recall and F1 at the predetermined 0.5 threshold. LoRA improved human AUROC but reduced thresholded recall/F1. Temporal encoding recovered two human smoke detections relative to LoRA; gated fusion lost eight relative to temporal. None of the added stages surpassed the frozen baseline's human F1. These are exploratory, single-seed observations, not proof of a population-level advantage or disadvantage.

## Data and experimental setup

| Cohort | N | Human | Model-generated | No-smoke / smoke |
|---|---|---|---|---|
| Training | 15,945 | 762 | 15,183 uncertain soft targets | 14,962 / 983 (hard reference counts) |
| Combined test | 7,928 | 667 | 7,261 high-confidence pseudo references | 7,006 / 922 |
| Human test subset | 667 | 667 | 0 | 528 / 139 |
| Pseudo test subset | 7,261 | 0 | 7,261 | 6,478 / 783 |

Training includes 405 human FIgLib images, 357 human HPWREN observations and 15,183 uncertain FIgLib predictions. Every retained uncertain target uses its preserved teacher smoke probability, with positive confidence/reason weights (actual range 0.015719–0.212496); human targets have weight 1. Binary loss is the fixed minibatch mean of weighted BCE on the smoke/no-smoke logit difference. Weighted soft positive mass is 628.62543 / 2,927.93164 (21.47%); hard class counts are not the soft objective's target mass. Of 24,707 requested training candidates, 8,762 were excluded for component/weather-context conflicts or duplication, never solely low confidence. The prior 655 scientific-hold weak-training overrides remain flagged and downweighted; archival changes no eligibility.

All four models use the same 15,945 / 7,928 observations. Original 397 validation and 270 human test observations form the 667 human-reference subset; there is no separate validation phase. Reviewer A is the sole human reference; Reviewer B remains AI-assisted evidence. There are 184 training and 117 test leakage components, with no known component/pixel/temporal-input/weather-atom overlap. Forty-two cameras appear in both partitions, so this is not camera-held-out evaluation. Most physical event identities remain unresolved; component counts are not independent wildfire counts.

The public package preserves the full 42,416-row index (41,669 decoded FIgLib + 747 HPWREN observations), all 17 approved artifact hashes, and exact active train/test manifests. The separately known zero-byte archive member remains outside the decoded cohort. No imagery, human annotation, prediction, split or feature tensor was changed.

## Four-stage architecture and training policy

Official DINOv2 ViT-L/14 source is pinned at `7764ea0f912e53c92e82eb78a2a1631e92725fc8`, with 1,024-dimensional image features, 24 transformer blocks and 224-pixel aspect-preserving letterboxing/ImageNet normalization. The original 2.5% top-banner mask remains; it does not guarantee removal of publisher boxes or other shortcuts. LoRA uses rank 8, alpha 16 on qkv projections in all 24 blocks. Heads are LayerNorm → Linear(128) → GELU → Dropout(0.1) → binary logits.

| Stage | Trained components | Frozen components | Trainable parameters |
|---|---|---|---|
| 1 | New classification head | Official pretrained vision | 133,506 |
| 2 | LoRA and new classification head | Original base weights | 919,938 |
| 3 | 128-unit temporal GRU and new head | Stage 2 adapted vision, including LoRA | 460,930 |
| 4 | 64-unit weather GRU, 32-unit geographic encoder, 224-unit concatenate-then-sigmoid gate and new head | Stage 3 vision and temporal representations | 97,410 |

Stage 2 starts independently from official weights. Stage 3 loads Stage 2's final LoRA; Stage 4 loads Stage 3's final LoRA and temporal state. Export audit confirmed exact parent checkpoint SHA-256, tensor equality for every inherited representation, trainable-name membership and optimizer slot shapes. Frozen parameters were absent from optimization. LoRA receives no extra training in Stages 3/4, and the temporal encoder receives none in Stage 4. Final files embed inherited states for standalone reconstruction; heads/optimizers are new in each stage.

Each stage completed 20 epochs and 159,460 optimizer steps: batch 2, four loader workers, seed 20261113, AdamW 3e-4 for new heads/encoders, Stage 2 LoRA LR 1e-4, weight decay 0.01 and gradient clip 1. Fixed final checkpoints and threshold 0.5 were used; no early stopping, calibration fitting, test-driven hyperparameter tuning or checkpoint selection occurred. Frozen FP32 representations were cached by dataset/source/tensor/partition/index digests. Original final and epoch-19 latest checkpoints, optimizer/RNG state and all caches are preserved.

Temporal input targets −180/−120/−60/0 seconds, uses only past observations, and preserves missing slots/masks. Weather is 24 hourly UTC endpoints and eight ERA5-Land variables plus masks, ending at the floored image hour; land-cover selection is historical/pre-event where supported. Static features comprise 27 USGS terrain/Annual NLCD summaries plus masks. There are 14,915 / 7,150 complete four-frame train/test windows; complete weather covers 6,552 / 3,800 observations and any weather 14,238 / 7,160; geographic coverage is 14,238 / 7,330. Test includes 170 timing holds with suppressed history/weather. No coordinates are verified historical deployments: current-site proxies and 1,707 / 598 unresolved locations remain explicit. ERA5-Land is retrospective context, not a claim of real-time operational availability.

## Completed jobs and measured resources

| Job | Phase | Elapsed | GPU type* | Host peak RSS (Slurm M) | GPU-memory TRES max | Exit |
|---|---|---|---|---|---|---|
| 23983759 | Frozen vision + head | 00:24:23 | A100 | 12314.38M | 1980M | 0:0 |
| 23983760 | LoRA + head | 02:11:19 | A100 | 14366.01M | 2726M | 0:0 |
| 23983761 | Frozen LoRA + temporal | 00:30:01 | A40 | 10655.30M | 1852M | 0:0 |
| 23983762 | Frozen vision/time + gated fusion | 00:15:59 | A100 | 6035.06M | 1724M | 0:0 |
| 23983763 | Final evaluation | 00:14:55 | A100 | 10796.20M | 2036M | 0:0 |

All five jobs are `COMPLETED`, exit `0:0`, and their original afterok chain is archived. One GPU, eight CPUs and 48 GiB host RAM were allocated per job. Summed allocated GPU wall time is **12,997 seconds = 3.61028 GPU-hours**, versus 14.75 hours requested conservatively. This is allocated wall time, not active GPU compute time or a billing-unit claim. Queuing explains the multi-day span: first execution began Nov 15 08:33:29 and final evaluation ended Nov 18 11:07:52, America/Denver. Raw UTC accounting and Denver-converted timestamps are preserved.

*GPU type follows recorded node IDs and the export-time node configuration (four A100 jobs and the temporal stage on A40). TRES values are sampled Slurm high-water accounting, not continuous profiling; CPU/GPU utilization fields remain in the raw accounting file. Cross-stage speed is not a hardware-controlled throughput comparison. Epoch-duration sums in the histories exclude initial source loading/cache construction and some checkpoint work. Training loss is a mean of weighted minibatch losses, not validation loss.

![Twenty-epoch training loss](figures/dinov2_large_v1/training_loss.png)

## Human-reference results (primary interpretation)

At the predetermined 0.5 threshold; smoke is positive. Percentages below use all 667 human references (139 smoke, 528 absence).

| Model | Accuracy | Precision | Recall | F1 | AUROC | TN / FP / FN / TP |
|---|---|---|---|---|---|---|
| Frozen vision + head | 91.60% | 100.00% | 59.71% | 74.77% | 0.881840 | 528 / 0 / 56 / 83 |
| LoRA + head | 87.41% | 100.00% | 39.57% | 56.70% | 0.919330 | 528 / 0 / 84 / 55 |
| Frozen LoRA + temporal | 87.71% | 100.00% | 41.01% | 58.16% | 0.910971 | 528 / 0 / 82 / 57 |
| Frozen vision/time + gated fusion | 86.51% | 100.00% | 35.25% | 52.13% | 0.913799 | 528 / 0 / 90 / 49 |

![Human-reference comparison](figures/dinov2_large_v1/human_comparison.png)

All models recorded zero false-positive **images** in this human subset, but missed 56, 84, 82 and 90 smoke images respectively. This does not establish zero false alarms per camera-hour. Human evaluation contains only six leakage components and one reviewer; adjacent frames are correlated. There are 366 HPWREN absence-only observations and 301 human FIgLib observations (162 absence, 139 smoke). On human FIgLib alone, accuracies are 81.40%, 72.09%, 72.76% and 70.10%; all models classify the 366 HPWREN frames as absence. The source-stratified table is preserved to expose this easier negative component.

LoRA increases human AUROC from 0.881840 to 0.919330 (+0.037490), but F1 falls from 0.747748 to 0.567010 and recall from 0.597122 to 0.395683. Temporal encoding increases F1 by 0.014622 over LoRA and recall by 0.014388 (two additional true smoke detections), while AUROC decreases to 0.910971. Fusion lowers F1 by 0.060356 and recall by 0.057554 compared with temporal (eight fewer smoke detections), despite a small AUROC increase to 0.913799. Ranking quality and fixed-threshold detection therefore differ. No threshold was retrospectively changed to improve these results.

![Human ROC](figures/dinov2_large_v1/human_roc.png)

## Combined and pseudo-reference results

The combined cohort is **91.587% pseudo-labeled**. These rows report model-reference agreement, not independent ground-truth performance. The teacher was trained on the same representation family and selected confident examples, making high agreement unsurprising.

### Combined: 7,928

| Model | Accuracy | Precision | Recall | F1 | AUROC | FN |
|---|---|---|---|---|---|---|
| Frozen vision + head | 99.29% | 100.00% | 93.93% | 96.87% | 0.995566 | 56 |
| LoRA + head | 98.86% | 100.00% | 90.24% | 94.87% | 0.992464 | 90 |
| Frozen LoRA + temporal | 98.84% | 100.00% | 90.02% | 94.75% | 0.995251 | 92 |
| Frozen vision/time + gated fusion | 98.69% | 100.00% | 88.72% | 94.02% | 0.994834 | 104 |

### Pseudo only: 7,261

| Model | Accuracy | Precision | Recall | F1 | AUROC | FN |
|---|---|---|---|---|---|---|
| Frozen vision + head | 100.00% | 100.00% | 100.00% | 100.00% | 1.000000 | 0 |
| LoRA + head | 99.92% | 100.00% | 99.23% | 99.62% | 1.000000 | 6 |
| Frozen LoRA + temporal | 99.86% | 100.00% | 98.72% | 99.36% | 1.000000 | 10 |
| Frozen vision/time + gated fusion | 99.81% | 100.00% | 98.21% | 99.10% | 1.000000 | 14 |


Combined absence-only accuracy would be 88.37%; class imbalance makes accuracy insufficient. Pseudo AUROC is 1.0 for all four models, yet pseudo recall at 0.5 falls slightly in later stages. The baseline matches all 7,261 teacher references; this is not evidence of perfect real-world smoke detection.

![All confusion matrices](figures/dinov2_large_v1/confusion_matrices.png)

## Calibration and event-level evidence

| Model | Human Brier | Human 10-bin ECE | Human component-macro accuracy | Human component-macro AUROC |
|---|---|---|---|---|
| Frozen vision + head | 0.084298 | 0.066497 | 0.877535 | 0.940376 |
| LoRA + head | 0.096450 | 0.087791 | 0.814549 | 0.953235 |
| Frozen LoRA + temporal | 0.098009 | 0.076761 | 0.820226 | 0.948578 |
| Frozen vision/time + gated fusion | 0.098091 | 0.080386 | 0.801027 | 0.949734 |

Brier/ECE are descriptive against one human reference, using ten fixed bins without fitting. Baseline Brier is lowest. Sample sizes per bin and all reliability points are archived; temporal ECE improves relative to LoRA while Brier slightly worsens. Pseudo/combined Brier/ECE measure agreement with pseudo references, not independent probability calibration.

![Human reliability](figures/dinov2_large_v1/human_calibration.png)

Component summaries cover 117 groups (six human-reference and 111 pseudo-reference). Single-class AUROC/recall can be undefined; original conventions are preserved. F1/precision can be zero in absence-only groups, so their macro values must not be interpreted as incident-detection rates. There is only one preserved physical-event association (`CALFIRE-2017-07-08-whittier`), covering 60 pseudo-reference observations and no human-reference incident group; its metrics are archived as observed-frame classification with unresolved identity assurance, not independently certified event detection. Certified fire-free camera-hours and independent onset-delay metrics remain unavailable.

## Limitations and interpretation

The study does not demonstrate improved fixed-threshold human smoke detection from LoRA, temporal encoding or gated fusion over the frozen baseline. It does show a LoRA ranking/AUROC improvement on this small exploratory reference set and a small temporal recovery over Stage 2. There is no multi-seed replication or statistical significance claim. Frozen-representation reuse makes the prescribed stages interpretable but does not test end-to-end multimodal fine-tuning, other feature choices or hyperparameters.

The teacher's upstream historical validation/test audit informed label policy. It was trained on 203 human images within components now reserved to the student test; those images were excluded from student training, but pseudo references are not independently generated benchmark truth. Former validation observations are merged into the test after upstream development. This is not an untouched confirmatory benchmark. Unresolved events, shared cameras, current-site geographic proxies, missing contexts, low-confidence training targets and teacher missed distant smoke remain risks. Publisher boxes occur in 41 train and 100 test images and can create shortcuts. The original scientific quarantines and weak-training flags remain unchanged. No findings justify deployment claims or automatic fire-free certification.

## Checkpoints, export and publication decisions

| Model | Original final bytes | Compact inference bytes | Parameter tensors | GitHub |
|---|---|---|---|---|
| Frozen vision + head | 1,623,155 | 539,873 | 6 | Ordinary Git compact export |
| LoRA + head | 11,117,546 | 3,700,329 | 54 | Ordinary Git compact export |
| Frozen LoRA + temporal | 8,720,115 | 5,011,765 | 58 | Ordinary Git compact export |
| Frozen vision/time + gated fusion | 6,139,734 | 5,335,981 | 66 | Ordinary Git compact export |

The original checkpoints already exclude the dense pretrained backbone; they contain trained parameters, inherited frozen LoRA/temporal tensors, optimizer state, RNG state and bindings. `representation_state` shares tensors with `parameter_state`, rather than independently serializing a second dense backbone. Final+latest originals total **55,201,572 bytes** and remain on the Mac and Delta. Compact exports total **14,587,948 bytes**, embed every required inherited representation, and omit optimizer/RNG restart state. The separate official pretrained backbone (1,217,586,395 bytes) and source ZIP are verified in the local archive and retained on Delta, with URLs, metadata and SHA-256 published.

Every compact export round-tripped all tensors bitwise and matched the official architecture schema. The optimizer audit confirms only the intended trainable components were optimized. Bounded inference-only job **24132011** reconstructed each original and compact model on a real GPU and produced bitwise-identical logits on two actual test observations per model (maximum difference 0; zero optimizer steps). Original checkpoints remained unchanged. This is a checkpoint-equivalence check, not a repeated corpus experiment; all corpus metrics were separately reproduced from the original predictions/labels.

Git LFS is not installed/configured locally and was not needed: compact weights are 0.54–5.34 MB, and the largest published feature file is 32,575,616 bytes (31.07 MiB). [GitHub warns above 50 MiB and blocks ordinary-Git files above 100 MiB](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github). Original restart checkpoints and reproducible feature caches stay in the verified archive; the 1.2GB official base is not duplicated in Git. This preserves scientific reconstruction while avoiding redundant binaries.

## Reproduction, storage and retention

The [versioned experiment package](../../experiments/dinov2_large/v1/README.md) includes exact configurations, approved derived feature tensors/indexes/manifests, saved predictions, all original metrics, histories, logs, Slurm scripts, accounting, compact weights and inventories. Source training code remains pinned at `18ff39b`. See [metrics CSV](../../experiments/dinov2_large/v1/analysis/metrics.csv), [inventory JSON](../../experiments/dinov2_large/v1/artifact_inventory.json) and checkpoint audit in `provenance/checkpoint_audit.json`.

Local archive: **`/Users/mmiovski/Downloads/firesight/artifacts/experiments/dinov2_large/v1_18ff39b_20261118/`**. The first transfer verified 188 files / 1,569,561,056 bytes; a second verified 13 export/validation files / 14,782,657 bytes. Thus **201 transferred files / 1,584,343,713 source bytes** passed independent SHA-256 checks, including original checkpoints, source bundle, approved dataset, caches and the official base. Additional authored tables, figures, source snapshots, report and completion receipts are inventoried separately. Sealed payload sizes and hashes are in `archive_storage.json` and `archive_checksums.json`; checksums exclude self-referential receipt/manifest files as documented. The post-publication receipt additionally records the pushed commit, complete publication Git-bundle hash and final local-directory footprint.

Measured Delta retention snapshot (2026-11-18 15:21:53 America/Denver):

| User-owned root | Logical bytes | Allocated bytes |
|---|---|---|
| /work/hdd/bidb/mmiovski/firesight | 81,249,308,982 | 81,392,635,904 |
| /work/nvme/bidb/mmiovski/firesight | 164,173,585 | 178,450,432 |
| /projects/bidb/mmiovski/firesight | 869,279,404 | 873,000,960 |
| /u/mmiovski/firesight | 16,701,138,996 | 15,838,327,808 |

These are per-root `du` measurements, hardlinks counted once within each root and symlinks not followed; they are not a cross-root deduplicated total. The experiment publication tree is about 94 MB before Git compression, with exact final counts retained in its checksum/storage inventory. No raw FIgLib/HPWREN imagery, original ERA5-Land/USGS inputs, large frozen feature caches or pretrained base are published to GitHub. All scientifically necessary outputs of these four Large runs, including caches/checkpoints, are mirrored outside Delta; none remains exclusively there. Complete raw/upstream study data and runtime environments were not mirrored by this experiment export and remain dependencies for end-to-end re-training, as do any earlier study outputs outside this run.

Metric replay needs only the archived dataset/predictions and NumPy/Pandas; it passed for every original metric, including confusion matrices, provenance breakdowns, calibration and component/event summaries. Model reconstruction needs the exact source ZIP, original `model_sources.json` bytes and official base, all present in the archive. Export-time runtime was Python 3.11.13, PyTorch 2.8.0+cu128, NumPy 2.2.6, Pandas 2.3.2, PyArrow 21.0.0 and Pillow 11.3.0. Original scripts pinned the training environment; this later snapshot does not prove every historical package was independently version-logged. Only one seed was run, deterministic algorithms were warn-only, and bitwise retraining across hardware/software is not promised. Exact saved-metric replay and original/compact same-device inference equivalence are verified.

Validation: **518 local tests passed, four skipped** (Mac has no PyTorch; no Mac ML framework was added); the inference-validation job passed its focused CPU tests and all four real reconstruction checks. The final focused Delta suite passed **five tests**, including public replay without private optimizer checkpoints; Git publication receipts are archived with the experiment. The original experiment was not retrained or tuned during archival. No Giant implementation/training, data cleanup or deletion occurred. Full Delta retention continues through any future extension and verified exports, until explicit owner authorization to clean up.

Attribution and applicable source terms, including the required HPWREN publication statement, are retained in the [experiment README](../../experiments/dinov2_large/v1/README.md#attribution-and-retention). Large v1 remains a distinct frozen baseline for any separately authorized Giant study.
