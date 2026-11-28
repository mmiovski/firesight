# DINOv2-Large v2: completed controlled-supervision results

Analysis and export verified on 2026-11-28. Training release: `ee1504d0cc38569fa437773e320482efb649af47`. The original Large v1 experiment remains unchanged. No new training, threshold optimization, checkpoint selection or calibration fitting was performed for this analysis.

## Findings

Halving pseudo supervision **relative to human supervision** improves the adapted models on this previously examined human test cohort, but worsens the frozen baseline. Arm B versus A gains 7, 10 and 9 net smoke detections for LoRA, temporal and fusion, with no additional human-reference false positives in these adapted stages. All versions still miss every one of Otay Mountain’s 36 human smoke frames at 0.5. The best descriptive human F1 is Arm A’s frozen baseline (0.7665), rather than an adapted or multimodal model.

The intervention partially addresses the conservative adapted predictions; it does not establish general improvement, a multimodal advantage or operational readiness. Six correlated held-out human components, one training seed, a single human annotation source, historical teacher exposure and an already examined test set limit inference. Training-side calibration was invalid under the fixed targets, so **calibrated results are unavailable**, not silently replaced by test fitting.

## Completion and experimental controls

All ten jobs are `COMPLETED`, exit `0:0`. Every stage has 20 consecutive history entries, 159,460 optimizer steps, all 20 retained epoch checkpoints, final/latest restart files, complete training diagnostics, results, test predictions and checksum bindings. Both final evaluation receipts are complete. The archive includes 160 epoch checkpoints plus final/latest files; hard links are retained where supplied. All saved cohort/component scores and the completed A/B/v1 comparison table were independently reproduced from predictions.

Both arms use the identical SHA-verified `v4_two_split` dataset (`80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202`): **15,945 train** (762 human, 15,183 pseudo) and **7,928 test** (667 human, 7,261 pseudo). There is no validation split. The human test has 139 smoke/528 absence observations; pseudo references have 783 smoke/6,478 absence observations. Fixed seed 20261113, 20 epochs, batch two, learning rates, preprocessing, causal four-frame context, 24-hour weather context, masks, architecture, optimizer, clipping and final-checkpoint rule match. Executed checkpoint-bound configurations equal the submitted release configurations; A/B differences are only declared supervision/arm identity and owned paths.

Frozen-stage lineage and tensor equality were checked against the actual original checkpoints and official architecture. Stage 1 trains only the head (133,506 parameters). Stage 2 independently starts from official pretrained Large and trains LoRA/head (919,938); Stage 1 is only its scheduling predecessor. Stage 3 inherits its own arm’s final Stage 2 vision, freezes it, and trains temporal/head (460,930). Stage 4 inherits and freezes that arm’s vision/temporal parameters, training weather/geospatial encoders, gate/new head (97,410). Optimizer membership excludes frozen parameters. Compact exports retain every required learned tensor, with bitwise-identical parameter round-trips and exact predecessor equality. These export checks are CPU tensor/schema checks; no new GPU forward comparison was run.

Arm B keeps raw human weights 1 and multiplies raw pseudo weights by 0.5, then applies the predeclared global normalizer **1.586984204605**. Total effective weight stays 2,927.931515919; human objective share rises 26.025%→41.302%. Thus effective human coefficients increase 58.70%, and effective pseudo coefficients become 0.7934921023 of control. This is a relative-supervision intervention with constant total mass, not a 50% reduction of the entire objective. Targets and all uncertain examples remain unchanged.

Arm A is a repeat control, not a claim of bitwise v1 reproduction. Its observed variation versus v1 (for example human LoRA AUROC 0.8956 versus 0.9193) is important context: GPU/library execution, BF16 and stochastic optimization can differ despite fixed configuration/seed. There are no repeated seeds to estimate training-run variability.

## Human-reference results (667 observations)

Fixed raw-probability threshold 0.5. Rows are observations, not independent incidents. AP denotes average precision. Confusion entries are TN/FP/FN/TP (equivalent to the full matrix `[[TN, FP], [FN, TP]]`).

