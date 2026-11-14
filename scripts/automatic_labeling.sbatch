#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4,gpuA100x4
#SBATCH --gpus=1
#SBATCH --cpus-per-task=12
#SBATCH --mem=64G
#SBATCH --time=01:30:00
#SBATCH --job-name=firesight-auto-label-v1
#SBATCH --output=/projects/bidb/mmiovski/firesight/manifests/automatic_labeling/v1/gpu-label-%j.log
set -euo pipefail
cd /u/mmiovski/firesight
export PYTHONPATH=/u/mmiovski/firesight/src
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1
META=/projects/bidb/mmiovski/firesight/manifests/automatic_labeling/v1
.venv/bin/python -m pytest -q tests/test_autolabel.py > "$META/policy-tests-$SLURM_JOB_ID.log" 2>&1
module load pytorch-conda/2.8
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python -u scripts/automatic_label_figlib.py \
 --plan "$META/inference_plan.parquet" \
 --parent-dataset /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v1 \
 --model-root /work/hdd/bidb/mmiovski/firesight/models/dinov2-task9 \
 --output /work/hdd/bidb/mmiovski/firesight/experiments/automatic_labeling/v1 \
 --batch-size 16 --workers 8
