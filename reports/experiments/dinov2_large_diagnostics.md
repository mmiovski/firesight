# FireSight DINOv2-Large v1 diagnosis

Diagnostic date: 2026-11-18 (America/Denver). Training commit: `18ff39b35d90afa620e2e68b40da1ec9bba6c8b8`; published archive commit: `3b1f153bd69cd8ecedd8c606fe7cee0d3fe7036a`. Inputs are the immutable [Large v1 archive](../../experiments/dinov2_large/v1/README.md), not newly trained models. All numbers below refer to archived **test** predictions unless explicitly described as training quantities or inference probes.

## Finding

The frozen baseline wins human-reference F1 because it detects **83/139** smoke images at 0.5, versus **55, 57, and 49** for LoRA, temporal, and fusion. Every model has zero false positives among 528 human absence images. LoRA improves ranking (AUROC 0.882 → 0.919; average precision 0.804 → 0.821), while assigning many true positives probabilities below 0.5. These are different properties; higher AUROC does not ensure higher fixed-threshold F1 or calibrated probabilities.

The regression is concentrated in Cranston and Mt. San Miguel. Inference on the training cohort confirms that LoRA/time/fusion already fit all 762 human training labels correctly, consistent with a substantial event-generalization gap rather than failure to fit those labels. A separate Otay view defeats every model (0/36 human smoke frames detected). The strongest Large v2 priorities are training-side calibration, supervision/event-diversity controls, and preserving small-plume evidence. Environmental gates are mostly suppressed; adding modalities did not establish independent human-test benefit. There is no evidence that doubling epochs, making the fusion gate larger, or moving to Giant would resolve these problems. Temporal/fusion training objectives are already essentially flat.

This is an exploratory diagnosis with **one seed, one human reference source, four smoke-containing human test components, and two absence-only components**. Components are leakage-control units, not six independently verified wildfires. No new labels, operating threshold, trained weights, or dataset allocations were created.

## Cohorts and probability behavior

The common test cohort contains 7,928 observations: 667 human references (139 smoke, 528 absence) and 7,261 selected high-confidence teacher references (783 smoke, 6,478 absence). The latter constitute 91.59% of test rows. Combined and pseudo results must be reported as reference agreement, not independently measured smoke accuracy.

| Stage | Human precision | Human recall | Human F1 | Human AUROC | Human AP | Human Brier ↓ | Human ECE ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 Frozen vision | 1.000 | 0.597 | **0.748** | 0.882 | 0.804 | **0.0843** | **0.0665** |
| 2 LoRA | 1.000 | 0.396 | 0.567 | **0.919** | **0.821** | 0.0964 | 0.0878 |
| 3 Frozen LoRA + temporal | 1.000 | 0.410 | 0.582 | 0.911 | 0.797 | 0.0980 | 0.0768 |
| 4 Frozen vision/time + fusion | 1.000 | 0.353 | 0.521 | 0.914 | 0.806 | 0.0981 | 0.0804 |

AP is non-interpolated average precision over tied score groups. ECE uses ten fixed equal-width bins; it is sensitive to binning and small group coverage. AUROC and AP measure discrimination; Brier/ECE measure aspects of probability reliability under this cohort's prevalence.

| Stage | Combined accuracy | Combined F1 | Combined AUROC | Pseudo F1 | Pseudo AUROC | Human FN / TP |
|---|---:|---:|---:|---:|---:|---:|
| Frozen | 0.9929 | 0.9687 | 0.9956 | 1.0000 | 1.0000 | 56 / 83 |
| LoRA | 0.9886 | 0.9487 | 0.9925 | 0.9962 | 1.0000 | 84 / 55 |
| Temporal | 0.9884 | 0.9475 | 0.9953 | 0.9936 | 1.0000 | 82 / 57 |
| Fusion | 0.9869 | 0.9402 | 0.9948 | 0.9910 | 1.0000 | 90 / 49 |

All stages have combined TN=7,006 and FP=0 at 0.5. Their combined high scores largely describe agreement with a confidence-selected DINOv2-based teacher. The teacher/student share a representation family; the upstream teacher also used 203 human observations now in student test components, although those observations/components are excluded from student training. Historical development/test exposure further limits confirmatory claims. Known student train/test image hashes, components and causal-context guards remain separate; that does not eliminate upstream teacher dependence, unidentified physical-event overlap, or shared-camera shortcuts. Forty-two cameras occur in both student partitions.

