# DINOv2-Large v2: controlled supervision, completed

Training commit: `ee1504d0cc38569fa437773e320482efb649af47`. Archive ID: `v2_ee1504d_20261128`.

Full results: [dinov2_large_v2_results.md](../../../reports/experiments/dinov2_large_v2_results.md). Arm A uses original supervision; Arm B multiplies raw pseudo weights by 0.5 with the predeclared global normalization. All eight models completed exactly 20 epochs; there is no test-selected checkpoint or new training in this export.

## Package

- `compact/arm_a_control/` and `compact/arm_b_weak_half/`: four compact checkpoints per arm and original-to-compact audits. All inherited learned representations are embedded. Frozen official pretrained base and optimizer are omitted.
- `run/`: original predictions, result metadata, histories, supervision/gradient/gate diagnostics, evaluation receipts, comparison tables and all Slurm stdout/stderr logs. Original Delta paths are preserved in metadata.
- `analysis/`: reproduced v1/A/B metrics, group errors, probability quantiles, paired changes, conditional component-bootstrap intervals, target-entropy/excess loss analysis, resource records and scientific figures.
- `release/` and `submission/`: exact training source/configuration snapshots and submission provenance. These historical snapshots are evidence; the active analysis implementation is in the repository's current `src/` and `scripts/`.
- `dependencies/`: official DINOv2 source/weight identity, license and model card.
- `provenance/`: transfer verification, complete original artifact inventory, accounting, tests and storage receipts.
- `artifact_inventory.*`: every exported artifact's source path, Mac path, SHA-256 and publication disposition.
- `dataset_reference.json`: references the unchanged, already published `../v1/data/v4_two_split/` derived dataset; raw images are not in Git.
- `CHECKSUMS.json`: SHA-256 of every publication payload except itself.

The complete Mac archive is `/Users/mmiovski/Downloads/firesight/artifacts/experiments/dinov2_large/v2_ee1504d_20261128/`. It also preserves all 160 epoch checkpoints, final/latest optimizer/RNG restart states, representation caches, source bundle and the verified transfer bundle. Delta originals and previous v1 data/results remain intact. The official 1.2 GB backbone/source ZIP already retained in the v1 full Mac archive is reused by identity, rather than duplicated here.

## Reproduce without Delta, images or PyTorch

From the repository root, install the project with its ordinary dependencies (see main README). Then:

```bash
.venv/bin/python scripts/reproduce_large_v2_metrics.py \
  --output /tmp/firesight-large-v2-replay
```

This checks every public payload and the original derived dataset, binds each original prediction to its compact model/source checkpoint, verifies executed configurations and supervision exposure, and reproduces all three versions on exactly 667 human, 7,261 pseudo and 7,928 combined test observations. It never fits calibration, selects thresholds or runs a model. The private full-archive audit additionally verifies every original/epoch checkpoint:

```bash
.venv/bin/python scripts/analyze_large_v2_results.py \
  --archive artifacts/experiments/dinov2_large/v2_ee1504d_20261128 \
  --output /tmp/firesight-large-v2-full-audit
```

The second command also regenerates figures. Install `.[reports]` for Matplotlib. Outputs belong in a new directory; source experiments are unchanged. Historical absolute paths in archived configurations are not silently rewritten.

## Reconstruct inference models

Use the recorded Python 3.11/PyTorch 2.8 environment and the official pretrained source/weights whose SHA-256 values are in `dependencies/model_sources.json`. Restore the exact metadata file, ZIP and pretrained `.pth` from the full v1 Mac archive into a model directory, then extract the official ZIP into its checksum-bound commit directory. See [v1 reconstruction instructions](../v1/README.md).

```python
from firesight.models.inference_checkpoint import load_inference_checkpoint
model, provenance = load_inference_checkpoint(
    'experiments/dinov2_large/v2/compact/arm_b_weak_half/models/full_lora_gate.pt',
    '/path/to/official-model-directory')
model.eval()
```

Each compact file includes all required inherited LoRA/temporal parameters. Use the published feature schema, normalization, preprocessing and masks. Raw image inference requires the acquired native images or an explicit restored path mapping; prediction-based metric replay does not. Export validation checked official architecture shapes, optimizer membership, bitwise tensor round-trips and frozen predecessor identities; no additional GPU forward round-trip was performed for v2.

## Interpretation and attribution

The historical exposure audit preserves 397 former teacher-development human references and 270 historical test references separately within the unchanged 667-human comparison. None of those 667 or their six components were in direct teacher fitting; 203 excluded teacher-fitting anchors instead share three pseudo-test components. No historical portion is promoted to a fresh benchmark.

Human results use a single human reference; pseudo results measure agreement with model-generated references. These are not independent benchmark certification. Raw threshold stays 0.5. Calibration is unavailable because valid training-only student OOF evidence is missing under the fixed teacher targets. No test fitting, threshold search or new training was performed. False alarms per certified camera-hour and independently grounded onset delay remain unavailable. Conditional component-bootstrap intervals do not establish population or across-seed significance.

Retain [v1's attribution and retention conditions](../v1/README.md#attribution-and-retention), including HPWREN/UC San Diego attribution, FIgLib citation and applicable noncommercial CC BY-NC 4.0 terms; Copernicus/ECMWF ERA5-Land and USGS provenance; and the supplied official DINOv2 license. These are derived research artifacts, not original publisher annotations or endorsed operational outputs.

Required HPWREN publication statement: "HPWREN data are not intended to be used as a decision-making tool, or as a replacement for such tools."

Do not delete Delta or Mac artifacts. No additional training, Giant experiment or automated monitoring was launched.
