# DINOv2-Large v2: controlled supervision experiment

Authorized design, 2026-11-18. No claim of v2 improvement is made before execution. The [v1 diagnosis](dinov2_large_diagnostics.md) and all 143 immutable v1 payloads are preserved. This release prepares two independent four-stage chains and one final evaluation per arm. It creates no Giant experiment or monitoring automation.

## Fixed cohort and single changed factor

Approved dataset: `v4_two_split`, manifest SHA-256 `80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202`. Each arm uses **15,945 training** observations (762 human / 15,183 weak) and the identical **7,928 combined test** observations (667 human / 7,261 pseudo references). Dataset files, splits, labels, targets, images and feature normalization are unchanged. Test labels are unavailable to the training runner and do not choose calibration, hyperparameters, epochs or checkpoints.

| Quantity | Arm A: reproduction/control | Arm B: weak half |
|---|---:|---:|
| Human raw weight | 1 | 1 |
| Pseudo multiplier | 1 | 0.5 |
| Original weight sum | 2,927.931515919 | 2,927.931515919 |
| Attenuated weight sum | 2,927.931515919 | 1,844.965757960 |
| Global objective multiplier | 1 | **1.586984204605** |
| Normalized effective weight sum | 2,927.931515919 | 2,927.931515919 |
| Human share of effective objective mass | 26.025% | 41.302% |
| Weighted soft-positive fraction | 21.470% | 21.969% |

For each minibatch, `L = Z × mean(w_base × s × BCE(binary_logit_margin, q))`, where `s=1` for humans and the arm multiplier for pseudo rows. `Z = sum_train(w_base) / sum_train(w_base × s)`, computed **once over training rows**, never per minibatch or from test. Raw human weights/targets are unchanged; the single global multiplier applies to the objective, including human terms. Effective human contribution is therefore increased relative to pseudo supervision, as mathematically required when preserving the original total scale. All weak examples and original soft probabilities remain. Arm A skips multiplication by one in the actual loss path; its logits and gradients match the legacy path in deterministic fixtures.

Both arms retain 20 epochs, seed 20261113, batch two, workers four, original LR 3e-4 / LoRA 1e-4, decay .01, clipping 1, rank 8/alpha 16, 224 letterboxing/banner masking, four causal frames over three minutes, 24 UTC-hour weather context, existing geographic features and concatenate-then-gate fusion. No class reweighting, sampler, resolution, temporal span, threshold search or early stopping is introduced. Hardware/library differences can prevent bitwise reproduction across actual GPU jobs despite identical settings; actual devices and execution times are recorded.

## Calibration: audited fallback, not test fitting

The [training-side audit](../../experiments/dinov2_large/v2_supervision/calibration_policy.json) uses only current training observations and immutable teacher-training identity evidence. All **762/762 human training observations** were in the existing teacher's fitting set, across all five current human components (four containing smoke). Each component-held-out student fit would still receive pseudo targets from a teacher exposed to that held component. The teacher's historical OOF calibration does not make its final pseudo targets fold-specific. No independently valid OOF student prediction set exists for the fixed targets.

Therefore **bias-only and strongly regularized Platt candidates are NOT FITTED**, and calibrated results are explicitly unavailable. The declared objective for a valid future candidate comparison is training-side held-out Brier, favoring bias-only on ties, regularization .1, with threshold 0.5 after calibration. Current arms use **raw probability at fixed 0.5**, as authorized. No in-sample logits, historical validation/test labels, or current test labels substitute for valid held-out evidence. Building fold-specific teachers and replacing targets would be another experiment and is not performed here.

Audit folds also check temporal context against held component membership. Dataset leakage groups preserve known duplicate/event associations; uncertain physical identities and shared cameras remain limitations, not newly independent events. Calibration primitives and failure guards are covered by synthetic tests; no real-data calibration optimization occurs in these chains.

## Independent stage lineage and retained outputs

Configurations: `configs/ablations/large_v2/arm_a_control/` and `arm_b_weak_half/`. Output base:

`/work/hdd/bidb/mmiovski/firesight/experiments/dinov2_large_v2_supervision_20261118/`

Each arm has its own directory, stages, logs and representation cache:

1. `image`: official frozen pretrained Large; only head trained.
2. `image_lora`: independent official pretrained initialization; LoRA and head trained. Stage 1 is a scheduling dependency, not initialization.
3. `temporal_lora`: load **that arm's** final Stage 2 LoRA, freeze vision; train temporal encoder/new head.
4. `full_lora_gate`: load **that arm's** final vision/time, freeze both; train weather/geographic encoders, gate/new head.

Cross-arm, legacy, non-final, wrong-dataset and incomplete predecessor states are rejected. Cache keys bind source, dataset, representation and row membership. Only official unsupervised frozen vision caches are copied into the new arm caches to avoid redundant extraction. No learned v1 representation is used as a new arm's trained predecessor; v1 caches remain untouched. Each epoch checkpoint is retained with an immutable `epoch-NNNN.pt` link, alongside normal `latest.pt`/`final.pt`; there is no test-based checkpoint selection.

Per epoch, `training_diagnostics.json` records human/pseudo and binary-reference strata; normalized weight mass; positive/negative soft BCE contributions; predicted probability quantiles; human-component online Brier/BCE; gradient norms/clipping; and temporal/weather/geographic gate means and saturation. These are **online pre-update training forwards with dropout active**, not held-out calibration or endpoint generalization estimates. Instrumentation reuses the existing forward, consumes no additional RNG and introduces no optimization steps. Standard training histories preserve convergence/epoch timing; results bind configs, parent hashes, dataset identity, actual GPU, peak CUDA memory and Slurm job ID.

## Predetermined evaluation

Each final evaluation uses only the four fixed 20-epoch checkpoints, preserves raw predictions and reports accuracy, precision, recall, F1, AUROC, average precision, confusion matrices, Brier/ECE, provenance-specific and component/event summaries. The v1 archive is compared with each arm. Arm B's evaluation also waits for Arm A's evaluation to produce paired A/B/v1 tables and six-human-component conditional uncertainty; test results do not alter any job or checkpoint.

The human cohort is already examined and exploratory. Pseudo/combined metrics measure model-reference agreement, not independent smoke accuracy or true-label calibration. Small numbers of human event components, upstream teacher exposure, uncertain physical event/camera identities, current-site proxies and single-human labeling limit conclusions. Conditional component-bootstrap intervals are descriptive; no frame-independent significance claim is intended. Certified false alarms per camera-hour and independently verified onset delay remain unavailable.

## Execution and stopping rule

Each arm submits `image → image_lora → temporal_lora → full_lora_gate → evaluation` using Slurm `afterok`. The arms can train independently. Arm B evaluation additionally depends on successful Arm A evaluation for a complete joint comparison. Submission records persist before/after every `sbatch`, prohibit duplicate reruns, and stop without retries on ambiguous acceptance. No `squeue`, polling, monitor or recurring worker is used by the submission tool.

All jobs use `bidb-delta-gpu`, one GPU from `gpuA40x4,gpuA100x4`, eight CPUs and 48 GB RAM:

| Job within each arm | Reservation |
|---|---:|
| Stage 1 | 2 h |
| Stage 2 | 7 h |
| Stage 3 | 2.5 h |
| Stage 4 | 1.25 h |
| Final evaluation | 2 h |

Total conservative reservation: **29.5 GPU-hours across ten jobs**. V1's two-chain runtime extrapolation is ~7.22 GPU-hours before additional logging/checkpoint overhead; it is not a new performance measurement or guarantee. Setup requires ≥8 GiB free HDD headroom. Logs, final outputs and all epoch checkpoints remain on Delta; no dataset/model/cache deletion or mirroring is performed. Temporary Delta storage is not a durable export.

Source is committed/pushed and synchronized into an immutable commit-named release before submission. Runtime guards verify source/config checksums, the fixed calibration policy, dataset payloads and official model artifacts. Exact job IDs/dependencies/scripts/config hashes and release identity are recorded in the submission receipt under the Delta project manifest directory and local `.cache/large_v2/`. After Slurm accepts both chains, the agent reports those IDs and **stops without monitoring or waiting**. The user will monitor manually and provide results for later analysis.

Validation evidence is summarized in [validation.json](../../experiments/dinov2_large/v2_supervision/validation.json); detailed setup receipts and large future training outputs are outside Git. No v2 result is claimed at preparation time.