Human-positive median probability falls from **0.610 → 0.417 → 0.423 → 0.416**. Human-negative medians are 0.098, 0.106, 0.101, 0.106. LoRA compresses the upper negative quartile (0.190 → 0.124), while also reducing many positive margins. The human smoke interquartile interval changes from [0.198, 0.853] to [0.207, 0.625]. Better aggregate ordering is compatible with worse decisions at 0.5 and worse Brier/ECE. This supports a score-scale/operating-point problem in addition to event-specific recognition failure; it does not establish that the learned representation is universally better.

![Human ROC and precision–recall](figures/dinov2_large_diagnostics/roc_pr_human.png)

![Probability distributions by human class](figures/dinov2_large_diagnostics/probability_distributions.png)

### Fixed-grid threshold diagnosis, not selection

The predeclared grid is 0.1, 0.2, …, 0.9 for all three provenance cohorts. No best threshold is selected, no calibrator fitted, and original results remain at 0.5. Selected grid rows illustrate the trade-off; the complete table is [fixed_threshold_grid.csv](../../experiments/dinov2_large/diagnostics_v1/fixed_threshold_grid.csv).

| Stage | Threshold | TP | FP | Precision | Recall | F1 | Absence-frame FPR |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen | 0.5 | 83 | 0 | 1.000 | 0.597 | 0.748 | 0.000 |
| Frozen | 0.4 | 93 | 38 | 0.710 | 0.669 | 0.689 | 0.072 |
| LoRA | 0.5 | 55 | 0 | 1.000 | 0.396 | 0.567 | 0.000 |
| LoRA | 0.4 | 72 | 0 | 1.000 | 0.518 | 0.682 | 0.000 |
| LoRA | 0.2 | 106 | 47 | 0.693 | 0.763 | 0.726 | 0.089 |
| Temporal | 0.5 | 57 | 0 | 1.000 | 0.410 | 0.582 | 0.000 |
| Temporal | 0.4 | 71 | 0 | 1.000 | 0.511 | 0.676 | 0.000 |
| Fusion | 0.5 | 49 | 0 | 1.000 | 0.353 | 0.521 | 0.000 |
| Fusion | 0.4 | 71 | 0 | 1.000 | 0.511 | 0.676 | 0.000 |

These rows are retrospective sensitivity, not recommendations to deploy 0.4 or 0.2. At 0.3, 41 human absence frames from the same Mt. San Miguel sequence become false positives in all four models. Lowering a threshold cannot be presumed safe. Absence-frame FPR is **not false alarms per certified camera-hour**.

![Fixed threshold-grid scores](figures/dinov2_large_diagnostics/fixed_thresholds.png)

![Reliability diagrams](figures/dinov2_large_diagnostics/reliability.png)

For v2, use **training-only component-held-out cross-fitting**, excluding every held-out component's images, pseudo targets and temporal neighbors from the fitting fold. Audit the upstream teacher for the same exclusion; otherwise call the exercise development calibration, not unbiased out-of-fold validation. Training has only four human smoke-containing components plus one HPWREN absence component: use four smoke-component folds with an explicit negative-group coverage limitation; keep the HPWREN-only group held out in a separate stress check rather than pretending four independent negative groups exist. Do not split a camera interval into independent calibration folds.

Pool only held-out **human** binary outcomes to compare a predeclared bias-only correction with strongly regularized Platt scaling. Use a fixed training-side objective (e.g. Brier/log loss), then a prespecified threshold rule and precision/recall report; freeze both before any test replay. Temperature-only scaling is insufficient to change 0.5 decisions because dividing the binary logit margin by positive temperature preserves its sign. With so few groups, avoid flexible isotonic calibration and report leave-component-out stability. Preserve raw probabilities alongside calibrated ones. The already examined test is an exploratory regression cohort; a fresh independently reviewed event set is required for a confirmatory claim.

## Training dynamics and supervision

All four stages used 20 fixed epochs, batch size two, constant new-module LR 3e-4, Stage 2 LoRA LR 1e-4, AdamW decay 0.01, clipping 1.0, seed 20261113. Stage 3 freezes vision; Stage 4 freezes vision and temporal features. There is no archived held-out learning curve, gradient-norm history, or per-epoch test prediction series. This analysis does not invent those measurements.