| Version | Stage | Accuracy | Precision | Recall | F1 | AUROC | AP | TN/FP/FN/TP |
|---|---|---|---|---|---|---|---|---|
| v1 | 1 Frozen | 0.9160 | 1.0000 | 0.5971 | 0.7477 | 0.8818 | 0.8039 | 528/0/56/83 |
| v1 | 2 LoRA | 0.8741 | 1.0000 | 0.3957 | 0.5670 | 0.9193 | 0.8213 | 528/0/84/55 |
| v1 | 3 Temporal | 0.8771 | 1.0000 | 0.4101 | 0.5816 | 0.9110 | 0.7967 | 528/0/82/57 |
| v1 | 4 Fusion | 0.8651 | 1.0000 | 0.3525 | 0.5213 | 0.9138 | 0.8059 | 528/0/90/49 |
| A | 1 Frozen | 0.9205 | 0.9886 | 0.6259 | 0.7665 | 0.8917 | 0.8098 | 527/1/52/87 |
| A | 2 LoRA | 0.8726 | 1.0000 | 0.3885 | 0.5596 | 0.8956 | 0.7683 | 528/0/85/54 |
| A | 3 Temporal | 0.8681 | 1.0000 | 0.3669 | 0.5368 | 0.8796 | 0.7477 | 528/0/88/51 |
| A | 4 Fusion | 0.8681 | 1.0000 | 0.3669 | 0.5368 | 0.8828 | 0.7527 | 528/0/88/51 |
| B | 1 Frozen | 0.9085 | 0.9875 | 0.5683 | 0.7215 | 0.8827 | 0.7997 | 527/1/60/79 |
| B | 2 LoRA | 0.8831 | 1.0000 | 0.4388 | 0.6100 | 0.9088 | 0.8084 | 528/0/78/61 |
| B | 3 Temporal | 0.8831 | 1.0000 | 0.4388 | 0.6100 | 0.8974 | 0.7957 | 528/0/78/61 |
| B | 4 Fusion | 0.8816 | 1.0000 | 0.4317 | 0.6030 | 0.8991 | 0.7959 | 528/0/79/60 |

![Human comparison](figures/dinov2_large_v2/human_comparison.png)

## Pseudo-reference results (7,261 observations)

These measure agreement with the existing automated labeling system, **not independently verified smoke accuracy**. Their near-perfect scores must not outweigh the human-reference errors.

| Version | Stage | Accuracy | Precision | Recall | F1 | AUROC | AP | TN/FP/FN/TP |
|---|---|---|---|---|---|---|---|---|
| v1 | 1 Frozen | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 6478/0/0/783 |
| v1 | 2 LoRA | 0.9992 | 1.0000 | 0.9923 | 0.9962 | 1.0000 | 1.0000 | 6478/0/6/777 |
| v1 | 3 Temporal | 0.9986 | 1.0000 | 0.9872 | 0.9936 | 1.0000 | 1.0000 | 6478/0/10/773 |
| v1 | 4 Fusion | 0.9981 | 1.0000 | 0.9821 | 0.9910 | 1.0000 | 1.0000 | 6478/0/14/769 |
| A | 1 Frozen | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 6478/0/0/783 |
| A | 2 LoRA | 0.9985 | 0.9987 | 0.9872 | 0.9929 | 1.0000 | 0.9999 | 6477/1/10/773 |
| A | 3 Temporal | 0.9983 | 0.9987 | 0.9860 | 0.9923 | 1.0000 | 0.9999 | 6477/1/11/772 |
| A | 4 Fusion | 0.9985 | 0.9974 | 0.9885 | 0.9929 | 1.0000 | 0.9999 | 6476/2/9/774 |
| B | 1 Frozen | 0.9975 | 0.9775 | 1.0000 | 0.9886 | 1.0000 | 1.0000 | 6460/18/0/783 |
| B | 2 LoRA | 0.9994 | 1.0000 | 0.9949 | 0.9974 | 1.0000 | 1.0000 | 6478/0/4/779 |
| B | 3 Temporal | 0.9993 | 1.0000 | 0.9936 | 0.9968 | 1.0000 | 1.0000 | 6478/0/5/778 |
| B | 4 Fusion | 0.9992 | 1.0000 | 0.9923 | 0.9962 | 1.0000 | 1.0000 | 6478/0/6/777 |

