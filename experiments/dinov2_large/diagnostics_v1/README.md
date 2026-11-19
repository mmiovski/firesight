# Large v1 diagnostic outputs (no retraining)

Read the [diagnostic report](../../../reports/experiments/dinov2_large_diagnostics.md). This directory is separate from the immutable `../v1/` publication. New work is intentionally uncommitted for review.

- `metrics.csv`, `probability_quantiles.csv`, `roc_pr_points.parquet`, `fixed_threshold_grid.csv`: all 7,928 archived test observations, separated into human, pseudo and combined references. The fixed grid 0.1–0.9 is descriptive; no threshold or calibrator is selected/fitted.
- `human_error_index.parquet`, `stratified_errors.csv`, `paired_changes.csv`: joined predictions, camera/sequence/component, source-offset, weather completeness, location and temporal-coverage diagnostics. Labels are unchanged.
- `grouped_uncertainty.json`, `leave_one_group_out.csv`: conditional six-component uncertainty and omission sensitivity. Components are not independently confirmed physical events.
- `supervision.json`, `training_dynamics.csv`: training-only loss-weight/target-mass calculations and archived 20-epoch objective trends. Weight scenarios do not predict new model performance.
- `visual_review_selection.parquet`, `visual_inspection_notes.json`, `human_photometric_proxies.csv`, `viewing_crops.json`: 24 deterministic AI diagnostic inspections, 667 source-hash/decode checks, and approximate viewing crops. No new ground truth or smoke segmentation. Imagery is separately credited in the report.
- `cached_probe/`: 95,492 **inference-only** rows from existing frozen feature caches and compact checkpoints; source hashes before/after, Slurm job 24137112 accounting, and the execution script. No training, optimizer/backward call, checkpoint or cache write. Original probabilities remain authoritative; Stage 2 probe uses FP32 cached vision whereas original Stage 2 used BF16 vision.
- `probe_consistency.csv`, `probe_sensitivity.csv`, `gate_summaries.csv`: exact/precision-variant comparison to original predictions, all reported stress tests, and learned gate summaries. These are not retrained ablations or causal importance measures.
- `training_endpoint_scores.csv`, `training_residual_proxy.csv`: **in-sample** training endpoint checks, kept separate from held-out results. Margin residuals `w*(p−q)` are inference proxies, not archived training gradient norms.
- `archive_integrity.json`, `input_binding.json`, `probe_transfer_verification.json`: all 143 v1 inventory payloads unchanged, all archived metrics reproduced, dataset binding and Delta-output SHA verification.
- `local_tests.txt`, `delta_tests.txt`, `validation.json`, `diagnostic_checksums.json`: reproducible validation and output/source inventory.

From the repository root:

```bash
.venv/bin/python scripts/diagnose_dinov2_large.py
# Optional private original-image review package:
.venv/bin/python scripts/diagnose_dinov2_large.py --review-root "$HOME/Downloads/FireSight_Reviewer_A"
.venv/bin/python scripts/document_large_visual_review.py --review-root "$HOME/Downloads/FireSight_Reviewer_A"
# Reuse the saved inference-only probe; does not run a model:
.venv/bin/python scripts/summarize_large_probe.py
.venv/bin/pytest -q tests/test_large_diagnostics.py
```

The first command reproduces numeric outputs without Torch, Delta or private images. Plots require the project's `reports` extra. Actual probe replay needs Torch 2.8, the recorded cache/checkpoint paths (or an explicit restored archive mapping), and a **new** output directory. `scripts/probe_large_fusion.py --help` describes inputs. No network retrieval or training occurs inside these analysis scripts. The saved Slurm script records historical Delta paths/resources, not an instruction to submit another job.
