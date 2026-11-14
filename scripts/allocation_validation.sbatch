#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4-interactive,gpuA100x4-interactive
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=00:30:00
#SBATCH --job-name=firesight-allocation-checks
#SBATCH --output=/projects/bidb/mmiovski/firesight/manifests/multimodal/v4_two_split/checks-%j.log
set -euo pipefail
cd /u/mmiovski/firesight
export PYTHONPATH=/u/mmiovski/firesight/src
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
export FIRESIGHT_PREPARATION_ONLY=1 CUDA_VISIBLE_DEVICES=""
META=/projects/bidb/mmiovski/firesight/manifests/multimodal/v4_two_split
WORK=/work/nvme/bidb/mmiovski/firesight/allocation-validation-$SLURM_JOB_ID
mkdir -p "$WORK/tmp"
export TMPDIR="$WORK/tmp"
# Hash existing real weights before and after all checks. Never deserialize them.
.venv/bin/python scripts/snapshot_task9_weights.py --output "$WORK/weights-before.json"
.venv/bin/python -m pytest -q > "$META/project-tests-$SLURM_JOB_ID.log" 2>&1
.venv/bin/python scripts/validate_two_split.py \
 --root /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split \
 --parent /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v3_auto \
 --metadata "$META" --native-check --output "$META/validation-$SLURM_JOB_ID.json"
module load pytorch-conda/2.8
export FIRESIGHT_PREPARATION_ONLY=1 CUDA_VISIBLE_DEVICES=""
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python -m pytest -q tests/test_fixed_schedule_torch.py tests/test_fixed_schedule.py tests/test_two_split.py tests/test_combined_test.py tests/test_model_dataset.py > "$META/cpu-fixture-tests-$SLURM_JOB_ID.log" 2>&1
/u/mmiovski/firesight/.venv/bin/python scripts/snapshot_task9_weights.py --output "$WORK/weights-after.json" --compare "$WORK/weights-before.json"
cp "$WORK/weights-before.json" "$META/weights-before-$SLURM_JOB_ID.json"
cp "$WORK/weights-after.json" "$META/weights-after-$SLURM_JOB_ID.json"