## Combined results (7,928 observations)

Pseudo references comprise 91.59% of this cohort. High combined scores are dominated by model-reference agreement; they do not certify smoke detection, fire-free hours or independent event detection.

| Version | Stage | Accuracy | Precision | Recall | F1 | AUROC | AP | TN/FP/FN/TP |
|---|---|---|---|---|---|---|---|---|
| v1 | 1 Frozen | 0.9929 | 1.0000 | 0.9393 | 0.9687 | 0.9956 | 0.9844 | 7006/0/56/866 |
| v1 | 2 LoRA | 0.9886 | 1.0000 | 0.9024 | 0.9487 | 0.9925 | 0.9778 | 7006/0/90/832 |
| v1 | 3 Temporal | 0.9884 | 1.0000 | 0.9002 | 0.9475 | 0.9953 | 0.9809 | 7006/0/92/830 |
| v1 | 4 Fusion | 0.9869 | 1.0000 | 0.8872 | 0.9402 | 0.9948 | 0.9794 | 7006/0/104/818 |
| A | 1 Frozen | 0.9933 | 0.9989 | 0.9436 | 0.9704 | 0.9967 | 0.9863 | 7005/1/52/870 |
| A | 2 LoRA | 0.9879 | 0.9988 | 0.8970 | 0.9451 | 0.9938 | 0.9747 | 7005/1/95/827 |
| A | 3 Temporal | 0.9874 | 0.9988 | 0.8926 | 0.9427 | 0.9942 | 0.9763 | 7005/1/99/823 |
| A | 4 Fusion | 0.9875 | 0.9976 | 0.8948 | 0.9434 | 0.9947 | 0.9774 | 7004/2/97/825 |
| B | 1 Frozen | 0.9900 | 0.9784 | 0.9349 | 0.9562 | 0.9965 | 0.9844 | 6987/19/60/862 |
| B | 2 LoRA | 0.9897 | 1.0000 | 0.9111 | 0.9535 | 0.9910 | 0.9749 | 7006/0/82/840 |
| B | 3 Temporal | 0.9895 | 1.0000 | 0.9100 | 0.9529 | 0.9927 | 0.9760 | 7006/0/83/839 |
| B | 4 Fusion | 0.9893 | 1.0000 | 0.9078 | 0.9517 | 0.9923 | 0.9755 | 7006/0/85/837 |

## Calibration and probability distributions

No valid fitted calibrator exists for either v2 arm: `UNAVAILABLE_UPSTREAM_TEACHER_EXPOSURE`, both bias-only and regularized Platt candidates `NOT_FITTED`. All 762 human training observations influenced the teacher producing the fixed pseudo targets; ordinary student cross-fitting would retain that upstream exposure. No test labels were used for calibration or threshold selection. V1 also uses raw 0.5. The following Brier/log-loss/ECE values are descriptive human-reference probability diagnostics, not recalibrated scores. Ten-bin ECE is bin-dependent and does not replace Brier/AP/ranking analysis. Full pseudo and combined diagnostics are in `analysis/metrics.csv`; their values describe reference agreement only.

| Version | Stage | Brier ↓ | Log loss ↓ | ECE ↓ | Median p(smoke), smoke references |
|---|---|---|---|---|---|
| v1 | 1 Frozen | 0.0843 | 0.2868 | 0.0665 | 0.6095 |
| v1 | 2 LoRA | 0.0964 | 0.3118 | 0.0878 | 0.4173 |
| v1 | 3 Temporal | 0.0980 | 0.3169 | 0.0768 | 0.4225 |
| v1 | 4 Fusion | 0.0981 | 0.3222 | 0.0804 | 0.4163 |
| A | 1 Frozen | 0.0824 | 0.2778 | 0.0716 | 0.6753 |
| A | 2 LoRA | 0.1011 | 0.3264 | 0.0805 | 0.3882 |
| A | 3 Temporal | 0.1070 | 0.3437 | 0.0915 | 0.3707 |
| A | 4 Fusion | 0.1053 | 0.3400 | 0.0829 | 0.3750 |
| B | 1 Frozen | 0.0854 | 0.2942 | 0.0671 | 0.6179 |
| B | 2 LoRA | 0.0953 | 0.3137 | 0.0663 | 0.4698 |
| B | 3 Temporal | 0.0978 | 0.3229 | 0.0679 | 0.4484 |
| B | 4 Fusion | 0.0965 | 0.3203 | 0.0611 | 0.4450 |

