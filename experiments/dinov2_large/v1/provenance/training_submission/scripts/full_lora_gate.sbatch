#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4,gpuA100x4
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=01:15:00
#SBATCH --job-name=firesight-v4-full_lora_gate
#SBATCH --output=/work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/logs/%x-%j.out
#SBATCH --error=/work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/logs/%x-%j.err
set -euo pipefail
unset FIRESIGHT_PREPARATION_ONLY
export PYTHONDONTWRITEBYTECODE=1
cd /u/mmiovski/firesight/.cache/training_releases/18ff39b35d90afa620e2e68b40da1ec9bba6c8b8
module load pytorch-conda/2.8
export PYTHONPATH=/u/mmiovski/firesight/.cache/training_releases/18ff39b35d90afa620e2e68b40da1ec9bba6c8b8/src
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1
/u/mmiovski/firesight/.venv/bin/python /projects/bidb/mmiovski/firesight/manifests/training/two_split_frozen_v1/verify_release.py
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python scripts/train_fixed_ablation.py --config configs/ablations/two_split/full_lora_gate.yaml --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/full_lora_gate --execute-training --authorize-full-training