| Stage | Epoch 1 loss | Epoch 20 loss | Mean epochs 11–15 | Mean epochs 16–20 | Relative late decrease |
|---|---:|---:|---:|---:|---:|
| Frozen | 0.074993 | 0.065991 | 0.067033 | 0.066352 | 1.015% |
| LoRA | 0.071329 | 0.065559 | 0.065555 | 0.065226 | 0.501% |
| Temporal | 0.064202 | 0.063762 | 0.063772 | 0.063766 | 0.0108% |
| Fusion | 0.064044 | 0.063726 | 0.063733 | 0.063727 | 0.0101% |

These are weighted minibatch BCE means, including soft-target entropy; a nonzero plateau is not itself underfitting. LoRA is noisy: epoch 10 training loss is 0.063951, with spikes at 7/13 and a last-ten-epoch slightly positive slope. Temporal/fusion are flat to roughly 1e-5. The frozen head still decreases modestly. None of this proves overfitting or predicts held-out gains from longer training. LoRA's better human ranking is evidence for useful aggregate score separation, not proof of generalizable feature improvement or successful extra training.

**Epoch recommendation:** retain **20** for the first controlled v2. **30** is justifiable only as a separately preregistered, training-side-controlled duration experiment if new cross-fit curves show continuing improvement; it is not justified by these final test scores. **40** has no current evidence-based justification. A separate constant-vs-decaying LR experiment is more plausible than blind doubling, but cannot be combined with the supervision change in the minimal comparison. Do not select epoch 10 retrospectively as the v1 checkpoint.

![Training losses](figures/dinov2_large_diagnostics/training_losses.png)

### Training-endpoint generalization gap

The read-only frozen-cache probe also evaluated **training** observations, explicitly kept separate from test metrics. On the 762 human training images, frozen vision obtains 176 TP, 6 FN, 1 FP and 579 TN (F1 0.981). LoRA, temporal and fusion each obtain 182 TP, zero FN/FP and 580 TN (F1 1.000). The least confident human training positive is 0.999995 for LoRA, 0.999990 for temporal and 0.999999 for fusion, while human **test** recall is only 0.396/0.410/0.353. This endpoint contrast is consistent with memorization/domain-specific fitting of four smoke training components. It is not a per-epoch overfitting curve, and cannot isolate label noise, background shortcuts or distribution shift. It substantially weakens a simple undertraining explanation.

Inference-mode weighted logit-margin residuals, `w*(p−q)`, are near zero on the adapted models' human training rows. These are residual proxies, **not recorded optimization/backbone gradient norms**; dropout is disabled. The supervision intervention below tests which representation is learned under a different objective. It cannot be justified by claiming the existing models failed to optimize human training positives, and increasing their weights alone may reinforce memorization. See `training_endpoint_scores.csv` and `training_residual_proxy.csv`.

### Effective supervision, not just hard-label counts

Training contains **15,945** observations: 762 human (580 absence, 182 smoke) and 15,183 uncertain teacher observations (14,382 hard absence, 801 hard smoke). All uncertain rows remain soft-target supervised. Human labels are authoritative; no third class exists.

| Training stratum | Rows | Loss-weight sum | Weighted soft-positive mass | Median target | Median weight |
|---|---:|---:|---:|---:|---:|
| Human absence | 580 | 580.000 | 0.000 | 0.000 | 1.000 |
| Human smoke | 182 | 182.000 | 182.000 | 1.000 | 1.000 |
| Weak hard-absence | 14,382 | 2,101.298 | 403.677 | 0.185 | 0.162 |
| Weak hard-smoke | 801 | 64.634 | 42.948 | 0.612 | 0.075 |

Total weight ≈2,927.932; soft-positive mass ≈628.625 (**21.47%**). The hard-positive row fraction is only 6.16%, but applying hard class frequencies to this soft-target objective would misdescribe its positive mass. Weak targets supply **73.97% of total loss weight** and 71.05% of positive target mass. Hard-smoke weak rows receive less than half the median weight of hard-absence weak rows. Human smoke rows supply only 6.22% of total weight, 28.95% of soft-positive mass, and 1.14% of sampled rows. Under independent uniform sampling, a batch of two contains a human smoke example only **2.27%** of the time; any human example, 9.33%. Adjacent frames reduce event diversity further.