Arm B raises adapted smoke-reference medians versus A (LoRA 0.388→0.470, temporal 0.371→0.448, fusion 0.375→0.445), but all remain below 0.5. It lowers adapted human Brier/ECE, while its frozen baseline is worse on F1, Brier and recall. LoRA AUROC/AP improve relative to A but remain below v1 LoRA; temporal/fusion rankings also improve versus A yet remain below v1. Improvements are not simply universal ranking gains.

![Human reliability](figures/dinov2_large_v2/human_reliability.png)

## Weighting intervention and paired errors

| Stage | Δ recall (pp) | Δ F1 (pp) | Smoke corrected/regressed | Human FP A→B | Δ AUROC | Δ Brier |
|---|---|---|---|---|---|---|
| 1 Frozen | -5.76 | -4.51 | 0/8 | 1→1 | -0.0090 | +0.0030 |
| 2 LoRA | +5.04 | +5.04 | 8/1 | 0→0 | +0.0132 | -0.0057 |
| 3 Temporal | +7.19 | +7.32 | 10/0 | 0→0 | +0.0178 | -0.0092 |
| 4 Fusion | +6.47 | +6.62 | 9/0 | 0→0 | +0.0163 | -0.0088 |

Arm B frozen loses eight A smoke detections, with the same one human false positive; pseudo false positives rise from zero to 18. B LoRA corrects eight A smoke errors but regresses one (net +7). Temporal corrects ten with no regressions; fusion corrects nine with no regressions. Against v1, B gains 6/4/11 net smoke detections for LoRA/temporal/fusion, but loses four for frozen. Detailed image keys, paired decisions, probabilities and source provenance are preserved in `analysis/joined_test_predictions.parquet` and `paired_decisions.csv`.

Within Arm B, temporal corrects one LoRA smoke error and creates another (net zero: 61 TP each); fusion loses one (60 TP). Human F1 is 0.610/0.610/0.603 for LoRA/temporal/fusion. Arm A temporal loses three LoRA detections, and fusion changes no human binary decisions. V1 temporal gains two over LoRA but fusion loses eight. No consistent incremental temporal or weather/geospatial benefit is demonstrated by these stage comparisons.

## Event/leakage-component analysis

The human subset has four smoke-containing FIgLib components plus two absence-only HPWREN components. Physical incident identities/deployments remain provisional; these are not six independently certified wildfire events. Both HPWREN components (252 and 114 frames) have zero human false positives in all models. The one frozen A/B human FP is in the Mt. San Miguel sequence.

| Sequence/component | Smoke n | v1 TP stages 1/2/3/4 | A TP stages 1/2/3/4 | B TP stages 1/2/3/4 |
|---|---|---|---|---|
| 20180725_Cranston_hp-n-mobo-c | 37 | 30/12/11/9 | 29/12/11/11 | 25/12/13/13 |
| 20160604_FIRE_rm-n-mobo-c | 40 | 35/34/33/33 | 37/34/33/33 | 36/35/35/35 |
| 20160619_FIRE_om-e-mobo-c | 36 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| 20180706_FIRE_sm-n-mobo-c | 26 | 18/9/13/7 | 21/8/7/7 | 18/14/13/12 |

Otay Mountain (`alloc4-c565ce28f6b01af0`, `20160619_FIRE_om-e-mobo-c`) remains **0/36 TP for every stage/version**, although within-sequence rankings are above chance. Reweighting did not solve its absolute probability suppression at the fixed threshold. Tiny smoke scale, domain/viewpoint effects and weak-target bias remain hypotheses from the earlier diagnostic review, not newly proven causes. No onset timestamp, label or operating threshold was changed.

