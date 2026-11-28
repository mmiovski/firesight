# Final Ablation Configurations

| Directory | Experiment |
| --- | --- |
| `two_split/` | V1, original supervision |
| `large_v2/arm_a_control/` | V2 control, original supervision |
| `large_v2/arm_b_weak_half/` | V2 pseudo raw weights multiplied by 0.5 with total-mass normalization |

Each directory contains `image.yaml`, `image_lora.yaml`, `temporal_lora.yaml`, and `full_lora_gate.yaml` in execution order. All use the shared `v4_two_split` dataset, seed 20261113, 20 fixed epochs, and threshold 0.5.

Stage 2 initializes independently from official pretrained weights. Stage 3 freezes Stage 2 vision and LoRA. Stage 4 freezes Stage 3 vision and temporal state. All later heads are new.

These are the exact historical configurations, including original deployment paths. Use copies with explicit local dataset, model, cache, parent-checkpoint, and calibration-policy paths for a new deployment. Keep separate arm roots and preserve the pinned dataset identity. See the [artifact guide](../../experiments/README.md) for dependency restoration and the dry-run training command.