Weights sum objective contributions; they are not measured backbone gradient norms. Soft-negative examples also carry nonzero smoke mass. The weak target policy can encourage conservative score scales and teacher imitation; its contribution to the specific regression remains a hypothesis until a controlled refit. Frozen features and teacher-selected test frames are particularly aligned, so pseudo agreement is an unsuitable objective for selecting improved supervision.

Predeclared alternatives computed from training metadata alone:

| One-factor change | Human share of weight | Soft-positive fraction | Interpretation |
|---|---:|---:|---|
| v1 | 26.03% | 21.47% | Reference |
| Multiply every weak weight by 0.5 | 41.30% | 21.97% | Reduce teacher dominance; little class-prior change |
| Multiply every weak weight by 0.25 | 58.46% | 22.53% | Stronger human emphasis, more four-event overfit risk |
| Multiply human smoke weights by 580/182 = 3.187 | 34.88% | 30.87% | Explicit human class balance; may increase false positives |

These are objective-mass calculations, not predicted improvements. Preserve all uncertain examples and their soft targets. Normalize total training weight to the v1 mean in a future weighting experiment so a global gradient-scale/LR change does not become an unintended second factor. First test **weak ×0.5 alone**; compare human-smoke ×3.187 in a separate arm only if training-side evidence supports it. Do not combine them initially.

A separate group-aware sampler could draw 20% human rows, balanced within human class, increasing human-positive sampling density from 1.14% to 10% (~8.76×). Cap event repetition and preserve every weak row's scheduled exposure; replacing the v1 epoch with a much shorter sampled epoch would confound update counts. Pure 50/50 human/pseudo sampling would repeatedly expose the same four smoke groups and is not the first choice. Focal loss is lower priority: it emphasizes hard examples that may be noisy teacher targets, and standard hard-label focal loss is not automatically appropriate for uncertain soft targets.

## Where the misses occur

| Human FIgLib sequence (directory identity, provisional event) | Smoke / absence | Frozen TP | LoRA TP | Temporal TP | Fusion TP |
|---|---:|---:|---:|---:|---:|
| `20160604_FIRE_rm-n-mobo-c` (Red Mountain view) | 40 / 38 | 35 | 34 | 33 | 33 |
| `20160619_FIRE_om-e-mobo-c` (Otay Mountain view) | 36 / 42 | **0** | **0** | **0** | **0** |
| `20180706_FIRE_sm-n-mobo-c` (Mt. San Miguel view) | 26 / 41 | 18 | 9 | 13 | 7 |
| `20180725_Cranston_hp-n-mobo-c` | 37 / 41 | 30 | 12 | 11 | 9 |

Another 366 human HPWREN absence observations across two components have no false positives at 0.5. Camera names from image banners are viewing locations, not new verified incident identities. Of LoRA's 28 newly wrong human decisions, **18 are Cranston, nine Mt. San Miguel, one Red Mountain**, with no rescues. Temporal changes eight decisions: five rescues, three regressions (net +2 TP). Fusion changes eight: all regressions, no rescues. Score changes are not uniformly downward: fusion raises mean human probability by 0.003 while losing eight positives, illustrating why aggregate means alone are inadequate.

### Actual visual inspection

All **667 human test JPEGs** were decoded and checked against their recorded source SHA-256 before calculating photometric proxies. A deterministic selection of **24** examples was inspected using three contact sheets; three key images were also inspected at native resolution, and four native-crop/model-input comparisons were checked. [Selection, original labels, scores and notes](../../experiments/dinov2_large/diagnostics_v1/visual_inspection_notes.json) preserve AI diagnostic reviewer identity. These observations are qualitative, not independent human adjudication, new segmentation masks, or changed labels.