B−A LoRA gains come from Mt. San Miguel (+6 TP) and Red Mountain (+1), with Cranston unchanged. Temporal gains Cranston +2, Red Mountain +2, Mt. San Miguel +6. Fusion gains +2/+2/+5. Otay contributes no improvement. Group metrics/AP and known source associations are preserved in `analysis/group_metrics.csv`; absent groups with no positives have undefined AUROC rather than invented event-detection scores.

![Group recall](figures/dinov2_large_v2/group_recall.png)

## Historical development exposure within the human cohort

The saved teacher binding distinguishes **zero direct teacher-fitting overlap with the 667 human test images or their six current components** from development exposure. Of those 667, **397 were former teacher-development/validation references** and 270 were historical teacher test references (`test_used_for_selection=false`). The historical test has nevertheless been examined in subsequent v1/v2 analyses and is not a fresh untouched benchmark. Separately, 203 teacher-fitting observations are now excluded student anchors in three **pseudo-test components**, not 203 of the 667 human evaluation images. This limits pseudo/combined independence. All 762 current human training examples were teacher-fitting examples, which is why student training-side cross-fit calibration cannot simply reuse the fixed pseudo targets. The preserved binding SHA and component/identity audit are in `analysis/teacher_exposure.json` and `provenance/teacher_model_binding.json`.

The following is a descriptive partition of the unchanged 667-human cohort, not a new split or selection rule. Every original metric for these historical portions is in `analysis/historical_human_cohorts.csv`.

| Version | Stage | Former dev 397 recall | Former dev F1 | Historical test 270 recall | Historical test F1 | Historical test AUROC |
|---|---|---|---|---|---|---|
| v1 | 1 Frozen | 0.8030 | 0.8908 | 0.4110 | 0.5825 | 0.8386 |
| v1 | 2 LoRA | 0.6515 | 0.7890 | 0.1644 | 0.2824 | 0.9597 |
| v1 | 3 Temporal | 0.6970 | 0.8214 | 0.1507 | 0.2619 | 0.9504 |
| v1 | 4 Fusion | 0.6061 | 0.7547 | 0.1233 | 0.2195 | 0.9540 |
| A | 1 Frozen | 0.8788 | 0.9280 | 0.3973 | 0.5686 | 0.8507 |
| A | 2 LoRA | 0.6364 | 0.7778 | 0.1644 | 0.2824 | 0.9489 |
| A | 3 Temporal | 0.6061 | 0.7547 | 0.1507 | 0.2619 | 0.9466 |
| A | 4 Fusion | 0.6061 | 0.7547 | 0.1507 | 0.2619 | 0.9468 |
| B | 1 Frozen | 0.8182 | 0.8926 | 0.3425 | 0.5102 | 0.8321 |
| B | 2 LoRA | 0.7424 | 0.8522 | 0.1644 | 0.2824 | 0.9551 |
| B | 3 Temporal | 0.7273 | 0.8421 | 0.1781 | 0.3023 | 0.9425 |
| B | 4 Fusion | 0.7121 | 0.8319 | 0.1781 | 0.3023 | 0.9450 |

B−A LoRA gains all seven net detections in the former development portion and **none** in the historical 270. Temporal gains eight former-development detections and two historical-test detections; fusion gains seven and two. On the historical test, B LoRA remains 12/73 smoke detections (16.44% recall); temporal/fusion reach 13/73 (17.81%), versus A’s 11/73. This concentration materially weakens a broad generalization claim despite improvements in the primary 667 pooled score.

## Statistical reliability

Images are not treated as independent trials. The paired analysis uses the same 667 observations and **1,024 exact ordered stratified cluster resamples** of four smoke-containing and two absence-only components. Models use identical resamples, preserving within-component correlation. These are conditional 95% percentile descriptive intervals, not population-valid confidence claims: only four positive components are represented, their physical independence is uncertain, a single seed was trained, the cohort has been examined repeatedly, and no multiplicity adjustment was applied.

