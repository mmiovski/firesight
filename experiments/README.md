# Experiment Artifacts

## Layout

```text
dinov2_large/
├── diagnostics_v1/          # Probability, error, gate, and supervision analyses
├── v1/
│   ├── data/v4_two_split/   # Shared final catalog, arrays, splits, checksums
│   ├── data/manifests/      # Allocation, grouping, and source evidence
│   ├── dependencies/       # Official DINOv2 specification and notices
│   ├── models/             # Four compact inference checkpoints
│   ├── results/            # Predictions, metrics, bindings, training histories
│   ├── analysis/           # V1 summary tables
│   ├── figures/
│   ├── provenance/         # Checkpoint audit and resource accounting
│   └── CHECKSUMS.json
└── v2/
    ├── compact/            # Four checkpoints and audit per arm
    ├── run/                # Per-arm predictions, metrics, histories, diagnostics
    ├── analysis/           # All-version comparison tables and figures
    ├── provenance/         # Teacher exposure, calibration policy, experiment plan
    ├── dataset_reference.json
    └── CHECKSUMS.json
```

The final configurations live once in [configs/ablations](../configs/ablations/README.md). V2 references the shared v1 dataset rather than duplicating its arrays. Each version's checksum manifest covers its curated payload. Original result JSON, predictions, arrays, and model bytes are unchanged. Historic absolute paths inside result bindings describe their original producers and are not live dependencies for metric replay.

## Reproduce The Results

From the repository root after installing the base and development dependencies.

```bash
python scripts/reproduce_results.py --output outputs/reproduced
```

Use a new or empty output directory. This verifies both payload inventories and the 17-file dataset, checks original-to-compact model hashes, validates fixed 20-epoch histories and arm equivalence, recomputes saved metrics from all predictions, and compares the resulting 36 cohort/model rows with the published comparison. It performs no fitting, inference, or remote access. Grouped uncertainty and teacher-exposure analyses are also regenerated.

The shared dataset has 42,416 catalog rows, including unused and excluded observations. Its approved subset lists select 15,945 training and 7,928 test anchors. `checksums.json` has SHA-256 `80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202`. `samples.parquet` preserves label provenance, source hashes, original image paths, grouping, and eligibility. `allocation_decisions.parquet` explains exclusions. Raw imagery is not included in Git.

## Restore Model Dependencies

Use Python 3.11 and the original PyTorch 2.8 runtime for model reproduction. The `training` extra installs PyTorch, while `auxiliary` and `terrain` support source-data reconstruction. The archived runtime was Linux/CUDA on Delta. PyTorch 2.8 availability depends on the local platform.

```bash
python -m pip install -e '.[training]'
python scripts/prepare_dinov2.py --output artifacts/pretrained/dinov2-large --extract-source
```

This explicit acquisition command retrieves approximately 1.22 GB of official source and pretrained weights. It uses the [pinned dependency specification](dinov2_large/v1/dependencies/model_sources.json), verifies size and SHA-256, and preserves the exact `model_sources.json` bytes required by the compact checkpoints. Existing conflicting files fail rather than being overwritten.

The official backbone SHA-256 is `d5383ea8f4877b2472eb973e0fd72d557c7da5d3611bd527ceeb1d7162cbf428`. The source ZIP SHA-256 is `04276715cddb29d45d05bff3a6fc132224dc27749b279ac98ad2ce4620e20d48`.

## Load A Compact Checkpoint

```python
from firesight.models.inference_checkpoint import load_inference_checkpoint

model, metadata = load_inference_checkpoint(
    "experiments/dinov2_large/v2/compact/arm_b_weak_half/models/full_lora_gate.pt",
    "artifacts/pretrained/dinov2-large",
)
```

The loader verifies the dependency manifest, official source and backbone, tensor membership, shapes, and training-policy bindings. Each compact file embeds the required learned predecessor representations, so inference needs no separate parent checkpoint. The full pretrained backbone and optimizer are deliberately omitted. The retained checkpoint audits bind each compact file to its original training checkpoint and record the completed export validation.

Use `firesight.data.model_dataset.ModelDataset` for preprocessing, masks, and train-only normalization. Images must be restored at the catalog's recorded native paths, or explicitly remapped in a separately versioned deployment. A review-package image root alone does not contain all pseudo-labeled images. Metric replay does not need those images.

## Inspect Or Reproduce Training

[Final configurations](../configs/ablations/README.md) retain the exact historical settings. Paths for datasets, model dependencies, output caches, parent checkpoints, and the v2 calibration policy must be materialized for a new deployment in copies of those configurations. Preserve the dataset identity and isolated per-arm output roots. Stage 3 requires a completed Stage 2 checkpoint, and Stage 4 requires Stage 3. Original optimizer-bearing checkpoints are required for exact restart, while compact files support inference.

```bash
python scripts/train_fixed_ablation.py --config configs/ablations/two_split/image.yaml
```

This prints a plan without training. Actual execution requires both explicit execution and authorization flags plus a new output path. `run_ablations.py` and `submit_large_v2.py` preserve Slurm chain rendering, with historical deployment paths and runtime guards. `verify_large_v2_release.py` validates a fresh deployment manifest, which must bind the chosen checkout and restored assets. Old release snapshots and machine logs are not part of the curated package.

Exact continuation state and acquisition evidence remain in the existing ignored local archives under `artifacts/`, while the published training commits identify the historical source, v1 `18ff39b35d90afa620e2e68b40da1ec9bba6c8b8`, v2 `ee1504d0cc38569fa437773e320482efb649af47`. These archives are not a dependency of public metric replay. The repository does not include the complete raw corpus or claim bitwise cross-platform retraining.

## Source Notices

DINOv2's [license](dinov2_large/v1/dependencies/DINOv2_LICENSE.txt) and [model card](dinov2_large/v1/dependencies/DINOv2_MODEL_CARD.md) apply to its code and weights. HPWREN imagery retains its attribution and noncommercial terms. ERA5-Land data require Copernicus attribution and dataset terms. USGS datasets retain their source provenance and product metadata. No new license grant for third-party materials is implied.
