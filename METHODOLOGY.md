# Methodology

## Initial Exploration and Data Acquisition

FireSight combines fixed-camera smoke imagery with environmental context to test whether information beyond a single image improves wildfire detection. The study uses [FIgLib](https://www.hpwren.ucsd.edu/FIgLib/) because its camera sequences include the transition around publisher-marked smoke references. Directory names and reference offsets provide useful search evidence, but do not establish independent wildfire identities or verified image labels.

The archive audit accounted for 526 original sequence records. It acquired 524 nonempty archives, excluded the unresolved CoolFire filename anomaly, and identified one empty GilmanFire placeholder. Downloads passed source-identity, size, SHA-256, gzip, tar-safety, and membership checks. Sequential Mac staging and checksum-verified Globus transfers kept local storage bounded. Independent destination verification preceded staging cleanup.

Malformed publisher links sometimes concealed valid frame names. Corrections required exact filename membership, unchanged source identity, and preserved evidence. The BernardoFire exception retained literal malformed names only after member-level hashes proved the documented aliases. ResortFire event ambiguity, WitchCreek paired onset references, and BernardoFire offset ambiguity remained scientific holds. Raw preservation did not resolve their annotations.

Additional [HPWREN](https://www.hpwren.ucsd.edu/) images supplied candidate smoke-absence observations. Candidate intervals were reviewed for smoke, timing, camera continuity, and incident overlap. An absence label describes the reviewed image. It does not certify the intervening footage as fire-free.

[ERA5-Land hourly time series](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries) provide consistent retrospective weather across historical events. Acquisition covered 33 grid nodes. [USGS 3DEP](https://www.usgs.gov/3d-elevation-program) terrain and [Annual NLCD](https://www.usgs.gov/centers/eros/science/annual-national-land-cover-database) land cover provide landscape context without learning camera identity directly. Geographic acquisition covered 36 terrain sites and 396 annual land-cover patches.

SOJR required a pre-staged official 3DEP tile after service exports failed. The selected 1/3 arc-second tile has approximately 10 m native spacing, NAD83 horizontal coordinates, and NAVD88 elevations in metres. Its derived 65×65 patch matches the requested service geometry in EPSG:3857. Resampling does not create additional terrain detail. Survey dates and vertical-datum comparability remain source-specific.

## Data Preparation and Labeling

### Image Integrity and Review

Extraction produced 41,669 decoded FIgLib images and one separately recorded zero-byte member. Pixel hashing identified 41,110 distinct decoded arrays. Encoded hashes, decoded-pixel hashes, camera timestamps, sequence relationships, and event evidence informed duplicate and leakage groups. Matching content was not counted as independent acquisition evidence.

Reviewer A supplied 1,668 original observations across FIgLib and HPWREN, followed by 505 targeted revisions and consistency reviews. The follow-up revises existing observations rather than adding 505 independent samples. Provenance retains reviewer identity, confidence, uncertainty, original labels, and revisions. Reviewer B's submission is AI-assisted evidence and contributes neither an independent human vote nor inter-rater agreement.

### Automatic Binary Labeling

A regularized one-logit classifier on frozen DINOv2-Large features extended the human annotations to the complete decoded FIgLib corpus. Uncertain human annotations were excluded from binary fitting. The classifier predicts smoke or no smoke for every decoded image, with a separate probability and uncertainty assessment. Human labels remain authoritative.

The labeler selected regularization from a fixed grid using its historical validation partition. Leave-one-training-component-out Platt calibration and held-out precision/recall checks informed selective confidence thresholds. Minimum sample and component counts, a precision target of 0.95, and a Wilson lower-bound requirement guarded against apparently precise selections supported by very little evidence. Feature-support checks and isolated temporal flips flagged uncertainty without rewriting predictions.

This teacher-development validation is distinct from the final four-stage experiments, which use no validation partition. High teacher confidence indicates agreement with this learned reference, not independently verified smoke visibility.

### Final Dataset Allocation

The final index contains 42,416 observations, including 41,669 FIgLib images and 747 HPWREN candidates. A requested uncertain-image training pool was reconciled against reserved evaluation components, weather contexts, and duplicates. Low confidence alone did not remove a training observation.

| Partition | Human Labels | Pseudo Labels | Total | No Smoke | Smoke |
| --- | --- | --- | --- | --- | --- |
| Training | 762 | 15,183 | 15,945 | 14,962 | 983 |
| Combined Test | 667 | 7,261 | 7,928 | 7,006 | 922 |

Pseudo-label class counts use the teacher's binary prediction. Training instead retains its continuous smoke probability as a soft target. The remaining 18,543 indexed observations are either explicitly excluded or unused. Allocation records distinguish event/context conflicts, duplicate suppression, and observations outside the requested pools.

Human training targets have weight 1. For a pseudo target with smoke probability \(p\), the initial weight is

\[
w = 0.25\left(0.25 + 0.75|2p-1|\right).
\]

Each out-of-support, isolated-flip, or scientific-hold flag multiplies the weight by 0.5, with a floor of 0.01. This retains uncertain data while reducing its influence. A weak training inclusion does not promote an uncertain observation to definitive evaluation evidence.

## Multimodal Alignment

### Weather and Geographic Features

Each image receives the 24 hourly ERA5-Land observations ending at the last completed UTC hour before capture. This avoids using an unfinished hour containing future information. Nearest acquired 0.1-degree grid nodes map camera sites to weather observations.

Eight variables represent air temperature, dew point, wind components, surface pressure, precipitation, surface solar radiation, and shallow soil moisture. Native units are retained. Small negative precipitation or radiation values and other invalid observations are masked without clipping or fabricating replacement measurements. Normalization uses unique training grid-hour observations, so overlapping windows do not repeatedly weight the scaler.

Terrain is reprojected to a local UTM grid for elevation, slope, and aspect summaries. Bilinear reprojection requires valid source support. Annual NLCD uses the preceding local event year, fixed within a sequence, to avoid changing landscape context across frames. Terrain summaries, land-cover fractions, and coverage measures form 27 geographic features.

Current camera-site coordinates act as explicit proxies where historical deployments are not verified. Location and timing holds remain visible in metadata. Weather and geographic masks accompany the features, and unavailable normalized inputs are set to zero only after masking. This permits the same evaluation cohort across all four stages without claiming complete observations.

### Image Sequences and Split Controls

Image inputs use 224×224 aspect-preserving letterboxing, ImageNet normalization, and a fixed top-2.5-percent banner mask. Original pixels are unchanged. Four-frame causal windows target offsets of −180, −120, −60, and 0 seconds, with at most 30 seconds of backward matching tolerance. Missing frames carry masks and ages rather than future substitutes.

Split components join duplicate content, camera/epoch matches, known physical-event relationships, and existing leakage edges. Evaluation takes precedence when assignments conflict. Shared evaluation weather contexts are reserved, and duplicate selection prefers human evidence before a deterministic image-key order.

The result has 184 training and 117 test leakage components, with no cross-partition image, pixel-duplicate, or component overlap. These components are not all independently established wildfire events. Forty-two cameras occur in both partitions, so this is not a camera-held-out experiment.

All four stages use the same 15,945 training and 7,928 test anchors. Missingness differs. Complete weather covers 6,552 training and 3,800 test observations, while geographic values cover 14,238 and 7,330. Four actual temporal frames are available for 14,915 training and 7,150 test anchors. Masks preserve the common comparison cohort.

## Model Architecture

The visual encoder is official [DINOv2 ViT-L/14](https://github.com/facebookresearch/dinov2), pinned to source commit `7764ea0f912e53c92e82eb78a2a1631e92725fc8`. Its 1,024-dimensional representation supports a compact downstream model without fitting a large visual backbone from scratch.

| Stage | Initialization and Frozen Representations | Newly Trained Components | Trainable Parameters |
| --- | --- | --- | --- |
| Frozen Image | Official pretrained encoder, frozen | Classification head | 133,506 |
| LoRA | Official pretrained encoder, base weights frozen | Rank-8 LoRA and head | 919,938 |
| Temporal | Trained Stage 2 vision and LoRA, frozen | Temporal GRU and new head | 460,930 |
| Gated Fusion | Trained Stage 3 vision and temporal state, frozen | Weather GRU, geographic encoder, gate, new head | 97,410 |

LoRA uses alpha 16 in the joint query/key/value projection of all 24 transformer blocks. Stage 2 starts independently from official pretrained weights rather than inheriting the Stage 1 head.

The temporal GRU maps image representations, frame masks, and ages to 128 features. A weather GRU maps eight values and eight masks per hour to 64 features. The geographic encoder maps 27 values and their masks to 32 features. Stage 4 concatenates these into 224 features, applies a learned sigmoid gate elementwise, and classifies the gated representation. This makes contextual modulation explicit without allowing later stages additional visual adaptation.

Each classification head uses layer normalization, a 128-unit hidden layer, GELU, dropout 0.1, and two output logits. Binary cross-entropy uses their smoke-minus-no-smoke difference. Frozen representations stay in evaluation mode and are cached where practical. Strict parent-checkpoint bindings and tensor comparisons verify inheritance and freezing.

## Initial V1 Experiment

All four stages ran for 20 fixed epochs with seed 20261113, batch size 2, AdamW, head learning rate 0.0003, LoRA learning rate 0.0001, weight decay 0.01, and gradient clipping at 1. The loss is the fixed-batch mean of per-image weighted binary cross-entropies. There is no uncertainty class, class-balancing sampler, early stopping, or test-based checkpoint selection.

Each stage uses its final epoch checkpoint. The raw decision threshold stays at 0.5. Test evaluation occurs after training, with separate human-reference, pseudo-reference, and combined summaries. These controls make stage differences interpretable without adapting the schedule to favorable test scores.

## Diagnostic Analysis and Motivation for V2

V1's high combined scores contrasted with substantial missed smoke on human references. Diagnostics examined probability distributions, event-level errors, training losses, gate responses, image resizing, and the contribution of pseudo supervision. The Otay Mountain component exposed a persistent failure shared by all stages.

Pseudo labels dominated the number of training observations. Their soft targets could encourage conservative probabilities while preserving agreement with the teacher. V2 reduced their influence to test this explanation directly. It retained the architecture and 20-epoch schedule because changing capacity or duration simultaneously would confound the intervention. Adapted temporal and fusion losses had also largely plateaued, so longer training lacked a clear diagnostic justification.

## Controlled V2 Experiment

Arm A retains the original weights. Arm B multiplies pseudo-label weights by 0.5 and then applies one global normalizer to preserve the original total objective weight. Human raw weights remain 1, while their effective objective share increases from approximately 26.0 to 41.3 percent. Arm B's normalizer is approximately 1.586984, making effective pseudo weights approximately 0.793492 of control and effective human weights approximately 1.586984 of control.

Both arms preserve targets, splits, architecture, seed, optimizer, batch size, schedule, checkpoint policy, and inherited-stage freezing. Per-arm caches prevent cross-arm representation reuse. V2 adds online training diagnostics without extra optimization exposure.

A proposed student calibrator was not fitted. All current human training anchors had upstream teacher-fitting exposure, preventing the intended independent student cross-fitting procedure with the fixed teacher targets. Both arms retain raw probabilities and threshold 0.5. Reported Brier scores and reliability curves describe calibration quality without implying an applied calibrator.

## Methodological Limitations

The 667 human test observations come from one human reviewer and only six leakage components, four containing smoke. The cohort was previously examined, and 397 observations had served teacher development while 270 had served its historical test. None of these 667 images or their components directly entered teacher fitting, but the set is not a fresh confirmatory benchmark.

Pseudo-reference scores measure teacher agreement. Current-site proxies, partially missing environmental data, low-resolution inputs, scientific holds, and single-seed training constrain interpretation. Image-level smoke absence does not support false alarms per independently certified camera-hour, and sparse onset evidence does not support a reliable corpus-wide detection-delay claim.