- **Tiny/distant and low contrast:** Otay D06 shows a small pale plume in a distant saddle; D07 remains pale against a bright, hazy ridge later in the sequence. The 2048×1536 image becomes a 224×168 scene inside a 224 letterbox. The early plume occupies only a few model pixels. All stages miss all 36 human positives in this view, including later frames. This is a scene/visibility limitation, not only a misplaced threshold at one onset frame.
- **Adaptation regression on visible smoke:** Cranston D18 has a visible small rising plume (baseline 0.698, LoRA 0.315). D19 has a large conspicuous vertical plume (baseline 0.934, LoRA 0.496, temporal 0.548, fusion 0.487). Thus some errors are near-threshold decisions even when the plume is visually substantial. Simply blaming low resolution for every regression is unsupported.
- **Cloud/haze confusion:** Mt. San Miguel D12–D15 show a distant plume near clouds and an antenna. D14 crosses back and forth around 0.5 across stages. The human-absence D22 cloud/haze scene scores 0.385 under LoRA; lowering to 0.3 produces an error. No original v1 false positive exists to inspect at 0.5. D23 is an explicitly marked **diagnostic FP at 0.2**, not a v1 FP.
- **Edge truncation:** Red Mountain later frames include a bright plume/cloud complex at the right boundary; several are missed despite an earlier, generally successful run. Partial field of view is a plausible source of difficulty, not a quantified cause.
- **Environmental coverage:** Inspected positive scenes are daylight; some have bright cloud banks or terrain haze. D24 is a monochrome daytime absence control. There is no diagnostic evidence here supporting night/fire-weather robustness. The inspected HPWREN absence controls are from 2026, while positive sequences are from 2016/2018; capture-era and processing differences can confound class/provenance comparisons, although those older FIgLib sequences also contain human absence frames. Global grayscale means/contrast are recorded as photometric proxies, not illumination/weather truth: camera gain and scene composition confound them. No measured plume-area estimates are claimed.

![Native viewing crops versus actual model inputs](figures/dinov2_large_diagnostics/native_vs_model_input.jpg)

The [contact sheets](figures/dinov2_large_diagnostics/visual_contact_sheet_1.jpg) retain positive and negative controls; sheets [two](figures/dinov2_large_diagnostics/visual_contact_sheet_2.jpg) and [three](figures/dinov2_large_diagnostics/visual_contact_sheet_3.jpg) cover the key regressions and threshold-only false positives. Imagery: HPWREN, University of California San Diego; copyright Regents of the University of California. [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) applies as recorded in the acquisition audit; contact sheets, crops and resizing are FireSight modifications. “HPWREN data are not intended to be used as a decision-making tool, or as a replacement for such tools.”

### Time relative to publisher reference

Human-positive recall by source offset is 1/6 for all stages at 0–299 seconds; 17/40, 10/40, 10/40, 10/40 at 300–899 seconds; and 65/93, 44/93, 46/93, 38/93 at ≥900 seconds. Errors therefore persist well beyond the reference, with weak early performance in every stage. Offsets are publisher visibility annotations, **not independently verified ignition/onset truth**. Pre-reference frames are not automatically absence labels. HPWREN intervals have no such reference. Group/appearance and temporal offset are confounded, so these are descriptive bins, not a detection-delay benchmark. No certified fire-free camera-hours or independently supported onset-delay metric is available.

## Temporal, weather and geographic diagnostics

The approved temporal input is four same-camera causal frames at approximately −180, −120, −60 and 0 seconds. Every one of the 667 human test observations has **four actual frames**: human regression cannot be attributed to padding. Pseudo test rows have 280 one-frame, 173 two-frame, 325 three-frame and 6,483 four-frame windows. A three-minute window may miss slower plume evolution; increasing it requires a separate controlled experiment and renewed context-leakage checks.

ERA5-Land input is 24 hourly UTC steps × eight variables, with train-only normalization and masks. Human test rows: 318 fully populated; 271 have 191/192 valid values and 78 have 190/192. Thus every human observation is at least **98.96% complete**. Pseudo rows: 3,482 complete; 768 entirely missing; the rest 98.44–99.48% complete. The apparent complete/incomplete human F1 contrast (frozen 0.933 vs 0.653; fusion 0.904 vs 0.278) is confounded: **all 40 complete-weather human positives are Red Mountain**. The other three smoke groups comprise the incomplete positives. It is not evidence that one or two missing ERA5 atoms caused the regression. Missing weather is a substantive issue for some pseudo observations, not a general explanation for human recall.

All human geographic vectors are present; all 667 locations are **current-site proxies**, not verified historical deployments. Among pseudo observations, 6,663 have complete proxy-based vectors and 598 have no geographic data/unresolved location. Numeric completeness is not positional accuracy. ERA5 grid-scale weather and site terrain/land cover describe background conditions, not the visible plume's precise coordinates. Site features can act as camera/event shortcuts and weather context is largely shared within sequence. With only four positive test components, independent incremental utility is weakly identified.

### Learned gates and read-only sensitivity checks