| Stage | B−A F1 interval (pp) | B−A recall interval (pp) | B−A AUROC interval |
|---|---|---|---|
| 1 Frozen | [-7.35, -1.20] | [-11.11, -1.32] | [-0.0267, +0.0053] |
| 2 LoRA | [+0.00, +16.22] | [+0.00, +15.79] | [-0.0160, +0.0479] |
| 3 Temporal | [+2.35, +18.74] | [+1.38, +16.95] | [-0.0231, +0.0865] |
| 4 Fusion | [+2.35, +16.22] | [+1.38, +14.41] | [-0.0179, +0.0779] |

The observed-group resampling supports the direction of B’s temporal/fusion recall/F1 gains and frozen regression; the LoRA interval reaches zero. Every A/B AUROC interval includes zero. This does not demonstrate a reproducible treatment effect on new wildfire populations or other random seeds. Full v1/A/B and within-arm paired intervals are in `analysis/grouped_uncertainty.json`; no frame-level significance test or test-optimized threshold is substituted.

## Training dynamics and loss attribution

Online diagnostics reuse pre-update training forwards with dropout active. They are not endpoint inference, held-out calibration or generalization estimates. Per-stratum weighted loss, soft-positive/negative terms, human-group online Brier, probabilities, gradients and gates remain available in the original histories. The following final-epoch table separates human/pseudo contributions from the **irreducible entropy of soft pseudo targets**. Excess is approximately BCE−weighted target entropy, with small mixed-precision/serialization rounding. It is a probability-fit diagnostic, not a gradient-importance or causal explanation.

| Arm | Stage | Human weighted BCE sum | Pseudo weighted BCE sum | Pseudo entropy floor sum | Total excess sum | Human unweighted mean BCE |
|---|---|---|---|---|---|---|
| A | 1 Frozen | 31.7530 | 1018.4958 | 1014.9015 | 35.3473 | 0.0416706 |
| A | 2 LoRA | 32.0582 | 1018.6307 | 1014.9015 | 35.7874 | 0.0420712 |
| A | 3 Temporal | 23.1834 | 1016.9444 | 1014.9015 | 25.2263 | 0.0304245 |
| A | 4 Fusion | 15.9273 | 1016.3092 | 1014.9015 | 17.3350 | 0.020902 |
| B | 1 Frozen | 50.8584 | 807.5437 | 805.3163 | 53.0858 | 0.0420567 |
| B | 2 LoRA | 29.2956 | 808.8513 | 805.3163 | 32.8306 | 0.0242256 |
| B | 3 Temporal | 0.0007 | 806.6752 | 805.3163 | 1.3596 | 5.50434e-07 |
| B | 4 Fusion | 0.0000 | 806.2815 | 805.3163 | 0.9652 | 3.68158e-08 |

Arm A’s batch-mean entropy floor is approximately 0.063650; B’s is 0.050506. B’s lower absolute objective therefore mostly reflects the changed supervision mixture, not directly better test performance. At the final temporal/fusion epochs B’s human online BCE is near zero while held-out recall remains 43–44%: a pronounced training/generalization gap. A retains nonzero human online loss, especially positive examples. Pseudo entropy dominates raw BCE even when pseudo probabilities are fitted well, so raw loss shares alone do not establish gradient dominance.

| Version | Stage | Epoch 1 | Epoch 20 | Mean 11–15 | Mean 16–20 | Late loss decrease |
|---|---|---|---|---|---|---|
| v1 | 1 Frozen | 0.074993 | 0.065991 | 0.067033 | 0.066352 | +1.015% |
| v1 | 2 LoRA | 0.071329 | 0.065559 | 0.065555 | 0.065226 | +0.501% |
| v1 | 3 Temporal | 0.064202 | 0.063762 | 0.063772 | 0.063766 | +0.011% |
| v1 | 4 Fusion | 0.064044 | 0.063726 | 0.063733 | 0.063727 | +0.010% |
| A | 1 Frozen | 0.074967 | 0.065867 | 0.066900 | 0.066399 | +0.749% |
| A | 2 LoRA | 0.070379 | 0.065895 | 0.064324 | 0.064885 | -0.872% |
| A | 3 Temporal | 0.066471 | 0.065232 | 0.065296 | 0.065204 | +0.140% |
| A | 4 Fusion | 0.065517 | 0.064737 | 0.064986 | 0.064940 | +0.070% |
| B | 1 Frozen | 0.068339 | 0.053835 | 0.055382 | 0.055104 | +0.503% |
| B | 2 LoRA | 0.061593 | 0.052565 | 0.055246 | 0.051595 | +6.609% |
| B | 3 Temporal | 0.051031 | 0.050591 | 0.050600 | 0.050592 | +0.016% |
| B | 4 Fusion | 0.050961 | 0.050567 | 0.050573 | 0.050568 | +0.011% |

