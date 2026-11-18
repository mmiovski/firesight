#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4-interactive,gpuA100x4-interactive
#SBATCH --gpus=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:20:00
#SBATCH --job-name=firesight-large-archive-check
#SBATCH --output=/projects/bidb/mmiovski/firesight/manifests/exports/dinov2_large/v1_18ff39b_20261118/verification-%j.out
#SBATCH --error=/projects/bidb/mmiovski/firesight/manifests/exports/dinov2_large/v1_18ff39b_20261118/verification-%j.err
set -euo pipefail
cd /projects/bidb/mmiovski/firesight/manifests/exports/dinov2_large/v1_18ff39b_20261118/analysis_source
module load pytorch-conda/2.8
export PYTHONPATH=/projects/bidb/mmiovski/firesight/manifests/exports/dinov2_large/v1_18ff39b_20261118/analysis_source/src
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1 PYTHONDONTWRITEBYTECODE=1
unset FIRESIGHT_PREPARATION_ONLY
export TMPDIR=/work/nvme/bidb/mmiovski/firesight/archive-verification-$SLURM_JOB_ID
mkdir -p "$TMPDIR"
PY=/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python
"$PY" -m pytest -q tests/test_experiment_archive.py tests/test_inference_checkpoint.py > /projects/bidb/mmiovski/firesight/manifests/exports/dinov2_large/v1_18ff39b_20261118/verification-tests.log 2>&1
"$PY" scripts/verify_dinov2_checkpoint_archive.py  --run-root /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1  --model-root /work/hdd/bidb/mmiovski/firesight/models/dinov2-task9  --dataset-root /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split  --output /projects/bidb/mmiovski/firesight/manifests/exports/dinov2_large/v1_18ff39b_20261118/generated  --training-commit 18ff39b35d90afa620e2e68b40da1ec9bba6c8b8 --gpu-roundtrip
