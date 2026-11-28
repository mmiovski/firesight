#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4,gpuA100x4
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=01:15:00
#SBATCH --job-name=firesight-v2-B-full_lora_gate
#SBATCH --output=/work/hdd/bidb/mmiovski/firesight/experiments/dinov2_large_v2_supervision_20261118/arm_b_weak_half/logs/%x-%j.out
#SBATCH --error=/work/hdd/bidb/mmiovski/firesight/experiments/dinov2_large_v2_supervision_20261118/arm_b_weak_half/logs/%x-%j.err
set -euo pipefail
unset FIRESIGHT_PREPARATION_ONLY
export PYTHONDONTWRITEBYTECODE=1
module load pytorch-conda/2.8
cd /u/mmiovski/firesight/.cache/training_releases/ee1504d0cc38569fa437773e320482efb649af47
export PYTHONPATH=/u/mmiovski/firesight/.cache/training_releases/ee1504d0cc38569fa437773e320482efb649af47/src
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1
PY=/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python
"$PY" scripts/verify_large_v2_release.py --release /u/mmiovski/firesight/.cache/training_releases/ee1504d0cc38569fa437773e320482efb649af47 --manifest /projects/bidb/mmiovski/firesight/manifests/training/dinov2_large_v2_supervision_20261118/release_manifest.json --policy /projects/bidb/mmiovski/firesight/manifests/training/dinov2_large_v2_supervision_20261118/calibration_policy.json
"$PY" scripts/train_fixed_ablation.py --config configs/ablations/large_v2/arm_b_weak_half/full_lora_gate.yaml --output /work/hdd/bidb/mmiovski/firesight/experiments/dinov2_large_v2_supervision_20261118/arm_b_weak_half/full_lora_gate --execute-training --authorize-full-training
