# Large v2 controlled supervision

See [experiment plan](../../../reports/experiments/dinov2_large_v2_plan.md).

`plan.json` pins the approved dataset, all eight config hashes, the arm-specific paths and exact loss scaling. `calibration_policy.json` records why valid teacher-independent training-component calibration is unavailable and locks raw threshold 0.5. `validation.json` records preparation checks. Training outputs stay on Delta, outside Git.

No v1 artifact is modified. Arm A reproduces v1 settings; Arm B changes only pseudo supervision to one half and a training-only global objective normalizer. Raw human weights/labels and all soft targets are preserved. Five human training components contain 762 human labels, all exposed to the original teacher; calibration candidates remain not fitted. This is not resolved by calibrating in-sample predictions.

Submission is an explicit one-time operation using `scripts/submit_large_v2.py`. It writes a durable receipt for every accepted or ambiguous submission and never polls jobs. Do not run it again to recover an ambiguous acceptance. Both arms use separate final-checkpoint lineage; final Arm B evaluation waits for both its Stage 4 and Arm A evaluation. Actual job receipts, logs and exact released source snapshots remain under the documented Delta project manifest paths and local `.cache/large_v2/`.
