# Workflow Entry Points

Run commands from the repository root after installing FireSight. Use each entry point's `--help` for required paths and safeguards. Data-producing commands write to ignored storage and require the acquired inputs or explicit source access.

| Step | Entry Points | Purpose |
| --- | --- | --- |
| Discover And Acquire | `figlib_inventory.py`, `figlib_acquire.py`, `figlib_acquire_run.py`, `figlib_delta_transfer.py` | Bounded source discovery, resumable transfers, independent destination verification |
| Environmental Sources | `auxiliary_full.py`, `hpwren_negative_pilot.py` | Weather, geographic sources, candidate absence footage |
| Event Evidence | `figlib_group_events.py`, `resolve_incidents.py`, `finalize_incident_resolution.py` | Provisional event resolution and leakage guards |
| Extract And Validate | `prepare_figlib.py`, `assess_prepared_figlib.py` | Integrity, decoding, timestamps, duplicates, eligibility |
| Review And Import | `render_review_packets.py`, `build_human_review_packages.py`, `import_human_review.py`, `adjudicate_labels.py` | Blinded review evidence and authoritative human labels |
| Align Human Data | `build_multimodal.py`, `validate_multimodal.py` | Weather, terrain, land cover, causal context, source bindings |
| Label And Expand | `automatic_label_figlib.py`, `revise_automatic_eligibility.py`, `build_expanded_multimodal.py` | Binary teacher, confidence flags, full-corpus feature alignment |
| Allocate Final Splits | `build_two_split.py`, `validate_two_split.py` | Test-priority grouping, duplicate suppression, soft supervision |
| Restore Pretraining | `prepare_dinov2.py` | Hash-pinned official source and backbone |
| Train Fixed Stages | `train_fixed_ablation.py`, `run_ablations.py`, `submit_large_v2.py` | Plan by default, explicit execution authorization required |
| Evaluate | `predict_final_checkpoint.py`, `evaluate_combined_test.py`, `evaluate_large_v2.py` | Final-epoch predictions, provenance-stratified scores |
| Inspect Completed Results | `reproduce_results.py` | Local checksum verification and metric replay without model execution |

`configs/multimodal.yaml` and `multimodal_delta.yaml` describe the human-data preparation parent. Their earlier partitions and modes are intermediate construction settings, not the final experimental allocation. `configs/two_split.yaml` defines the final allocation. The only completed experiment configurations are under `configs/ablations/two_split/` and `configs/ablations/large_v2/`.

`verify_dinov2_checkpoint_archive.py` supports compact export and integrity checks from original checkpoints. `verify_large_v2_release.py` guards deployed Slurm jobs. Supporting acquisition and review helpers remain because the final workflow depends on their source evidence and decisions.
