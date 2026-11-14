#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4-interactive,gpuA100x4-interactive
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=00:25:00
#SBATCH --job-name=firesight-task9-smoke
#SBATCH --output=/projects/bidb/mmiovski/firesight/manifests/multimodal/v1/gpu-smoke-%j.log
set -euo pipefail
cd /u/mmiovski/firesight
export PYTHONPATH=/u/mmiovski/firesight/src
export OMP_NUM_THREADS=8
export OPENBLAS_NUM_THREADS=1
export XFORMERS_DISABLED=1
export TORCH_HOME=/work/hdd/bidb/mmiovski/firesight/models/torch-cache-task9
META=/projects/bidb/mmiovski/firesight/manifests/multimodal/v1
DATA=/work/hdd/bidb/mmiovski/firesight/processed/multimodal/v1
WORK=/work/nvme/bidb/mmiovski/firesight/task9/reproduction-$SLURM_JOB_ID
RESULT=/work/hdd/bidb/mmiovski/firesight/experiments/task9-smoke/job-$SLURM_JOB_ID
mkdir -p "$WORK"
.venv/bin/python -m pytest -q > "$WORK/metadata-tests.log" 2>&1
.venv/bin/python scripts/validate_multimodal.py --root "$DATA" --metadata "$META" --reproduce-config configs/multimodal_delta.yaml --work "$WORK" > "$WORK/reproduction.log" 2>&1
module load pytorch-conda/2.8
TRAINPY=/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python
"$TRAINPY" -m pytest tests/test_training_models.py tests/test_model_dataset.py -q > "$WORK/training-tests.log" 2>&1
nvidia-smi
"$TRAINPY" -u scripts/task9_gpu_smoke.py --output "$RESULT" --steps 5