One bounded **inference-only** job, Slurm **24137112**, ran on `bidb-delta-gpu` / `gpuA100x4-interactive`, one A100 40 GB, four CPUs, 16 GB, 15-minute limit. It completed 0:0 in **80 seconds** (72.6 seconds inside the script, ≈0.022 allocated GPU-h). It loaded compact parameters and already cached frozen representations; there was no dense-vision rerun, optimizer, backward call, training, checkpoint write, or cache modification. **All 39 bound input files passed SHA-256 before and after**. The 95,492 probe rows are four stages × (15,945 training + 7,928 test observations).

| Gate block | Mean gate, human | Mean gate, pseudo | Saturated dimension fraction, human¹ | Gated RMS per dimension, human |
|---|---:|---:|---:|---:|
| Temporal (128 dims) | 0.422 | 0.415 | 0.372 | 0.431 |
| Weather (64 dims) | 0.043 | 0.036 | 0.790 | 0.021 |
| Geospatial (32 dims) | 0.038 | 0.029 | 0.761 | 0.009 |

¹ Gate <0.05 or >0.95, averaged over rows/dimensions. Small environmental means imply suppression predominates. Gates are elementwise, **not normalized modality weights**; different latent/head scales mean gate means or latent RMS cannot be equated with causal importance. The learned model strongly attenuates environmental channels on this cohort, but this alone does not show that the underlying inputs are useless.

Stage 1 and full Stage 4 cached-probe test probabilities match the archived predictions exactly. Stage 3 differs by mean absolute 0.000007, maximum 0.002136, with no decision flips. Stage 2's FP32 cached vision differs from its original BF16 vision path: mean absolute 0.000774, maximum 0.041405, **four decision flips, two human**. Consequently original archived outputs determine all primary scores. Perturbations are compared with their own probe reference; no probe replaces v1 predictions. Full-stage sensitivity has an exact archived reference.

| Full fusion inference input | Human TP / FN | Human F1 | Mean absolute probability change |
|---|---:|---:|---:|
| Original | 49 / 90 | 0.521 | 0.0000 |
| Keep anchor, mask earlier frames | 48 / 91 | 0.513 | 0.0084 |
| Weather values zero, masks false | 51 / 88 | 0.537 | 0.0021 |
| Geographic values zero, masks false | 50 / 89 | 0.529 | 0.0014 |
| Both environmental inputs missing | 52 / 87 | 0.545 | 0.0028 |
| Force gate to one | 60 / 79 | 0.603 | 0.0780 |

All six rows have zero human FP at 0.5. These are **out-of-distribution inference stress tests, not retrained modality ablations, causal effects, or a selected replacement configuration**. Removing all environmental inputs changes only three decisions; their marginal influence on this test is small. Gate bypass changes latent scales and the head's effective operating point; its larger recall does not prove ungated fusion would train better or justify modifying the checkpoint. Report all probes, not a winning probe.

Stage 3 anchor-only sensitivity reduces human TP from 57 to 51 (eight decision changes), so history contributes useful information within the trained temporal model even though Stage 3 only narrowly improves over Stage 2. The full model's smaller history sensitivity and mostly closed environmental gates suggest reliance on the inherited temporal representation. A new classification head and changed loss fit can alter the operating point independently of added information. The architecture's frozen representations prevent end-to-end adaptation by design; these probes cannot establish that freezing caused the regression. Preserve this constraint for interpretable v2 experiments; regularization or broader event supervision should be studied before claiming the architecture is inadequate.

![Gate and inference sensitivity](figures/dinov2_large_diagnostics/gate_sensitivity.png)


## Statistical reliability

Use components as clusters, not 667 independent Bernoulli trials. We enumerated **1,024 ordered stratified bootstrap resamples**: four smoke-containing groups sampled four times with replacement, two absence-only groups sampled twice. The same component weights are used for all models; AUC counts ties and all weighted positive-negative pairs. These are conditional descriptive percentile intervals, **not robust population confidence bounds** for future independent incidents. Physical identities remain provisional and frame adjacency creates strong dependence.

| Stage | Human F1 | Conditional 95% interval | Human AUROC | Conditional 95% interval |
|---|---:|---:|---:|---:|
| Frozen | 0.748 | [0.343, 0.915] | 0.882 | [0.776, 0.986] |
| LoRA | 0.567 | [0.153, 0.841] | 0.919 | [0.839, 0.991] |
| Temporal | 0.582 | [0.177, 0.824] | 0.911 | [0.817, 0.989] |
| Fusion | 0.521 | [0.117, 0.815] | 0.914 | [0.822, 0.991] |

