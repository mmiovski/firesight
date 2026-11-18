#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4,gpuA100x4
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=01:15:00
#SBATCH --job-name=firesight-v4-full_lora_gate
set -euo pipefail
cd /u/mmiovski/firesight
module load pytorch-conda/2.8
export PYTHONPATH=/u/mmiovski/firesight/src
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python scripts/train_fixed_ablation.py --config configs/ablations/two_split/full_lora_gate.yaml --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/full_lora_gate --execute-training --authorize-full-training
