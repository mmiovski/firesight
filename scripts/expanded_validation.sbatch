#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4-interactive,gpuA100x4-interactive
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --job-name=firesight-selective-validation-v2
#SBATCH --output=/projects/bidb/mmiovski/firesight/manifests/automatic_labeling/v1/selective-validation-%j.log
set -euo pipefail
cd /u/mmiovski/firesight
export PYTHONPATH=/u/mmiovski/firesight/src
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1
META=/projects/bidb/mmiovski/firesight/manifests/automatic_labeling/v1
DATA=/work/hdd/bidb/mmiovski/firesight/processed/multimodal/v3_auto
.venv/bin/python -m pytest -q > "$META/project-tests-$SLURM_JOB_ID.log" 2>&1
.venv/bin/python -u scripts/revise_automatic_eligibility.py --original /work/hdd/bidb/mmiovski/firesight/experiments/automatic_labeling/v1/labels --output /work/hdd/bidb/mmiovski/firesight/experiments/automatic_labeling/v1/labels_selective_v2
.venv/bin/python -u scripts/build_expanded_multimodal.py \
 --predictions /work/hdd/bidb/mmiovski/firesight/experiments/automatic_labeling/v1/labels_selective_v2/all_predictions.parquet \
 --parent-dataset /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v1 \
 --parent-metadata /projects/bidb/mmiovski/firesight/manifests/multimodal/v1 \
 --output "$DATA" --metadata /projects/bidb/mmiovski/firesight/manifests/multimodal/v3_auto \
 --feature-parent /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v2_auto \
 --feature-metadata /projects/bidb/mmiovski/firesight/manifests/multimodal/v2_auto
.venv/bin/python scripts/validate_expanded_loaders.py --root "$DATA" --output "$META/loader-validation-selective-v2.json"
module load pytorch-conda/2.8
TRAINPY=/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python
"$TRAINPY" -m pytest -q tests/test_training_models.py tests/test_automatic_labeler_training.py tests/test_autolabel.py tests/test_expanded_dataset.py tests/test_model_dataset.py tests/test_selective_labels.py > "$META/training-tests-$SLURM_JOB_ID.log" 2>&1
for mode in image image_lora temporal_lora full_lora_gate; do
 "$TRAINPY" -u scripts/train_ablation.py --config "configs/ablations/approved_four/$mode-expanded.yaml" --output "/work/hdd/bidb/mmiovski/firesight/experiments/automatic_labeling/v1/selective-validation-smoke-$SLURM_JOB_ID/$mode" --steps 2 --warmup 1 --batch-size 2
 done