B LoRA’s final-five-epoch objective improves by ~6.61% over epochs 11–15, while B temporal/fusion improve only ~0.0155%/~0.0109%. A temporal/fusion improve ~0.140%/~0.0704%; A LoRA is noisy and its final-five mean worsens ~0.87%. None of these training curves provides a held-out epoch-selection rule. More epochs alone are not supported as a remedy for the frozen-stage generalization gap. The fixed final checkpoints remain authoritative.

![Training losses](figures/dinov2_large_v2/training_losses.png)

Final-epoch online fusion gates:

| Arm | Representation | Mean gate | Fraction <0.05 or >0.95 |
|---|---|---|---|
| A | temporal | 0.4758 | 40.15% |
| A | weather | 0.0519 | 82.92% |
| A | geo | 0.0591 | 74.45% |
| B | temporal | 0.5063 | 40.95% |
| B | weather | 0.0288 | 90.93% |
| B | geo | 0.0292 | 91.88% |

B’s weather/geographic gate means are ~0.029, lower than A’s ~0.052/~0.059; ~91% of those B gate entries lie outside [0.05,0.95]. Given these small nonnegative mean gates, this is consistent with strong environmental suppression. Gate magnitude is not a causal feature-importance measure and can interact with representation scaling. No new intervention/ablation was run to establish causation.

## Resource consumption

| Job | State | Exit | Elapsed minutes | Peak training CUDA GiB | Device |
|---|---|---|---|---|---|
| 24139747 | COMPLETED | 0:0 | 13.18 | 1.152 | NVIDIA A40 |
| 24139748 | COMPLETED | 0:0 | 143.75 | 2.059 | NVIDIA A100-SXM4-40GB |
| 24139749 | COMPLETED | 0:0 | 28.03 | 1.170 | NVIDIA A100-SXM4-40GB |
| 24139750 | COMPLETED | 0:0 | 17.08 | 1.164 | NVIDIA A100-SXM4-40GB |
| 24139751 | COMPLETED | 0:0 | 10.95 | — | evaluation: allocated GPU |
| 24139752 | COMPLETED | 0:0 | 13.05 | 1.152 | NVIDIA A40 |
| 24139753 | COMPLETED | 0:0 | 134.33 | 2.059 | NVIDIA A100-SXM4-40GB |
| 24139754 | COMPLETED | 0:0 | 27.15 | 1.170 | NVIDIA A100-SXM4-40GB |
| 24139755 | COMPLETED | 0:0 | 16.88 | 1.164 | NVIDIA A100-SXM4-40GB |
| 24139756 | COMPLETED | 0:0 | 10.43 | — | evaluation: allocated GPU |

All jobs requested one GPU, 8 CPUs and 48 GB host RAM under `bidb-delta-gpu`. Total elapsed one-GPU allocation: **6.9142 GPU-hours**, versus 29.5 reserved GPU-hours. Arm A: 3.5500; B: 3.3642. These include evaluations, exclude queue time and are not energy measurements. CUDA peaks reset after cache preparation and describe training-loop allocation, not complete-job maximum memory; evaluation peak CUDA was not instrumented. Raw batch-step host RSS is retained in accounting. V1 used ~3.6103 GPU-hours for one chain, with different cache/setup conditions; this is not a controlled throughput benchmark.

## Export, reproducibility and publication

