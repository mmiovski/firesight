# FireSight

FireSight studies wildfire smoke detection from fixed-camera imagery, recent weather, terrain, and land cover. The research asks whether adapting a pretrained visual model, adding short image sequences, and adding environmental context improve detection over a frozen image encoder.

Smoke can occupy only a few pixels and resemble clouds, haze, or glare. Camera and event differences make generalization more demanding than agreement with automatically generated labels.

## Study Overview

The completed study uses DINOv2-Large in four controlled stages.

| Stage | Representation | Trained Components |
| --- | --- | --- |
| 1 | Frozen pretrained vision | Classification head |
| 2 | Pretrained vision with LoRA | LoRA adapters and classification head |
| 3 | Frozen Stage 2 vision | Temporal encoder and new head |
| 4 | Frozen Stage 3 vision and temporal state | Weather and geographic encoders, concatenate-then-gate fusion, new head |

FIgLib supplies wildfire imagery. HPWREN supplies candidate negative imagery. ERA5-Land provides hourly weather, while USGS 3DEP and Annual NLCD provide terrain and land cover. Human annotations supervise an automatic binary labeler and remain distinguishable from its predictions.

The initial experiment, v1, tested all four stages. Diagnostics motivated v2, a controlled comparison of original pseudo-label weights against weights multiplied by 0.5.

## Key Results

These findings use the 667 human-labeled test images and a fixed decision threshold of 0.5.

- The frozen DINOv2-Large baseline achieved the strongest human-reference F1, reaching 0.748 in v1 and 0.767 in v2 Arm A. Its pretrained image features outperformed the more complex configurations in the completed comparison.
- Halving pseudo-label supervision in v2 raised LoRA F1 from 0.560 to 0.610, while frozen-baseline F1 fell from 0.767 to 0.721. Reducing the automatic labeler's influence helped the adapted models, but did not improve every configuration.
- Temporal encoding and gated multimodal fusion provided no consistent improvement over LoRA. In v2 Arm B, temporal F1 matched LoRA at 0.610 and fusion reached 0.603, so the added context did not justify its extra complexity under this design.

See [Results](RESULTS.md) for the complete experimental comparisons.

## Repository Guide

| Location | Contents |
| --- | --- |
| [Methodology](METHODOLOGY.md) | Data selection, supervision, alignment, architecture, experimental rationale |
| [Results](RESULTS.md) | Human and pseudo-reference results, event errors, interpretation |
| [Source](src/firesight) | Acquisition, annotation, alignment, models, evaluation |
| [Scripts](scripts) | Command-line preparation, training, and result reproduction |
| [Configurations](configs/ablations/README.md) | Final v1 and v2 settings |
| [Experiment Artifacts](experiments/README.md) | Dataset tables, predictions, histories, compact weights, loading instructions |
| [Tests](tests) | Data integrity, leakage, supervision, freezing, evaluation checks |

## Local Setup

Use Python 3.11 from the repository root.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev,reports]'
pytest -q
python scripts/reproduce_results.py --output outputs/reproduced
```

Result reproduction uses saved predictions and feature tables. It does not require images, a GPU, or PyTorch. Model execution additionally requires the training dependencies and pinned official DINOv2 source and backbone described in the artifact guide.

Raw data, credentials, environments, and generated outputs are excluded from Git. Historical deployment paths in the final configurations document the completed Delta runs. Restoring source images is necessary to rerun inference or training.

## Data Attribution

HPWREN imagery is credited to HPWREN, University of California San Diego, and the Regents of the University of California, under [CC BY-NC 4.0](https://www.hpwren.ucsd.edu/cc.html). Follow the original [FIgLib](https://www.hpwren.ucsd.edu/FIgLib/) citation and attribution requirements when reusing imagery. ERA5-Land, USGS, and DINOv2 retain their respective source terms and notices, linked in the methodology and artifact guide.
