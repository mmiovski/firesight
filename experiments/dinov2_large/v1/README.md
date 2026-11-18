# DINOv2-Large fixed-stage experiment, version 1

Training commit: `18ff39b35d90afa620e2e68b40da1ec9bba6c8b8`. Archive ID: `v1_18ff39b_20261118`.
The full measured report is [dinov2_large_results.md](../../../reports/experiments/dinov2_large_results.md).
This experiment is distinct from any future Giant extension. No Giant code or training is included.

## Contents and immutable inputs

- `models/`: four compact inference checkpoints (original heads and required inherited LoRA/temporal weights). No optimizer or duplicate pretrained base.
- `data/v4_two_split/`: complete original approved derived dataset, including original all-row index, labels/probabilities/weights, weather/geographic tensors and masks, causal windows, scalers and hashes. These are derived features, not raw source imagery/ERA5/USGS downloads.
- `data/manifests/`: allocation decisions, train/test manifests, provenance and source grid/site/year bindings.
- `configs/`: exact training configurations. Historical Delta paths are retained as provenance, not silently rewritten.
- `results/`: all original 20-epoch histories, predictions, bindings, per-reference metrics and result metadata.
- `analysis/`: independently reproduced metrics/tables and verification results.
- `provenance/`: submission scripts, logs, accounting, configuration/code snapshots and inference verification.
- `artifact_inventory.*`: source/destination paths, byte sizes, SHA-256 and publication decisions for every transferred artifact.

Historical preparation receipts retain their original pre-execution flags; completed `results/*/result.json` and final accounting establish completion. Compact/original SHA links allow public metric replay without the private optimizer-bearing final files.

## Reproduce metrics and figures without Delta, imagery or PyTorch

From the repository root:

```bash
python3.11 -m venv .venv-reproduction
.venv-reproduction/bin/pip install -e '.[dev,reports]'
.venv-reproduction/bin/python - <<'PYCODE'
from firesight.evaluation.experiment_archive import reproduce_evaluation
print(reproduce_evaluation('experiments/dinov2_large/v1/data/v4_two_split',
                           'experiments/dinov2_large/v1/results'))
PYCODE
```

For the full archived layout, recreate all figures/tables with:

```bash
.venv-reproduction/bin/python scripts/analyze_dinov2_experiment.py  --archive /path/to/v1_18ff39b_20261118 --output /path/to/new-analysis-directory
```

`reference` fields separate 667 single-human labels from 7,261 pseudo references. Pseudo/combined results are agreement with model-generated references, not independent accuracy. Threshold stays 0.5. There is no validation phase or post-hoc tuning. False alarms per certified camera-hour and independent onset delay are unavailable.

## Reconstruct trained models

Use Python 3.11 with the recorded PyTorch 2.8 environment (see `provenance/checkpoint_audit.json`), and repository `training` dependencies. `dependencies/model_sources.json` is the **exact** metadata file expected by checkpoint bindings; preserve its bytes instead of regenerating timestamps.

1. Copy that file into a model directory.
2. Restore the matching official `dinov2-source.zip` and `dinov2_vitl14_pretrain.pth` from the verified Mac archive, or obtain them from the URLs in that file and verify the recorded SHA-256. The backbone is 1,217,586,395 bytes and is intentionally not in Git.
3. Extract the checksum-verified official ZIP into that model directory, preserving the `dinov2-7764ea0f912e53c92e82eb78a2a1631e92725fc8/` tree.
4. Load the compact checkpoint:

```python
from firesight.models.inference_checkpoint import load_inference_checkpoint
model, provenance = load_inference_checkpoint(
    'experiments/dinov2_large/v1/models/full_lora_gate.pt', '/path/to/model-directory')
model.eval()
```

All four compact files include their inherited representation weights, so a separate Stage 2 or 3 checkpoint is **not needed for inference**. Training lineage/parent hashes remain recorded. Input batches use the published feature schema and preprocessing; inference does not need old absolute training paths. Original final/latest checkpoints, optimizer/RNG state and full feature caches remain in the local archive for training-resume reproduction.

The full image corpus and original auxiliary inputs remain on Delta. End-to-end training or image-level inference requires restoring those image paths or an explicit new path mapping; raw images are not in this publication. Archived predictions suffice for exact metric reproduction. Re-training on different GPU/library versions need not be bitwise identical; only one seed was run. The recorded environment snapshot was taken at export time, not retroactively logged at every training step.

## Attribution and retention

Data courtesy of HPWREN, University of California San Diego (https://www.hpwren.ucsd.edu/). Retain the [HPWREN conditions](https://www.hpwren.ucsd.edu/cc.html), applicable [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) noncommercial terms, and FIgLib citation ([Dewangan et al., FIgLib & SmokeyNet, *Remote Sensing* 14(4),1007, 2022](https://doi.org/10.3390/rs14041007)). Labels, derived features and experimental summaries are modifications; no HPWREN endorsement is implied. ERA5-Land: Copernicus Climate Change Service/ECMWF, [DOI 10.24381/ee82e357](https://doi.org/10.24381/ee82e357), CC BY 4.0. USGS 3DEP and Annual NLCD provenance/public-domain acknowledgements are preserved. Official DINOv2 source is Apache 2.0; its license is retained separately and does not replace source-data conditions.

Required HPWREN publication statement: "HPWREN data are not intended to be used as a decision-making tool, or as a replacement for such tools."

The versioned local archive is `artifacts/experiments/dinov2_large/v1_18ff39b_20261118/`. No Mac or Delta dataset, environment, cache, checkpoint or result is deleted. Delta retention continues until all experiments/extensions and exports are finished and the owner explicitly authorizes cleanup.