The Mac export has **528 SHA-256-verified payloads**, 1,746,847,816 logical bytes (1,636,431,744 unique source-inode bytes). The transfer bundle is 1,449,805,700 bytes, SHA-256 `914aecb798e1627d32b748d5416149d725fe4e610cd7371f5ee4cdae2fd0857f`. Every transferred artifact was checked independently against the source inventory after safe extraction. All eight compact checkpoints, original final/latest/epoch restart files, optimizer/RNG states, feature caches, predictions, metrics, histories, diagnostics, all 20 Slurm stdout/stderr logs, submitted scripts, code/configuration snapshots, metadata, official dependency identity and derived dataset features are preserved.

Full Mac archive: `/Users/mmiovski/Downloads/firesight/artifacts/experiments/dinov2_large/v2_ee1504d_20261128/`. Delta runs: `/work/hdd/bidb/mmiovski/firesight/experiments/dinov2_large_v2_supervision_20261118/`; Delta export: `/projects/bidb/mmiovski/firesight/manifests/exports/dinov2_large/v2_ee1504d_20261128/`. Original Mac/Delta data and artifacts are retained. The existing local v1 official pretrained backbone/source archive supplies the identical dependencies; no redundant backbone download was needed.

Published package: `experiments/dinov2_large/v2/`, including eight compact inference checkpoints, original prediction/result/history/diagnostic files, all metrics/AP/confusion/calibration tables, conditional uncertainty, group errors, configuration and source provenance, checksums and reproduction instructions. Original optimizer-bearing/epoch checkpoints, representation caches and the transfer bundle remain in the full local archive rather than Git. The package references the existing immutable `v1/data/v4_two_split` derived data and official model dependencies. Raw source images/ERA5/USGS downloads and credentials are not published.

Measured storage: full Mac archive **3,197,124,677 logical / 3,098,099,712 allocated bytes**, including the retained compressed transfer bundle; Delta completed-run allocation **1,537,658,880 bytes** and new export allocation **1,479,249,920 bytes**. The small public package is approximately 38.4 MB. `provenance/storage.json` records exact measurement scope and free Mac space. All 143 original v1 payloads and both local official pretrained dependency files were reverified unchanged; 187 archived release source files match the independently retained original submission manifest. All ten submitted script hashes and dependency receipts match. All 528 Delta source payloads were also rehashed unchanged after export.

Reproduction commands and input requirements are documented in the package README. `scripts/analyze_large_v2_results.py` audits the complete archive; `scripts/reproduce_large_v2_metrics.py` replays the public package without Torch, images or Delta. Both preserve the raw fixed-threshold policy. Tests and actual storage receipts are in `provenance/`. Local tests: 554 passed/5 skipped; focused Delta tests: 46 passed. Detailed logs are preserved. Full real-data replay validates all 36 version/stage/cohort rows and exact observation identities. Skipped local tests require unavailable local Torch; corresponding freezing/instrumentation tests run on Delta.

## Recommendations and remaining limitations

1. **Prioritize a controlled Large improvement** before treating scale as the solution. B’s adapted recall improvement is promising, but the frozen baseline remains substantially stronger at the fixed operating point. A future separately approved study should address tiny-plume representation/resolution, supervision/teacher shift and generalization, with an independent training-side calibration design and repeated seeds/groups. Do not choose a new threshold or schedule from this already examined test set.
2. **Keep Giant as a bounded research extension, not a claimed remedy.** A matched Large-versus-Giant frozen-feature pilot could test whether capacity improves small-smoke ranking, using a newly fixed protocol and adequate resources. The current evidence does not show that greater capacity will resolve Otay, label provenance or suppressed environmental utility. It favors Large diagnosis/improvement first, with Giant as a secondary complementary hypothesis; no Giant job or acquisition was launched.
3. **Improve independent evaluation evidence** before operational claims: more distinct held-out fires/cameras, human-confirmed small-plume cases, genuinely independent benchmark review and continuous fire-free intervals. Pseudo references cannot establish smoke accuracy; image absence cannot certify fire-free camera-hours. Verified false alarms per camera-hour and independently grounded onset delay remain unavailable. Forty-two shared cameras mean this is not camera-held-out evaluation. Historical camera/current-site proxies, coarse weather and land-cover/terrain applicability also limit environmental conclusions.

This analysis and export do not modify any trained checkpoint, dataset, label, split or prior result. No additional training or remote deletion is authorized or performed.