Paired F1 difference intervals are LoRA−frozen [−0.366, −0.012], temporal−LoRA [−0.025, +0.100], fusion−temporal [−0.192, 0.000]. The ranking improvement's paired AUROC interval is [−0.017, +0.109]. Conditional bootstrap support for the observed F1 regression does not overcome four-event sampling, label uncertainty, one seed, or prior test exposure. No formal population significance claim is made. Frame-wise McNemar tests or narrow image-bootstrap intervals would overstate independent evidence.

Removing only Otay raises frozen F1 from 0.748 to **0.892** (83 TP/20 FN); omitting Red Mountain lowers it to 0.653. This event-composition sensitivity is larger than some stage effects. The test has 117 total components but only six human-reference components; its only populated physical incident ID is an inherited Whittier association on **60 pseudo-reference rows**. Do not call 117 components 117 verified wildfire incidents or use pseudo groups to inflate human uncertainty calculations.

![Conditional grouped uncertainty](figures/dinov2_large_diagnostics/grouped_uncertainty.png)

## Ranked Large v2 plan

Ranking below is practical experiment priority, balancing evidence, review effort and cost; expected benefits are hypotheses, not estimated causal gains. Preserve the four-stage design exactly: (1) frozen official Large + head; (2) official initialization + LoRA/head; (3) freeze Stage 2 vision, train time/head; (4) freeze inherited vision/time, train weather/geo encoders, concatenate-then-gate and new head. Do not jointly unfreeze Stage 3/4 representations as part of this plan.

| Rank | Controlled change | Evidence / expected benefit | Complexity and incremental GPU cost | Interpretability |
|---|---|---|---|---|
| 1 | Training-only group-cross-fit calibration protocol | Higher LoRA ranking but lower positive margins; can address operating point without backbone expansion; no guaranteed recall/FPR improvement | Low code, high split discipline; inference/head-only pilot ~0.6–0.8 GPU-h for four smaller 20-epoch cached-head fits, using existing official frozen features (reserve 2 h), before any full LoRA cross-fit | Strong if teacher/fold exclusions and provenance are enforced |
| 2 | Weak weights ×0.5, with baseline total-weight normalization | Human weight share 26.0→41.3%, all soft examples retained; directly tests teacher dominance | Low implementation; one complete fixed-stage run ~3.61 GPU-h at v1 measured mix, reserve conservative v1 budget | Strong one-factor supervision comparison |
| 3 | Human-smoke weight ×3.187 in a separate arm | Raises soft-positive mass fraction 21.5→30.9%; possible recall gain with FP cost | Low; another ~3.61 measured GPU-h; do not combine initially with rank 2 | Strong, but four human smoke training groups limit generalization |
| 4 | Repeated seeds and additional independently verified event/absence coverage | Four human positive test components, universal Otay misses, shared-camera/teacher effects | Same-model three-seed study ~10.83 GPU-h total before cross-fitting; human evidence effort dominates | Highest value for credible comparisons; not an architecture change |
| 5 | Single-factor higher-resolution or deterministic multi-crop study | Actual few-pixel Otay plumes; some regression frames still conspicuous | Medium; 448 doubles each side: 4× tokens, up to 16× attention-pair work, not a measured end-to-end multiplier; re-extract frozen caches and measure memory/throughput first | Useful visibility test, but more costly than calibration/supervision |
| 6 | Longer temporal span, regularized fusion or modality-dropout training, separate arms | Sparse independent event variation and sensitivity to scene/site; temporal objective already flat | Medium; Stage 3/4-only repeats ~0.77 GPU-h for Stage 3+4, ~1.02 h including one final evaluation, provided predecessor hashes/caches unchanged | Maintain frozen lineage; a new head makes stages representational comparisons, not causal feature additions |
| 7 | Longer training / focal loss | No held-out learning curve or late temporal/fusion improvement; uncertain targets make focal emphasis risky | 30/40 epochs add nominal 50%/100% training work; unsupported benefit | Lowest priority now |

Costs are extrapolations from v1 accounting (mixed A100/A40, small batches), not new throughput measurements or resource guarantees. V1 measured Stage 1 0.406 h, Stage 2 2.189 h, Stage 3 0.500 h, Stage 4 0.266 h, final evaluation 0.249 h = **3.610 GPU-h**. The archived frozen-head epoch total is 702.6 seconds; four three-quarter-size fits extrapolate to ~0.59 GPU-h before loading and prediction overhead, motivating the 0.6–0.8 h pilot estimate. Full four-stage four-fold cross-fitting would conservatively require up to roughly 13.4 training GPU-h plus fold inference (four full-v1 training-runtime equivalents; actual folds are smaller), not the cached-head pilot: Stage 2 must be independently trained within each fold. Reuse of a LoRA representation already exposed to the held-out calibration event is not honest representation-level cross-fitting. Three seeds quantify optimization variation but cannot substitute for new events. Retain conservative reviewed reservations rather than scheduling to exact measured minima.

### Minimal sequence, one factor at a time

1. Lock v1, current splits, raw outputs and this diagnosis. Predeclare training-side component folds, teacher/context exclusions, calibration objective, operating rule, class/provenance metrics and seed. Add per-epoch **training-side** human/pseudo losses, class residual summaries, gate distributions and train-group cross-fit curves; do not select using current final test.
2. Do a cached frozen-head calibration feasibility pilot on training components only. Keep the fixed 20-epoch schedule and prospectively set the primary operating threshold to 0.5 after training-side calibration. Assess regularization/fold stability and negative-group coverage; document any training-side holdout protocol as a v2 development change. No final test is used for threshold selection.
3. Run a faithful v1-control and weak-weight ×0.5 arm through the same four frozen stages, with identical seeds, exposure/update counts and calibration protocol. Control learning-rate scale through total-weight normalization. Freeze the plan before the single exploratory test comparison. Preserve separate human and pseudo summaries, raw 0.5 metrics and predeclared calibrated metrics.
4. If training-side results justify further work, test human-smoke weighting **or** resolution in a separate arm. Add seeds for promising comparisons. Do not simultaneously change epochs, LR, LoRA rank, temporal span and fusion regularization. Reserve a genuinely independent event-level benchmark for final confirmation.

This task recommends the plan; **none of these training experiments was launched**. No Giant extension is needed to interpret the present failure.

## Reproduction and validation

Numeric outputs, per-image error indexes, group summaries, uncertainty resamples, supervision calculations, inspection notes and probe bindings are under [diagnostics_v1](../../experiments/dinov2_large/diagnostics_v1/README.md). Scripts are separate from training and never select a test operating threshold. The archived approved dataset and all Large v1 files remain unchanged.

```bash
.venv/bin/python scripts/diagnose_dinov2_large.py --review-root /Users/mmiovski/Downloads/FireSight_Reviewer_A
.venv/bin/python scripts/document_large_visual_review.py
.venv/bin/python scripts/summarize_large_probe.py
.venv/bin/pytest -q
```

The first command can omit `--review-root` to reproduce numeric diagnostics without private imagery. The inspection-notes script requires the unchanged local Reviewer A package. The probe script requires the archived checksum-verified frozen caches, compact checkpoints, Torch 2.8 and an allocated device; its output directory must be new. Original test predictions remain the authoritative metrics; probe outputs do not replace them.

Validation completed:

- **526 passed, 4 skipped** locally (40 existing dependency/deprecation warnings). Four skips require the isolated Torch runtime unavailable on the Mac. Eight focused diagnostic tests also pass on Delta; real inference probe 24137112 completed 0:0.
- Tests cover tied-score AP, fixed-threshold/ranking distinction, invalid curve inputs, soft-target weight mass, paired component resampling and cohort guards. Full original test metrics reproduce for all four models and all provenance cohorts. New scripts compile; whitespace checks pass.
- **143/143** published v1 inventory payloads remain SHA-identical. All 17 dataset payload checks pass (42,416 index rows); the approved dataset manifest SHA remains `80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202`. Probe checkpoint hashes match the v1 compact audit; its 39 inputs are unchanged before/after, and both transferred output hashes match Delta.
- The 667 original human test images decode and match source hashes; 24 diagnostic examples and plots were visually inspected. No source JPEG, annotation, dataset allocation, checkpoint, or old v1 result was changed. No training, Giant experiment, remote deletion, commit or push occurred. The only submitted job was the bounded read-only cached-feature inference probe.

The completed diagnosis supports a controlled Large v2 development study. It does not support claims of improved operational fire detection, calibrated deployment probabilities, independent test-label accuracy on pseudo observations, or additional benefit from Giant.
